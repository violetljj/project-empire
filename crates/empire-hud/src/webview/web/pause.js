// Nested pages share one pause. Repaint the controls only on page changes;
// host acknowledgements must not steal a held slider or keyboard focus.
import { seal } from './heraldry.js';

// Thin, open line cuts, not more full-colour crests. The legend and command
// text stay readable without them. Paths are local constants only.
const MARKS = {
  resume: 'M6 4l13 8L6 20Z',
  back: 'M19 12H5m7-7-7 7 7 7',
  save: 'M4 15v5h16v-5 M12 3v12m-5-5 5 5 5-5',
  load: 'M4 15v5h16v-5 M12 15V3M7 8l5-5 5 5',
  help: 'M3 5h18v14H3Z M7 9h.5m4 0h.5m4 0h.5M7 12h.5m4 0h.5m4 0h.5M9 15h6',
  settings: 'M4 6h4m4 0h8M8 4h4v4H8ZM4 13h10m4 0h2m-6-2h4v4h-4ZM4 19h2m4 0h10M6 17h4v4H6Z',
  'ask-surrender': 'M6 21V3m0 2c6-5 6 3 13-1v9c-7 4-7-4-13 1',
  'ask-quit': 'M12 20H4V4h8m-2 8h11m-5-5 5 5-5 5',
};
function menuRow(action, name, key = '') {
  return `<button type="button" class="menu-row${action.startsWith('ask-') ? ' quiet' : ''}" data-menu="${action}">
    <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="${MARKS[action] ?? MARKS['ask-' + action]}"/></svg>
    <span>${name}</span>${key ? `<kbd>${key}</kbd>` : ''}</button>`;
}

