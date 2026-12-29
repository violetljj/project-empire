// The match around the battlefield: the pause menu, the hotkey sheet, and what the host tells the
// player (notices, under-attack fronts, refusals). Ported from the browser client's settings-menu.ts,
// hotkey-help-modal.ts, event-ticker.ts and under-attack-tracker.ts, cut to what the desktop host wires.
//
// In:  {type:'ui', action} from a hotkey: menu | help | confirm_removal | jump_to_attack | tech_tree |
//      save_menu | archive | quick_save | quick_load | settings_not_saved
//      state.notices: { id, kind: under_attack|rejected|age_up|research_done|built, text, at? }[],
//      at in milli-tiles; ids rise through a match.
// Out: {type:'menu', action: open|resume|quit|surrender}, {type:'jump', x, y} in tiles.
// The archive (archive.js) opens from the menu or Ctrl S / Ctrl L and pauses like the menu does.

import { createArchive } from './archive.js';
import { createLoadFeedback } from './archive-curtain.js';
import { createPausePages } from './pause.js';
import { sheetHeading } from './sheets.js';
import { timeAt } from './race-reading.js';
import { createFieldNews } from './field-news.js';
import { lexicon } from './lexicon.js';
import { medal } from './field-icons.js';
import { engraving } from './engraving.js';

// What the desktop keys do today. Mirrors crates/empire-input/src/hotkeys.generated.rs.
const HELP = [
  ['选择与编队', [
    ['左键 / 拖框', '点选目标 / 框选优先选军队'],
    ['Alt + 拖框', [['idle','优先选居民']]],
    ['Ctrl + 拖框', [['mixedRanks','军民混选']]],
    ['Ctrl + Alt + 拖框', [['swords','只选军队']]],
    ['双击', '选中屏幕内同类目标'],
    ['Ctrl + 1–9', '建立编队'],
    ['Shift + 1–9', '加入编队'],
    ['1–9', '选择编队，双按定位'],
    ['. / ,', '定位待命居民 / 军队'],
    ['Shift + .', '全选待命居民'],
    ['Ctrl + Shift + A', '全选己方军队'],
    ['Tab', '依次优先：旋转、轮选、遇袭'],
  ]],
  ['指挥与建造', [
    ['右键', [['move','移动'],['sword','攻击'],['carry','采集']]],
    ['Shift + 右键', '追加下一道指令'],
    ['右键拖动', '拉线布阵，反拖换面'],
    ['A / D', [['attackMove','攻击移动'],['guard','坚守或恢复追击']]],
    ['右键 / Esc', '取消攻击移动或对地攻击'],
    ['Q / W / E', [['formationBox','方阵'],['formationStaggered','散阵'],['formationFlank','包抄阵']]],
    [':patrol / :stop', [['patrol','巡逻'],['stop','停止']]],
    ['G / V / U', [['garrison','避难或集结'],['bell','敲钟'],['unload','卸下驻军']]],
    ['B', '切换建造分类'],
    ['Z / X / C', [['house','房屋','buildings'],['farm','农田','buildings'],['granary','粮仓','buildings']]],
    ['R', '转向建筑 / 切换跨街式'],
    ['Delete', '遣散或拆除，再按确认'],
    ['国徽 / T', '科技图志；T 优先对地攻击'],
  ]],
  ['镜头与对局', [
    ['方向键 / 中键', '平移镜头'],
    ['滚轮 / :zoom_in / :zoom_out', '缩放镜头'],
    [':focus_selection / :focus_town', '定位所选目标 / 城镇中心'],
    ['舆图左键', '移动镜头'],
    ['舆图右键', '调动部队'],
    [':jump_to_attack', [['aim','定位遇袭处，连按轮换']]],
    [':return_camera', [['pivot','回上个镜头']]],
    [':pause', [['pause','暂停或继续']]],
    ['[ / ]', '减速 / 加速'],
    ['Ctrl + S / Ctrl + L', '打开存档 / 读档'],
    ['F5', '快速存档'],
    ['F8', '直接读取快速存档'],
    ['Esc / F10', '逐级取消 / 打开菜单'],
    ['F1 / ?', '显示或收起快捷键'],
  ]],
];

