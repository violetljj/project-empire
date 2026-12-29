// Ages, civilisation mechanics and the deputies (TASK-249 segment 4, main agent):
// - the crown's age line carries the road to the next age as a hairline; clicking it opens a ledger of
//   where the progress comes from (prosperity, plunder, food, ...) and what is left;
// - the steppe's own measures sit after population in the bar: plunder, the herds, camps on the move;
// - a 副官 chip opens three switches that hand economy, war or diplomacy to the AI deputy and back.
//
// In: state.mechanics = { plunderBalance, pastures: [{ pastureId, livestockCount, capacity }],
//       ageProgress?: { targetAge, current, threshold, sources: [{ kind, points }] },
//       pendingAgeBranch?: { targetAge, choices: [{ id, displayName }] }, packedBuildingCount },
//     state.delegation = { economy, military, diplomacy }, state.playerId.
// Out: {type:'command', command: {type:'set_delegation', playerId, module, delegated}}.

import { engraving } from './engraving.js';
import { medal } from './field-icons.js';
import { closeSheet, openSheet, sheetHeading } from './sheets.js';
import { fmt } from './realm-parts.js';
import { raidAdvice } from './realm-start.js';
import { ageName, oathName, era } from './court.js';
import { paintVista, branchGifts } from './charter-vista.js';
const SOURCE = {
  prosperity: ['繁荣度', 'var(--gold)', 'home'],
  plunder: ['劫掠', 'var(--ink)', 'swords'],
  food: ['食物', 'var(--silver)', 'food'],
  gold: ['黄金', 'var(--gold)', 'gold'],
  // The simulation scores lifetime fame, unspent patents and prestige separately.
  fame: ['计入晋升的名望', 'var(--gold)', 'laurel'],
  patent: ['可用专利', 'var(--ink)', 'research'],
  renown: ['威望', 'var(--gold)', 'prestige'],
  trade_scale: ['商贸规模', 'var(--silver)', 'trade'],
};
const MODULES = [
  ['economy', '经营', '建造、分工、采集与生产', 'work', ['rebuild', 'pop', 'ecoTab', 'gear']],
  ['military', '军事', '训练、编队、出击与防守', 'army', ['milTab', 'formationBox', 'swords', 'defend']],
  ['diplomacy', '外交', '议和、结盟、条款与称臣', 'scroll', ['cease', 'realms', 'scroll', 'lowerFlag']],
];


