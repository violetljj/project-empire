import { dismissSheet } from './sheets.js';
// Desktop overlay mounted in the native WebView. One host snapshot drives all readouts.
import { observeHitRegions } from './hit-regions.js';
import { createChronicle } from './chronicle.js';
import { engraving } from './engraving.js';
import { facade } from './facades.js';
import { effigy } from './portraits.js';
import { createEstimate, reserveWarning } from './street.js';
import { tradeReceipt } from './duties.js';
import { createOrders, orderGlyph, orderEffect } from './orders.js';
import { seal } from './heraldry.js';
import { createCourt, civName, mountDial, ageName, era, ageOrder, oathName, unlockNames } from './court.js';
import { createIndex } from './index-book.js';
import { createMinimap } from './minimap.js';
import { createCity } from './city.js';
import { createGuidance } from './guidance.js';
import { createRoster } from './roster.js';
import { createSession } from './session.js';
import { createNetworkStatus } from './network.js';
import { createForecast } from './forecast.js';
import { createHegemony } from './hegemony.js';
import { createDiplomacy } from './diplomacy.js';
import { createMechanics } from './mechanics.js';
import { createRealm } from './realm.js';
import { createStock } from './stock.js';

const host = window.chrome?.webview;
const send = message => host?.postMessage(message);
const $ = id => document.getElementById(id);

// One 16:9 composition in logical pixels. The world and the native hit
// rectangles stay at display resolution. Wider fields just gain space.
let fieldScale;
function fitField() {
  if (!innerWidth || !innerHeight) return;
  fieldScale = Math.min(innerWidth / 1600, innerHeight / 900);
  $('hud').style.zoom = String(fieldScale);
}
fitField();
addEventListener('resize', fitField);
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

const COST_GLYPHS = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']];

// Always fall back within the same family of high-contrast vector marks.
const alternatives = { controls: 'helpBar', units: 'militia', buildings: 'house' };
const glyph = (set, id, cls) => engraving(set, id, cls) ??
  engraving(set, alternatives[set], cls) ?? engraving('controls', 'research', cls);
const CONTROL_ALIASES = { statAtk: 'sword', stopTab: 'stop' };
const hudIcon = (key, cls = 'hud-svg') => glyph('controls', CONTROL_ALIASES[key] ?? key, cls);
for (const [id, glyph] of [['deputy','steward'], ['realms','realms'], ['hegemony','councilCrown']]) {
  $(id + '-chip').insertAdjacentHTML('afterbegin', hudIcon(glyph));
}
const CARD = 'hud-svg field-command-icon';

function subjectIcon(kind, id, owner = state?.playerId) {
  if (kind === 'building') {
    // Use the same roofline for a site and its finished building. Never
    // project our age onto another realm or infer a missing identity.
    const ours = owner === state?.playerId;
    const civ = ours ? state?.civId : state?.diplomacy?.rivals?.find(r => r.playerId === owner)?.civId;
    return facade(id, civ, ours ? state?.age : undefined, CARD + ' elevation')
      ?? glyph('buildings', id, CARD);
  }
  if (kind === 'unit') {
    // Keep the profile from the train action through the queue to selection.
    return effigy(id) ?? engraving('units', id, CARD) ?? engraving('buildings', id, CARD) ?? glyph('units', 'militia', CARD);
  }
  if (kind === 'tech') return glyph('technology', id, CARD);
  if (kind === 'age') return glyph('technology', 'age-' + id, CARD);
  return hudIcon('research', CARD);
}

const portrait = item => item.camp
  ? subjectIcon('building', item.camp.buildingDefId, item.ownerId)
  : subjectIcon(item.kind === 'building' ? 'building' : 'unit', item.defId, item.ownerId);

// What a command produces, from its id: train/<b>/<unit>, research/<b>/<tech>, build/<def>,
// advance/<b>/<Age>/<branch>[/landmark], target/<order>.
function commandSubject(action) {
  const [verb, , subject, branch] = action.id.split('/');
  if (verb === 'train') return { kind: 'unit', id: subject };
  if (verb === 'research') return { kind: 'tech', id: subject };
  if (verb === 'build') return { kind: 'building', id: action.id.slice(6) };
  if (verb === 'advance') return { kind: 'age', id: subject.toLowerCase(), branch };
  return undefined;
}
const TARGET_ICONS = { rally: 'rally', attack_move: 'attackMove', patrol: 'patrol', bell: 'bell', garrison: 'garrison',
  pack: 'campPack', unpack: 'campUnpack', slaughter_1: 'slaughter', slaughter_5: 'slaughter' };
