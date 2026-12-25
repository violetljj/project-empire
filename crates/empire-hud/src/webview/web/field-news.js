import { ageName } from './court.js';
import { timeAt, ticksPerSecond } from './race-reading.js';

const FRONT_RADIUS = 4, FRONT_LIFETIME = 12000, REPORT_LIVE = 8000, KEEP = 56;
const ICON = { age_up: 'ageUp', research_done: 'research', built: 'rebuild', under_attack: 'statAtk',
  loss: 'breach', cart: 'caravan', rejected: 'stop', lost: 'lowerFlag', treaty: 'scroll', gained: 'rally',
  defended: 'shield', deed: 'laurel', lead: 'councilCrown', receded: 'lowerFlag', enemyLead: 'councilCrown',
  trade: 'caravan', interrupted: 'trade', enemyTrade: 'caravan', escortPaused: 'pause', escortResumed: 'resume' };
const DANGER = new Set(['loss','lost','cart','interrupted','enemyLead','enemyTrade','under_attack']);
const URGENT = new Set(['rejected','treaty','loss','cart','lost','interrupted','enemyLead','enemyTrade']);
// A receipt shares the log heading while folded. Preserve the original
// message, including the slot name, in the history and failure handling.
export function saveGlance(kind, text) {
  if (kind !== 'save_done') return '';
  if (text === '已转为练习 · 原对局保留' || text === '练习分支 · 不改写原记录') return '原局已保留';
  if (text === '已存档 · 快速存档') return '已快速存档';
  if (text.startsWith('已自动存档')) return '已自动存档';
  return '';
}

// A flag capture is a dated fact, not proof the same soldier is still
// there. Keep the named witness in history and retire the live cue if
// the latest public observation no longer supports it.
export function flagGlance(state, kind, tile) {
  if (!tile || (kind !== 'gained' && kind !== 'defended')) return null;
  const here = p => p && tile.x === p.x + .5 && tile.y === p.y + .5;
  const region = state?.regions?.find(g => here(g.captureTile));
  if (!region?.capture || region.controllerPlayerId !== state.playerId
      || region.capture.contested || region.capture.tradeGuarded === false
      || state.trial?.stations?.some(post => here(post) && !post.stationed)) return '';
  return (kind === 'gained' ? '夺得' : '守住') + region.name;
}

const DIR = ['东','东南','南','西南','西','西北','北','东北'];
export function direction(home, x, y) {
  if (!home) return '';
  const dx = x - home[0], dy = y - home[1];
  if (Math.hypot(dx, dy) < 5) return '城内';
  return DIR[(Math.round(Math.atan2(dy, dx) * 4 / Math.PI) + 8) % 8] + '侧';
}
export function retainedIndex(rows) {
  // Keep a dated record of a declined order even if dozens of houses finish.
  if (rows.length <= KEEP) return -1;
  for (const matcher of [r => r.kind === 'built', r => !URGENT.has(r.kind)]) {
    const i = rows.findIndex(matcher);
    // A new ordinary notice should still be seen if all older ones are important.
    if (i >= 0 && i !== rows.length - 1) return i;
  }
  return 0;
}

// The roll is chronological. Only its live line gives priority to a
// recent loss, interruption or treaty over a routine completion.
export function liveReport(rows) {
  return rows.findLast(r => r.live && URGENT.has(r.kind)) ?? rows.findLast(r => r.live);
}

