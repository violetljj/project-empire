// Desktop overlay mounted in the native WebView. One host snapshot drives all readouts.
import { mountInkHints } from './field-hints.js';
import { fieldLayout } from './field-layout.js';
import { stateFrames } from './state-frames.js';
import { dismissSheet } from './sheets.js';
import { observeHitRegions } from './hit-regions.js';
import { createChronicle } from './chronicle.js';
import { ticksPerSecond } from './race-reading.js';
import { costHtml, createSubjects, glyph, hudIcon, RESOURCE_ZH } from './field-subjects.js';
import { createIdleRail, createTopBar } from './field-status.js';
import { createSelection } from './field-selection.js';
import { createOrders } from './orders.js';
import { createCommands } from './field-commands.js';
import { createFieldInput } from './field-input.js';
import { seal } from './heraldry.js';
import { createCourt } from './court.js';
import { createIndex } from './index-book.js';
import { createMinimap } from './minimap.js';
import { coverRestore, restoreMap, uncover } from './archive-curtain.js';
import { createCity } from './city.js';
import { createGuidance } from './guidance.js';
import { createSortie } from './sortie.js';
import { createSession } from './session.js';
import { createNetworkStatus } from './network.js';
import { createForecast } from './forecast.js';
import { createHegemony } from './hegemony.js';
import { createDiplomacy } from './diplomacy.js';
import { createMechanics } from './mechanics.js';
import { createRealm } from './realm.js';

const host = window.chrome?.webview;
const send = message => host?.postMessage(message);
const $ = id => document.getElementById(id);

mountInkHints($('hud'));
const { scaleField, placeAbove, drawMarquee } = fieldLayout($);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };
// Store long generated SVG strings outside the DOM. They are equality keys, not attributes.
const lastMarkup = new WeakMap();
const putHtml = (el, html) => {
  if (lastMarkup.get(el) === html) return false;
  lastMarkup.set(el, html);
  el.innerHTML = html;
  return true;
};

const AGE_ORDER = ['dark', 'feudal', 'castle', 'imperial'];
for (const [id, icon] of [['deputy', 'steward'], ['realms', 'realms'], ['hegemony', 'councilCrown']]) {
  $(id + '-chip').insertAdjacentHTML('afterbegin', hudIcon(icon));
}
$('view-seat').insertAdjacentHTML('afterbegin', hudIcon('vision'));

let state = null;
const current = () => state;
const subjects = createSubjects(current);
const toast = (...args) => session.toast(...args);
const topBar = createTopBar({ $, put, toast, onOrder: e => onOrder(e) });

// Restart only the feedback we own. Reading offsetWidth between successive
// counter writes used to force layout once per resource, then again on selection.
const pulses = new WeakMap();
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
function pulse(el, frames, duration, easing = 'cubic-bezier(.2,.8,.2,1)') {
  pulses.get(el)?.cancel();
  if (!host || reduceMotion.matches || document.documentElement.dataset.motion === 'reduced') return;
  const animation = el.animate(frames, { duration, easing });
  pulses.set(el, animation);
}

// Both keyboard paging and the native pointer use the same current deck.
const orders = createOrders({ $, esc, commandIcon: subjects.commandIcon, subjectIcon: subjects.subjectIcon,
  hudIcon, resources: RESOURCE_ZH, pulse, layout: () => scheduleRegions(),
  refresh() { commands.render(selection.orders); guidance.refresh(); } });
const commands = createCommands({ $, esc, putHtml, placeAbove, pulse, orders, current, send, live: !!host,
  research: id => book.description(id), dismissLayer: dismissOrderChoice });
const { onOrder, chooseAdvancement, hideTip } = commands;
const renderIdle = createIdleRail({ $, put, onOrder });

// WebView focus and battlefield focus route Esc differently. Dismiss the
// foreground choice once; never open the game menu behind it.
function dismissOrderChoice() {
  if (!$('tech-index').hidden || document.querySelector('[aria-modal="true"]:not([hidden])')) return false;
  if (minimap.dismiss?.() || commands.dismissAge()) return true;
  // A player can read the history without closing the ledger behind it.
  if ($('event-ticker').contains(document.activeElement) && session.foldNews()) return true;
  return diplomacy.dismiss() || orders.dismissFan() || dismissSheet() || city.dismiss() || session.foldNews();
}

const { scheduleRegions, refreshRegions } = observeHitRegions(send, host);
const chronicle = createChronicle({ survey: () => minimap.survey?.(), put, putHtml, send, onOrder, onLayout: scheduleRegions,
  review: () => session.open.archive('review') });