// Drafting residents (draft/militia, draft/repair, disband/<group>).
const DRAFT_ICONS = { militia: 'sword', repair: 'rebuild' };
// The eight civilisations' own orders (audit 4 P1-11): each its own glyph and a verb printed on the tile,
// since no one has learned these from another game. A refit shows the unit it becomes.
const MECHANIC_ICONS = { hire: 'gold', district: 'home', subvert: 'trade', reinforce: 'formationBox' };
function commandIcon(action) {
  const subject = commandSubject(action);
  if (subject) return subjectIcon(subject.kind, subject.id);
  const [verb, order] = action.id.split('/');
  const glyph = orderGlyph(action.id);
  if (glyph) return hudIcon(glyph, CARD);
  if (verb === 'exchange') return hudIcon(action.id.split('/')[3], CARD);
  if (verb === 'refit') return subjectIcon('unit', action.id.split('/')[3]);
  if (verb === 'redeem') return hudIcon(action.id.endsWith('/labor') ? 'rebuild' : 'carry', CARD);
  if (MECHANIC_ICONS[verb]) return hudIcon(MECHANIC_ICONS[verb], CARD);
  if (verb === 'draft') return hudIcon(DRAFT_ICONS[order] ?? 'regent', CARD);
  if (verb === 'disband') return hudIcon('retreat', CARD);
  return hudIcon(TARGET_ICONS[order] ?? (action.label.includes('警') ? 'bell' : 'move'), CARD);
}

function costHtml(cost, resources) {
  if (!cost) return '';
  const parts = COST_GLYPHS.filter(([k]) => cost[k] > 0).map(([k, glyph]) =>
    `<span class="cost-item${cost[k] > (resources?.[k] ?? 0) ? ' lack' : ''}" data-resource="${k}" aria-label="${cost[k]}${glyph}">${hudIcon(k, 'hud-svg cost-glyph')}${cost[k]}</span>`);
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}
const RESOURCE_ZH = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' };
// What is still missing for a price, said once: "还差 75 食物".
function shortfall(cost) {
  const missing = COST_GLYPHS.map(([k]) => [k, (cost?.[k] ?? 0) - (state.resources?.[k] ?? 0)]).filter(([, n]) => n > 0);
  return missing.length ? `<span class="age-short">还差 ${missing.map(([k, n]) => `${n} ${RESOURCE_ZH[k]}`).join('、')}</span>` : '';
}
// ── State ───────────────────────────────────────────────────────────────────────────────────────────
let state = null;
const nameOf = id => state?.names?.[id] ?? id;

const setDial = mountDial($('match-clock'));
const renderStock = createStock({ resources: RESOURCE_ZH, hudIcon, put });
function renderTopBar(previous) {
  const r = state.resources ?? {};
  for (const k of ['food', 'wood', 'gold', 'stone']) {
    if (!previous || previous.resources?.[k] !== r[k]) put($(`res-${k}`), String(r[k] ?? 0));
  }
  renderStock(state);
  put($('res-pop'), `${state.population}/${state.populationCap}`);
  const remaining = state.populationCap - state.population;
  const pop = $('res-pop').closest('.population');
  pop.classList.toggle('capped', remaining <= 0);
  pop.classList.toggle('near-cap', remaining > 0 && remaining <= 2);
  put($('age-badge'), ageName(state, state.age));
  put($('civ-badge'), civName(state));
  const s = Math.floor((state.tick ?? 0) / SIM_TPS);
  if (!previous || Math.floor((previous.tick ?? 0) / SIM_TPS) !== s) {
    setDial(s);
    put($('match-clock'), `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`);
  }
  if (!previous || previous.speed !== state.speed || previous.paused !== state.paused) renderSpeed();
}

// ── Match speed (old HUD index.html speed-group): pause left of the crown, the live speed right of it ──
$('speed-group').querySelector('[data-speed="0"]').innerHTML = hudIcon('pause');
$('speed-group').addEventListener('click', e => onOrder(e));   // onOrder is declared further down
// Keep the five speeds in place while picking. Reordering on each host
// echo used to put a different multiplier under a second quick click.
const rates = $('speed-group').querySelector('.speed-rates');
function pinRate() {
  if (!rates.querySelector('[data-anchor]')) rates.querySelector('.active')?.setAttribute('data-anchor', '');
}
function releaseRate() {
  if (!rates.matches(':hover,:has(:focus-visible)')) rates.querySelector('[data-anchor]')?.removeAttribute('data-anchor');
}
rates.addEventListener('pointerenter', pinRate);
rates.addEventListener('pointerleave', releaseRate);
rates.addEventListener('focusin', e => { if (e.target.matches(':focus-visible')) pinRate(); });
rates.addEventListener('focusout', () => queueMicrotask(releaseRate));
function roomControls({ host: leader }) {
  const group = $('speed-group');
  group.dataset.room = leader ? 'host' : 'guest';
  group.setAttribute('aria-label', leader ? '房主控制对局流速' : '当前流速，由房主控制');
  for (const button of group.querySelectorAll('.speed-btn')) {
    const value = Number(button.dataset.speed);
    button.hidden = ![0, 1, 2].includes(value);
    button.disabled = !leader;
    button.removeAttribute('data-anchor');
  }
  if (state) renderSpeed();
}

