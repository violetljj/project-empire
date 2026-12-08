// The resident city on the desktop HUD (TASK-249 part 1): prosperity in the top bar, the advisor
// reading the city's needs, and the workplace, house and resident rows of the selection dossier.
// Reads the desktop_v1 fields of DesktopHudState (prosperity, needGaps, residentCounts) and of its
// selection items (workers, output, stopReason, residents, capacity, houseTier, unmetNeeds,
// residentState). Under the legacy rules none of them are present and nothing here shows.
//
// Workplace controls are actions the host offers on the selected building, kind 'workplace':
//   workers/<buildingId>/slots/<n>             set the number of posts
//   workers/<buildingId>/priority/<low|normal|high>
// Without them the rows are read-only.

import { realmAdvice } from './realm-advice.js';

const NEED_ZH = { food: '缺粮', market: '离市集太远', protection: '没有防护' };
const STOP_ZH = { blocked: '道路被堵，货送不出去', sheltered: '居民在避难', no_workers: '没有人上岗' };
const RESIDENT_ZH = { idle: '待命', working: '上工中', hauling: '搬运中', drafted: '征召中', sheltered: '避难中' };
const PRIORITY_ZH = { low: '靠后', normal: '普通', high: '优先' };
const TIER_ZH = ['', '一级住宅', '二级住宅', '三级住宅'];
const MAX_PIPS = 8;

