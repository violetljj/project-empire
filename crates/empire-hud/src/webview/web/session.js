// The match around the battlefield: the pause menu, the hotkey sheet, and what the host tells the
// player (notices, under-attack fronts, refusals). Ported from the browser client's settings-menu.ts,
// hotkey-help-modal.ts, event-ticker.ts and under-attack-tracker.ts, cut to what the desktop host wires.
//
// In:  {type:'ui', action} from a hotkey: menu | help | confirm_removal | jump_to_attack | tech_tree |
//      save_menu | archive | quick_save | quick_load | power_scoreboard | toggle_autopilot | chat | …
//      state.notices: { id, kind: under_attack|rejected|age_up|research_done|built, text, at? }[],
//      at in milli-tiles; ids rise through a match.
// Out: {type:'menu', action: open|resume|quit|surrender}, {type:'jump', x, y} in tiles.
// The archive (archive.js) opens from the menu or Ctrl S / Ctrl L and pauses like the menu does.

import { createArchive } from './archive.js';
import { createPausePages } from './pause.js';
import { sheetHeading } from './sheets.js';
import { ageName } from './court.js';

const FRONT_RADIUS = 4;          // tiles: hits closer than this are one front
const FRONT_LIFETIME = 12_000;   // ms a front stays on the alert after its last hit
const REPORT_LIVE = 8_000;       // ms a report stays on the field before it folds into the history
const REPORT_KEEP = 24;

// What the desktop keys do today. Mirrors crates/empire-input/src/hotkeys.generated.rs.
const HELP = [
  ['选择与编队', [
    ['左键 / 拖框', '点选目标 / 框选优先选军队'],
    ['Alt + 拖框', '优先选居民'],
    ['Ctrl + 拖框', '混选军队与居民'],
    ['Ctrl + Alt + 拖框', '只选军队'],
    ['双击', '选中屏幕内同类目标'],
    ['Ctrl + 1–9', '建立编队'],
    ['Shift + 1–9', '加入编队'],
    ['1–9', '选择编队，双按定位'],
    ['. / ,', '定位待命居民 / 军队'],
    ['Shift + .', '全选待命居民'],
    ['Ctrl + Shift + A', '全选己方军队'],
    ['Tab', '混编时轮选兵种，否则定位遇袭处'],
  ]],
  ['指挥与建造', [
    ['右键', '移动、攻击或采集'],
    ['Shift + 右键', '追加下一道指令'],
    ['右键拖动', '沿线展开部队'],
    ['A / D', '攻击移动 / 坚守或恢复追击'],
    ['Q / W / E', '方阵 / 散阵 / 包抄阵'],
    ['J / S', '巡逻 / 停止'],
    ['G / V / U', '避难或集结 / 敲钟 / 卸下驻军'],
    ['B', '切换建造分类'],
    ['Z / X / C', '城建：房屋 / 农田 / 粮仓'],
    ['R', '转向建筑 / 切换跨街式'],
    ['Delete', '遣散或拆除，再按确认'],
    ['国徽 / T', '科技图志；T 优先对地攻击'],
  ]],
  ['镜头与对局', [
    ['方向键 / 中键', '平移镜头'],
    ['滚轮 / PgUp / PgDn', '缩放镜头'],
    ['空格 / H', '定位所选目标 / 城镇中心'],
    ['舆图左键', '移动镜头'],
    ['舆图右键', '调动部队'],
    ['P', '暂停或继续'],
    ['[ / ]', '减速 / 加速'],
    ['Ctrl + S / Ctrl + L', '打开存档 / 读档'],
    ['F5', '快速存档'],
    ['F8', '直接读取快速存档'],
    ['Esc / F10', '逐级取消 / 打开菜单'],
    ['F1 / ?', '显示或收起快捷键'],
  ]],
];

const PENDING = {
  power_scoreboard: '国力榜', toggle_autopilot: 'AI 托管', chat: '局内聊天',
};
const REPORT_ICON = { age_up: 'ageUp', research_done: 'research', built: 'rebuild' };
const REPORT_TONE = { age_up: 'milestone', research_done: 'milestone', built: 'economy' };

