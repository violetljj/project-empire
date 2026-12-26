import { engraving } from './engraving.js';
import { ticksPerSecond } from './race-reading.js';

// Preserve the real endpoints. An active capture must not say 0% on
// the first sample or 100% while the old flag is still in control.
export function capturePercent(permille) {
  if (permille <= 0) return 0;
  if (permille >= 1000) return 100;
  return Math.min(99, Math.max(1, Math.round(permille / 10)));
}

export function visibleFronts(state, objectiveOpen = false, prior = null) {
  if (state?.outcome) return [];
  const me = state?.playerId;
  const duration = state?.raceReading?.captureTicks;
  const rows = [];
  for (const g of state?.regions ?? []) {
    const c = g.capture;
    // No live capture sample => territory memory, not a live alarm.
    if (!c || !g.captureTile) continue;
    const held = g.controllerPlayerId ?? g.ownerPlayerId;
    const gap = c.tradeGuarded === false;
    const lost = gap && g.controllerPlayerId !== me;
    const ours = c.playerId === me;
    const moving = c.playerId != null && (c.contested || c.progressPermille > 0);
    const threat = moving && held === me && !ours;
    if (!gap && !threat && !(moving && ours)) continue;
    // An open escort already names this empty post and links to it.
    // Keep every actual contest, change of hands and other route visible.
    if (objectiveOpen && gap && !moving && !lost && state.trial?.needsRoute
      && state.trial.stations?.some(s => !s.stationed && !s.optional
        && s.x === g.captureTile.x && s.y === g.captureTile.y)) continue;
    const reclaim = g.ownerPlayerId === c.playerId && g.ownerPlayerId !== g.controllerPlayerId;
    const tone = threat || gap ? 'loss' : 'gain';
    const gapText = lost ? '商路未控旗' : '商路缺守';
    const action = threat ? (gap ? '护路告急' : reclaim ? '敌方收复' : '敌方夺旗')
      : gap ? gapText : reclaim ? '我方收复' : held == null ? '我方进驻' : '我方夺旗';
    const progress = moving ? c.progressPermille : 0;
    // On withdrawal the last claimant can stay on the flag while its
    // progress runs backwards. Compare only consecutive live reports.
    const last = moving && prior && prior.playerId === me && prior.tick < state.tick && g.id != null
      ? prior.regions?.find(r => r.id === g.id)?.capture : null;
    const falling = !!last && !c.contested && last.playerId === c.playerId && last.progressPermille > progress;
    // A full-rate *lower bound* from visible completed steps. A capture
    // can recede or stall, so never promise it will complete at this time.
    const fastest = !falling && !c.contested && moving && duration
      ? Math.ceil(Math.max(1, duration - Math.ceil((progress + 1) * duration / 1000) + 1) / ticksPerSecond(state))
      : null;
    const rank = gap && threat ? 0 : threat && !c.contested ? 1 : gap ? 2 : threat ? 3 : 4;
    const text = g.name + ' · ' + action;
    const status = !moving ? (state.review || state.observing ? '定位' : held === me ? '派兵' : '夺旗') : c.contested ? '争夺中' :
      falling ? '回落 ' + capturePercent(progress) + '%' :
      fastest ? '最快 ' + fastest + ' 秒' : capturePercent(progress) + '%';
    const mark = gap ? 'cart' : c.contested ? 'swords' : threat ? 'defend' : 'rally';
    const detail = threat && gap ? ' · ' + gapText : '';
    rows.push({ g, text, action, tone, status, progress, rank, moving, mark, detail, fastest });
  }
  return rows.sort((a,b) => a.rank - b.rank || b.progress - a.progress);
}

const icon = {
  swords: engraving('controls', 'swords'), defend: engraving('controls', 'defend'),
  rally: engraving('controls', 'rally'), cart: engraving('units', 'trade_cart'),
};
const jumpMark = engraving('controls', 'locate');