function renderSpeed() {
  const group = $('speed-group');
  // A host that publishes no speed cannot change it: no control rather than a dead one.
  group.hidden = typeof state.speed !== 'number';
  if (group.hidden) return;
  for (const button of group.querySelectorAll('.speed-btn')) {
    const value = Number(button.dataset.speed);
    const on = value === 0 ? !!state.paused : Math.abs(value - state.speed) < 1e-3;
    if (button.classList.contains('active') !== on) {
      button.classList.toggle('active', on);
      button.setAttribute('aria-pressed', String(on));
    }
  }
}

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
function revealSelection() {
  for (const panel of $('orders-dock').children) {
    if (panel.matches('section:not([hidden])')) pulse(panel, { opacity: [.82, 1] }, 75);
  }
}

// A single own unit's figures (selection-panel.ts stat chips): attack, range for missile troops, armour
// melee/pierce, speed in tiles per second; then its current task and load.
const SIM_TPS = 20;
const tiles = milli => (milli / 1000).toFixed(1).replace(/\.0$/, '');
const chip = (icon, label, value, note, detail = '') => `<span class="stat-chip" data-stat="${icon}" tabindex="0" role="group"
  aria-label="${label} ${value}" data-note="${esc(note)}" data-detail="${esc(detail)}">
  ${hudIcon(icon)}<small class="stat-label">${label}</small><span>${value}</span></span>`;
function statChips(inspect, wagon = false) {
  if (!inspect) return '';
  const chips = [];
  if (inspect.attack != null) chips.push(chip('statAtk', '攻击', inspect.attack, `主武器攻击力 ${inspect.attack}`, '不含兵种克制加成'));
  if (inspect.range > 1500) chips.push(chip('statRange', '射程', tiles(inspect.range), `最远射程 ${tiles(inspect.range)} 格`));
  // A packed camp is a cart with the camp's health: armour figures would only say 0/0.
  if (!wagon) chips.push(chip('shield', '护甲', `${inspect.meleeArmor}/${inspect.pierceArmor}`,
    `近战护甲 ${inspect.meleeArmor}　/　远程护甲 ${inspect.pierceArmor}`, '分别抵减近战和穿刺伤害'));
  if (inspect.speedMilli) {
    const speed = tiles(inspect.speedMilli * SIM_TPS);
    chips.push(chip('speed', '移速', speed, `每秒移动 ${speed} 格`));
  }
  return chips.join('');
}
// Reserve 100% for a full bar and 0% for an empty one. Preserve the
// fractional width of a small wound or a job that is about to finish.
const fieldPct = value => value > 0 && value < 100 ? Math.min(99, Math.max(1, Math.round(value))) : value;
function workLine(label, permille) {
  const done = Math.max(0, Math.min(100, permille / 10));
  return `<div class="camp-progress"><span>${label}</span>
    <span class="building-health-track" aria-hidden="true"><i style="width:${done}%"></i></span>
    <strong>${fieldPct(done)}%</strong></div>`;
}
const CAMP_STAGE = { packing: '收拢中', packed: '车队', unpacking: '展开中' };
const TASK_ZH = { idle: '待命', gather: '采集中', build: '建造中', repair: '修理中', attack: '交战中', move: '行军中', garrison: '驻守中' };
function unitOrder(inspect, resident) {
  const load = inspect?.carry;
  const carry = load ? `<span data-stat="carry" tabindex="0" role="group" aria-label="携带${RESOURCE_ZH[load.resource] ?? '资源'} ${load.amount}" data-note="单趟最多携带 ${load.capacity}">
    ${hudIcon(RESOURCE_ZH[load.resource] ? load.resource : 'carry')}${RESOURCE_ZH[load.resource] ?? ''}<b>${load.amount}<small>/${load.capacity}</small></b></span>` : '';
  const task = inspect?.task && !(resident && inspect.task === 'idle')
    ? `<div class="sel-status-line" data-task="${inspect.task}"><strong>${esc(TASK_ZH[inspect.task] ?? inspect.task)}</strong></div>` : '';
  return resident || task || carry ? `<div class="sel-unit-order">${resident}${task}${carry}</div>` : '';
}