export function createSession({ hudIcon, esc, send, live, onLayout }) {
  const $ = id => document.getElementById(id);
  let state = null, network = null;

  // ── Toast: one line under the bar for a refusal or a reminder ────────────────────────────────────
  const toastEl = $('toast-banner');
  let toastTimer = 0;
  function toast(text, tone = 'info') {
    toastEl.textContent = text;
    toastEl.dataset.tone = tone;
    toastEl.classList.remove('hidden');
    toastEl.style.animation = 'none';
    void toastEl.offsetWidth;
    toastEl.style.animation = '';
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.add('hidden'), tone === 'warn' ? 2800 : 2200);
  }

  // ── Under attack: nearby hits share a front; the alert jumps to each front in turn ─────────────────
  const stack = $('hud-alert-stack');
  const alarm = document.createElement('button');
  alarm.type = 'button';
  alarm.id = 'btn-under-attack';
  alarm.className = 'hit';
  alarm.hidden = true;
  alarm.innerHTML = `${hudIcon('statAtk')}<span>遇袭</span><span class="front-count" hidden></span><kbd aria-hidden="true">Tab</kbd>`;
  alarm.title = '定位最近遇袭处，连续点击轮切战线';
  stack.prepend(alarm);
  let fronts = [], cursor = 0, expiry = 0;
  function hit(x, y) {
    const now = performance.now();
    fronts = fronts.filter(f => now - f.at < FRONT_LIFETIME);
    const near = fronts.findIndex(f => Math.hypot(f.x - x, f.y - y) <= FRONT_RADIUS);
    if (near >= 0) fronts.splice(near, 1);
    fronts.unshift({ x, y, at: now });
    cursor = 0;
    if (alarm.hidden) replay(alarm, 'alarm-in');
    drawAlarm();
  }
  function drawAlarm() {
    clearTimeout(expiry);
    const now = performance.now();
    fronts = fronts.filter(f => now - f.at < FRONT_LIFETIME);
    const was = alarm.hidden;
    alarm.hidden = fronts.length === 0;
    const count = alarm.querySelector('.front-count');
    count.hidden = fronts.length < 2;
    count.textContent = `×${fronts.length}`;
    alarm.setAttribute('aria-label', fronts.length > 1 ? `定位遇袭战线，共 ${fronts.length} 处` : '定位遇袭地点');
    if (fronts.length) expiry = setTimeout(drawAlarm, FRONT_LIFETIME - (now - fronts[fronts.length - 1].at) + 20);
    if (was !== alarm.hidden) onLayout();
  }
  function nextFront() {
    if (!fronts.length) return false;
    const front = fronts[cursor % fronts.length];
    cursor += 1;
    send({ type: 'jump', x: front.x, y: front.y });
    return true;
  }
  alarm.addEventListener('click', nextFront);

  // ── Reports: the latest stays on the field for a while, the rest wait under "战报" ─────────────────
  const ticker = $('event-ticker');
  ticker.removeAttribute('role');
  ticker.removeAttribute('aria-live');
  const history = document.createElement('button');
  history.type = 'button';
  history.className = 'battle-report-toggle hit';
  history.setAttribute('aria-controls', 'battle-report-list');
  history.innerHTML = `${hudIcon('techTab')}<span>战报</span><span class="battle-report-count" aria-hidden="true"></span>`;
  const list = document.createElement('div');
  list.id = 'battle-report-list';
  list.className = 'hit';
  list.setAttribute('role', 'log');
  list.setAttribute('aria-live', 'polite');
  ticker.append(history, list);
  let rows = [];
  function drawHistory() {
    const open = ticker.classList.contains('history-open');
    history.hidden = rows.length === 0;
    history.setAttribute('aria-expanded', String(open));
    history.setAttribute('aria-label', `${open ? '收起' : '展开'}战报，共 ${rows.length} 条`);
    history.querySelector('.battle-report-count').textContent = String(rows.length);
  }
  history.addEventListener('click', () => {
    ticker.classList.toggle('history-open');
    list.scrollTop = 0;
    drawHistory();
    onLayout();
  });
  function report(notice) {
    const tile = notice.at ? { x: notice.at.x / 1000, y: notice.at.y / 1000 } : null;
    const row = document.createElement(tile ? 'button' : 'div');
    if (tile) row.type = 'button';
    const proclaimed = notice.kind === 'age_up' && $('age-proclamation')?.hidden === false;
    const text = notice.kind === 'age_up' && state.age && notice.text === `已进入${ageName(null, state.age)}`
      ? `已进入${ageName(state, state.age)}` : notice.text;
    row.className = proclaimed ? 'battle-report' : 'battle-report live';
    row.dataset.tone = REPORT_TONE[notice.kind] ?? 'economy';
    row.innerHTML = `${hudIcon(REPORT_ICON[notice.kind] ?? 'check', 'hud-svg report-kind')}<span class="report-copy">${esc(text)}</span>`
      + (tile ? hudIcon('signalPin', 'hud-svg report-locate') : '');
    if (tile) {
      row.title = '移至此处';
      row.addEventListener('click', () => send({ type: 'jump', x: tile.x, y: tile.y }));
    }
    list.prepend(row);
    const timer = setTimeout(() => { row.classList.remove('live'); onLayout(); }, REPORT_LIVE);
    rows.push({ row, timer });
    if (rows.length > REPORT_KEEP) {
      const old = rows.shift();
      clearTimeout(old.timer);
      old.row.remove();
    }
    drawHistory();
  }
  drawHistory();

  // Notices are the host's last few; only ids past the last one seen are news. A page loaded mid-match
  // starts from what is already there, so an old raid does not ring again.
  let seen = live ? null : 0;
  function notices(list) {
    const items = list ?? [];
    const top = items.reduce((n, item) => Math.max(n, item.id), 0);
    if (seen === null || top < seen) { seen = top; return; }   // first sight, or a new match
    for (const notice of items) {
      if (notice.id <= seen) continue;
      if (notice.kind === 'rejected') {
        // Save errors go beside the name and controls, not across a row.
        if (!archive.isWaiting()) toast(notice.text, 'warn');
      }
      else if (notice.kind === 'under_attack' && notice.at) hit(notice.at.x / 1000, notice.at.y / 1000);
      else report(notice);
    }
    if (top > seen) { seen = top; onLayout(); }
  }

  // ── Overlays: the pause menu and the hotkey sheet; both cover the field so it takes no clicks ──────
  const menu = $('game-menu');
  const help = $('hotkey-help');
  const end = $('match-end');
  let resumeOnClose = false, returnFocus = null;
  function rememberFocus() {
    const el = document.activeElement;
    if (el !== document.body && !el?.closest('[aria-modal="true"]')) returnFocus = el;
  }
  const canPause = () => !network || network.host;
  const clock = () => {
    const s = Math.floor((state?.tick ?? 0) / 20);
    return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  };

  const pages = createPausePages(menu, {
    send, closeMenu, openArchive, openHelp,
    finish(action) {
      menu.hidden = true;
      resumeOnClose = false;
      send({ type: 'menu', action });
      onLayout();
    },
  });
  function openMenu() {
    if (!menu.hidden || !end.hidden) return;
    rememberFocus();
    closeHelp();
    archive.close({ keepPaused: true });
    // The host pauses on its own for Esc; a click on the bar's button asks it to.
    resumeOnClose = canPause() && !state?.paused;
    if (canPause()) send({ type: 'menu', action: 'open' });
    menu.hidden = false;
    pages.show(state?.civId ?? 'random', clock(), state?.paused,
      !(state?.observing || state?.outcome || state?.matchEnded || state?.defeated), resumeOnClose, network);
    onLayout();
  }
  function closeMenu() {
    if (menu.hidden) return;
    menu.hidden = true;
    document.activeElement?.blur();
    if (resumeOnClose) send({ type: 'menu', action: 'resume' });
    resumeOnClose = false;
    onLayout();
  }
  // ── Archive: from the menu it takes over the menu's pause; from a hotkey it pauses on its own ───────
  // The native window normally reclaims keyboard focus on every frame.
  // Keep it in the WebView across nested pages, not just during text entry.
  let modal = false;
  const syncModal = () => {
    const open = !menu.hidden || !help.hidden || archive.isOpen() || !end.hidden;
    $('btn-game-menu').setAttribute('aria-expanded', String(!menu.hidden));
    if (open === modal) return;
    modal = open;
    if (!open) {
      if (returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
      returnFocus = null;
    }
    send({ type: 'modal', open });
    send({ type: 'editing', active: open });
  };
  queueMicrotask(() => {
    const watch = new MutationObserver(syncModal);
    for (const el of [menu, help, $('archive'), end]) {
      watch.observe(el, { attributes: true, attributeFilter: ['hidden'] });
    }
    syncModal();
  });

  let archiveReturn = null;
  const archive = createArchive({ esc, send, onLayout, onClose: ({ keepPaused, loading }) => {
    const from = archiveReturn;
    archiveReturn = null;
    if (from && !keepPaused && !loading) {
      menu.hidden = false;
      pages.focus(from);
      return;
    }
    if (resumeOnClose && !keepPaused) send({ type: 'menu', action: 'resume' });
    if (!keepPaused) resumeOnClose = false;
  } });
  function openArchive(mode) {
    if (!end.hidden || network) return;
    rememberFocus();
    closeHelp();
    if (!menu.hidden) { archiveReturn = mode; menu.hidden = true; document.activeElement?.blur(); }
    else if (!archive.isOpen()) {
      resumeOnClose = !state?.paused;
      send({ type: 'menu', action: 'open' });
    }
    archive.open(mode);
  }

  function showBinding([key]) {
    if (!network) return true;
    if (['F5', 'F8', 'Ctrl + S / Ctrl + L'].includes(key)) return false;
    return network.host || !['P', '[ / ]'].includes(key);
  }
  help.querySelector('.help-sheet').insertAdjacentHTML('afterbegin', sheetHeading('快捷键',
    '<button type="button" id="help-guide" aria-controls="field-guide" hidden></button>'));
  const guide = $('help-guide');
  const closeKey = help.querySelector('[data-close]');
  closeKey.classList.add('help-close');
  closeKey.setAttribute('aria-label', '关闭快捷键（F1）');
  help.querySelector('h2').id = 'hotkey-help-title';
  function renderHelp() {
    help.querySelector('.help-columns').innerHTML = HELP.map(([title, items], i) => `<section>
      <h3>${hudIcon(['formationBox', 'swords', 'compass'][i])}${title}</h3><dl>${items.filter(showBinding).map(([keys, what]) => `<div><dt>${keys.split(' / ').map(k =>
        `<kbd>${esc(k)}</kbd>`).join('<span class="help-or">/</span>')}</dt><dd>${esc(what)}</dd></div>`).join('')}</dl></section>`).join('');
  }
  renderHelp();
  let helpReturn;
  function toggleHelp() {
    if (!help.hidden) closeHelp();
    else if (!archive.isOpen()) openHelp();
  }
  function openHelp() {
    if (!help.hidden || !end.hidden) return;
    rememberFocus();
    helpReturn = menu.contains(document.activeElement) ? document.activeElement : null;
    help.hidden = false;
    closeKey.focus({ preventScroll: true });
    help.querySelector('.help-columns').scrollTop = 0;
    $('btn-hotkey-help').setAttribute('aria-expanded', 'true');
    onLayout();
  }
  function closeHelp() {
    if (help.hidden) return;
    help.hidden = true;
    if (helpReturn?.isConnected) helpReturn.focus({ preventScroll: true });
    else if (!menu.hidden) pages.focus('help');
    else document.activeElement?.blur();
    helpReturn = null;
    $('btn-hotkey-help').setAttribute('aria-expanded', 'false');
    onLayout();
  }
  help.addEventListener('click', e => { if (e.target === help || e.target.closest('.help-close')) closeHelp(); });

  $('btn-hotkey-help').innerHTML = hudIcon('helpBar');
  $('btn-game-menu').innerHTML = hudIcon('gear');
  $('btn-hotkey-help').addEventListener('click', toggleHelp);
  $('btn-game-menu').addEventListener('click', () => (menu.hidden ? openMenu() : closeMenu()));

  // The same dismissal works with DOM focus or via the native shortcut.
  document.addEventListener('keydown', e => {
    if (e.defaultPrevented || e.isComposing) return;
    const helpKey = e.key === 'F1' || e.key === '?';
    const escape = e.key === 'Escape' || e.key === 'F10';
    if ((e.repeat && (escape || helpKey)) || (modal && ['F5','F8'].includes(e.key))) { e.preventDefault(); return; }
    if (modal && e.key === 'Tab' && !e.target.closest?.('[aria-modal=true]')) {
      // A click on the artwork or a native focus handoff can leave focus
      // on body. Re-enter the foremost page, never a destructive action.
      const front = [end, help, $('archive'), menu].find(el => !el.hidden);
      const safe = front?.querySelector('[data-do="cancel"], [data-menu="back"], .archive-close');
      (safe ?? front?.querySelector('button:enabled:not([data-do])'))?.focus();
      e.preventDefault();
      return;
    }
    if (!end.hidden) {
      if (escape) { e.preventDefault(); $('match-end-watch').click(); }
      else if (helpKey || (e.ctrlKey && ['KeyL', 'KeyS'].includes(e.code))) e.preventDefault();
      return;
    }
    if (modal && e.ctrlKey && ['KeyS', 'KeyL'].includes(e.code)) {
      e.preventDefault();
      if (!e.repeat && help.hidden && !menu.hidden && menu.dataset.page === 'main') {
        openArchive(e.code === 'KeyS' ? 'save' : 'load');
      }
      return;
    }
    if (!help.hidden && e.key === 'Tab') {
      e.preventDefault();
      (guide.hidden || document.activeElement === guide ? closeKey : guide).focus();
    } else if (escape) {
      e.preventDefault();
      if (!help.hidden) closeHelp(); else if (archive.isOpen()) archive.close(); else if (!menu.hidden) pages.back(); else openMenu();
    } else if (helpKey) {
      e.preventDefault();
      toggleHelp();
    }
  });

  // ── Hotkeys the game hands to the page ───────────────────────────────────────────────────────────
  function shortcut(action) {
    if (network && ['save_menu', 'archive', 'quick_save', 'quick_load'].includes(action)) {
      toast('联机对局不支持存档或读档');
      return;
    }
    if (action === 'menu') {
      // Esc over an open sheet closes it; the host has just paused, so undo that unless the menu was up.
      if (!end.hidden) {
        $('match-end-watch').click();
        if (canPause() && !state?.paused) send({ type: 'menu', action: 'resume' });
      } else if (!help.hidden) {
        closeHelp();
        if (canPause() && menu.hidden && !archive.isOpen() && !state?.paused) send({ type: 'menu', action: 'resume' });
      } else if (archive.isOpen()) archive.close();
      else if (!menu.hidden) pages.back();
      else { openMenu(); }
    } else if (action === 'help') toggleHelp();
    else if (action === 'save_menu') openArchive('save');
    else if (action === 'archive') openArchive('load');
    else if (action === 'confirm_removal') toast('再按一次 Delete 确认', 'warn');
    // The host has already framed the latest hit; with several fronts live, Tab walks through them.
    else if (action === 'jump_to_attack' && fronts.length > 1) {
      if (cursor === 0) cursor = 1;
      nextFront();
    }
    else if (PENDING[action]) toast(`${PENDING[action]}在桌面版还没开放`);
  }

  function replay(el, cls) {
    el.classList.remove(cls);
    void el.offsetWidth;
    el.classList.add(cls);
  }

  return {
    render(next) {
      state = next;
      if (!end.hidden && (!menu.hidden || !help.hidden || archive.isOpen())) {
        // A network game can finish while a local page is still open.
        menu.hidden = true;
        help.hidden = true;
        $('btn-hotkey-help').setAttribute('aria-expanded', 'false');
        helpReturn = returnFocus = null;
        resumeOnClose = false;
        archive.close({ keepPaused: true });
      }
      notices(next.notices);
      archive.render(next);
      if (!menu.hidden) pages.time(clock(), state.paused);
    },
    receive(message) {
      if (message.type === 'network') {
        const changed = !network || network.host !== message.host;
        network = message;
        if (changed) renderHelp();
        if (!menu.hidden) pages.receive(message);
      }
      else if (message.type === 'ui') shortcut(message.action);
      else pages.receive(message);
    },
    shortcut, toast,
    open: { menu: openMenu, help: openHelp, archive: openArchive },
  };
}
