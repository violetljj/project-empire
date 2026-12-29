import { panelGlyph } from './panel-glyphs.js';

const tabMarks = { display:'display', sound:'soundOn', camera:'compass', keys:'keys' };
const channelMarks = { master:'mixer', music:'music', effects:'effects', sfx:'swords', voice:'voice', ambience:'forestCover', ui:'ui' };
const settingMarks = { quality:'display', fullscreen:'fullscreen', frameLimit:'speed', powerSaver:'laurel',
  hudScale:'scale', cameraSpeed:'compass', edgePan:'ui', highContrast:'contrast', briefAlerts:'bell', reducedEffects:'vision' };
const setting = (key,label) => `<span class="ink-setting">${panelGlyph(settingMarks[key])}${label}</span>`;

// Tab-local edits. The native client confirms the complete table on every accepted
// change. Repainting the entire menu on that acknowledgement would drop a held slider.
export const ACTIONS = {
  focus_selection: ['定位所选', 'Space'], focus_town: ['回城', 'KeyH'],
  return_camera: ['返回上个镜头', 'Backspace'], jump_to_attack: ['遇袭地点', 'F3'],
  zoom_in: ['放大', 'PageUp'], zoom_out: ['缩小', 'PageDown'],
  stop: ['停止', 'KeyS'], patrol: ['巡逻', 'KeyJ'], pause: ['暂停', 'KeyP'],
};
const FREE = ['KeyI', 'KeyK', 'KeyL', 'KeyM', 'KeyN', 'KeyO', 'KeyY', 'F2', 'F7', 'Home', 'End',
  'Semicolon', 'Quote', 'Minus', 'Equal'];
const KEYS = Object.fromEntries(Object.entries(ACTIONS).map(([id, [, key]]) => [id, key]));
export function keyName(code) {
  return ({ Space: '空格', Backspace: '退格', PageDown: 'PgDn', PageUp: 'PgUp', Semicolon: ';',
    Quote: '’', Minus: '−', Equal: '=' })[code] ?? code?.replace(/^Key/, '') ?? '';
}
export function bindingError(table, action, code) {
  const conflict = Object.keys(ACTIONS).find(other => other !== action &&
    (table[other] === code || KEYS[other] === code));
  if (conflict) return `${keyName(code)} 已分给「${ACTIONS[conflict][0]}」`;
  if (code !== KEYS[action] && !FREE.includes(code)) return '该键已保留，请选下方空闲键。';
  return '';
}

const TABS = { display: '画面', sound: '声音', camera: '操作', keys: '按键' };
const DEFAULTS = {
  display: { fullscreen: false, hudScale: 100, frameLimit: 0, powerSaver: false },
  sound: { master: 1, music: 1, effects: 1, sfx: 1, voice: 1, ambience: 1, ui: 1 },
  camera: { cameraSpeed: 100, edgePan: true, highContrast: false, reducedEffects: false, briefAlerts: false },
  keys: { shortcuts: KEYS },
};
const QUALITY = {
  high: ['高', '精细薄雾、环境遮蔽与双级阴影。'],
  medium: ['中', '保留双级阴影，降低薄雾与环境遮蔽精度。'],
  low: ['低', '保留单级阴影，关闭薄雾与环境遮蔽。'],
};
const LEVELS = { master: '总音量', music: '音乐', effects: '非音乐', sfx: '战场', voice: '语音', ambience: '环境', ui: '界面' };
const toggle = (key, label) => `<button type="button" class="menu-row menu-switch" data-toggle="${key}" role="switch">
  ${setting(key,label)}<span class="switch-state" aria-hidden="true"></span><i class="field-switch" aria-hidden="true"></i></button>`;
function segments(key, label, choices) {
  return `<div class="menu-quality">${setting(key,label)}
    <div class="menu-segments" role="group" aria-label="${label}" style="--choices:${choices.length}">${choices.map(([id, name]) =>
      `<button type="button" class="menu-segment" data-pick="${key}" data-choice="${id}">${name}</button>`).join('')}</div></div>`;
}
const range = (key, label, min, max, mute = '', preview = '') => `<div class="menu-level${mute ? ' mixer' : ' percent'}">
  <label for="level-${key}" data-ink="${mute ? label : ''}" aria-label="${label}">${mute ? panelGlyph(channelMarks[key]) : setting(key,label)}</label>${mute}
  <input id="level-${key}" type="range" min="${min}" max="${max}" step="5" aria-label="${label}" data-level="${key}">
  <output for="level-${key}"></output>${preview}</div>`;