let singleId;
function renderSelection() {
  const panel = $('selection-panel');
  const sel = state.selection ?? [];
  if (!sel.length && panel.hidden) return;
  const previous = singleId;
  singleId = sel.length === 1 ? sel[0].entityId : undefined;
  if (panel.hidden !== !sel.length) panel.hidden = !sel.length;
  if (singleId !== previous) panel.tabIndex = singleId != null && sel[0].kind === 'unit' ? 0 : -1;
  if (sel.length < 2) roster.clear();
  if (!sel.length) return;
  const first = sel[0];
  // Producers and builders (a building that trains or researches, villagers with their build list) lay
  // the dossier and the orders out as a production desk whose tile grid sets the width.
  const producing = (state.actions ?? []).some(a => a.kind === 'train' || a.kind === 'research' || a.kind === 'build');
  $('orders-dock').classList.toggle('production-orders', producing);
  if (sel.length === 1) {
    if (singleId !== previous) revealSelection();
    if ($('sel-inspector').dataset.kind !== first.kind) $('sel-inspector').dataset.kind = first.kind;
    const own = first.ownerId === state.playerId;
    const camp = first.camp;
    const name = nameOf(camp?.buildingDefId ?? first.defId);
    put($('sel-title'), name);
    $('sel-title').parentElement.classList.toggle('long-name', name.length > 4 && !camp);
    const relation = !own && state.diplomacy?.rivals?.find(r => r.playerId === first.ownerId)?.relation;
    const owner = { war: '敌方', ally: '同盟', peace: '和平', vassal: '藩属', overlord: '宗主' };
    put($('sel-sub'), own ? (camp?.phase === 'packed' ? CAMP_STAGE.packed : '') : owner[relation] ?? (first.ownerId < 0 ? '' : '他国'));
    const faction = relation === 'war' ? 'faction-badge enemy' : own || relation === 'ally' ? 'faction-badge ally' : 'faction-badge';
    if ($('sel-sub').className !== faction) $('sel-sub').className = faction;
    const hp = Math.max(0, Math.min(100, first.hpPermille / 10));
    const tone = hp > 55 ? '' : hp > 28 ? 'warn' : 'crit';
    const unit = first.kind === 'unit';
    const health = `<div class="sel-durability ${tone}" role="meter" aria-label="${unit ? '生命' : '耐久'}" aria-valuenow="${hp}"
      aria-valuemin="0" aria-valuemax="100"${hp === 100 ? ' data-full' : ''}>
      <span class="vital-line"><i style="width:${hp}%"></i></span>${hp < 100 ? '<strong>' + fieldPct(hp) + '%</strong>' : ''}</div>`;
    const work = camp && camp.phase !== 'packed' ? workLine(CAMP_STAGE[camp.phase], camp.permille)
      : first.buildPermille != null && first.buildPermille < 1000 ? workLine('建造中', first.buildPermille) : '';
    const cityInfo = city.dossier(first, state);
    const stats = statChips(state.inspect, camp && camp.phase !== 'packing');
    const inspector = $('sel-inspector');
    const keepStat = singleId === previous && document.activeElement?.dataset.stat;
    const changed = putHtml(inspector, `
      <div class="sel-portrait-frame">${portrait(first)}</div>
      <div class="sel-detail-col">${health}${stats ? '<div class="sel-stat-grid">' + stats + '</div>' : ''}${work}${unit ? '' : cityInfo}</div>
      ${unit ? unitOrder(state.inspect, cityInfo) : ''}`);
    // HP and load can change under the reader's fingers. Restore only a
    // passive stat on that same unit, never a queue cancellation button.
    if (changed && keepStat) {
      inspector.querySelector(`[data-stat="${keepStat}"]`)?.focus({ preventScroll: true });
    }
    if (state.productionQueue?.length || queueOwner !== null) renderQueue();
  } else {
    delete $('sel-inspector').dataset.kind;
    putHtml($('sel-inspector'), '');
    putHtml($('sel-queue'), '');
    queueOwner = null;
    // A casualty within the same squads shouldn't make the dock fade or jump.
    if (roster.render(state)) revealSelection();
  }
}

// The production queue of the selected building (selection-panel.ts): the head with its progress,
// the waiting jobs as chips; clicking one cancels it through its cancel_train action.
function renderQueue() {
  const queue = state.productionQueue ?? [];
  const cancels = new Map();
  for (const a of state.actions ?? []) {
    if (a.enabled && a.kind === 'cancel_train') cancels.set(a.id.slice(0, a.id.lastIndexOf('/')), a.id);
  }
  // An age takes time after the prosperity threshold. Keep that work
  // visible without turning the indicator into a one-click cancellation.
  const cancelId = q => q.item.kind === 'age' ? undefined
    : cancels.get(`cancel/${q.buildingId}/${q.index}`);
  const jobName = item => item.kind === 'age' ? `晋升 · ${ageOrder(state, item)}` : nameOf(item.id);
  const kindOf = item => item.kind === 'tech' ? 'tech' : item.kind === 'age' ? 'age' : 'unit';
  const attrs = (q, position = 0) => {
    const id = cancelId(q);
    const name = esc(jobName(q.item));
    const note = position ? `等候 ${position}/${queue.length - 1} · ${name}` : name;
    return id ? `type="button" data-id="${esc(id)}" data-cancel-queue-index="${q.index}" data-building-id="${q.buildingId}" data-queue-item="${esc(q.item.id)}" data-queue-kind="${q.item.kind}" aria-label="取消${name}" data-note="${note}" data-detail="点击取消此项"`
      : `tabindex="0" role="group" aria-label="${name}" data-note="${note}"`;
  };
  const head = queue[0];
  const tag = q => (cancelId(q) ? 'button' : 'div');
  const current = head ? `<${tag(head)} class="queue-head" ${attrs(head)}>
      <span class="queue-icon">${subjectIcon(kindOf(head.item), head.item.id)}</span>
      <span class="queue-body"><span class="queue-row"><b>${esc(jobName(head.item))}</b><span class="queue-pct"></span></span>
      <span class="queue-track"><i></i></span></span>
    </${tag(head)}>` : '';
  const waiting = queue.length > 1 ? `<div class="queue-rest"><small>等候 <b>${queue.length - 1}</b></small>
    <div class="queue-rank">${queue.slice(1).map((q, i) => {
      const element = cancelId(q) ? 'button' : 'span';
      return `<${element} class="queue-chip" ${attrs(q, i + 1)}>${subjectIcon(kindOf(q.item), q.item.id)}</${element}>`;
    }).join('')}</div></div>` : '';
  // The structure re-renders only when the queue itself changes; progress is written in place, so a job
  // that has just joined keeps its arrival animation while the head advances.
  const box = $('sel-queue');
  const owner = head?.buildingId ?? null;
  const changed = putHtml(box, current + waiting);
  if (head) {
    const done = Math.min(100, 100 * head.item.progressTicks / Math.max(1, head.item.totalTicks));
    const fill = box.querySelector('.queue-track > i');
    const scale = `scaleX(${+(done / 100).toFixed(3)})`;
    if (fill.style.transform !== scale) fill.style.transform = scale;
    put(box.querySelector('.queue-pct'), `${done < 100 ? Math.min(99, Math.round(done)) : 100}%`);
  }
  if (changed && owner !== null && owner === queueOwner && queue.length > queueSize) {
    box.querySelector('.queue-chip:last-child')?.classList.add('fresh');
  }
  queueSize = queue.length;
  queueOwner = owner;
}
let queueSize = 0;
let queueOwner = null;

