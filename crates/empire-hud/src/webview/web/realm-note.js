import { camera } from './city-facts.js';
import { engraving } from './engraving.js';
import { ticksPerSecond } from './race-reading.js';
import { firstGain, encounterHint } from './realm-start.js';
import { paintVista } from './charter-vista.js';

// The first tribute can be many minutes after the first scouting order.
// Keep its route on the margin; after the first age only show live escorts
// and deliveries. No old victim or escort location survives a state update.
export function openingBrief(state) {
  if (state.age === 'imperial') return;
  const capture = state.civMechanics?.capture;
  if (state.tick > 90 * ticksPerSecond(state)
    && !(capture && (state.age === 'dark' || state.mechanics?.captives?.length))) return;
  const hint = firstGain(state);
  if (!capture || state.age === 'dark' || hint?.escort || hint?.tribute) return hint;
}

// This is a glance, not an overlay that opens a ledger or a camera by itself.
// A counter disappears the moment that enemy type leaves this seat's sight.
export function createBrief(guide, { send, put }) {
  const note = document.createElement('section');
  note.className = 'realm-brief';
  note.hidden = true;
  note.innerHTML = `<header><button type="button" aria-controls="realm-brief-line" aria-expanded="false">${engraving('controls','laurel')}<span></span></button>
    <button type="button" aria-label="本局关闭开局提醒" title="本局关闭开局提醒">×</button></header>
    <div id="realm-brief-line" hidden><div></div><p></p><button type="button" hidden></button></div>`;
  guide.append(note);
  const [fold, dismiss, focus] = note.querySelectorAll('button');
  const line = note.lastElementChild;
  const heading = fold.lastElementChild;
  const memo = 'empire.realms.folded';
  let closed = false, pinned = false, preview = false, tip, enemy, since, snapshot;
  const seen = new Set();
  // Existing players who explicitly pinned their note keep it open.
  try { pinned = localStorage.getItem(memo) === '0'; } catch { /* per match */ }
  function expand() {
    const open = !!enemy || pinned || preview;
    if (fold.getAttribute('aria-expanded') !== String(open)) fold.setAttribute('aria-expanded', String(open));
    line.toggleAttribute('hidden', !open);
    if (open) paintVista(line.firstElementChild, snapshot, enemy ? { encounter: tip.tags } : undefined);
  }
  function peek(active) {
    if (preview === active || pinned || enemy) return;
    preview = active;
    expand();
  }
  fold.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') peek(true); });
  note.addEventListener('pointerleave', () => { if (!note.querySelector(':focus-visible')) peek(false); });
  fold.addEventListener('focus', () => { if (fold.matches(':focus-visible')) peek(true); });
  note.addEventListener('focusout', e => { if (!note.contains(e.relatedTarget)) peek(false); });
  window.addEventListener('blur', () => peek(false));
  fold.addEventListener('click', () => {
    if (enemy) {
      enemy = null;
      note.hidden = true;
      return;
    }
    preview = false;
    pinned = !pinned;
    expand();
    try { localStorage.setItem(memo, pinned ? '0' : '1'); } catch { /* per match */ }
  });
  dismiss.addEventListener('click', () => {
    if (enemy) enemy = null;
    else closed = true;
    note.hidden = true;
  });
  focus.addEventListener('click', () => {
    if (!tip || note.hidden || line.hidden || focus.hidden) return;
    if (tip.point) send({ type: 'jump', x: tip.point[0], y: tip.point[1] });
    else document.getElementById(tip.open)?.click();
  });
  function render(state, reset) {
    snapshot = state;
    if (reset) { preview = false; closed = false; enemy = null; seen.clear(); }
    const board = state.settlement;
    if (!board || guide.hidden || state.trial) { note.hidden = true; preview = false; return; }
    const visible = board.encounters ?? {};
    const tps = ticksPerSecond(state);
    if (enemy && (!visible[enemy] || state.tick - since >= 12 * tps)) enemy = null;
    if (!enemy) {
      enemy = Object.keys(visible).find(id => !seen.has(id));
      if (enemy) { seen.add(enemy); since = state.tick; }
    }
    const encounter = visible[enemy];
    const opening = !closed && !encounter && openingBrief(state);
    if (!encounter && !opening) { note.hidden = true; preview = false; return; }
    if (encounter) {
      preview = false;
      tip = {
        title: '初遇 · ' + encounter.name, text: encounterHint(encounter.tags), tags: encounter.tags,
        point: camera(encounter.at), label: '查看敌兵',
      };
    } else {
      const open = state.mechanics?.ageProgress ? 'age-line' : state.civMechanics?.capture ? 'realm-chip' : null;
      const label = opening.point ? opening.label : open === 'age-line' ? '查看晋升' : '查看神殿';
      tip = { ...opening, open, label };
    }
    note.toggleAttribute('data-encounter', !!encounter);
    note.toggleAttribute('data-captive', !!(tip.escort || tip.tribute));
    // Hide only a repeated quote. The first-raid hint adds advice about
    // home defence, and an encounter must still be able to take its place.
    note.toggleAttribute('data-ledger', !!tip.ledger);
    note.toggleAttribute('data-quote', !!tip.ledger && !tip.advice);
    put(heading, tip.title);
    const dismissLabel = encounter ? '收起这条敌情' : '本局关闭开局提醒';
    if (dismiss.title !== dismissLabel) {
      dismiss.title = dismissLabel;
      dismiss.setAttribute('aria-label', dismissLabel);
    }
    put(line.querySelector('p'), tip.text);
    focus.toggleAttribute('hidden', !tip.point && !tip.open);
    if (!focus.hidden) put(focus, tip.label);
    expand();
    note.toggleAttribute('hidden', false);
  }
  return {
    render,
    closePreview() {
      if (!preview) return false;
      peek(false);
      return true;
    },
  };
}
