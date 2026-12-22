// Nested pages share one pause. Repaint the controls only on page changes;
// host acknowledgements must not steal a held slider or keyboard focus.
import { createPreferences } from './preferences.js';
import { seal } from './heraldry.js';
import { engraving } from './engraving.js';
import { orderNames } from './order-names.js';

const icon = name => engraving('controls', name);
const marks = { save: 'unload', load: 'unload', review: 'vision', help: 'helpBar', settings: 'gear', surrender: 'lowerFlag', quit: 'lobby' };
function menuRow(action, name, key = '') {
  const glyph = marks[action.replace(/^ask-/, '')];
  const path = action === 'resume' ? 'M6 3 21 12 6 21Z' : 'M3 12 12 3 14 5 8 11H22V13H8L14 19 12 21Z';
  return `<button type="button" class="menu-row${action.startsWith('ask-') ? ' quiet' : ''}" data-menu="${action}">
    ${glyph ? icon(glyph) : `<svg class="hud-svg" aria-hidden="true" viewBox="0 0 24 24" fill="currentColor"><path d="${path}"/></svg>`}
    <span>${name}</span>${key ? `<kbd>${key}</kbd>` : ''}</button>`;
}

export function createPausePages(menu, { send, closeMenu, openArchive, openHelp, finish }) {
  const menuDie = document.createElement('div');
  menuDie.className = 'menu-die';
  menu.querySelector('.menu-title').before(menuDie);
  const localRows = [
    menuRow('save', '存档', 'Ctrl + S'),
    menuRow('load', '读档', 'Ctrl + L'),
    menuRow('review', '复盘练习'),
  ].join('');
  const MENU_ROWS = [
    menuRow('help', '快捷键与术语', 'F1'),
    menuRow('settings', '设置'),
    '<i class="menu-rule" aria-hidden="true"></i>',
    menuRow('ask-surrender', '认输'),
    menuRow('ask-quit', '返回大厅'),
  ].join('');
  const CONFIRM = {
    surrender: ['确认认输？', '本席将直接战败，军队和建筑移除。无需对方同意，也不移交国库。', '确认认输'],
    quit: ['返回大厅', '离开将结束对局，未保存的进度会丢失。', '确认离开'],
  };
  let canSurrender = true, resume = true, network = null, paused = false;
  const body = menu.querySelector('.menu-body');
  const focus = action => body.querySelector(`[data-menu="${action}"]`)?.focus({ preventScroll: true });
  const options = createPreferences(body, { send, icon, menuRow, page });
  let previousTab;
  function diagnostics() {
    previousTab = body.querySelector('.prefs-tabs [aria-pressed=true]')?.dataset.menu.slice(4);
    page('diagnostics', '本局诊断', `<p class="menu-note">仅在本机预览。没有玩家名、房间码、地址或文件路径。</p>
      <textarea id="support-preview" readonly spellcheck="false" aria-label="可复制的本局诊断">正在读取…</textarea>
      <p class="menu-note" role="status" id="support-note">如需反馈，请检查内容，另附刚才的操作和实际现象。</p>
      <footer class="support-controls">${menuRow('back','返回','Esc')}
        <button type="button" data-menu="select-summary" id="support-select" disabled>选取摘要</button></footer>`, 'back');
    send({ type: 'diagnostics' });
  }
  function page(id, title, html, target) {
    if (id !== 'settings') options.dismiss();
    menu.dataset.page = id;
    menu.querySelector('.menu-title').textContent = title;
    body.innerHTML = html;
    updateSurrender();
    if (id.startsWith('ask-')) menu.setAttribute('aria-describedby', 'menu-consequence');
    else menu.removeAttribute('aria-describedby');
    body.scrollTop = 0;
    focus(target);
  }
  function main(target = 'resume') {
    const lead = menuRow('resume', resume ? '继续游戏' : '返回战场', 'Esc');
    const extra = network ? '<p class="menu-note menu-online" role="status"></p>' : localRows;
    page('main', network ? '联机菜单' : '暂停', lead + extra + MENU_ROWS, target);
    if (network) onlineStatus();
  }
  function updateSurrender() {
    const key = body.querySelector('[data-menu="ask-surrender"], [data-menu="surrender"]');
    if (!key) return;
    const permitted = !network || (network.connected && network.live?.canResign === true);
    key.disabled = !canSurrender || !permitted;
    key.title = permitted ? '' : '需本席主控、连接正常且中继支持认输';
  }
  function quitConsequence() {
    if (network.live?.failure || network.phase === 'ended') return '返回大厅后将关闭当前战场。';
    if (network.localOwner) return '本机正在托管中继。离开将结束全员对局，其他玩家无法重连。';
    return network.connected ? '你将离开当前联机对局。' : '正在尝试重连。现在离开将停止重连。';
  }
  function onlineStatus() {
    updateSurrender();
    if (menu.dataset.page === 'ask-quit') {
      // A retry can succeed or become terminal while confirmation is open.
      // Update the consequence, not the buttons or their keyboard focus.
      body.querySelector('#menu-consequence').textContent = quitConsequence();
    }
    if (menu.dataset.page !== 'main') return;
    const note = body.querySelector('.menu-online');
    if (!note) return;
    if (network.live?.failure) note.textContent = (network.note || network.live.failure) + ' · 请选择「返回大厅」离开';
    else if (!network.connected || network.phase === 'ended') note.textContent = network.note;
    else {
      const who = network.host ? '你是房主' : '由房主控制暂停';
      note.textContent = (network.note || (paused ? '对局已暂停' : '对局进行中')) + ' · ' + who;
    }
  }
  function time(clock, stopped) {
    const label = menu.querySelector('.menu-clock');
    if (label.textContent !== clock) label.textContent = clock;
    if (paused !== stopped) {
      paused = stopped;
      if (network) onlineStatus();
    }
  }
  function back() {
    if (menu.dataset.page === 'main') closeMenu();
    else if (menu.dataset.page === 'diagnostics') {
      options.open(previousTab);
      focus('diagnostics');
    }
    else main(menu.dataset.page);
  }
  menu.addEventListener('click', e => {
    const act = e.target.closest('[data-menu]')?.dataset.menu;
    if (!act) { if (e.target === menu) back(); return; }
    if (act === 'resume') closeMenu();
    else if (act === 'back') back();
    else if (['save', 'load', 'review'].includes(act)) openArchive(act);
    else if (act === 'help') openHelp();
    else if (act === 'settings') options.open();
    else if (act === 'diagnostics') diagnostics();
    else if (act === 'select-summary') {
      const preview = body.querySelector('#support-preview');
      preview.focus();
      preview.select();
      body.querySelector('#support-note').textContent = '已选取。按 Ctrl + C 复制，是否对外分享由你决定。';
    }
    else if (act.startsWith('ask-')) {
      const [title, question, verb] = CONFIRM[act.slice(4)];
      const line = network && act === 'ask-quit'
        ? quitConsequence()
        : network && act === 'ask-surrender' ? '本席全体玩家将认输，军队和建筑移除。其他席位继续游戏，房主不会自动离开。' : question;
      page(act, title, `<p id="menu-consequence" class="menu-confirm">${line}</p>
        ${menuRow('back', '取消', 'Esc')}${menuRow(act.slice(4), verb)}`, 'back');
    } else if (menu.dataset.page === 'ask-' + act) finish(act);
  });

  menu.addEventListener('keydown', e => {
    if (e.repeat && ['Enter', ' '].includes(e.key)) { e.preventDefault(); return; }
    const tab = e.key === 'Tab';
    const segment = e.target.matches('.menu-segment');
    const horizontal = segment && ['ArrowLeft', 'ArrowRight'].includes(e.key);
    if (!tab && !horizontal && (!['ArrowUp', 'ArrowDown'].includes(e.key) || e.target.matches('input,textarea'))) return;
    const buttons = horizontal ? [...e.target.parentElement.querySelectorAll('.menu-segment')]
      : [...body.querySelectorAll('button:enabled, input, textarea')];
    const next = tab ? !e.shiftKey : ['ArrowRight', 'ArrowDown'].includes(e.key);
    e.preventDefault();
    const target = buttons[(buttons.indexOf(e.target) + (next ? 1 : -1) + buttons.length) % buttons.length];
    target.focus();
    if (horizontal) target.click();
  });

  return {
    back, focus, time, label: options.label, dismiss: options.dismiss,
    show(civ, clock, stopped, playing, resumeOnClose, online) {
      canSurrender = playing;
      resume = resumeOnClose;
      network = online;
      paused = stopped;
      menuDie.innerHTML = seal(civ, 54);
      time(clock, stopped);
      main();
    },
    receive(message) {
      if (message.type === 'diagnostics') {
        if (menu.dataset.page === 'diagnostics' && typeof message.summary === 'string') {
          const order = message.submitted;
          const verb = order && Object.hasOwn(orderNames, order.kind) ? orderNames[order.kind] : '其他指令';
          const last = Number.isSafeInteger(order?.tick) ? `\n最近提交：${verb} · 当时画面 tick ${order.tick}` : '';
          body.querySelector('#support-preview').value = message.summary + last;
          body.querySelector('#support-select').disabled = false;
        }
        return;
      }
      if (message.type === 'network') { network = message; onlineStatus(); return; }
      options.receive(message);
    },
  };
}
