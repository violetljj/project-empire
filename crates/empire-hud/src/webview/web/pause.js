// Nested pages share one pause. Repaint the controls only on page changes;
// host acknowledgements must not steal a held slider or keyboard focus.
import { seal } from './heraldry.js';
import { engraving } from './engraving.js';

const icon = name => engraving('controls', name);
const marks = { save: 'unload', load: 'unload', help: 'helpBar', settings: 'gear', surrender: 'lowerFlag', quit: 'lobby' };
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
  ].join('');
  const MENU_ROWS = [
    menuRow('help', '快捷键', 'F1'),
    menuRow('settings', '设置'),
    '<i class="menu-rule" aria-hidden="true"></i>',
    menuRow('ask-surrender', '我方投降'),
    menuRow('ask-quit', '返回大厅'),
  ].join('');
  const CONFIRM = {
    surrender: ['我方投降', '投降一旦生效，本局即告战败。', '确认投降'],
    quit: ['返回大厅', '离开将结束对局，未保存的进度会丢失。', '确认离开'],
  };
  // Graphics quality: applied by the renderer at once (quality.rs) and kept between sessions. The host
  // tells the page the current setting when the page loads ({type:'graphics', quality}).
  const QUALITY = [
    ['high', '高', '精细薄雾、环境遮蔽与双级阴影。'],
    ['medium', '中', '保留双级阴影，降低薄雾与环境遮蔽精度。'],
    ['low', '低', '保留单级阴影，关闭薄雾与环境遮蔽。'],
  ];
  let quality = 'high', canSurrender = true, resume = true, network = null, paused = false;
  // Sound levels and window mode (audit 4 P1-12): the host keeps them in player-settings.json and tells
  // the page on load ({type:'settings', master, music, effects, fullscreen}); levels run 0..1.
  const beforeMute = {};
  const settings = { master: 1, music: 1, effects: 1, fullscreen: false };
  const LEVELS = [['master', '总音量'], ['music', '音乐'], ['effects', '音效']];
  const settingsRows = () => `
    <p class="menu-section">画面</p>
    <div class="menu-quality"><span>画质</span>
      <div class="menu-segments" role="group" aria-label="画质" aria-describedby="quality-note">${QUALITY.map(([id, name]) => `
        <button type="button" class="menu-segment" data-menu="quality-${id}">${name}</button>`).join('')}
      </div>
    </div>
    <p class="menu-note" id="quality-note" aria-live="polite"></p>
    <button type="button" class="menu-row menu-switch" data-menu="fullscreen" role="switch">
      <span>全屏</span><span class="switch-state" aria-hidden="true"></span><i class="field-switch" aria-hidden="true"></i></button>
    <p class="menu-section">声音</p>
    ${LEVELS.map(([key, name]) => `
    <div class="menu-level">
      <label for="level-${key}">${name}</label>
      <button type="button" class="menu-mute" data-mute="${key}" aria-label="${name}静音">${icon('soundOn')}${icon('soundOff')}</button>
      <input id="level-${key}" type="range" min="0" max="100" step="5" data-level="${key}">
      <output for="level-${key}"></output></div>`).join('')}
    <i class="menu-rule" aria-hidden="true"></i>
    ${menuRow('back', '返回', 'Esc')}`;

  const body = menu.querySelector('.menu-body');
  const focus = action => body.querySelector(`[data-menu="${action}"]`)?.focus({ preventScroll: true });
  function sync() {
    if (menu.dataset.page !== 'settings') return;
    for (const option of body.querySelectorAll('.menu-segment')) {
      option.setAttribute('aria-pressed', String(option.dataset.menu === 'quality-' + quality));
    }
    const note = body.querySelector('.menu-note');
    const text = QUALITY.find(([id]) => id === quality)[2];
    if (text !== note.textContent) note.textContent = text;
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
    if (id === 'main') body.querySelector('[data-menu="ask-surrender"]').disabled = !canSurrender;
    if (id.startsWith('ask-')) menu.setAttribute('aria-describedby', 'menu-consequence');
    else menu.removeAttribute('aria-describedby');
    body.scrollTop = 0;
    sync();
    focus(target);
  }
  function main(target = 'resume') {
    const lead = menuRow('resume', resume ? '继续游戏' : '返回战场', 'Esc');
    const extra = network ? '<p class="menu-note menu-online" role="status"></p>' : localRows;
    page('main', network ? '联机菜单' : '暂停', lead + extra + MENU_ROWS, target);
    if (network) onlineStatus();
  }
  function onlineStatus() {
    if (menu.dataset.page !== 'main') return;
    const who = network.host ? '你是房主' : '由房主控制暂停';
    const note = body.querySelector('.menu-online');
    if (note) note.textContent = (network.note || (paused ? '对局已暂停' : '对局进行中')) + ' · ' + who;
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
    else main(menu.dataset.page);
  }
  menu.addEventListener('click', e => {
    const mute = e.target.closest('[data-mute]');
    if (mute) {
      const key = mute.dataset.mute;
      const input = body.querySelector(`[data-level="${key}"]`);
      input.value = input.value === '0' ? (beforeMute[key] ?? 100) : 0;
      changeLevel(input);
      return;
    }
    const act = e.target.closest('[data-menu]')?.dataset.menu;
    if (!act) { if (e.target === menu) back(); return; }
    if (act === 'resume') closeMenu();
    else if (act === 'back') back();
    else if (act === 'save' || act === 'load') openArchive(act);
    else if (act === 'help') openHelp();
    else if (act === 'settings') page(act, '设置', settingsRows(), 'quality-' + quality);
    else if (act.startsWith('quality-')) {
      if (quality === act.slice(8)) return;
      quality = act.slice(8);
      sync();
      send({ type: 'graphics', quality });
    } else if (act === 'fullscreen') {
      settings.fullscreen = !settings.fullscreen;
      sync();
      send({ type: 'settings', fullscreen: settings.fullscreen });
    } else if (act.startsWith('ask-')) {
      const [title, question, verb] = CONFIRM[act.slice(4)];
      const line = network && act === 'ask-quit' ? '你将离开当前联机对局。' : question;
      page(act, title, `<p id="menu-consequence" class="menu-confirm">${line}</p>
        ${menuRow('back', '取消', 'Esc')}${menuRow(act.slice(4), verb)}`, 'back');
    } else if (menu.dataset.page === 'ask-' + act) finish(act);
  });

  menu.addEventListener('keydown', e => {
    if (e.repeat && ['Enter', ' '].includes(e.key)) { e.preventDefault(); return; }
    const tab = e.key === 'Tab';
    const segment = e.target.matches('.menu-segment');
    const horizontal = segment && ['ArrowLeft', 'ArrowRight'].includes(e.key);
    if (!tab && !horizontal && (!['ArrowUp', 'ArrowDown'].includes(e.key) || e.target.matches('input'))) return;
    const buttons = [...body.querySelectorAll(horizontal ? '.menu-segment' : 'button:enabled, input')];
    const next = tab ? !e.shiftKey : ['ArrowRight', 'ArrowDown'].includes(e.key);
    e.preventDefault();
    const target = buttons[(buttons.indexOf(e.target) + (next ? 1 : -1) + buttons.length) % buttons.length];
    target.focus();
    if (horizontal) target.click();
  });

  function readout(input) {
    const mute = input.previousElementSibling;
    const silent = input.value === '0';
    if (!silent) beforeMute[input.dataset.level] = input.value;
    mute.setAttribute('aria-pressed', String(silent));
    mute.title = silent ? '恢复音量' : '静音';
    input.style.setProperty('--fill', `${input.value}%`);
    input.setAttribute('aria-valuetext', input.value + '%');
    input.nextElementSibling.textContent = input.value + '%';
  }
  // A level follows the slider as it moves; the host saves each change.
  function changeLevel(input) {
    const key = input.dataset.level;
    settings[key] = Number(input.value) / 100;
    readout(input);
    send({ type: 'settings', [key]: settings[key] });
  }
  menu.addEventListener('input', e => { if (e.target.dataset.level) changeLevel(e.target); });

  return {
    back, focus, time,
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
      if (message.type === 'network') { network = message; onlineStatus(); return; }
      if (message.type === 'graphics' && QUALITY.some(([id]) => id === message.quality)) quality = message.quality;
      else if (message.type === 'settings') {
        for (const key of ['master', 'music', 'effects']) if (typeof message[key] === 'number') settings[key] = message[key];
        if (typeof message.fullscreen === 'boolean') settings.fullscreen = message.fullscreen;
      } else return;
      sync();
    },
  };
}