// Both keyboard paging and the native pointer use the same current deck.
const orders = createOrders({ $, esc, commandIcon, subjectIcon, hudIcon, resources: RESOURCE_ZH, pulse,
  refresh() { renderCommands(); guidance.refresh(); },
  layout: () => scheduleRegions() });
function renderCommands() {
  // Workplace and squad-specific orders already live on their dossier rows.
  const actions = (state.actions ?? []).filter(a => a.kind !== 'terms' && a.kind !== 'cancel_train' && a.kind !== 'workplace'
    && !a.id.startsWith('select/') && !roster.orders.has(a.id));
  const ages = actions.filter(a => a.kind === 'advance_age');
  const replaced = orders.update(actions, ages.length ? ageTile(ages) : null, state);
  if (tipButton && replaced) {
    const next = card.querySelector('.build-site:hover');
    if (next && next.dataset.id === tipButton.dataset.id) {
      tipButton = next;
      next.setAttribute('aria-describedby', tooltip.id);
    } else hideTip();
  }
  // Even with stable controls, quotes and the open chooser depend on current
  // prices, requirements, research and our progress towards victory.
  if (tipButton) showTip(tipButton);
  if (!$('age-chooser').hidden) {
    if (ages.length && card.querySelector('[data-age-open]')) renderAgeChooser();
    else closeAgeChooser();
  }
}

// The age tile stands for all the ways to the next age: one price, enabled when any of them is.
function ageTile(ages) {
  const target = commandSubject(ages[0]).id;
  return { id: 'age', target, cost: ages[0].cost, enabled: ages.some(a => a.enabled),
    label: `晋升${ageName(state, target)}`, hotkey: ages.find(a => a.hotkey)?.hotkey };
}

// ── Age chooser: one card per branch, advancing in place or by raising its landmark ─────────────────
function renderAgeChooser() {
  const ages = (state.actions ?? []).filter(a => a.kind === 'advance_age');
  if (!ages.length) return closeAgeChooser();
  const target = commandSubject(ages[0]).id;
  const price = costHtml(ages[0].cost, state.resources);
  const progress = state.mechanics?.ageProgress;
  const measure = progress?.sources?.length === 1 && progress.sources[0].kind === 'prosperity' ? '繁荣度' : '晋升进度';
  const requirement = price ? `<span>晋升费用</span>${price}${shortfall(ages[0].cost)}`
    : progress?.targetAge === target ? `<span>${measure}</span><b>${progress.current}/${progress.threshold}</b>` : '';
  const action = (a, text) => `<button type="button" class="age-act${a.id.endsWith('/landmark') ? ' landmark' : ''}" data-id="${esc(a.id)}"${a.enabled ? '' : ' aria-disabled="true"'}>${esc(text)}</button>`;
  const branches = ages.filter(a => !a.id.endsWith('/landmark')).map(a => {
    const landmark = ages.find(l => l.id === a.id + '/landmark');
    const branch = commandSubject(a).branch;
    const name = branch ? oathName(state, branch, a.label.split('・')[1] ?? a.label) : ageName(state, target);
    const rewards = unlockNames(state, target, branch);
    return `<section class="age-branch"><strong class="age-branch-name">${esc(name)}</strong>
      ${rewards.length ? `<small class="age-unlocks">解锁　${esc(rewards.join('、'))}</small>` : ''}
      <div class="age-acts">${action(a, '就地晋升')}${landmark ? action(landmark, landmark.label) : ''}</div></section>`;
  }).join('');
  putHtml($('age-chooser'), `<header class="age-head"><span class="age-mark">${subjectIcon('age', target)}</span>
      <h3>晋升至${esc(ageName(state, target))} · ${era(target)}</h3>
      <button type="button" class="age-close" aria-label="收起" data-age-close>${hudIcon('close')}</button></header>
    ${requirement ? `<div class="age-price">${requirement}</div>` : ''}
    <div class="age-branches">${branches}</div>`);
}
function chooseAdvancement() {
  // The advisor can be followed while the production desk is on its build page.
  orders.revealSubject();
  const tile = card.querySelector('[data-age-open]');
  if (tile) openAgeChooser(tile);
  else $('age-line').click();
}
function openAgeChooser(tile) {
  const chooser = $('age-chooser');
  renderAgeChooser();
  hideTip();
  chooser.hidden = false;
  placeAbove(chooser, tile, $('command-panel'));
  tile.classList.add('active');
}
function closeAgeChooser() {
  $('age-chooser').hidden = true;
  document.querySelector('[data-age-open].active')?.classList.remove('active');
}