export function createPausePages(menu, { send, closeMenu, openArchive, openHelp, finish }) {
  const menuDie = document.createElement('div');
  menuDie.className = 'menu-die';
  menu.querySelector('.menu-title').before(menuDie);
  const MENU_ROWS = [
    menuRow('resume', '继续游戏', 'Esc'),
    menuRow('save', '存档', 'Ctrl + S'),
    menuRow('load', '读档', 'Ctrl + L'),
    menuRow('help', '快捷键', 'F1'),
    menuRow('settings', '设置'),
    '<i class="menu-rule" aria-hidden="true"></i>',
    menuRow('ask-surrender', '我方投降'),
    menuRow('ask-quit', '返回大厅'),
  ].join('');
  const BACK = menuRow('back', '返回', 'Esc');
  const CONFIRM = {
    surrender: ['我方投降', '投降后本局判负，对手获胜。', '确认投降'],
    quit: ['返回大厅', '离开将结束对局，未保存的进度会丢失。', '确认离开'],
  };
  // Graphics quality: applied by the renderer at once (quality.rs) and kept between sessions. The host
  // tells the page the current setting when the page loads ({type:'graphics', quality}).
  const QUALITY = [
    ['high', '高', '保留低空薄雾、光束、环境遮蔽和两级阴影。'],
    ['medium', '中', '降低薄雾和环境遮蔽的精度，减轻显卡负担。'],
    ['low', '低', '关闭薄雾、光束和环境遮蔽，只保留一级阴影。'],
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
      <button type="button" class="menu-segment" data-menu="quality-${id}">${name}</button>`).join('')}
    </div>
    <p class="menu-note" aria-live="polite"></p>
    <p class="menu-section">显示</p>
    <button type="button" class="menu-row menu-switch" data-menu="fullscreen" role="switch">
      <span>全屏</span><span class="switch-state"></span><i class="field-switch" aria-hidden="true"></i></button>
    <p class="menu-section">声音</p>
    ${LEVELS.map(([key, name]) => `
    <label class="menu-level"><span>${name}</span>
      <input type="range" min="0" max="100" step="5" value="${Math.round(settings[key] * 100)}" data-level="${key}" style="--fill: ${Math.round(settings[key] * 100)}%">
      <output>${percent(settings[key])}</output></label>`).join('')}
    <i class="menu-rule" aria-hidden="true"></i>
    ${BACK}`;

  const body = menu.querySelector('.menu-body');
  const focus = action => body.querySelector(`[data-menu="${action}"]`)?.focus({ preventScroll: true });
  function sync() {
    if (menu.dataset.page !== 'settings') return;
    for (const option of body.querySelectorAll('.menu-segment')) {
      option.setAttribute('aria-pressed', String(option.dataset.menu === 'quality-' + quality));
    }
    body.querySelector('.menu-note').textContent = QUALITY.find(([id]) => id === quality)[2];
    body.querySelector('.menu-switch').setAttribute('aria-checked', String(settings.fullscreen));
    body.querySelector('.switch-state').textContent = settings.fullscreen ? '开' : '关';
    for (const input of body.querySelectorAll('input')) {
      if (input.matches(':active')) continue;
      input.value = Math.round(settings[input.dataset.level] * 100);
      readout(input);
    }
  }
  function page(id, title, html, target) {
    menu.dataset.page = id;
    menu.querySelector('.menu-title').textContent = title;
    body.innerHTML = html;
    body.scrollTop = 0;
    sync();
    focus(target);
  }
  function main(target = 'resume') { page('main', '暂停', MENU_ROWS, target); }
  function back() {
    if (menu.dataset.page === 'main') closeMenu();
    else main(menu.dataset.page);
  }
  menu.addEventListener('click', e => {
    const act = e.target.closest('[data-menu]')?.dataset.menu;
    if (!act) { if (e.target === menu) back(); return; }
    if (act === 'resume') closeMenu();
    else if (act === 'back') back();
    else if (act === 'save' || act === 'load') openArchive(act);
    else if (act === 'help') openHelp();
    else if (act === 'settings') page(act, '设置', settingsRows(), 'quality-' + quality);
    else if (act.startsWith('quality-')) {
      quality = act.slice(8);
      sync();
      send({ type: 'graphics', quality });
    } else if (act === 'fullscreen') {
      settings.fullscreen = !settings.fullscreen;
      sync();
      send({ type: 'settings', fullscreen: settings.fullscreen });
    } else if (act.startsWith('ask-')) {
      const [title, line, verb] = CONFIRM[act.slice(4)];
      page(act, title, `<p class="menu-confirm">${line}</p>${BACK}${menuRow(act.slice(4), verb)}`, 'back');
    } else if (menu.dataset.page === 'ask-' + act) finish(act);
  });

  menu.addEventListener('keydown', e => {
    const tab = e.key === 'Tab';
    const segment = e.target.matches('.menu-segment');
    const horizontal = segment && ['ArrowLeft', 'ArrowRight'].includes(e.key);
    if (!tab && !horizontal && (!['ArrowUp', 'ArrowDown'].includes(e.key) || e.target.matches('input'))) return;
    const buttons = [...body.querySelectorAll(horizontal ? '.menu-segment' : 'button, input')];
    const next = tab ? !e.shiftKey : ['ArrowRight', 'ArrowDown'].includes(e.key);
    e.preventDefault();
    buttons[(buttons.indexOf(e.target) + (next ? 1 : -1) + buttons.length) % buttons.length].focus();
  });

  function readout(input) {
    input.style.setProperty('--fill', `${input.value}%`);
    input.nextElementSibling.textContent = input.value + '%';
  }
  // A level follows the slider as it moves; the host saves each change.
  menu.addEventListener('input', e => {
    const key = e.target.dataset?.level;
    if (!key) return;
    settings[key] = Number(e.target.value) / 100;
    readout(e.target);
    send({ type: 'settings', [key]: settings[key] });
  });

  return {
    back, focus,
    show(civ, time) {
      menuDie.innerHTML = seal(civ, 54);
      menu.querySelector('.menu-clock').textContent = time;
      main();
    },
    receive(message) {
      if (message.type === 'graphics' && QUALITY.some(([id]) => id === message.quality)) quality = message.quality;
      else if (message.type === 'settings') {
        for (const key of ['master', 'music', 'effects']) if (typeof message[key] === 'number') settings[key] = message[key];
        if (typeof message.fullscreen === 'boolean') settings.fullscreen = message.fullscreen;
      } else return;
      sync();
    },
  };
}
