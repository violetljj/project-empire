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

const FRONT_RADIUS = 4;          // tiles: hits closer than this are one front
const FRONT_LIFETIME = 12_000;   // ms a front stays on the alert after its last hit
const REPORT_LIVE = 8_000;       // ms a report stays on the field before it folds into the history
const REPORT_KEEP = 24;

// What the desktop keys do today. Mirrors crates/empire-input/src/hotkeys.generated.rs.
const HELP = [
  ['选择与编队', [
    ['左键 / 拖框', '选择单位或建筑'],
    ['双击', '选中屏内同型的单位或建筑'],
    ['Ctrl + 1–9', '把当前选择编为一队'],
    ['Shift + 1–9', '追加到这一队；按数字选队，连按两次镜头跟过去'],
    ['. / ,', '依次定位待命的居民 / 军队'],
    ['Shift + .', '全选待命居民'],
    ['Ctrl + Shift + A', '全选己方军队'],
    ['Tab', '在混编队伍里轮选兵种；没有混编时跳到最近遇袭处'],
  ]],
  ['指挥', [
    ['右键', '移动、攻击或采集；Shift + 右键排队'],
    ['右键拖线', '拉出阵线，部队沿线展开'],
    ['A', '攻击移动，沿途接敌'],
    ['Q / W / E', '方阵 / 散阵 / 包抄阵'],
    ['J / T / S', '巡逻 / 轰击地面 / 停止'],
    ['G / V / U', '避难或集结 / 城镇警钟 / 卸下驻军'],
    ['R', '放置建筑时旋转'],
    ['Delete', '遣散或拆除，再按一次确认'],
  ]],
  ['镜头与对局', [
    ['方向键 / 中键拖动', '平移镜头'],
    ['滚轮 / PageUp PageDown', '拉近或拉远'],
    ['空格 / H', '镜头回到所选目标 / 城镇中心'],
    ['小地图 左键 / 右键', '跳转镜头 / 把选中部队调过去'],
    ['P', '暂停或继续'],
    ['[ / ]', '减速 / 加速'],
    ['Esc / F10', '取消指令、取消选择，或打开菜单'],
    ['F1', '打开或关闭这张速查表'],
  ]],
];

const PENDING = {
  tech_tree: '科技树', power_scoreboard: '国力榜', toggle_autopilot: 'AI 托管', chat: '局内聊天',
};
const REPORT_ICON = { age_up: 'ageUp', research_done: 'research', built: 'rebuild' };
const REPORT_TONE = { age_up: 'milestone', research_done: 'milestone', built: 'economy' };