// ── Tooltip (command-card.ts setTip) ────────────────────────────────────────────────────────────────
const tooltip = $('cmd-tooltip');
let tipButton;
function hideTip() {
  if (tipButton?.matches('.build-site')) estimate.clear();
  tipButton?.removeAttribute('aria-describedby');
  tipButton = null;
  tooltip.classList.add('hidden');
}
function showTip(button) {
  if (!button.isConnected || button.closest('.order-fan[hidden]') || !$('age-chooser').hidden || !$('tech-index').hidden || state?.matchEnded) return hideTip();
  const ages = (state?.actions ?? []).filter(a => a.kind === 'advance_age');
  const action = button.hasAttribute('data-age-open') ? ages.length && ageTile(ages)
    : (state?.actions ?? []).find(a => a.id === button.dataset.id);
  if (!action) return hideTip();
  const moved = tipButton !== button;
  if (moved) {
    if (tipButton?.matches('.build-site')) estimate.clear();
    tipButton?.removeAttribute('aria-describedby');
    tipButton = button;
    button.setAttribute('aria-describedby', tooltip.id);
  }
  const build = action.kind === 'build';
  tooltip.classList.toggle('estimate', build);
  const content = build ? estimate.quote(action, state) : orderTip(action);
  const changed = putHtml(tooltip, content);
  if (!changed && !moved) return;
  tooltip.classList.remove('hidden');
  // Clear the category row above the street and any taller stack of orders.
  placeAbove(tooltip, button, button.closest('.order-fan') ?? card, $('vil-build-tabs'));
}
function blockedOrder(action) {
  if (state.observing) return '观战中，不能下令';
  if (action.id === 'order/stop') return '暂无可停止的行动';
  const note = state.orderNotes?.[action.id];
  const progress = action.id === 'age' && state.mechanics?.ageProgress;
  const reason = progress && progress.current < progress.threshold
    ? `晋升进度 ${progress.current}/${progress.threshold}` : note;
  const requirement = reason && `<span class="age-short">${esc(reason)}</span>`;
  return [requirement, shortfall(action.cost)].filter(Boolean).join('　') || '暂不可用';
}
function orderTip(action) {
  if (action.id.startsWith('exchange/')) {
    const receipt = tradeReceipt(action, state, RESOURCE_ZH, shortfall);
    if (receipt) return receipt;
  }
  const effect = orderEffect(action.id) ?? (action.kind === 'research' && book.description(commandSubject(action)?.id));
  const key = action.hotkey && action.enabled ? `<kbd class="cmd-tip-key">${esc(action.hotkey)}</kbd>` : '';
  const price = costHtml(action.cost, state.resources);
  const cost = price ? `<div class="tip-cost">${price}${key}</div>` : '';
  const description = effect ? `<div class="tip-desc">${esc(effect)}</div>` : '';
  const current = tipButton.getAttribute('aria-pressed') === 'true';
  const why = current || action.enabled ? '' : `<div class="tip-desc">${blockedOrder(action)}</div>`;
  const risk = action.kind === 'train' || action.kind === 'research' ? reserveWarning(action, state) : '';
  return `<strong>${esc(action.label)}${price ? '' : key}</strong>${description}${why}${cost}${risk}`;
}
// Keep the centre of a preview on the button even as its text changes.
function placeAbove(panel, button, ...rows) {
  const anchor = button.getBoundingClientRect();
  const width = panel.offsetWidth;
  const x = (anchor.left + anchor.width / 2) / fieldScale - width / 2;
  const top = Math.min(...rows.filter(row => !row.hidden).map(row => row.getBoundingClientRect().top));
  const y = top / fieldScale - panel.offsetHeight - 10;
  panel.style.left = Math.max(8, Math.min(innerWidth / fieldScale - width - 8, x)) + 'px';
  panel.style.top = Math.max(8, y) + 'px';
}
const card = $('command-grid');
const estimate = createEstimate({ card, hudIcon, esc, refresh: showTip });
// WebView can hold a normal mouseover for a compositor frame. Use the
// earliest hit for the quote, never for orders. One render per button edge,
// not per sample (including travel across the SVG inside a single button).
let overTile;
function followTip(e) {
  if (e.buttons) return;
  const button = e.target.closest('.cmd-btn, .build-site');
  if (button === overTile) return;
  overTile = button;
  if (button) showTip(button); else hideTip();
}
card.addEventListener('pointerrawupdate', followTip, { passive: true });
card.addEventListener('mouseover', followTip);
card.addEventListener('focusin', e => {
  if (e.target.matches(':is(.cmd-btn, .build-site):focus-visible')) showTip(e.target);
});
card.addEventListener('focusout', hideTip);
card.addEventListener('mouseleave', () => { overTile = null; hideTip(); });
window.addEventListener('blur', hideTip);
window.addEventListener('resize', hideTip);
// WebView focus and battlefield focus route Esc differently. Dismiss the
// foreground choice once; never open the game menu behind it.
function dismissOrderChoice() {
  if (!$('tech-index').hidden || document.querySelector('[aria-modal="true"]:not([hidden])')) return false;
  if (!$('age-chooser').hidden) {
    const returnFocus = $('age-chooser').contains(document.activeElement);
    closeAgeChooser();
    if (returnFocus) card.querySelector('[data-age-open]')?.focus({ preventScroll: true });
    return true;
  }
  return diplomacy.dismiss() || orders.dismissFan() || dismissSheet();
}
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  hideTip();
  if (!dismissOrderChoice()) return;
  e.preventDefault();
  e.stopPropagation();
}, true);
document.addEventListener('pointerdown', e => {
  if (!$('age-chooser').hidden && !e.target.closest('#age-chooser, [data-age-open]')) closeAgeChooser();
});