export function createCity({ hudIcon, esc, put, putHtml }) {
  const $ = id => document.getElementById(id);

  // ── Top bar: prosperity, with the residents' day in its tooltip ─────────────────────────────────
  $('ico-prosperity').innerHTML = hudIcon('home');
  function renderProsperity(state) {
    const cell = $('res-prosperity').closest('.resource');
    cell.hidden = typeof state.prosperity !== 'number';
    if (cell.hidden) return;
    const value = Math.round(state.prosperity / 10);
    put($('res-prosperity'), `${value}%`);
    cell.dataset.tone = value >= 70 ? 'high' : value >= 40 ? 'mid' : 'low';
    const c = state.residentCounts;
    cell.title = c
      ? `繁荣度 ${value}%：上工 ${c.working} · 搬运 ${c.hauling} · 待命 ${c.idle} · 征召 ${c.drafted} · 避难 ${c.sheltered}`
      : `繁荣度 ${value}%`;
  }

  // ── Advisor (browser advisor-guide.ts): what the city lacks, said as the next thing to do ──────
  const guide = $('advisor-guide');
  const toggle = guide.querySelector('.advisor-toggle');
  const detail = $('advisor-detail');
  let opened = true;
  try { opened = localStorage.getItem('empire.advisor.open') !== '0'; } catch { /* storage may be denied */ }
  toggle.innerHTML = `${hudIcon('advisor')}<span>顾问</span><small></small><i aria-hidden="true"></i>`;
  toggle.addEventListener('click', () => {
    opened = !opened;
    try { localStorage.setItem('empire.advisor.open', opened ? '1' : '0'); } catch { /* not kept */ }
    draw();
  });
  let last = null;

  function advice(state) {
    const out = [];
    const c = state.residentCounts ?? {};
    if (c.sheltered > 0) out.push({ tone: 'alarm', text: `${c.sheltered} 名居民在避难，相关建筑停工。敌军撤走后他们会自己回岗。` });
    // The civilisation's own engine (realm-advice.js), at most two lines, ahead of the city's needs.
    out.push(...realmAdvice(state).slice(0, 2));
    const gaps = [...(state.needGaps ?? [])].sort((a, b) => b.houses - a.houses);
    for (const gap of gaps) {
      const n = gap.houses;
      if (gap.need === 'food') out.push({ text: `${n} 座住宅缺粮。多开农田，或把农田调成优先。` });
      else if (gap.need === 'market') out.push({ text: `${n} 座住宅离市集太远。在住宅区旁边建一座市集。` });
      else if (gap.need === 'protection') out.push({ text: `${n} 座住宅没有防护。把住宅建在城镇中心附近，或在旁边建塔楼、城墙。` });
    }
    if (c.idle >= 3) out.push({ text: `${c.idle} 名居民没有活干。建新的生产建筑，或给现有建筑加工位。` });
    if (!out.length) out.push({ tone: 'calm', text: '全城的需求都满足了，住宅会逐级升级。' });
    return out.slice(0, 3);
  }

  function draw() {
    const state = last;
    guide.hidden = !state || typeof state.prosperity !== 'number';
    if (guide.hidden) return;
    toggle.setAttribute('aria-expanded', String(opened));
    detail.hidden = !opened;
    const needs = (state.needGaps ?? []).length;
    const list = advice(state);
    const stopped = list.some(a => a.tone === 'alarm');
    put(toggle.querySelector('small'), needs ? `${needs} 项需求` : stopped ? '有停工' : list.some(a => a.tone === 'need') ? '有事待办' : '安定');
    guide.dataset.tone = stopped ? 'alarm' : needs || list.some(a => a.tone === 'need') ? 'need' : 'calm';
    if (opened) putHtml(detail.querySelector('ul'), list.map(a => `<li${a.tone ? ` data-tone="${a.tone}"` : ''}>${esc(a.text)}</li>`).join(''));
  }

  // ── Dossier rows ─────────────────────────────────────────────────────────────────────────────────
  const actionFor = (state, id) => (state.actions ?? []).find(a => a.id === id && a.enabled);
  const pips = (filled, total, cls) => total > MAX_PIPS ? ''
    : `<span class="${cls}" aria-hidden="true">${Array.from({ length: total }, (_, i) => `<i${i < filled ? ' class="on"' : ''}></i>`).join('')}</span>`;

  function workplace(item, state) {
    const w = item.workers;
    const step = n => actionFor(state, `workers/${item.entityId}/slots/${n}`);
    const less = step(w.slots - 1), more = step(w.slots + 1);
    const stepper = less || more ? `<span class="city-stepper">
        <button type="button"${less ? ` data-id="${esc(less.id)}"` : ' aria-disabled="true"'} aria-label="减少一个工位">−</button>
        <button type="button"${more ? ` data-id="${esc(more.id)}"` : ' aria-disabled="true"'} aria-label="增加一个工位">+</button></span>` : '';
    const priorities = ['low', 'normal', 'high'].map(p => [p, actionFor(state, `workers/${item.entityId}/priority/${p}`)]);
    const priority = priorities.some(([, a]) => a)
      ? `<span class="city-segment" role="group" aria-label="上工优先级">${priorities.map(([p, a]) =>
          `<button type="button"${a ? ` data-id="${esc(a.id)}"` : ' aria-disabled="true"'} aria-pressed="${p === w.priority}">${PRIORITY_ZH[p]}</button>`).join('')}</span>`
      : `<strong>${PRIORITY_ZH[w.priority] ?? w.priority}</strong>`;
    const output = item.output === 'stopped'
      ? `<div class="sel-status-line" data-tone="combat">停工：<strong>${STOP_ZH[item.stopReason] ?? '原因不明'}</strong></div>`
      : item.output === 'slowed'
        ? `<div class="sel-status-line" data-tone="idle">减产${item.stopReason ? `：<strong>${STOP_ZH[item.stopReason]}</strong>` : ''}</div>`
        : `<div class="sel-status-line">生产正常</div>`;
    return `<div class="sel-city">
      <div class="city-row"><span class="city-label">工位</span>${pips(w.assigned, w.slots, 'city-pips')}<span class="city-count">${w.assigned}<small>/${w.slots}</small></span>${stepper}</div>
      <div class="city-row"><span class="city-label">上工</span>${priority}</div>${output}</div>`;
  }

  function house(item) {
    const tier = item.houseTier ?? 0;
    const needs = item.unmetNeeds ?? [];
    const chips = needs.length
      ? needs.map(n => `<span class="city-need">${NEED_ZH[n] ?? n}</span>`).join('')
      : `<span class="city-need met">需求都已满足${tier < 3 ? '，等待升级' : ''}</span>`;
    const residents = item.capacity != null
      ? `<div class="city-row"><span class="city-label">住户</span>${pips(item.residents ?? 0, item.capacity, 'city-pips')}<span class="city-count">${item.residents ?? 0}<small>/${item.capacity}</small></span></div>` : '';
    return `<div class="sel-city">
      <div class="city-row"><span class="city-label">等级</span>${pips(tier, 3, 'city-pips tier')}<strong>${TIER_ZH[tier] ?? ''}</strong></div>
      ${residents}<div class="city-needs">${chips}</div></div>`;
  }

  /** Rows for one selected item, or '' when it is no part of the resident city. */
  function dossier(item, state) {
    if (item.ownerId !== state.playerId) return '';
    if (item.workers) return workplace(item, state);
    if (item.houseTier != null) return house(item);
    if (item.residentState) {
      const tone = item.residentState === 'sheltered' || item.residentState === 'drafted' ? ' data-tone="idle"' : '';
      return `<div class="sel-status-line"${tone}>居民 · <strong>${RESIDENT_ZH[item.residentState] ?? item.residentState}</strong></div>`;
    }
    return '';
  }

  return {
    render(state) { last = state; renderProsperity(state); draw(); },
    dossier,
  };
}