export function createFronts(strips, { send, onLayout }) {
  let active, last = [], pressed = false;
  const more = document.createElement('button');
  more.type = 'button';
  more.hidden = true;
  more.className = 'front-rotate hit';
  strips.append(more);
  const locate = row => {
    const at = row.g.captureTile;
    send({ type: 'jump', x: at.x + .5, y: at.y + .5 });
  };
  more.addEventListener('click', () => {
    if (last.length < 3) return;
    const i = Math.max(1, last.findIndex(row => row.g.id === active));
    const row = last[i + 1] ?? last[1];
    active = row.g.id;
    paint();
    locate(row);
  });
  strips.addEventListener('pointerdown', () => { pressed = true; });
  const release = () => {
    if (pressed) requestAnimationFrame(() => { pressed = false; paint(); });
  };
  document.addEventListener('pointerup', release);
  document.addEventListener('pointercancel', release);
  window.addEventListener('blur', release);
  function paint() {
    if (pressed && last.length) return;
    const index = Math.max(1, last.findIndex(row => row.g.id === active));
    const pair = [last[0], last[index]].filter(Boolean);
    const changed = strips.children.length !== pair.length + 1;
    let resized = changed || more.hidden !== (last.length < 3);
    more.toggleAttribute('hidden', last.length < 3);
    if (!more.hidden) {
      const label = `其余战线　${index} / ${last.length - 1} ›`;
      if (label !== more.textContent) more.textContent = label;
    }
    while (strips.childElementCount > pair.length + 1) more.previousElementSibling.remove();
    for (const [i, row] of pair.entries()) {
      const { g, text, tone, status, progress } = row;
      const jump = `${g.captureTile.x},${g.captureTile.y}`;
      let button = strips.children[i];
      if (!button || button.dataset.jump !== jump) {
        const fresh = document.createElement('button');
        fresh.type = 'button';
        fresh.className = 'capture-strip hit';
        fresh.dataset.jump = jump;
        fresh.innerHTML = '<i></i><span class="front-place"></span><span class="front-task"></span><b></b>';
        // A stale target that disappeared during a press no longer issues a jump.
        fresh.addEventListener('click', () => {
          const live = last.find(item => item.g.id === g.id);
          if (live) locate(live);
        });
        if (button && button !== more) button.replaceWith(fresh);
        else more.before(fresh);
        button = fresh;
        resized = true;
      }
      if (button.dataset.tone !== tone) button.dataset.tone = tone;
      button.toggleAttribute('data-moving', row.moving);
      button.toggleAttribute('data-credit', progress > 0);
      const fill = (progress / 1000).toFixed(3);
      if (button.style.getPropertyValue('--fill') !== fill) button.style.setProperty('--fill', fill);
      const [glyph, place, action, value] = button.children;
      if (button.dataset.mark !== row.mark) {
        glyph.innerHTML = icon[row.mark] + jumpMark;
        button.dataset.mark = row.mark;
      }
      if (place.textContent !== g.name) { place.textContent = g.name; resized = true; }
      if (action.textContent !== row.action) { action.textContent = row.action; resized = true; }
      if (row.moving) {
        if (value.textContent !== status) { value.textContent = status; resized = true; }
      } else if (!value.firstElementChild) {
        // Locating the flag never sends the selected army.
        value.innerHTML = jumpMark;
        resized = true;
      }
      const rate = progress && !status.includes('%') ? ' · ' + capturePercent(progress) + '%' : '';
      const tip = row.fastest ? '（满速估算，争夺可打断）' : '';
      const next = row.moving ? ' · ' + status : status === '定位' ? '' : status === '派兵' ? ' · 需派兵守旗' : ' · 先夺回旗位';
      const label = '定位' + text + row.detail + next + rate + tip;
      if (button.title !== label) {
        button.title = label;
        button.setAttribute('aria-label', label);
      }
    }
    if (resized) onLayout();
  }
  const objective = document.getElementById('sortie');
  const body = document.getElementById('sortie-body');
  let state, prior;
  function refresh() {
    const covered = objective && body && !objective.hidden && !body.hidden;
    last = visibleFronts(state, covered, prior);
    if (!last.some(row => row.g.id === active)) active = null;
    paint();
  }
  // A player can fold the objective while the simulation is paused.
  const folded = new MutationObserver(refresh);
  for (const element of [objective, body]) {
    if (element) folded.observe(element, { attributes: true, attributeFilter: ['hidden'] });
  }
  return (next, reset) => {
    if (reset || !state || !next || next.playerId !== state?.playerId || next.tick < state.tick) {
      active = null;
      pressed = false;
      prior = null;
    } else if (next.tick > state.tick) {
      prior = state;
    }
    state = next;
    refresh();
  };
}