const onOrder = e => {
  const age = e.target.closest('[data-age-open]');
  if (age) return $('age-chooser').hidden ? openAgeChooser(age) : closeAgeChooser();
  if (e.target.closest('[data-age-close]')) return closeAgeChooser();
  const button = e.target.closest('[data-id]');
  if (!button || button.getAttribute('aria-disabled') === 'true') return;
  if (button.matches('.build-site, .order-fan .cmd-btn')) hideTip();
  // A click can move focus off the previous quote after pointerover.
  // Keep the current lot under inspection while its price changes.
  if (button.dataset.id.startsWith('exchange/') && button.matches(':hover, :focus-visible')) showTip(button);
  send({ type: 'action', actionId: button.dataset.id });
  if (button.matches('.cmd-btn:not(.quote), .build-site')) pulse(button, [
    { color: 'var(--gold)' }, { color: 'var(--bright)' },
  ], 125);
  if (button.closest('#age-chooser')) closeAgeChooser();
};
$('orders-dock').addEventListener('click', onOrder);
$('age-chooser').addEventListener('click', onOrder);
$('idle-rail').addEventListener('click', onOrder);

// ── Idle rail (hud-controller.ts updateIdleCount): the count on each button, lit while anyone waits ──
// Keep the hover path open across any special measures below population.
const population = $('res-pop').closest('.population');
const citizens = population.closest('.citizens');
population.addEventListener('pointerenter', () => citizens.classList.add('inspect-idle'));
const leaveCensus = () => citizens.classList.remove('inspect-idle');
citizens.addEventListener('pointerleave', leaveCensus);
population.addEventListener('focus', () => {
  if (population.matches(':focus-visible')) citizens.classList.add('tab-idle');
});
citizens.addEventListener('focusout', e => {
  if (e.relatedTarget !== population && !$('idle-rail').contains(e.relatedTarget)) {
    citizens.classList.remove('tab-idle');
  }
});

function renderIdle() {
  const rail = $('idle-rail');
  if (rail.hidden !== !state.idle) rail.hidden = !state.idle;
  const tabIndex = rail.hidden ? -1 : 0;
  if (population.tabIndex !== tabIndex) population.tabIndex = tabIndex;
  if (!state.idle) return;
  for (const [id, count] of [['vil', state.idle.villagers], ['mil', state.idle.military]]) {
    const button = $(`btn-idle-${id}`);
    const action = (state.actions ?? []).find(a => a.id === button.dataset.id);
    put($(`idle-${id}-count`), String(count));
    button.classList.toggle('has-idle', count > 0);
    button.toggleAttribute('disabled', !action?.enabled);
    const title = `${button.getAttribute('aria-label')} · 当前空闲 ${count}${action?.hotkey ? ` (${action.hotkey})` : ''}`;
    if (button.title !== title) button.title = title;
  }
}

// ── Drag-select: the host sends the box in physical pixels while the left button sweeps the field ────────
function drawMarquee(rect) {
  let box = $('selection-box');
  if (!rect) { if (box) box.hidden = true; return; }
  if (!box) { box = document.createElement('div'); box.id = 'selection-box'; box.setAttribute('aria-hidden', 'true'); document.body.append(box); }
  const [l, t, r, b] = rect.map(v => v / devicePixelRatio);
  Object.assign(box.style, { left: `${l}px`, top: `${t}px`, width: `${r - l}px`, height: `${b - t}px` });
  box.hidden = false;
}