export function createSession({ hudIcon, esc, send, live, onLayout, home, markFronts }) {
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

  const news = createFieldNews({ hudIcon, esc, send, live, onLayout, home, markFronts, toast, waiting: text => archive.isWaiting(text) });
  const loadFeedback = createLoadFeedback(toast);

  // ── Overlays: the pause menu and the hotkey sheet; both cover the field so it takes no clicks ──────
  const menu = $('game-menu');
  const help = $('hotkey-help');
  const end = $('match-end');
  function leaveRecap() {
    const page = $('variate');
    if (page && !page.hidden) $('variate-back').click();
    else $('match-end-watch').click();
  }
  let resumeOnClose = false, returnFocus = null;
  function rememberFocus() {
    const el = document.activeElement;
    if (el !== document.body && !el?.closest('[aria-modal="true"]')) returnFocus = el;
  }
  const canPause = () => !network || network.host;
  const clock = () => timeAt(state?.tick ?? 0, state);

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
    toastEl.classList.add('hidden');
    rememberFocus();
    closeHelp();
    archive.close({ keepPaused: true });
    // The host pauses on its own for Esc; a click on the bar's button asks it to.
    resumeOnClose = canPause() && !state?.paused;
    if (canPause()) send({ type: 'menu', action: 'open' });
    menu.hidden = false;
    pages.show(state?.civId ?? 'random', clock(), state?.paused,
      state?.canResign !== false && !(state?.observing || state?.outcome || state?.review ||
        state?.matchEnded || state?.defeated), resumeOnClose, network);
    onLayout();
  }
  function closeMenu() {
    if (menu.hidden) return;
    pages.dismiss();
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
    return network.host || ![':pause', '[ / ]'].includes(key);
  }
  help.querySelector('.help-sheet').insertAdjacentHTML('afterbegin', sheetHeading('快捷键',
    '<button type="button" id="help-guide" aria-controls="field-guide" hidden></button>' +
    '<button type="button" id="help-book" aria-controls="help-lexicon" aria-expanded="false">术语表</button>'));
  const guide = $('help-guide');
  const book = $('help-book'), keys = help.querySelector('.help-columns');
  const words = document.createElement('div');
  words.id = 'help-lexicon';
  words.className = 'help-columns';
  words.hidden = true;
  keys.after(words);
  function glossary(open) {
    const heading = help.querySelector('h2');
    heading.childNodes[1].textContent = open ? '术语表' : '快捷键';
    book.setAttribute('aria-expanded', String(open));
    book.textContent = open ? '快捷键' : '术语表';
    words.hidden = !open;
    keys.hidden = open;
    if (open) words.innerHTML = lexicon(state, esc, hudIcon);
    (open ? words : keys).scrollTop = 0;
    onLayout();
  }
  book.addEventListener('click', () => glossary(words.hidden));
  const closeKey = help.querySelector('[data-close]');
  closeKey.classList.add('help-close');
  closeKey.setAttribute('aria-label', '关闭帮助（F1）');
  help.querySelector('h2').id = 'hotkey-help-title';
  // Pair common commands with the same silhouettes as their in-game buttons.
  function explain(what) {
    if (typeof what === 'string') return esc(what);
    return what.map(([id, label, set = 'controls']) =>
      `<span class="help-mark">${engraving(set,id)}${esc(label)}</span>`).join(' ');
  }
  function renderHelp() {
    keys.innerHTML = HELP.map(([title, items], i) => `<section>
      <h3>${medal(['banner', 'army', 'castle'][i])}${title}</h3><dl>${items.filter(showBinding).map(([keys, what]) => `<div><dt>${keys.split(' / ').map(k =>
        `<kbd>${esc(k.startsWith(':') ? pages.label(k.slice(1)) : k)}</kbd>`).join('<span class="help-or">/</span>')}</dt><dd>${explain(what)}</dd></div>`).join('')}</dl></section>`).join('');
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
    glossary(false);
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
      if (escape) { e.preventDefault(); if (!e.repeat) leaveRecap(); }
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
      const controls = [guide, book, closeKey].filter(b => !b.hidden && !b.disabled);
      const i = controls.indexOf(document.activeElement);
      controls[(i + (e.shiftKey ? -1 : 1) + controls.length) % controls.length].focus();
    } else if (!help.hidden && ['PageUp','PageDown','Home','End','ArrowDown','ArrowUp'].includes(e.key)) {
      e.preventDefault();
      const pane = words.hidden ? keys : words;
      if (e.key === 'Home' || e.key === 'End') pane.scrollTop = e.key === 'Home' ? 0 : pane.scrollHeight;
      else pane.scrollBy(0, (e.key.startsWith('Page') ? pane.clientHeight * .8 : 50) * (e.key.endsWith('Down') ? 1 : -1));
    } else if (!help.hidden && !words.hidden && e.key === 'Escape') {
      e.preventDefault();
      glossary(false);
      book.focus();
    } else if (escape) {
      e.preventDefault();
      if (!help.hidden) closeHelp(); else if (archive.isOpen()) archive.close(); else if (!menu.hidden) pages.back(); else if (!news.fold()) openMenu();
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
        leaveRecap();
        if (canPause() && !state?.paused) send({ type: 'menu', action: 'resume' });
      } else if (!help.hidden) {
        if (!words.hidden) { glossary(false); book.focus(); } else closeHelp();
        if (canPause() && menu.hidden && !archive.isOpen() && !state?.paused) send({ type: 'menu', action: 'resume' });
      } else if (archive.isOpen()) archive.close();
      else if (!menu.hidden) pages.back();
      else if (news.fold()) {
        if (canPause() && !state?.paused) send({ type: 'menu', action: 'resume' });
      } else { openMenu(); }
    } else if (action === 'help') toggleHelp();
    else if (action === 'save_menu') openArchive('save');
    else if (action === 'archive') openArchive('load');
    else if (action === 'confirm_removal' || action === 'dismiss_removal') {
      const prompt = '再按一次 Delete 确认';
      if (action === 'confirm_removal') {
        toast(prompt, 'warn');
        // Native input owns this interval and dismisses early on a change
        // of selection, loss of focus or a second press.
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => toastEl.classList.add('hidden'), 3500);
      } else if (toastEl.textContent === prompt) {
        clearTimeout(toastTimer);
        toastEl.classList.add('hidden');
      }
    }
    else if (action === 'jump_to_attack') news.cycle();
    else if (action === 'settings_not_saved') toast('本次设置已生效，但未保存。请检查个人目录权限和磁盘空间。', 'warn');
  }

  return {
    render(next) {
      state = next;
      if (!end.hidden && (!menu.hidden || !help.hidden || archive.isOpen())) {
        // A network game can finish while a local page is still open.
        pages.dismiss();
        menu.hidden = true;
        help.hidden = true;
        $('btn-hotkey-help').setAttribute('aria-expanded', 'false');
        helpReturn = returnFocus = null;
        resumeOnClose = false;
        archive.close({ keepPaused: true });
      }
      news.render(next);
      loadFeedback.frame(next);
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
      else if (['archive_state', 'archive_loaded'].includes(message.type)) {
        if (message.type === 'archive_loaded') {
          if (!loadFeedback.begin(message)) return;
          clearTimeout(toastTimer);
          toastEl.classList.add('hidden');
          news.reset();
          pages.dismiss();
          helpReturn = returnFocus = archiveReturn = null;
          menu.hidden = help.hidden = true;
          $('btn-hotkey-help').setAttribute('aria-expanded', 'false');
          resumeOnClose = false;
        }
        archive.receive?.(message);
      } else {
        pages.receive(message);
        if (message.type === 'settings') { news.quiet(message.briefAlerts); renderHelp(); }
      }
    },
    shortcut, toast, report: news.report, foldNews: news.fold, fieldReady: loadFeedback.flush, label: pages.label,
    open: { menu: openMenu, help: openHelp, archive: openArchive },
  };
}