const court = createCourt({ ages: AGE_ORDER });
const book = createIndex({ send, esc, hudIcon, subjectIcon: subjects.subjectIcon, costHtml, ages: AGE_ORDER,
  live: !!host, onLayout: scheduleRegions });

// Terrain and WebView paint are separate. Do not acknowledge a page painted
// underneath the dark loading veil: early orders would land on a hidden map.
let exposed = false, painted = false;
function confirmField() {
  if (!exposed || !state || painted) return;
  painted = true;
  requestAnimationFrame(() => requestAnimationFrame(() => {
    if (exposed && !$('first-frame')) send({ type: 'field_ready' });
    else painted = false;
  }));
}

let loaded = false;
function render(next) {
  const previous = state;
  const reset = loaded || !previous || next.playerId !== previous.playerId || next.civId !== previous.civId
    || next.observing !== previous.observing || next.review !== previous.review
    || next.tick < previous.tick || next.matchEnded !== previous.matchEnded;
  loaded = false;
  if (reset && previous) commands.reset();
  court.render(next, state);
  book.render(next, state);
  state = next;
  if (reset) {
    const seat = $('view-seat');
    // Archive playback identifies the seat in its own transport.
    seat.hidden = !state.observing || !!state.review;
    if (!seat.hidden) put(seat.lastElementChild, `第 ${state.playerId + 1} 席视野`);
    scheduleRegions();
  }
  topBar.render(state, previous);
  selection.render(state);
  commands.render(selection.orders);
  renderIdle(state);
  chronicle.render(state);
  city.render(state, reset);
  session.render(state);
  forecast.render(state);
  fieldInput.render(state);
  minimap.setRegions(state.regions, state);
  hegemony.render(state);
  diplomacy.render(state, reset && !state.matchEnded);
  mechanics.render(state, reset);
  network.field(state);
  realm.render(state);
  guidance.render(state, reset);
  sortie(state, reset);
  if (reset) refreshRegions();
  if (!previous) {
    $('viewport-root').style.removeProperty('opacity');
    confirmField();
  }
}

for (const k of [...Object.keys(RESOURCE_ZH), 'pop']) $(`ico-${k}`).innerHTML = hudIcon(k);
const city = createCity({ hudIcon, esc, put, putHtml, send, chooseAdvancement });
const selection = createSelection({ $, esc, put, putHtml, pulse, send, city, subjects });
const forecast = createForecast({ esc, putHtml });
const hegemony = createHegemony({ esc, send, onLayout: scheduleRegions, sectors: () => minimap.sectors?.() ?? [] });
const mechanics = createMechanics({ esc, send, onLayout: scheduleRegions, icon: glyph, toast });
const network = createNetworkStatus({ esc, send, onLayout: scheduleRegions });
const diplomacy = createDiplomacy({ esc, send, onLayout: scheduleRegions, report: item => session.report(item),
  crest: civ => seal(civ, 32) });
const realm = createRealm({ esc, send, onLayout: scheduleRegions, icon: glyph });
const session = createSession({ hudIcon, esc, send, live: !!host, onLayout: scheduleRegions, home: () => minimap.home(),
  markFronts: (fronts, focus) => minimap.markFronts(fronts, focus) });
const fieldInput = createFieldInput({ send, hudIcon, onLayout: scheduleRegions });
const guidance = createGuidance({ $, put, putHtml, send, session, city, hudIcon, chooseAdvancement });
const sortie = createSortie({ send, put, onLayout: scheduleRegions });
$('ico-idle').innerHTML = hudIcon('idle');
$('ico-idle-mil').innerHTML = hudIcon('sword');

// ── Minimap (minimap.js) and its back-home button ─────────────────────────────────────────────────────
const minimap = createMinimap($('minimap-canvas'), send, scheduleRegions);
$('btn-center-tc').innerHTML = hudIcon('home');
$('btn-center-tc').addEventListener('click', () => {
  const home = minimap.home();
  if (home) send({ type: 'jump', x: home[0], y: home[1] });
});

