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

import { ageName } from './court.js';
import { cityAdvice, housingStatus } from './city-advice.js';
import { createRegister } from './city-register.js';
import { createQuarters } from './city-quarters.js';
import { household, laborRisk, postFor, postStatus, priorityName as PRIORITY_ZH } from './city-facts.js';
import { cartWatch, creditTime, district, marketPlan } from './city-streets.js';
import { createBrief } from './realm-note.js';
import { medal } from './field-icons.js';

const NEED_ZH = { food: '缺粮', market: '离市场太远', protection: '没有防护' };
const STOP_ZH = { blocked: '道路被堵，货送不出去', sheltered: '居民在避难', no_workers: '没有人上岗' };
const RESIDENT_ZH = { idle: '待命', working: '上工中', hauling: '搬运中', drafted: '征召中', sheltered: '避难中' };
const TIER_ZH = ['', '一级住宅', '二级住宅', '三级住宅'];
const MAX_PIPS = 8;

export function createCity({ hudIcon, esc, put, putHtml, send, chooseAdvancement }) {
  const $ = id => document.getElementById(id);

  // ── Top bar: prosperity, with the residents' day in its tooltip ─────────────────────────────────
  function renderProsperity(state) {
    const cell = $('res-prosperity').closest('.resource');
    cell.toggleAttribute('hidden', typeof state.prosperity !== 'number');
    if (cell.hidden) return;
    const value = Math.round(state.prosperity / 10);
    put($('res-prosperity'), `${value}%`);
    const tone = value >= 70 ? 'high' : 'normal';
    if (cell.dataset.tone !== tone) cell.dataset.tone = tone;
    const progress = state.mechanics?.ageProgress;
    const credit = progress?.sources.find(source => source.kind === 'prosperity');
    const usesProsperity = state.civMechanics?.ageProgress?.transitions.some(stage =>
      stage.sources.some(source => source.kind === 'prosperity'));
    put($('daily-effect'), credit
      ? `晋升${ageName(state, progress.targetAge)}：繁荣贡献 ${credit.points} 点，总进度 ${progress.current}/${progress.threshold}。`
      : usesProsperity && !progress ? '本国以繁荣度推进晋升，现已到达最高时代。'
      : '改善供粮和住宅防护可提高繁荣度。本阶段晋升不按繁荣度计分。');
    const c = state.residentCounts;
    const housing = c && state.workforceTarget != null ? housingStatus(state) : null;
    const census = housing ? `居民 ${housing.people}　用工目标 ${state.workforceTarget}` : '';
    put($('daily-city'), census);
    const work = c ? [['rebuild', '上工', c.working], ['carry', '搬运', c.hauling], ['idle', '待命', c.idle]] : [];
    if (c?.drafted) work.push(['sword', '征召', c.drafted]);
    if (c?.sheltered) work.push(['shelter', '避难', c.sheltered]);
    putHtml($('daily-work'), work.map(([mark, name, count]) =>
      `<span>${hudIcon(mark)}${name}<b>${esc(count)}</b></span>`).join(''));
    put($('daily-needs'), !housing ? '' : housing.full ? '人口已满，暂停迁入'
      : housing.atTarget ? '用工已满，增开工位可吸引居民'
      : '迁入需要余粮、空床和人口名额');
  }

  // ── Advisor (browser advisor-guide.ts): what the city lacks, said as the next thing to do ──────
  const guide = $('advisor-guide');
  const register = createRegister(guide, { hudIcon, esc, put, putHtml, send });
  const quarters = createQuarters(guide, { hudIcon, put, send });
  const brief = createBrief(guide, { send, put });
  const toggle = guide.querySelector('.advisor-toggle');
  const detail = $('advisor-detail');
  const main = document.createElement('li'), extra = document.createElement('li');
  detail.querySelector('ul').append(main, extra);
  // A glance never changes the user's pinned preference.
  let opened = false, peeking = false;
  try { opened = localStorage.getItem('empire.advisor.open') === '1'; } catch { /* storage may be denied */ }
  toggle.innerHTML = `${hudIcon('advisor')}<small></small><i aria-hidden="true"></i>`;
  function peek(show) {
    if (show && guide.classList.contains('coaching')) return;
    if (peeking === show || opened) return;
    peeking = show;
    draw();
  }
  toggle.addEventListener('pointerenter', e => {
    if (!opened && e.pointerType === 'mouse') peek(true);
  });
  guide.addEventListener('pointerleave', () => {
    if (!guide.querySelector(':focus-visible')) peek(false);
  });
  guide.addEventListener('focusin', e => {
    if (e.target.matches(':focus-visible')) peek(toggle.contains(e.target) || detail.contains(e.target));
  });
  guide.addEventListener('focusout', e => { if (!guide.contains(e.relatedTarget)) peek(false); });
  window.addEventListener('blur', () => peek(false));
  document.addEventListener('keydown', e => { if (e.key === 'Escape') peek(false); });
  toggle.addEventListener('click', () => {
    peeking = false;
    opened = !opened;
    try { localStorage.setItem('empire.advisor.open', opened ? '1' : '0'); } catch { /* not kept */ }
    draw();
  });
  const observeCart = cartWatch();
  let last = null, opening, cartStay = 0;

  // No blind purchases: a build order only starts placement. The age choice
  // and deputy sheet stay on the normal UI path, including their confirmations.
  const openers = { ledger: '#age-line', deputy: '#deputy-chip', realm: '#realm-chip', victory: '#hegemony-chip' };
  let current;
  detail.addEventListener('click', e => {
    if (guide.hidden || detail.hidden) return;
    if (e.target.closest('.advisor-goal')) return $('age-line').click();
    const button = e.target.closest('.advisor-act');
    if (!button) return;
    const { action, point, open } = current;
    if (action?.enabled && button.dataset.order === action.id) send({ type: 'action', actionId: action.id });
    else if (point) send({ type: 'jump', x: point[0], y: point[1] });
    else if (open === 'chooser') chooseAdvancement();
    else if (open) document.querySelector(openers[open])?.click();
  });

  function primary(a) {
    if (a.short) return `<span class="advisor-short">${esc(a.short)}</span>`;
    if (!a.action && !a.point && !a.open) return '';
    const order = a.action ? ` data-order="${esc(a.action.id)}"` : '';
    const build = a.action?.kind === 'build';
    const title = build ? '左键放置 · R 旋转 · Esc 取消' : a.text || a.label;
    const icon = build ? 'rebuild' : a.point ? 'signalPin' : a.action?.kind === 'train' ? 'sword' : 'locate';
    return `<button type="button" class="advisor-act"${order} data-ink="${esc(title)}" aria-label="${esc(a.label)}">${hudIcon(icon)}<strong>${esc(a.label)}</strong>${a.note ? `<span>${esc(a.note)}</span>` : ''}</button>`;
  }

  function followUp(a) {
    if (!a.progress) return esc(a.text);
    const { current, threshold } = a.progress;
    return `<button type="button" class="advisor-goal" aria-controls="age-ledger" title="${esc(a.text)}"
      style="--progress:${Math.min(100, 100 * current / threshold)}%">
      <span>${esc(a.title)}</span><span>${esc(a.note)}</span></button>`;
  }

  function draw(reset) {
    const state = last;
    guide.toggleAttribute('hidden', !state || (!state.trial && typeof state.prosperity !== 'number') ||
      state.matchEnded || !!state.defeated || !!state.observing);
    if (reset != null) {
      register.render(state, reset);
      quarters.render(state, reset);
      brief.render(state, reset);
    }
    if (guide.hidden || state.trial) {
      peeking = false;
      return;
    }
    if (toggle.getAttribute('aria-pressed') !== String(opened)) toggle.setAttribute('aria-pressed', String(opened));
    const expanded = String(opened || peeking);
    if (toggle.getAttribute('aria-expanded') !== expanded) toggle.setAttribute('aria-expanded', expanded);
    detail.toggleAttribute('hidden', !opened && !peeking);
    const list = cityAdvice(state, opening);
    const urgent = register.pending[0];
    const market = marketPlan(state, cartStay);
    const selected = state.selection.length === 1 && state.selection[0].entityId;
    const bought = urgent?.key === 'rebuild' && (urgent.id === selected ||
      state.settlement?.markets?.some(m => m[0] === selected));
    const spare = urgent?.key === 'vacant' && list[0]?.templeId != null;
    if (urgent && !spare && (!state.selection.length || bought)) {
      // Report one headcount, with a camera link to the first affected workshop.
      if (urgent.key === 'shelter' && list[0]?.key === 'shelter') {
        const name = postFor(state, urgent.id)?.name;
        Object.assign(list[0], { point: urgent.point, label: name ? '定位' + name : urgent.label });
      } else list.unshift({ ...urgent, short: undefined });
    } else if (market && list[0]?.tone !== 'alarm') list.unshift(market);
    current = list[0];
    guide.toggleAttribute('data-gain-advice', !!current.firstGain);
    opening = current.opening;
    put(toggle.querySelector('small'), current.title);
    const tone = current.tone ?? 'need';
    if (guide.dataset.tone !== tone) guide.dataset.tone = tone;
    if (detail.hidden) return;
    // A changing age score must not replace a primary button between press and release.
    main.dataset.tone = guide.dataset.tone;
    const illustration = current.tone === 'alarm' ? 'ruin' : current.action?.kind === 'build' ? 'hammer'
      : market === current ? 'market' : current.progress ? 'scroll' : state.selection[0]?.workers ? 'work' : 'homes';
    putHtml(main, '<div class="advisor-reading">' + medal(illustration) + '<span>' +
      esc(current.text) + '</span></div>' + primary(current));
    extra.toggleAttribute('hidden', !list[1]);
    if (list[1]) {
      extra.dataset.tone = list[1].tone ?? 'need';
      putHtml(extra, followUp(list[1]));
    }
  }

  // ── Dossier rows ─────────────────────────────────────────────────────────────────────────────────
  const actionFor = (state, id) => (state.actions ?? []).find(a => a.id === id && a.enabled);
  const pips = (filled, total, cls) => total > MAX_PIPS ? ''
    : `<span class="${cls}" aria-hidden="true">${Array.from({ length: total }, (_, i) => `<i${i < filled ? ' class="on"' : ''}></i>`).join('')}</span>`;

  function workplace(item, state) {
    const w = item.workers;
    const post = postFor(state, item.entityId);
    const restore = actionFor(state, `workers/${item.entityId}/defaults`);
    const original = post ? '恢复 ' + post.defaultSlots + ' 个工位 · ' + PRIORITY_ZH[post.defaultPriority] : '恢复默认工位与优先级';
    const reset = !restore ? '' : `<button type="button" class="city-default" data-ink="${esc(original)}" aria-label="${esc(original)}" data-id="${esc(restore.id)}">${hudIcon('patrol')}</button>`;
    const step = n => actionFor(state, `workers/${item.entityId}/slots/${n}`);
    const less = step(w.slots - 1), more = step(w.slots + 1);
    const stepper = less || more ? `<span class="city-stepper">
        <button type="button"${less ? ` data-id="${esc(less.id)}"` : ' aria-disabled="true"'} aria-label="减少一个工位">−</button>
        <button type="button"${more ? ` data-id="${esc(more.id)}"` : ' aria-disabled="true"'} aria-label="增加一个工位">+</button></span>` : '';
    const priorities = ['low', 'normal', 'high'].map(p => [p, actionFor(state, `workers/${item.entityId}/priority/${p}`)]);
    const priority = priorities.some(([, a]) => a)
      ? `<span class="city-segment" role="group" aria-label="上工优先级">${priorities.map(([p, a]) =>
          `<button type="button"${a ? ` data-id="${esc(a.id)}"` : ' aria-disabled="true"'}${p === 'high' ? ' data-promote' : ''}
           aria-label="${PRIORITY_ZH[p]}" data-ink="上工 · ${PRIORITY_ZH[p]}" aria-pressed="${p === w.priority}">${hudIcon({ low: 'campUnpack', normal: 'idle', high: 'campPack' }[p])}</button>`).join('')}</span>`
      : `<strong>${PRIORITY_ZH[w.priority] ?? w.priority}</strong>`;
    // The markup key includes the exact site and legal order IDs. Retire
    // buttons on replacement or order changes, not when a carrier unloads.
    return `<div class="sel-city" data-worksite="${esc(item.ownerId)}/${esc(item.entityId)}">
      <div class="city-row"><span class="city-label" role="img" tabindex="0" data-ink="配员 / 工位" aria-label="工位">${hudIcon('rebuild')}</span><span class="city-staff"></span>${stepper}</div>
      <div class="city-row"><span class="city-label">上工</span>${priority}</div>
      <div class="sel-status-line city-output"><strong></strong><span class="city-risk"></span>${reset}</div></div>`;
  }

  // Live stock, staffing, HP and route changes may arrive during a click.
  // Update their own nodes without detaching the pressed/focused button.
  function syncWorkplace(inspector, item, state, details) {
    const w = item.workers;
    const post = postFor(state, item.entityId);
    const status = postStatus(post, state);
    const risk = status?.risk ?? laborRisk(state, post);
    const staff = inspector.querySelector('.city-staff');
    putHtml(staff, pips(w.assigned, w.slots, 'city-pips') +
      `<span class="city-count">${w.assigned}<small>/${w.slots}</small></span>`);
    const high = inspector.querySelector('[data-promote]');
    if (high) {
      high.classList.toggle('city-promote', !!risk);
      const hint = risk ? '设为优先，' + risk + '。' : '上工 · 优先';
      if (high.dataset.ink !== hint) high.dataset.ink = hint;
    }
    const reason = !w.slots ? '工位已关闭' : w.assigned && item.stopReason === 'no_workers' ? '暂时离岗' : STOP_ZH[item.stopReason];
    const [tone, label, fallback] = item.output === 'stopped'
      ? ['combat', '停工', reason ?? '检查工位']
      : item.output === 'slowed' ? ['idle', '减产', w.assigned < w.slots ? '工位未满' : '部分离岗或受阻']
      : ['', '', '生产正常'];
    const line = (label ? label + ' · ' : '') + (status?.short ?? fallback);
    const output = inspector.querySelector('.city-output');
    if (output.dataset.tone !== tone) output.dataset.tone = tone;
    const labelNode = output.querySelector('strong');
    const hint = status?.text ?? line;
    if (labelNode.title !== hint) labelNode.title = hint;
    put(labelNode, line);
    put(output.querySelector('.city-risk'), risk);
    return putHtml(inspector.querySelector('.sel-detail-col'), details);
  }

  function receipt({ benefit, advancedTicks }, needsMet, state) {
    const stage = { recovery: '安置', upgrade: '扩建', tax: '收税' }[benefit];
    // The clock is credited in whole simulation ticks. Do not
    // advertise the entire nominal share when only one tick was usable.
    const summary = '回款 · ' + stage + '进度 ' + creditTime(advancedTicks, state);
    const limit = state.workforceTarget == null ? '' : '、用工余量';
    const condition = benefit === 'recovery' ? '迁入仍需粮食、空床' + limit + '和人口名额。' : '';
    const tip = needsMet + '。商车回款推进本户计时，每车最多惠及三户。' + condition;
    return `<span class="city-need met" tabindex="0" aria-label="${summary}，${tip}" title="${tip}">${summary}</span>`;
  }

  function house(item, state) {
    const tier = item.houseTier ?? 0;
    const needs = item.unmetNeeds ?? [];
    const room = household(state, item);
    const vacancy = '空置 · ' + room.short;
    const status = !item.residents ? vacancy : tier < 3 ? '需求已满足，等待升级' : '需求已满足';
    const chips = !item.residents
      ? `<span class="city-need${room.key === 'waiting' ? ' met' : ''}" tabindex="0" title="${esc(room.text)}">${esc(vacancy)}</span>`
      : needs.length
      ? needs.map(n => `<span class="city-need" tabindex="0" data-ink="${esc(NEED_ZH[n] ?? n)}">${hudIcon({food:'food',market:'caravan',protection:'shield'}[n] ?? 'bell')}${esc(NEED_ZH[n] ?? n)}</span>`).join('')
      : item.marketReceipt && item.residents ? receipt(item.marketReceipt, status, state)
      : `<span class="city-need met">${status}</span>`;
    const bunk = item.populationSupport > item.capacity
      ? `<span class="city-need met" title="本楼共提供 ${item.populationSupport} 人口，含 ${item.capacity} 个住户床位。额外名额不自动生长人口。">营位 +${item.populationSupport - item.capacity}</span>` : '';
    const area = district(state.settlement, state.settlement?.homes.find(h => h[0] === item.entityId));
    const residents = item.capacity != null
      ? `<div class="city-row"><span class="city-label">住户</span>${pips(item.residents ?? 0, item.capacity, 'city-pips')}<span class="city-count">${item.residents ?? 0}<small>/${item.capacity}</small></span><small class="city-street">${esc(area)}</small></div>` : '';
    return `<div class="sel-city">
      <div class="city-row"><span class="city-label">等级</span>${pips(tier, 3, 'city-pips tier')}<strong>${TIER_ZH[tier] ?? ''}</strong></div>
      ${residents}<div class="city-needs">${bunk}${chips}</div></div>`;
  }

  /** Rows for one selected item, or '' when it is no part of the resident city. */
  function dossier(item, state) {
    if (item.ownerId !== state.playerId) return '';
    if (item.kind === 'building' && item.workers) return workplace(item, state);
    if (item.houseTier != null) return house(item, state);
    if (item.residentState) {
      const resident = state.settlement?.person;
      const activity = resident?.blocked ? '路途受阻' : resident?.away ? '临时离岗'
        : RESIDENT_ZH[item.residentState] ?? item.residentState;
      const tone = item.residentState === 'sheltered' || item.residentState === 'drafted' ? ' data-tone="idle"' : '';
      return `<div class="sel-status-line"${tone}><strong>${esc(activity)}</strong></div>`;
    }
    return '';
  }

  return {
    get advice() { return current; },
    get cartStay() { return cartStay; },
    get recovery() { return register.pending; },
    dismiss() { return quarters.dismiss() || register.dismiss() || brief.closePreview(); },
    endPeek() { peek(false); brief.closePreview(); },
    render(state, hostReset = false) {
      const reset = hostReset || !last || state.playerId !== last.playerId || state.civId !== last.civId || state.tick < last.tick;
      if (reset) opening = null;
      cartStay = observeCart(state, reset);
      last = state;
      renderProsperity(state);
      draw(reset);
    },
    dossier,
    syncWorkplace,
  };
}