export function createSession({ hudIcon, esc, send, live, onLayout }) {
  const $ = id => document.getElementById(id);
  let state = null;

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
    row.className = 'battle-report live';
    row.dataset.tone = REPORT_TONE[notice.kind] ?? 'economy';
    row.innerHTML = `${hudIcon(REPORT_ICON[notice.kind] ?? 'check', 'hud-svg report-kind')}<span class="report-copy">${esc(notice.text)}</span>`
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
      if (notice.kind === 'rejected') toast(notice.text, 'warn');
      else if (notice.kind === 'under_attack' && notice.at) hit(notice.at.x / 1000, notice.at.y / 1000);
      else report(notice);
    }
    if (top > seen) { seen = top; onLayout(); }
  }

  // ── Overlays: the pause menu and the hotkey sheet; both cover the field so it takes no clicks ──────
  const menu = $('game-menu');
  const help = $('hotkey-help');
  let resumeOnClose = false;
  const clock = () => {
    const s = Math.floor((state?.tick ?? 0) / 20);
    return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  };

  const MENU_ROWS = `
    <button type="button" class="menu-row" data-menu="resume"><span>继续游戏</span><kbd>Esc</kbd></button>
    <button type="button" class="menu-row" data-menu="save"><span>存档</span><kbd>Ctrl S</kbd></button>
    <button type="button" class="menu-row" data-menu="load"><span>读档</span><kbd>Ctrl L</kbd></button>
    <button type="button" class="menu-row" data-menu="help"><span>快捷键</span><kbd>F1</kbd></button>
    <button type="button" class="menu-row" data-menu="settings"><span>设置</span></button>
    <i class="menu-rule" aria-hidden="true"></i>
    <button type="button" class="menu-row quiet" data-menu="ask-surrender"><span>投降</span></button>
    <button type="button" class="menu-row quiet" data-menu="ask-quit"><span>返回大厅</span></button>`;
  const CONFIRM = {
    surrender: ['投降后本局判负，对手获胜。', '确认投降'],
    quit: ['离开后本局结束，不会保存。', '离开对局'],
  };
  // Graphics quality: applied by the renderer at once (quality.rs) and kept between sessions. The host
  // tells the page the current setting when the page loads ({type:'graphics', quality}).
  const QUALITY = [
    ['high', '高', '按设计呈现：低空薄雾与光束、环境遮蔽、两级阴影。'],
    ['medium', '中', '薄雾和环境遮蔽降一档，远看几乎没有差别，显卡稍轻。'],
    ['low', '低', '去掉薄雾、光束和环境遮蔽，阴影只留一级。画面偏平，显卡负担少约三成。'],
  ];
  let quality = 'high';
  // Sound levels and window mode (audit 4 P1-12): the host keeps them in player-settings.json and tells
  // the page on load ({type:'settings', master, music, effects, fullscreen}); levels run 0..1.
  let settings = { master: 1, music: 1, effects: 1, fullscreen: false };
  const LEVELS = [['master', '总音量'], ['music', '音乐'], ['effects', '音效']];
  const percent = v => `${Math.round(v * 100)}%`;
  const settingsRows = () => `
    <p class="menu-section">画质</p>
    <div class="menu-segments" role="group" aria-label="画质">${QUALITY.map(([id, name]) => `
      <button type="button" class="menu-segment${id === quality ? ' chosen' : ''}" data-menu="quality-${id}" aria-pressed="${id === quality}">${name}</button>`).join('')}
    </div>
    <p class="menu-note">${QUALITY.find(([id]) => id === quality)?.[2] ?? ''}</p>
    <p class="menu-section">显示</p>
    <button type="button" class="menu-row menu-switch" data-menu="fullscreen" role="switch" aria-checked="${settings.fullscreen}">
      <span>全屏</span><span class="switch-state">${settings.fullscreen ? '开' : '关'}</span></button>
    <p class="menu-section">声音</p>
    ${LEVELS.map(([key, name]) => `
    <label class="menu-level"><span>${name}</span>
      <input type="range" min="0" max="100" step="5" value="${Math.round(settings[key] * 100)}" data-level="${key}" style="--fill: ${Math.round(settings[key] * 100)}%">
      <output>${percent(settings[key])}</output></label>`).join('')}
    <i class="menu-rule" aria-hidden="true"></i>
    <button type="button" class="menu-row quiet" data-menu="back"><span>返回</span></button>`;
  function menuBody(html) {
    // No focus moves here: the keyboard stays with the game, which hands Esc and F1 to the page.
    menu.querySelector('.menu-body').innerHTML = html;
  }
  function openMenu() {
    if (!menu.hidden) return;
    closeHelp();
    archive.close({ keepPaused: true });
    // The host pauses on its own for Esc; a click on the bar's button asks it to.
    resumeOnClose = !state?.paused;
    send({ type: 'menu', action: 'open' });
    menu.querySelector('.menu-clock').textContent = clock();
    menuBody(MENU_ROWS);
    menu.hidden = false;
    onLayout();
  }
  function closeMenu() {
    if (menu.hidden) return;
    menu.hidden = true;
    document.activeElement?.blur();
    if (resumeOnClose) send({ type: 'menu', action: 'resume' });
    onLayout();
  }
  menu.addEventListener('click', e => {
    const row = e.target.closest('[data-menu]');
    if (!row) { if (e.target === menu) closeMenu(); return; }
    const act = row.dataset.menu;
    if (act === 'resume') closeMenu();
    else if (act === 'save' || act === 'load') openArchive(act);
    else if (act === 'help') { closeMenu(); openHelp(); }
    else if (act === 'back') menuBody(MENU_ROWS);
    else if (act === 'settings') menuBody(settingsRows());
    else if (act.startsWith('quality-')) {
      quality = act.slice(8);
      send({ type: 'graphics', quality });
      menuBody(settingsRows());
    }
    else if (act === 'fullscreen') {
      settings.fullscreen = !settings.fullscreen;
      send({ type: 'settings', fullscreen: settings.fullscreen });
      menuBody(settingsRows());
    }
    else if (act.startsWith('ask-')) {
      const [line, verb] = CONFIRM[act.slice(4)];
      menuBody(`<p class="menu-confirm">${line}</p>
        <button type="button" class="menu-row grave" data-menu="${act.slice(4)}"><span>${verb}</span></button>
        <button type="button" class="menu-row" data-menu="back"><span>返回</span></button>`);
    } else {
      menu.hidden = true;
      resumeOnClose = false;
      send({ type: 'menu', action: act });
      onLayout();
    }
  });

  // A level follows the slider as it moves; the host saves each change.
  menu.addEventListener('input', e => {
    const key = e.target.dataset?.level;
    if (!key) return;
    settings[key] = Number(e.target.value) / 100;
    e.target.style.setProperty('--fill', `${e.target.value}%`);
    e.target.nextElementSibling.textContent = percent(settings[key]);
    send({ type: 'settings', [key]: settings[key] });
  });

  // ── Archive: from the menu it takes over the menu's pause; from a hotkey it pauses on its own ───────
  // While a sheet covers the battlefield the host holds back every battlefield key but Esc.
  let modal = false;
  const syncModal = () => {
    const open = !menu.hidden || !help.hidden || archive.isOpen();
    if (open !== modal) send({ type: 'modal', open: modal = open });
  };
  queueMicrotask(() => {
    const watch = new MutationObserver(syncModal);
    for (const id of ['game-menu', 'hotkey-help', 'archive']) {
      const el = document.getElementById(id);
      if (el) watch.observe(el, { attributes: true, attributeFilter: ['hidden'] });
    }
    syncModal();
  });

  const archive = createArchive({ esc, send, onLayout, onClose: ({ keepPaused }) => {
    if (resumeOnClose && !keepPaused) send({ type: 'menu', action: 'resume' });
    if (!keepPaused) resumeOnClose = false;
  } });
  function openArchive(mode) {
    closeHelp();
    if (!menu.hidden) { menu.hidden = true; document.activeElement?.blur(); }
    else if (!archive.isOpen()) {
      resumeOnClose = !state?.paused;
      send({ type: 'menu', action: 'open' });
    }
    archive.open(mode);
  }

  help.querySelector('.help-columns').innerHTML = HELP.map(([title, items]) => `<section>
      <h3>${title}</h3><dl>${items.map(([keys, what]) => `<div><dt>${keys.split(' / ').map(k =>
        `<kbd>${esc(k)}</kbd>`).join('<span class="help-or">/</span>')}</dt><dd>${esc(what)}</dd></div>`).join('')}</dl></section>`).join('');
  help.querySelector('.help-close').innerHTML = hudIcon('close');
  function openHelp() {
    if (!help.hidden) return;
    help.hidden = false;
    $('btn-hotkey-help').setAttribute('aria-expanded', 'true');
    onLayout();
  }
  function closeHelp() {
    if (help.hidden) return;
    help.hidden = true;
    document.activeElement?.blur();
    $('btn-hotkey-help').setAttribute('aria-expanded', 'false');
    onLayout();
  }
  help.addEventListener('click', e => { if (e.target === help || e.target.closest('.help-close')) closeHelp(); });

  $('btn-hotkey-help').innerHTML = hudIcon('helpBar');
  $('btn-game-menu').innerHTML = hudIcon('gear');
  $('btn-hotkey-help').addEventListener('click', () => (help.hidden ? openHelp() : closeHelp()));
  $('btn-game-menu').addEventListener('click', () => (menu.hidden ? openMenu() : closeMenu()));

  // Esc is the game's key: it reaches the page only while the page holds focus.
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      e.preventDefault();
      if (!help.hidden) closeHelp(); else if (archive.isOpen()) archive.close(); else if (!menu.hidden) closeMenu(); else openMenu();
    } else if (e.key === 'F1') {
      e.preventDefault();
      help.hidden ? openHelp() : closeHelp();
    }
  });

  // ── Hotkeys the game hands to the page ───────────────────────────────────────────────────────────
  function shortcut(action) {
    if (action === 'menu') {
      // Esc over an open sheet closes it; the host has just paused, so undo that unless the menu was up.
      if (!help.hidden) {
        closeHelp();
        if (menu.hidden && !archive.isOpen() && !state?.paused) send({ type: 'menu', action: 'resume' });
      } else if (archive.isOpen()) archive.close();
      else if (!menu.hidden) closeMenu();
      else { openMenu(); }
    } else if (action === 'help') help.hidden ? openHelp() : closeHelp();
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
      notices(next.notices);
      archive.render(next);
      if (!menu.hidden) menu.querySelector('.menu-clock').textContent = clock();
    },
    receive(message) {
      if (message.type === 'ui') shortcut(message.action);
      else if (message.type === 'graphics' && QUALITY.some(([id]) => id === message.quality)) quality = message.quality;
      else if (message.type === 'settings') {
        for (const key of ['master', 'music', 'effects']) if (typeof message[key] === 'number') settings[key] = message[key];
        if (typeof message.fullscreen === 'boolean') settings.fullscreen = message.fullscreen;
      }
    },
    shortcut,
    open: { menu: openMenu, help: openHelp, archive: openArchive },
  };
}