if (host) {
  let observing = false, review = false, practice = false;
  const frames = stateFrames(send);
  host.addEventListener('message', e => {
    if (e.data?.type === 'probe_ui') {
      import('./field-proof.js').then(m => m.observeControls(send, () =>
        state && { tick: state.tick, tps: ticksPerSecond(state) }));
      return;
    }
    if (e.data?.type === 'first_frame') {
      const waiting = e.data.waiting;
      exposed = !waiting;
      $('hud').inert = waiting;
      if (waiting && !$('first-frame')) {
        const cover = document.createElement('div');
        cover.id = 'first-frame';
        cover.setAttribute('role', 'status');
        cover.textContent = '正在铺开战场…';
        $('hud').after(cover);
      }
      const cover = $('first-frame');
      if (waiting && e.data.restore) coverRestore(cover);
      if (!waiting && cover) {
        uncover(cover);
        // The saved scene may have taken longer to render than a notice
        // stays visible. Explain how to resume after, not under, the cover.
        if (cover.dataset.restore) session.fieldReady();
      }
      confirmField();
      return;
    }
    fieldInput.receive(e.data);
    if (e.data?.type === 'field_input') minimap.route?.(e.data);
    if (['archive_loaded', 'archive_state'].includes(e.data?.type)) {
      const meta = e.data.type === 'archive_loaded' ? e.data : e.data.state;
      review = !!meta?.review;
      practice = !!meta?.practice;
      if (e.data.type === 'archive_loaded') {
        loaded = true;
        minimap.reset?.();
        guidance.sample(null);
        document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
      }
      session.receive(e.data);
      return;
    }
    if (e.data?.type === 'settings') {
      if (scaleField(e.data.hudScale)) scheduleRegions();
      document.body.classList.toggle('reduced-effects', !!e.data.reducedEffects);
      document.documentElement.dataset.motion = e.data.reducedEffects ? 'reduced' : 'normal';
      document.body.classList.toggle('high-contrast', !!e.data.highContrast);
      minimap.contrast?.(!!e.data.highContrast);
    }
    if (e.data?.type === 'map' || e.data?.type === 'chart') {
      minimap.receive(e.data);
      network.chart(e.data);
      // A generated map's name is an id and seed; the atlas then keeps its own title.
      if (e.data.type === 'map') {
        refreshRegions();
        const name = /[一-鿿]/.test(e.data.name ?? '') ? e.data.name : '战场舆图';
        restoreMap(name);
        putHtml($('map-name'), esc(name).replace(/(\s+#\d+)$/, '<span>$1</span>'));
      }
    } else if (e.data?.type === 'seat') observing = e.data.observing;
    else if (e.data?.type === 'state' || e.data?.type === 'state_patch') {
      const frame = frames.read(e.data);
      if (frame) {
        minimap.setPlayer(frame.playerId);
        render({ ...frame, observing, review, practice });
      }
    }
    else if (e.data?.type === 'marquee') drawMarquee(e.data.rect);
    else if (e.data?.type === 'lesson') guidance.sample(e.data);
    else if (e.data?.type === 'placement') {
      guidance.tool(e.data);
      orders.placement(e.data.building);
    }
    else if (e.data?.type === 'research_index') {
      book.receive(e.data);
      commands.refreshTip();
    }
    else if (e.data?.type === 'ui' && book.shortcut(e.data.action)) { hideTip(); return; }
    else if (e.data?.type === 'ui' && e.data.action === 'dismiss_layer') {
      hideTip();
      dismissOrderChoice();
    }
    else if (e.data?.type === 'ui' && e.data.action === 'menu' && dismissOrderChoice()) {
      hideTip();
      // As with the atlas, undo only the pause the host just requested.
      if (!state?.paused) send({ type: 'menu', action: 'resume' });
    }
    else if (e.data?.type === 'ui' && e.data.action === 'build_category') orders.cycle();
    else if (e.data?.type === 'network') {
      const next = network.receive(e.data, minimap.beacon);
      chronicle.multiplayer(!!next);
      if (next.controlsChanged) topBar.roomControls(next, state);
      session.receive(next);
      mechanics.network(next);
    }
    else if (['ui', 'graphics', 'settings', 'diagnostics'].includes(e.data?.type)) {
      if (e.data.type === 'ui') hideTip();
      session.receive(e.data);
      if (e.data.type === 'settings' && e.data.shortcuts) guidance.refresh();
    }
    else if (e.data?.type === 'blur') { hideTip(); document.activeElement?.blur(); }
    // A press on the battlefield never reaches the page: it stands in as an outside press for every sheet
    // that closes on one (realms, hegemony, ages, deputies).
    else if (e.data?.type === 'field') document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
  });
  // Modal sheets own their entire focus session, including their text fields.
  const typing = el => !el?.closest?.('[aria-modal="true"]') && el?.matches?.('input:not([type=button], [type=checkbox], [type=radio]), textarea');
  document.addEventListener('focusin', e => { if (typing(e.target)) send({ type: 'editing', active: true }); });
  document.addEventListener('focusout', e => { if (typing(e.target) && !typing(e.relatedTarget)) send({ type: 'editing', active: false }); });
  // Tell the host this page is listening (a hot reload replaces the page mid-session).
  send({ type: 'ready' });
  frames.listen();
  refreshRegions();
} else {
  const { review } = await import('./field-review.js');
  review({ render, session, mechanics, realm, minimap });
}