export function createFieldNews({ hudIcon, esc, send, onLayout, live, home, markFronts, toast, waiting }) {
  const $ = id => document.getElementById(id);
  const alarm = document.createElement('button');
  alarm.type = 'button';
  alarm.id = 'btn-under-attack';
  alarm.className = 'hit';
  alarm.hidden = true;
  alarm.innerHTML = `${hudIcon('statAtk')}<span class="front-where">遇袭</span><span class="front-count" hidden></span><kbd aria-hidden="true">Tab</kbd>`;
  alarm.title = '定位遇袭地点，连续点击轮切战线';
  $('hud-alert-stack').prepend(alarm);
  let fronts = [], cursor = 0, expiry = 0, state, brief = false;
  function hit(x, y) {
    const now = performance.now();
    fronts = fronts.filter(f => now - f.at < FRONT_LIFETIME);
    const near = fronts.find(f => Math.hypot(f.x - x, f.y - y) <= FRONT_RADIUS);
    // Updating a hit must not keep rewinding the player's cycle to front one.
    if (near) Object.assign(near, { x, y, at: now });
    else {
      fronts.unshift({ x, y, at: now });
      cursor = 0;
    }
    if (alarm.hidden) {
      alarm.classList.remove('alarm-in');
      void alarm.offsetWidth;
      alarm.classList.add('alarm-in');
    }
    drawAlarm();
  }
  function drawAlarm() {
    clearTimeout(expiry);
    const now = performance.now();
    fronts = fronts.filter(f => now - f.at < FRONT_LIFETIME);
    alarm.hidden = fronts.length === 0;
    const count = alarm.querySelector('.front-count');
    count.hidden = fronts.length < 2;
    count.textContent = `×${fronts.length}`;
    if (fronts.length) {
      cursor %= fronts.length;
      const { x, y } = fronts[cursor];
      const where = direction(home?.(), x, y);
      alarm.querySelector('.front-where').textContent = `${where}遇袭`;
      alarm.setAttribute('aria-label', `定位${where}遇袭处，第 ${cursor + 1} / ${fronts.length} 处`);
      const oldest = Math.min(...fronts.map(f => f.at));
      expiry = setTimeout(drawAlarm, FRONT_LIFETIME - (now - oldest) + 20);
    }
    markFronts?.(fronts, cursor);
    onLayout();
  }
  function nextFront() {
    if (!fronts.length) return;
    const { x, y } = fronts[cursor++ % fronts.length];
    send({ type: 'jump', x, y });
    drawAlarm();
  }
  alarm.addEventListener('click', nextFront);

  const ticker = $('event-ticker');
  ticker.removeAttribute('aria-live');
  const history = document.createElement('button');
  history.className = 'battle-report-toggle hit';
  history.type = 'button';
  history.setAttribute('aria-controls', 'battle-report-list');
  history.innerHTML = `${hudIcon('techTab')}<span>战报</span><span class="battle-report-count"></span>`;
  const list = document.createElement('div');
  list.id = 'battle-report-list';
  list.setAttribute('role', 'log');
  list.setAttribute('aria-live', 'polite');
  const filter = document.createElement('button');
  filter.className = 'battle-report-filter hit';
  filter.type = 'button';
  filter.setAttribute('aria-controls', list.id);
  filter.title = '只看损失、拒令、断商和外交等要事';
  ticker.append(history, filter, list);
  const flagCues = new Set();
  let rows = [], seen = live ? null : 0, events = null;
  let headline;
  function refreshLine() {
    const next = liveReport(rows);
    if (next !== headline) {
      headline?.row.classList.remove('live');
      next?.row.classList.add('live');
      headline = next;
    }
    // The native surface must not swallow orders through a plain receipt.
    list.classList.toggle('hit', ticker.classList.contains('history-open') || !!headline?.tile);
    onLayout();
  }
  function drawHistory() {
    const open = ticker.classList.contains('history-open');
    const count = rows.filter(r => URGENT.has(r.kind)).length;
    filter.hidden = !open || count === 0;
    if (filter.hidden) ticker.classList.remove('history-important');
    const narrowed = ticker.classList.contains('history-important');
    filter.setAttribute('aria-pressed', String(narrowed));
    filter.textContent = (narrowed ? '显示全部' : '只看要事') + (narrowed ? '' : ' ' + count);
    history.hidden = !rows.length;
    history.setAttribute('aria-expanded', String(open));
    history.setAttribute('aria-label', `${open ? '收起' : '展开'}战报，共 ${rows.length} 条`);
    history.querySelector('.battle-report-count').textContent = String(rows.length);
    refreshLine();
  }
  filter.addEventListener('click', () => {
    ticker.classList.toggle('history-important');
    list.scrollTop = 0;
    drawHistory();
  });
  history.addEventListener('click', () => {
    ticker.classList.toggle('history-open');
    list.scrollTop = 0;
    drawHistory();
  });
  function fold() {
    if (!ticker.classList.contains('history-open')) return false;
    ticker.classList.remove('history-open');
    history.focus({ preventScroll: true });
    drawHistory();
    return true;
  }
  function remove(index) {
    const [old] = rows.splice(index, 1);
    clearTimeout(old.timer);
    flagCues.delete(old);
    old.row.remove();
  }
  function report({kind, at, text, tick = state?.tick ?? 0}, quiet = false) {
    const tile = at ? { x: at.x / 1000, y: at.y / 1000 } : null;
    const merge = kind === 'built' || kind === 'rejected' || kind === 'under_attack';
    const same = merge ? rows.findLastIndex(r => r.kind === kind && r.text === text &&
      tick - r.tick <= ticksPerSecond(state) * (brief ? 30 : 10) &&
      (kind !== 'under_attack' || (tile && r.tile && Math.hypot(r.tile.x - tile.x, r.tile.y - tile.y) <= FRONT_RADIUS))) : -1;
    const count = same >= 0 ? rows[same].count + 1 : 1;
    if (same >= 0) remove(same);
    const row = document.createElement(tile ? 'button' : 'div');
    if (tile) row.type = 'button';
    const proclaimed = kind === 'age_up' && $('age-proclamation')?.hidden === false && $('terms-card')?.hidden !== false;
    const message = kind === 'age_up' && state?.age && text === `已进入${ageName(null, state.age)}`
      ? `已进入${ageName(state, state.age)}` : text;
    row.className = 'battle-report';
    row.dataset.tone = URGENT.has(kind) ? 'important' : kind === 'built' ? 'economy' : 'milestone';
    if (DANGER.has(kind)) row.dataset.alert = '';
    const ack = saveGlance(kind, message);
    if (ack) row.dataset.ack = ack;
    const flag = flagGlance(state, kind, tile);
    if (flag) row.classList.add('report-flag');
    const atTime = timeAt(tick, state);
    row.innerHTML = `<time>${atTime}</time>${hudIcon(ICON[kind] ?? 'check', 'hud-svg report-kind')}`
      + (flag ? `<span class="report-short">${esc(flag)}</span>` : '')
      + `<span class="report-copy">${esc(message)}${count > 1 ? ' ×' + count : ''}</span>`
      + (tile ? hudIcon('signalPin', 'hud-svg report-locate') : '');
    if (atTime.length > 5) row.firstElementChild.dataset.hour = '';
    if (tile) {
      row.title = count > 1 ? '移至最近一处' : '移至此处';
      row.addEventListener('click', () => send({ type: 'jump', ...tile }));
    }
    list.prepend(row);
    const entry = { row, kind, tile, text, count, tick,
      live: !quiet && !proclaimed && flag !== '' && !(brief && count > 1) };
    if (flag && entry.live) flagCues.add(entry);
    if (entry.live) entry.timer = setTimeout(() => {
      entry.live = false;
      flagCues.delete(entry);
      if (entry === headline) refreshLine();
    }, ack ? 3400 : REPORT_LIVE);
    rows.push(entry);
    const index = retainedIndex(rows);
    if (index >= 0) remove(index);
    drawHistory();
  }
  function notices(items) {
    const top = items.reduce((n, item) => Math.max(n, item.id), 0);
    if (seen === null || top < seen) { seen = top; return; }
    for (const notice of items) {
      if (notice.id <= seen) continue;
      // A new save result supersedes only the old live cue, not the report
      // history, unrelated refusals, or the user's selected history item.
      if (notice.kind === 'rejected' && notice.text.startsWith('存档失败（')) {
        for (const prior of rows) {
          if (prior.kind === 'save_done' && /^已(?:自动)?存档/.test(prior.text)) {
            prior.live = false;
          }
        }
      } else if (notice.kind === 'save_done' && /^已(?:自动)?存档/.test(notice.text)) {
        const banner = $('toast-banner');
        if (banner?.textContent.startsWith('存档失败（')) banner.classList.add('hidden');
      }
      if (notice.kind === 'rejected') {
        if (!waiting(notice.text)) toast(notice.text, 'warn');
        report(notice, true);
      } else if (notice.kind === 'under_attack' && notice.at) {
        hit(notice.at.x / 1000, notice.at.y / 1000);
        report(notice, true);
      } else report(notice);
    }
    seen = top;
  }
  function reset() {
    while (rows.length) remove(rows.length - 1);
    fronts = [];
    cursor = 0;
    seen = live ? null : 0;
    events = null;
    ticker.classList.remove('history-open');
    drawAlarm();
    drawHistory();
  }
  drawHistory();
  return {
    report, reset, fold, quiet(on) { brief = !!on; },
    cycle() { if (fronts.length > 1) nextFront(); },
    render(next) {
      if (state && (state.playerId !== next.playerId || next.tick < state.tick)) reset();
      state = next;
      for (const entry of flagCues) {
        if (flagGlance(next, entry.kind, entry.tile)) continue;
        entry.live = false;
        flagCues.delete(entry);
        if (entry === headline) refreshLine();
      }
      notices(next.notices ?? []);
      if (!next.bulletins?.length) { events = new Set(); return; }
      const key = b => [b.tick, b.kind, b.title, b.at].join('/');
      for (const b of next.bulletins.toReversed()) {
        if (events?.has(key(b))) continue;
        report({ kind: b.kind, text: b.title, tick: b.tick, at: b.at && { x: b.at[0], y: b.at[1] } }, !events);
      }
      events = new Set(next.bulletins.map(key));
    },
  };
}