export function createPreferences(body, { send, icon, menuRow, page }) {
  const current = { ...Object.assign({}, ...Object.values(DEFAULTS)), quality: 'high' };
  const beforeMute = {};
  let tab, rebinding, preview, stopTimer;
  function rows() {
    if (tab === 'display') return [
      segments('quality', '画质', Object.entries(QUALITY).map(([id, [name]]) => [id, name])),
      '<p class="menu-note" id="quality-note"></p>', toggle('fullscreen', '全屏'),
      range('hudScale', '界面大小', 80, 140),
      segments('frameLimit', '帧率上限', [0, 30, 60, 90, 120].map(n => [n, n || '不限'])),
      toggle('powerSaver', '大厅与后台节能'),
      '<p class="menu-note">大厅 30 帧 · 后台 15 帧 · 战局照常推进。</p>',
    ].join('');
    if (tab === 'camera') return [
      range('cameraSpeed', '镜头速度', 50, 200), toggle('edgePan', '鼠标靠边移动镜头'),
      toggle('highContrast', '高对比度'), toggle('briefAlerts', '减少重复战报'),
      toggle('reducedEffects', '低刺激模式'),
      '<p class="menu-note">减少闪光、粒子与警报音量；保留遇袭提示。</p>',
    ].join('');
    if (tab === 'sound') return Object.entries(LEVELS).map(([key, name]) => range(key, name, 0, 100,
      `<button type="button" class="menu-mute" data-mute="${key}" aria-label="${name}静音">${icon('soundOn')}${icon('soundOff')}</button>`,
      ['master','effects'].includes(key) ? '' :
        `<button type="button" data-preview="${key}" aria-label="试听${name}" data-ink="试听${name}">${panelGlyph('play')}${panelGlyph('stop')}</button>`)).join('') +
        '<p class="menu-note" id="mix-note" role="status"></p>';
    return `<div class="hotkey-list">${Object.entries(ACTIONS).map(([key,[text]]) =>
      `<button type="button" data-key="${key}"><span>${text}</span><kbd></kbd></button>`).join('')}</div>
      <p class="menu-note" id="key-note" role="status"></p><div id="spare-keys"></div>`;
  }
  function open(name = 'display') {
    dismiss();
    tab = name;
    const tabs = Object.entries(TABS).map(([id,title]) =>
      `<button type="button" class="menu-segment" data-menu="tab-${id}" aria-label="${title}" data-ink="${id === tab ? '' : title}" aria-pressed="${id === tab}">${panelGlyph(tabMarks[id])}<span>${title}</span></button>`).join('');
    page('settings', '设置', `<nav class="prefs-tabs" aria-label="设置分类">${tabs}</nav>
      <div class="prefs-controls">${rows()}</div><footer class="prefs-foot">${menuRow('back','返回','Esc')}
      <button type="button" data-menu="diagnostics" aria-label="本局诊断" data-ink="本局诊断">${panelGlyph('effects')}</button>
      <button type="button" data-reset>恢复本页默认</button></footer>`, 'tab-' + tab);
    sync();
  }
  function readout(input) {
    const key = input.dataset.level, value = Number(input.value);
    if (key in LEVELS) {
      const mute = input.previousElementSibling;
      if (value > 0) beforeMute[key] = value;
      mute.setAttribute('aria-pressed', String(!value));
      mute.dataset.ink = (value ? '静音 · ' : '恢复 · ') + LEVELS[key];
    }
    input.style.setProperty('--fill', `${(value - input.min) * 100 / (input.max - input.min)}%`);
    input.setAttribute('aria-valuetext', value + '%');
    input.nextElementSibling.textContent = value + '%';
  }
  function sync() {
    if (!tab) return;
    for (const el of body.querySelectorAll('[data-pick]'))
      el.setAttribute('aria-pressed', String(current[el.dataset.pick] === (el.dataset.pick === 'quality' ? el.dataset.choice : Number(el.dataset.choice))));
    for (const el of body.querySelectorAll('[data-toggle]')) {
      const on = current[el.dataset.toggle];
      el.setAttribute('aria-checked', String(on));
      el.querySelector('.switch-state').textContent = on ? '开' : '关';
    }
    for (const input of body.querySelectorAll('[data-level]')) {
      if (input.matches(':active')) continue;
      const key = input.dataset.level;
      input.value = Math.round(current[key] * (key in LEVELS ? 100 : 1));
      readout(input);
    }
    if (tab === 'display') body.querySelector('#quality-note').textContent = QUALITY[current.quality][1];
    if (tab === 'sound') {
      for (const button of body.querySelectorAll('[data-preview]')) {
        button.setAttribute('aria-pressed', String(preview === button.dataset.preview));
        button.dataset.ink = (preview === button.dataset.preview ? '停止试听' : '试听') + LEVELS[button.dataset.preview];
        button.setAttribute('aria-label', button.dataset.ink);
      }
      const locked = preview && (!current.master || !current[preview] || (!current.effects && preview !== 'music'));
      body.querySelector('#mix-note').textContent = preview ?
        (locked ? '该声道或其上级音量为零。' : `试听${LEVELS[preview]} · 3 秒，紧急警报仍可听见。`)
        : '非音乐总控：战场、语音、环境、界面。';
    }
    if (tab === 'keys') {
      for (const button of body.querySelectorAll('[data-key]')) {
        const key = button.dataset.key;
        button.querySelector('kbd').textContent = key === rebinding ? '…' : keyName(current.shortcuts[key]);
        button.setAttribute('aria-pressed', String(key === rebinding));
      }
      body.querySelector('#key-note').textContent = rebinding
        ? `${ACTIONS[rebinding][0]} · 按新键，或选一个空闲键。Esc 取消。`
        : '选中操作后按新键。保留其他操作的原键。';
      body.querySelector('#spare-keys').innerHTML = !rebinding ? '' :
        [KEYS[rebinding], ...FREE].filter(k => !bindingError(current.shortcuts, rebinding, k)).map(k =>
          `<button type="button" data-spare="${k}">${keyName(k)}</button>`).join('');
    }
  }
  function change(fields) {
    Object.assign(current, fields);
    send({ type: 'settings', ...fields });
    sync();
  }
  function graphics(quality) {
    current.quality = quality;
    send({ type: 'graphics', quality });
    sync();
  }
  function sample(key) {
    clearTimeout(stopTimer);
    if (key === preview) key = null;
    preview = key;
    send({ type: 'cue', name: 'ui.preview.' + (key || 'end') });
    if (key) stopTimer = setTimeout(() => { preview = null; sync(); }, 3000);
    sync();
  }
  function dismiss() {
    if (preview) sample(null);
    tab = rebinding = null;
  }
  function assign(code) {
    if (!rebinding) return;
    const error = code && bindingError(current.shortcuts, rebinding, code);
    if (error) { body.querySelector('#key-note').textContent = error; return; }
    const action = rebinding;
    rebinding = null;
    if (code) change({ shortcuts: { ...current.shortcuts, [action]: code } });
    else sync();
    body.querySelector(`[data-key="${action}"]`)?.focus();
  }
  // Capture before the modal's ordinary Escape, Tab, help or save shortcuts.
  window.addEventListener('keydown', e => {
    if (!rebinding || body.closest('[hidden]')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    if (e.isComposing || e.repeat) return;
    if (e.key === 'Escape') assign(null);
    else if (e.ctrlKey || e.altKey || e.shiftKey || e.metaKey) body.querySelector('#key-note').textContent = '请输入单个按键。';
    else assign(e.code || 'Unknown');
  }, true);
  body.addEventListener('input', e => {
    if (e.target.dataset.level) readout(e.target);
  });
  // Commit on release or a keyboard step, not every pixel of a drag:
  // writing settings on input could also move a HUD scale handle mid-drag.
  body.addEventListener('change', e => {
    const key = e.target.dataset.level;
    if (!key) return;
    change({ [key]: Number(e.target.value) / (key in LEVELS ? 100 : 1) });
  });
  body.addEventListener('click', e => {
    const button = e.target.closest('button');
    if (!button || !tab) return;
    const d = button.dataset;
    if (d.menu?.startsWith('tab-')) open(d.menu.slice(4));
    else if (d.toggle) change({ [d.toggle]: !current[d.toggle] });
    else if (d.pick === 'quality') graphics(d.choice);
    else if (d.pick) change({ [d.pick]: Number(d.choice) });
    else if (d.mute) change({ [d.mute]: current[d.mute] ? 0 : (beforeMute[d.mute] ?? 100) / 100 });
    else if (d.preview) sample(d.preview);
    else if (d.key) { rebinding = d.key === rebinding ? null : d.key; sync(); }
    else if (d.spare) assign(d.spare);
    else if (d.reset != null) {
      rebinding = null;
      if (tab === 'display') graphics('high');
      change(DEFAULTS[tab]);
    }
  });
  return {
    open, dismiss,
    label: action => keyName(current.shortcuts[action]),
    receive(message) {
      if (message.type === 'graphics' && Object.hasOwn(QUALITY, message.quality)) current.quality = message.quality;
      else if (message.type === 'settings') {
        if (message.shortcuts) current.shortcuts = { ...KEYS, ...message.shortcuts };
        for (const key of Object.keys(current)) {
          if (key === 'shortcuts') continue;
          if (key !== 'quality' && typeof message[key] === typeof current[key] && message[key] != null) current[key] = message[key];
        }
      } else return;
      sync();
    },
  };
}