export function createMechanics({ esc, send, icon, onLayout, toast }) {
  const $ = id => document.getElementById(id);
  const ageLine = $('age-line'), ledger = $('age-ledger');
  const chip = $('deputy-chip'), deputy = $('deputy-sheet');
  const plunder = $('res-plunder'), herd = $('res-herd'), camps = $('res-camps');
  $('ico-herd').innerHTML = icon('buildings', 'ovoo_pasture');
  $('ico-camps').innerHTML = icon('units', 'trade_cart');
  let state = null;

  // ── Age progress ──────────────────────────────────────────────────────────────────────────────────
  const progress = () => state?.mechanics?.ageProgress;
  function renderAge() {
    const p = progress();
    ageLine.classList.toggle('has-progress', !!p);
    ageLine.toggleAttribute('disabled', !p);
    const label = `${era(state.age)} · ${ageName(state, state.age)}${p ? '，查看晋升进度' : ''}`;
    if (ageLine.getAttribute('aria-label') !== label) ageLine.setAttribute('aria-label', label);
    if (!p) {
      ageLine.classList.toggle('ready', false);
      if (ageLine.title !== era(state.age)) ageLine.title = era(state.age);
      if (!ledger.hidden) toggleLedger(false);
      return;
    }
    const share = Math.min(1, p.current / Math.max(1, p.threshold));
    ageLine.style.setProperty('--age-progress', share.toFixed(3));
    ageLine.classList.toggle('ready', share >= 1);
    const title = `${era(state.age)} · 迈向${ageName(state, p.targetAge)}：${fmt(p.current)}/${fmt(p.threshold)}`;
    if (ageLine.title !== title) ageLine.title = title;
    if (!ledger.hidden) renderLedger();
  }
  ledger.innerHTML = `<button type="button" data-close data-ink="收起时代进度" aria-label="收起时代进度">${engraving('controls','close')}</button>
    ${medal('crown')}<div class="age-readings"></div><div class="age-journey"></div><div class="age-terms"></div>`;
  const readings = ledger.querySelector('.age-readings');
  const journey = ledger.querySelector('.age-journey'), terms = ledger.querySelector('.age-terms');
  let previousReadings, previousTerms;
  ledger.querySelector('[data-close]').addEventListener('click', () => closeSheet(ledger, ageLine, toggleLedger));
  function renderLedger() {
    const p = progress();
    if (!p) return;
    const ready = p.current >= p.threshold;
    const total = Math.max(p.threshold, p.current, 1);
    const sources = p.sources.filter(s => s.points > 0);
    const bar = sources.map(s => `<i style="--w:${(s.points / total * 100).toFixed(2)}%;--source:${SOURCE[s.kind]?.[1] ?? 'var(--muted)'}"></i>`).join('');
    const raid = raidAdvice(state);
    const limits = raid && state.civMechanics.ageProgress?.transitions?.find(a => a.targetAge === p.targetAge)?.sources;
    const rows = p.sources.map(s => {
      const cap = limits?.find(v => v.kind === s.kind)?.maxPoints;
      const tally = fmt(s.points) + (cap ? ' / ' + fmt(cap) : '');
      const [name, color, mark] = SOURCE[s.kind] ?? [s.kind, 'var(--muted)', 'ageUp'];
      return `<li${cap ? ' data-limit data-ink="已计入点数 / 本项上限"' : ''} style="--source:${color}">
        <span>${engraving('controls', mark)}${esc(name)}</span><b>${tally}</b></li>`;
    }).join('');
    const next = raid?.ledger ?? (ready ? '已达标 · 在城镇中心选择晋升方向' : `还差 ${fmt(p.threshold - p.current)} 点 · 达标后在城镇中心晋升`);
    const branch = state.mechanics.pendingAgeBranch;
    const choice = branch?.choices?.length ? `<div class="age-ledger-branch">${branch.choices.map(c =>
      `<div>${esc(oathName(state, c.id, c.displayName))}${branchGifts(state, p.targetAge, c.id, esc)}</div>`
    ).join('<b>或</b>')}</div>` : '';
    const html = `<header><h2>迈向${esc(ageName(state, p.targetAge))}</h2>
        <p class="age-ledger-figure"><b>${fmt(p.current)}</b><span>/${fmt(p.threshold)}</span></p></header>
      <div class="age-ledger-bar" role="progressbar" aria-label="晋升进度"
        aria-valuenow="${Math.round(Math.min(1, p.current / Math.max(1, p.threshold)) * 100)}"
        aria-valuetext="${fmt(p.current)} / ${fmt(p.threshold)}" style="--goal:${(p.threshold / total * 100).toFixed(2)}%">${bar}</div>
      <ul class="age-ledger-sources">${rows}</ul>`;
    const outcome = `${choice}
      <p class="age-ledger-foot${ready ? ' ready' : ''}">${engraving('controls', ready ? 'check' : 'ageUp')}${esc(next)}</p>`;
    if (previousReadings !== html) { previousReadings = html; readings.innerHTML = html; }
    paintVista(journey, state, 'age');
    if (previousTerms !== outcome) { previousTerms = outcome; terms.innerHTML = outcome; }
  }
  function toggleLedger(open = ledger.hidden) {
    ledger.hidden = !open;
    ageLine.setAttribute('aria-expanded', String(open));
    if (open) { renderLedger(); openSheet(ledger, ageLine); }
    onLayout();
  }
  ageLine.addEventListener('click', () => { if (progress()) toggleLedger(); });

  // ── The steppe's measures in the bar ──────────────────────────────────────────────────────────────
  function renderMeasures(previous) {
    const m = state?.mechanics;
    const plunders = !!m && (m.plunderBalance > 0 || !!progress()?.sources.some(s => s.kind === 'plunder'));
    cell(plunder).toggleAttribute('hidden', !plunders);
    if (plunders) {
      if (m.plunderBalance > previous?.plunderBalance) gain(cell(plunder), m.plunderBalance - previous.plunderBalance);
      if (plunder.textContent !== fmt(m.plunderBalance)) plunder.textContent = fmt(m.plunderBalance);
    }
    // Fame earned toward an age and the balance spent on heroes are separate.
    // Mark actual raids, even when spending in that same frame hides the gain.
    if (m?.fame?.earned > previous?.fame?.earned) {
      const raid = m.fame.raidCount > previous.fame.raidCount;
      gain(cell($('res-fame')), m.fame.earned - previous.fame.earned, raid?'swords':'prestige');
    }
    const pastures = m?.pastures ?? [];
    cell(herd).toggleAttribute('hidden', !pastures.length);
    if (pastures.length) {
      const count = pastures.reduce((n, p) => n + p.livestockCount, 0), room = pastures.reduce((n, p) => n + p.capacity, 0);
      if (herd.textContent !== `${count}/${room}`) herd.innerHTML = `${count}<small>/${room}</small>`;
      const note = `畜群 · ${pastures.length} 处牧场，共 ${count} 头，上限 ${room} 头`;
      if ($('herd-note').textContent !== note) $('herd-note').textContent = note;
      cell(herd).classList.toggle('full', count >= room);
    }
    const packed = m?.packedBuildingCount ?? 0;
    cell(camps).toggleAttribute('hidden', packed <= 0);
    if (packed > 0 && camps.textContent !== String(packed)) camps.textContent = String(packed);
    const bar = $('mechanic-measures');
    bar.toggleAttribute('hidden', !bar.querySelector('.measure:not(.realm,[hidden]), #realm-chip:not([hidden])'));
  }
  const cell = el => el.closest('.resource');
  function gain(at, amount, mark) {
    at.querySelector('.plunder-gain')?.remove();
    const float = document.createElement('span');
    float.className = 'plunder-gain';
    float.setAttribute('aria-hidden','true');
    float.textContent = `+${fmt(amount)}`;
    if (mark) float.insertAdjacentHTML('afterbegin',engraving('controls',mark));
    at.append(float);
    float.addEventListener('animationend', () => float.remove());
    // With reduced motion there is no animation to end: the figure still leaves (audit 4 P2).
    setTimeout(() => float.remove(), 2400);
  }

  // ── Deputies ──────────────────────────────────────────────────────────────────────────────────────
  let online = false, blocked = '';
  const pending = new Map();
  function network(room) {
    online = true;
    const reason = room.connected === false ? '联机中断，暂不可操作副官'
      : !room.allowAutopilot ? '房规未开放副官托管' : '';
    if (reason === blocked) return;
    blocked = reason;
    chip.setAttribute('aria-disabled', String(!!blocked));
    chip.setAttribute('aria-label', blocked || '副官');
    if (blocked) {
      pending.clear();
      if (!deputy.hidden) toggleDeputy(false);
    }
    renderDeputy();
  }
  function renderDeputy() {
    const d = state?.delegation;
    chip.toggleAttribute('hidden', !d);
    if (!d) { if (!deputy.hidden) toggleDeputy(false); return; }
    for (const [key, label] of MODULES) {
      chip.querySelector(`[data-module="${key}"]`).classList.toggle('on', !!d[key]);
      const request = pending.get(key);
      if (!request) continue;
      if (request.target === !!d[key]) {
        pending.delete(key);
        toast(`${label}已${d[key] ? '交由副官代管' : '切回手动'}`);
      } else if (state.tick > request.tick + 120) {
        pending.delete(key);
        toast(`${label}托管未获确认，请核对当前状态`, 'warn');
      }
    }
    const any = MODULES.filter(([key]) => d[key]);
    const note = any.length ? `代管：${any.map(([, label]) => label).join('、')}` : '可把经营、军事或外交交给 AI 代管';
    if (chip.getAttribute('aria-description') !== (blocked || note)) chip.setAttribute('aria-description', blocked || note);
    if (!deputy.hidden) renderSheet();
  }
  // Build once: a host update must not interrupt a click or reset keyboard focus.
  deputy.innerHTML = `${sheetHeading('副官')}
    <ul>${MODULES.map(([key, label, scope, symbol, tasks]) => `<li>
      <button type="button" role="switch" data-module="${key}" aria-label="副官代管${label}" aria-describedby="scope-${key}">
        ${medal(symbol)}
        <span class="deputy-name">${label}</span>
        <span class="deputy-scope" id="scope-${key}" role="img" aria-label="${scope}">
          ${tasks.map(task => engraving('controls', task)).join('')}
        </span>
        <span class="deputy-role"></span><i class="field-switch" aria-hidden="true"></i>
      </button></li>`).join('')}</ul>`;
  const switches = [...deputy.querySelectorAll('[role="switch"]')];
  function renderSheet() {
    for (const button of switches) {
      const active = !!state.delegation[button.dataset.module];
      const waiting = pending.has(button.dataset.module);
      const role = waiting ? state.paused ? '待继续' : '待同步' : active ? '代管' : '手动';
      const text = button.querySelector('.deputy-role');
      if (button.getAttribute('aria-checked') === String(active) && text.textContent === role) continue;
      button.disabled = waiting;
      button.setAttribute('aria-checked', String(active));
      text.textContent = role;
      const scope = button.querySelector('.deputy-scope').getAttribute('aria-label');
      button.dataset.ink = `${waiting ? role : active ? '切回手动' : '交由副官代管'} · ${scope}`;
    }
  }
  deputy.addEventListener('keydown', e => {
    const index = switches.indexOf(e.target);
    if (index < 0 || !['ArrowDown', 'ArrowUp'].includes(e.key)) return;
    e.preventDefault();
    switches[index + (e.key === 'ArrowDown' ? 1 : -1)]?.focus({ preventScroll: true });
  });
  function toggleDeputy(open = deputy.hidden) {
    if (open && blocked) return toast(blocked, 'warn');
    deputy.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) { renderSheet(); openSheet(deputy, chip); }
    onLayout();
  }
  chip.addEventListener('click', () => toggleDeputy());
  deputy.addEventListener('click', e => {
    if (e.target.closest('[data-close]')) return closeSheet(deputy, chip, toggleDeputy);
    const button = e.target.closest('button[data-module]');
    if (!button || !state?.delegation || blocked) return;
    const module = button.dataset.module;
    if (pending.has(module)) return;
    const target = !state.delegation[module];
    if (online) {
      // While paused, orders wait for the next turn; time out in simulation
      // ticks rather than expiring a perfectly good request on the wall clock.
      pending.set(module, { target, tick: state.tick });
      renderSheet();
    }
    send({ type: 'command', command: { type: 'set_delegation', playerId: state.playerId, module, delegated: target } });
  });

  document.addEventListener('pointerdown', e => {
    if (!ledger.hidden && !e.target.closest('#age-ledger, #age-line')) toggleLedger(false);
    if (!deputy.hidden && !e.target.closest('#deputy-sheet, #deputy-chip, #hud-alert-stack, #terms-card')) toggleDeputy(false);
  });

  return {
    network,
    render(next, reset) {
      const previous = !reset && !next.observing && !next.review && !next.matchEnded
        && next.tick > state?.tick ? state.mechanics : null;
      if (reset) $('mechanic-measures').querySelectorAll('.plunder-gain').forEach(node=>node.remove());
      state = next;
      renderAge();
      renderMeasures(previous);
      renderDeputy();
    },
    open: { ledger: () => toggleLedger(true), deputy: () => toggleDeputy(true) },
  };
}