const { scheduleRegions, refreshRegions } = observeHitRegions(send);
const chronicle = createChronicle({ put, putHtml, onOrder, tps: SIM_TPS, onLayout: scheduleRegions });
const court = createCourt({ ages: AGE_ORDER });
const book = createIndex({ send, esc, hudIcon, subjectIcon, costHtml, ages: AGE_ORDER,
  tps: SIM_TPS, live: !!host, onLayout: scheduleRegions });

function render(next) {
  const previous = state;
  const reset = !previous || next.playerId !== previous.playerId || next.civId !== previous.civId
    || next.tick < previous.tick || next.matchEnded !== previous.matchEnded;
  if (reset && previous) {
    hideTip();
    closeAgeChooser();
    orders.reset();
  }
  court.render(next, state);
  book.render(next, state);
  state = next;
  renderTopBar(previous);
  renderSelection();
  renderCommands();
  renderIdle();
  chronicle.render(state);
  city.render(state);
  session.render(state);
  forecast.render(state);
  hegemony.render(state);
  diplomacy.render(state);
  mechanics.render(state);
  realm.render(state);
  guidance.render(state, reset);
  minimap.setRegions(state.regions);
  if (reset) refreshRegions();
  if (!previous) {
    $('viewport-root').style.removeProperty('opacity');
    // The page listening for messages isn't the same as a usable command bar.
    requestAnimationFrame(() => send({ type: 'field_ready' }));
  }
}

for (const k of ['food', 'wood', 'gold', 'stone', 'pop']) $(`ico-${k}`).innerHTML = hudIcon(k);
const city = createCity({ hudIcon, esc, put, putHtml, send, chooseAdvancement });
const roster = createRoster({ hudIcon, portrait, nameOf, esc, put, putHtml, send, resources: RESOURCE_ZH });
const forecast = createForecast({ esc, putHtml });
const hegemony = createHegemony({ esc, send, onLayout: scheduleRegions });
const mechanics = createMechanics({ esc, send, onLayout: scheduleRegions, icon: glyph, toast: (...args) => session.toast(...args) });
const network = createNetworkStatus({ esc, onLayout: scheduleRegions });
const diplomacy = createDiplomacy({ esc, send, onLayout: scheduleRegions,
  crest: civ => seal(civ, 32) });
const realm = createRealm({ esc, send, onLayout: scheduleRegions,
  icon: glyph });
const session = createSession({ hudIcon, esc, send, live: !!host, onLayout: scheduleRegions });
const guidance = createGuidance({ $, put, putHtml, send, session, city, hudIcon, chooseAdvancement });
$('ico-idle').innerHTML = hudIcon('idle');
$('ico-idle-mil').innerHTML = hudIcon('sword');

// ── Minimap (minimap.js) and its back-home button ─────────────────────────────────────────────────────
const minimap = createMinimap($('minimap-canvas'), send);
$('btn-center-tc').innerHTML = hudIcon('home');
$('btn-center-tc').addEventListener('click', () => {
  const home = minimap.home();
  if (home) send({ type: 'jump', x: home[0], y: home[1] });
});

if (host) {
  let observing = false;
  host.addEventListener('message', e => {
    if (e.data?.type === 'map' || e.data?.type === 'chart') {
      minimap.receive(e.data);
      // A generated map's name is an id and seed; the atlas then keeps its own title.
      if (e.data.type === 'map') {
        refreshRegions();
        const name = /[一-鿿]/.test(e.data.name ?? '') ? e.data.name : '战场舆图';
        putHtml($('map-name'), esc(name).replace(/(\s+#\d+)$/, '<span>$1</span>'));
      }
    } else if (e.data?.type === 'seat') observing = e.data.observing;
    else if (e.data?.type === 'state') { minimap.setPlayer(e.data.playerId); render({ ...e.data, observing }); }
    else if (e.data?.type === 'marquee') drawMarquee(e.data.rect);
    else if (e.data?.type === 'lesson') guidance.sample(e.data);
    else if (e.data?.type === 'placement') {
      guidance.tool(e.data);
      orders.placement(e.data.building);
    }
    else if (e.data?.type === 'research_index') {
      book.receive(e.data);
      if (tipButton) showTip(tipButton);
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
      const next = network.receive(e.data);
      if (next.controlsChanged) roomControls({ host: next.host && next.connected !== false });
      session.receive(next);
      mechanics.network(next);
    }
    else if (e.data?.type === 'ui' || e.data?.type === 'graphics' || e.data?.type === 'settings') {
      if (e.data.type === 'ui') hideTip();
      session.receive(e.data);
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
  refreshRegions();
} else {
  const { review } = await import('./field-review.js');
  review({ render, session, mechanics, realm, minimap });
}
