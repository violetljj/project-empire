import { game, sound } from '../app/game-state.js';
import { getGamePreferences, getPanKeys, getRightDragMode, resetGamePreferences, subscribeGamePreferences, updateGamePreferences } from '../app/game-preferences.js';
import { isVoiceLanguage } from '../audio/reverb-bus.js';
import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import { THEMES, applyTheme, currentTheme, isReducedMotion, setReducedMotion, type ThemeId } from './theme.js';
import './settings-menu.css';


function audioControlsMarkup(prefix: string): string {
  return `
    <label class="sp-toggle">
      <span><b>全局静音</b></span>
      <input type="checkbox" role="switch" id="${prefix}-muted" /><i aria-hidden="true"></i>
    </label>
    <label class="sp-toggle">
      <span><b>史诗配乐</b></span>
      <input type="checkbox" role="switch" id="${prefix}-music-enabled" /><i aria-hidden="true"></i>
    </label>
    <div class="sp-volume">
      <div class="sp-row">
        <label for="${prefix}-music-volume">配乐音量</label>
        <div class="sp-range"><input type="range" id="${prefix}-music-volume" min="0" max="100" step="1" /><output for="${prefix}-music-volume" aria-hidden="true"></output></div>
      </div>
      <div class="sp-row">
        <label for="${prefix}-sfx-volume">音效音量</label>
        <div class="sp-range"><input type="range" id="${prefix}-sfx-volume" min="0" max="100" step="1" /><output for="${prefix}-sfx-volume" aria-hidden="true"></output></div>
      </div>
      <div class="sp-row">
        <label for="${prefix}-voice-language">语音语言</label>
        <select id="${prefix}-voice-language">
          <option value="zh" lang="zh">中文</option><option value="en" lang="en">English</option>
          <option value="ja" lang="ja">日本語</option><option value="off">关闭</option>
        </select>
      </div>
      <div class="sp-row">
        <label for="${prefix}-voice-volume">语音音量</label>
        <div class="sp-range"><input type="range" id="${prefix}-voice-volume" min="0" max="100" step="1" /><output for="${prefix}-voice-volume" aria-hidden="true"></output></div>
      </div>
    </div>`;
}


const choices = {
  graphicsQuality: [['low', '低（核显流畅）'], ['medium', '中（均衡省电）'], ['high', '高（推荐画质）'], ['ultra', '极致（高分渲染）']],
  healthBars: [['smart', '智能受伤显示'], ['always', '始终显示'], ['selected', '仅选中显示']],
  rightDragMode: [['pan', '拖动视角，Shift 展阵'], ['formation', '优先展阵，空选拖视角']],
  panKeys: [['arrows', '方向键'], ['wasd', '方向键与 WASD']],
  autosaveMinutes: [[0, '关闭'], [3, '每 3 分钟'], [5, '每 5 分钟'], [10, '每 10 分钟']],
  uiScale: [[90, '紧凑 90%'], [100, '标准 100%'], [110, '舒适 110%']],
} as const;
const rangeKeys = ['panSpeed', 'zoomSensitivity'] as const;
const switchKeys = ['showFps', 'edgeScroll', 'preferMilitary', 'tacticalCallouts', 'revealAllSystems'] as const;
const tabs = [['graphics', '画质'], ['controls', '操控'], ['gameplay', '玩法'], ['audio', '音频']] as const;

function selectRow(key: keyof typeof choices, label: string): string {
  return `<div class="sp-row"><label for="sp-${key}">${label}</label><select id="sp-${key}">
    ${choices[key].map(([v, name]) => `<option value="${v}">${name}</option>`).join('')}</select></div>`;
}

function rangeRow(key: typeof rangeKeys[number], label: string): string {
  return `<div class="sp-row"><label for="sp-${key}">${label}</label><div class="sp-range">
    <input type="range" id="sp-${key}" min="50" max="200" step="1"><output for="sp-${key}"></output></div></div>`;
}

function syncRangeTrack(input: HTMLInputElement): void {
  const min = Number(input.min);
  const max = Number(input.max || 100);
  const pct = (input.valueAsNumber - min) / (max - min) * 100;
  input.style.setProperty('--val', `${pct}%`);
  const label = `${input.value}%`;
  input.setAttribute('aria-valuetext', label);
  input.parentElement!.querySelector('output')!.value = label;
}

function switchRow(key: typeof switchKeys[number] | 'motion', label: string): string {
  return `<label class="sp-toggle"><span><b>${label}</b></span>
    <input type="checkbox" role="switch" id="sp-${key}"><i aria-hidden="true"></i></label>`;
}

function bindGamePreferences(host: HTMLElement): void {
  const selectKeys = Object.keys(choices) as (keyof typeof choices)[];
  for (const key of selectKeys) {
    const el = host.querySelector<HTMLSelectElement>(`#sp-${key}`)!;
    el.addEventListener('change', () => {
      const option = choices[key][el.selectedIndex];
      if (option) updateGamePreferences({ [key]: option[0] });
    });
  }
  for (const key of rangeKeys) {
    const el = host.querySelector<HTMLInputElement>(`#sp-${key}`)!;
    const update = () => updateGamePreferences({ [key]: el.valueAsNumber });
    el.addEventListener('input', update);
    el.addEventListener('change', update);
  }
  for (const key of switchKeys) {
    const el = host.querySelector<HTMLInputElement>(`#sp-${key}`)!;
    el.addEventListener('change', () => updateGamePreferences({ [key]: el.checked }));
  }
  const sync = () => {
    const prefs = getGamePreferences();
    for (const key of selectKeys) {
      const value = key === 'rightDragMode' ? getRightDragMode() : key === 'panKeys' ? getPanKeys() : prefs[key];
      host.querySelector<HTMLSelectElement>(`#sp-${key}`)!.value = String(value);
    }
    for (const key of rangeKeys) {
      const el = host.querySelector<HTMLInputElement>(`#sp-${key}`)!;
      el.value = String(prefs[key]);
      syncRangeTrack(el);
    }
    for (const key of switchKeys) host.querySelector<HTMLInputElement>(`#sp-${key}`)!.checked = prefs[key];
    document.documentElement.style.setProperty('--game-ui-scale', String(prefs.uiScale / 100));
    const diagnostics = document.getElementById('map-diagnostics');
    if (diagnostics) diagnostics.hidden = !prefs.showFps;
  };
  sync();
  subscribeGamePreferences(sync);
}

/** Arrow keys move between tabs, while Tab goes straight to the selected page. */
function bindTabs(host: HTMLElement): void {
  const buttons = [...host.querySelectorAll<HTMLButtonElement>('[role="tab"]')];
  const pages = host.querySelector<HTMLElement>('.sp-pages')!;
  let selected = -1;
  function select(index: number) {
    if (index !== selected) pages.scrollTop = 0;
    selected = index;
    for (const [i, btn] of buttons.entries()) {
      btn.setAttribute('aria-selected', String(i === index));
      btn.tabIndex = i === index ? 0 : -1;
      host.querySelector<HTMLElement>('#' + btn.getAttribute('aria-controls'))!.hidden = i !== index;
    }
  }
  buttons.forEach((btn, index) => {
    btn.addEventListener('click', () => select(index));
    btn.addEventListener('keydown', ev => {
      let next: number;
      switch (ev.key) {
        case 'ArrowLeft': next = (index + buttons.length - 1) % buttons.length; break;
        case 'ArrowRight': next = (index + 1) % buttons.length; break;
        case 'Home': next = 0; break;
        case 'End': next = buttons.length - 1; break;
        default: return;
      }
      ev.preventDefault();
      select(next);
      buttons[next]?.focus();
    });
  });
  select(0);
}

interface MenuHooks {
  onHome(): void;
  onSave?(): void;
  onNewMatch?(): void;
  /** Single-player matches pause while the in-game menu is open; returns true when it paused. */
  onMenuOpen?(): boolean;
  onMenuClose?(): void;
}

/** A single settings dialog + quick audio mixer popover shared by the home screen and top bar. */
export function mountSettingsMenu(hooks: MenuHooks): { show(): void; hide(): void } {
  const { onHome, onSave } = hooks;
  const controls = document.querySelector<HTMLElement>('#top-bar .session-controls')!;
  const lobbyBtn = document.getElementById('btn-lobby')!;
  const muteButton = controls.querySelector<HTMLButtonElement>('#btn-mute');

  const syncMuteButton = () => {
    if (!muteButton) return;
    const muted = sound.isMuted();
    muteButton.innerHTML = hudIcon(muted ? 'soundOff' : 'soundOn');
    muteButton.classList.toggle('muted', muted);
    muteButton.setAttribute('aria-label', muted ? '声音调节（当前已静音）' : '声音与语音调节');
  };
  syncMuteButton();

  const button = document.createElement('button');
  button.id = 'btn-settings';
  button.className = 'bar-button icon-btn';
  button.dataset.tipTitle = '游戏菜单与设置';
  button.dataset.tipKey = 'F10';
  button.dataset.tip = '画质、音效、操控与存档管理';
  button.setAttribute('aria-label', '游戏菜单与设置');
  button.setAttribute('aria-controls', 'settings-dialog');
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-expanded', 'false');
  button.innerHTML = hudIcon('gearBar');
  controls.insertBefore(button, lobbyBtn);

  // Quick audio mixer popover anchored right under the speaker icon (non-blocking during gameplay).
  const audioPopover = document.createElement('aside');
  audioPopover.id = 'audio-popover';
  audioPopover.hidden = true;
  audioPopover.setAttribute('aria-label', '声音与语音调音台');
  audioPopover.innerHTML = `
    <div class="sp-head"><strong>声音与语音</strong>
      <button type="button" class="campaign-close audio-close" aria-label="关闭调音台">${hudIcon('close')}</button></div>
    <div class="audio-body">${audioControlsMarkup('ap')}</div>
    <p class="audio-hint">右键喇叭图标可一键静音 · 完整设置按 <kbd>F10</kbd></p>`;
  controls.appendChild(audioPopover);

  const dialog = campaignDialog('settings-dialog', 'settings-title', () => dialog.close());
  const popover = document.createElement('section');
  popover.id = 'settings-popover';
  popover.className = 'campaign-book';
  popover.innerHTML = `
    <header class="sp-head campaign-header">
      <div class="campaign-heading"><span class="campaign-header-mark" aria-hidden="true">${hudIcon('gearBar')}</span>
        <h2 id="settings-title">游戏设置</h2>
        <span class="sp-paused" aria-live="polite">${hudIcon('pause')}已暂停</span>
      </div>
      <button type="button" class="campaign-close" aria-label="关闭菜单" data-tip-title="关闭菜单" data-tip-key="Esc / F10">${hudIcon('close')}</button></header>
    <nav class="sp-game-actions" aria-label="对局操作">
      <button type="button" data-resume class="sp-primary">${hudIcon('speed')}<span>返回战场</span><kbd>Esc</kbd></button>
      <div class="sp-match-tools">
        <button type="button" data-save-match>${hudIcon('policy')}<span>保存进度</span><kbd>Ctrl S</kbd></button>
        <button type="button" data-load-match title="Ctrl L 打开档案，F8 快速读档">${hudIcon('archives')}<span>读取进度</span><kbd>Ctrl L</kbd></button>
        <button type="button" data-new-match>${hudIcon('lobbyBar')}<span>新对局</span></button>
        <button type="button" data-hotkeys>${hudIcon('helpBar')}<span>快捷键</span><kbd>F1</kbd></button>
      </div>
      <button type="button" data-home class="sp-leave">${hudIcon('home')}<span>退出到主页</span></button>
    </nav>
    <div class="sp-tabs" role="tablist" aria-label="设置分类">
      ${tabs.map(([id, name]) => `<button type="button" role="tab" id="sp-tab-${id}" aria-controls="sp-page-${id}">${name}</button>`).join('')}
    </div>
    <div class="sp-pages">
      <section role="tabpanel" id="sp-page-graphics" aria-labelledby="sp-tab-graphics">
        ${selectRow('graphicsQuality', '渲染画质')}
        <div class="sp-colors"><h3 id="sp-colors-label">画面色调</h3>
          <div class="sp-themes" role="group" aria-labelledby="sp-colors-label">
            ${THEMES.map(t => `<button type="button" class="sp-theme" data-theme-id="${t.id}">
              <span class="sp-swatch" style="--sw-a:${t.swatch[0]};--sw-b:${t.swatch[1]};--sw-c:${t.swatch[2]}"><i></i><i></i></span>
              <b>${t.id === 'obsidian' ? '玄黑鎏金' : '青黛鎏金'}</b>
              <span class="sp-check" aria-hidden="true">${hudIcon('check')}</span></button>`).join('')}
          </div></div>
        ${selectRow('healthBars', '血条显示')}
        ${switchRow('motion', '减弱动效')}${switchRow('showFps', '显示性能诊断')}
      </section>
      <section role="tabpanel" id="sp-page-controls" aria-labelledby="sp-tab-controls" hidden>
        ${selectRow('rightDragMode', '右键拖动')}
        ${selectRow('panKeys', '键盘平移')}
        ${rangeRow('panSpeed', '镜头平移速度')}${rangeRow('zoomSensitivity', '滚轮缩放灵敏度')}
        ${switchRow('edgeScroll', '屏幕边缘滚屏')}${switchRow('preferMilitary', '拖框优先选中军团')}
      </section>
      <section role="tabpanel" id="sp-page-gameplay" aria-labelledby="sp-tab-gameplay" hidden>
        ${switchRow('tacticalCallouts', '显示战术浮字')}${switchRow('revealAllSystems', '开局即显示全部系统')}${selectRow('autosaveMinutes', '自动存档频率')}
        ${selectRow('uiScale', '界面缩放')}
      </section>
      <section role="tabpanel" id="sp-page-audio" aria-labelledby="sp-tab-audio" hidden>${audioControlsMarkup('sp')}</section>
    </div>
    <footer class="sp-actions">
      <button type="button" data-reset>恢复默认设置</button>
      <button type="button" data-hotkeys class="sp-home-only">快捷键 <kbd>F1</kbd></button>
    </footer>`;
  dialog.appendChild(popover);
  bindTabs(popover);
  bindGamePreferences(popover);
  const home = popover.querySelector<HTMLButtonElement>('[data-home]')!;
  const save = popover.querySelector<HTMLButtonElement>('[data-save-match]')!;
  const load = popover.querySelector<HTMLButtonElement>('[data-load-match]')!;
  const newMatch = popover.querySelector<HTMLButtonElement>('[data-new-match]')!;
  const title = popover.querySelector<HTMLElement>('#settings-title')!;
  save.addEventListener('click', () => { dialog.close(); onSave?.(); });
  load.addEventListener('click', () => { dialog.close(); window.dispatchEvent(new Event('empire:open-archive')); });
  newMatch.addEventListener('click', () => { dialog.close(); hooks.onNewMatch?.(); });
  popover.querySelector('[data-resume]')!.addEventListener('click', () => dialog.close());
  const openHotkeys = () => {
    dialog.close();
    document.getElementById('btn-hotkey-help')?.click();
  };
  for (const btn of popover.querySelectorAll('[data-hotkeys]')) btn.addEventListener('click', openHotkeys);
  dialog.addEventListener('keydown', event => {
    if (event.code !== 'F1') return;
    event.preventDefault();
    event.stopPropagation();
    if (!event.repeat) openHotkeys();
  });

  const themeButtons = Array.from(popover.querySelectorAll<HTMLButtonElement>('.sp-theme'));
  const motion = popover.querySelector<HTMLInputElement>('#sp-motion')!;
  const bindAudioGroup = (host: HTMLElement, prefix: string, onSyncAll: () => void) => {
    const muted = host.querySelector<HTMLInputElement>(`#${prefix}-muted`)!;
    const enabled = host.querySelector<HTMLInputElement>(`#${prefix}-music-enabled`)!;
    const language = host.querySelector<HTMLSelectElement>(`#${prefix}-voice-language`)!;
    const musicVolume = host.querySelector<HTMLInputElement>(`#${prefix}-music-volume`)!;
    const sfxVolume = host.querySelector<HTMLInputElement>(`#${prefix}-sfx-volume`)!;
    const voiceVolume = host.querySelector<HTMLInputElement>(`#${prefix}-voice-volume`)!;
    const sync = () => {
      const isMuted = sound.isMuted();
      const prefs = sound.getVolumes();
      muted.checked = isMuted;
      enabled.checked = prefs.musicEnabled;
      language.value = sound.getVoiceLanguage();
      musicVolume.disabled = isMuted || !prefs.musicEnabled;
      sfxVolume.disabled = isMuted;
      voiceVolume.disabled = isMuted || language.value === 'off';
      for (const [input, value] of [[musicVolume, prefs.music], [sfxVolume, prefs.sfx], [voiceVolume, sound.getVoiceVolume()]] as const) {
        input.value = String(Math.round(100 * value));
        syncRangeTrack(input);
      }
    };
    muted.addEventListener('change', () => {
      if (sound.isMuted() !== muted.checked) sound.toggleMute();
      onSyncAll();
    });
    enabled.addEventListener('change', () => { sound.setMusicEnabled(enabled.checked); onSyncAll(); });
    language.addEventListener('change', () => {
      if (isVoiceLanguage(language.value)) sound.setVoiceLanguage(language.value);
      onSyncAll();
    });
    for (const [input, setVolume] of [
      [musicVolume, (v: number) => sound.setMusicVolume(v)],
      [sfxVolume, (v: number) => sound.setSfxVolume(v)],
      [voiceVolume, (v: number) => sound.setVoiceVolume(v)],
    ] as const) {
      const update = () => {
        setVolume(input.valueAsNumber / 100);
        onSyncAll();
      };
      input.addEventListener('input', update);
      input.addEventListener('change', update);
    }
    return sync;
  };

  let syncAudioPopover = () => {};
  let syncSettingsAudio = () => {};
  const syncAllAudio = () => { syncMuteButton(); syncAudioPopover(); syncSettingsAudio(); };
  syncAudioPopover = bindAudioGroup(audioPopover, 'ap', syncAllAudio);
  syncSettingsAudio = bindAudioGroup(popover, 'sp', syncAllAudio);
  syncAllAudio();

  const syncState = () => {
    const active = currentTheme();
    for (const btn of themeButtons) btn.setAttribute('aria-pressed', String(btn.dataset.themeId === active));
    motion.checked = isReducedMotion();
    syncAllAudio();
  };

  const closeAudioPopover = () => {
    if (audioPopover.hidden) return;
    audioPopover.hidden = true;
    muteButton?.setAttribute('aria-expanded', 'false');
    muteButton?.classList.remove('active');
  };
  const openAudioPopover = () => {
    if (dialog.open) dialog.close();
    syncAllAudio();
    audioPopover.hidden = false;
    muteButton?.setAttribute('aria-expanded', 'true');
    muteButton?.classList.add('active');
  };
  if (muteButton) {
    muteButton.addEventListener('click', (event) => {
      event.stopPropagation();
      if (audioPopover.hidden) openAudioPopover();
      else closeAudioPopover();
    });
    muteButton.addEventListener('contextmenu', (event) => {
      event.preventDefault();
      sound.toggleMute();
      syncAllAudio();
    });
  }
  audioPopover.querySelector('.audio-close')!.addEventListener('click', closeAudioPopover);
  document.addEventListener('pointerdown', (event) => {
    if (audioPopover.hidden) return;
    const target = event.target as Node | null;
    if (target && (audioPopover.contains(target) || muteButton?.contains(target))) return;
    closeAudioPopover();
  });
  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !audioPopover.hidden) {
      event.preventDefault();
      closeAudioPopover();
    }
  });

  function open(inGame: boolean): void {
    closeAudioPopover();
    if (dialog.open) return;
    dialog.dataset.location = inGame ? 'game' : 'home';
    title.textContent = inGame ? '游戏菜单' : '游戏设置';
    save.disabled = !inGame || !onSave || game.multiplayer || game.readOnly;
    load.disabled = game.multiplayer;
    newMatch.disabled = !inGame || game.multiplayer;
    home.disabled = !inGame;
    syncState();
    popover.toggleAttribute('data-paused', inGame && hooks.onMenuOpen?.() === true);
    dialog.showModal();
    button.setAttribute('aria-expanded', 'true');
    button.classList.add('active');
    popover.querySelector<HTMLButtonElement>('[role="tab"][aria-selected="true"]')?.focus({ preventScroll: true });
  }

  dialog.addEventListener('close', () => {
    button.setAttribute('aria-expanded', 'false');
    button.classList.remove('active');
    if (dialog.dataset.location === 'game') hooks.onMenuClose?.();
  });
  const hide = () => { closeAudioPopover(); dialog.close(); };
  button.addEventListener('click', () => open(true));
  popover.querySelector('.campaign-close')!.addEventListener('click', hide);
  home.addEventListener('click', () => { hide(); onHome(); });
  for (const btn of themeButtons) {
    btn.addEventListener('click', () => {
      applyTheme(btn.dataset.themeId as ThemeId);
      syncState();
    });
  }
  popover.querySelector('[data-reset]')!.addEventListener('click', () => {
    resetGamePreferences();
    applyTheme('indigo');
    setReducedMotion(false);
    if (sound.isMuted()) sound.toggleMute();
    sound.setMusicEnabled(true);
    sound.setMusicVolume(.45);
    sound.setSfxVolume(.75);
    sound.setVoiceVolume(.62);
    sound.setVoiceLanguage('zh');
    syncState();
  });
  motion.addEventListener('change', () => setReducedMotion(motion.checked));
  window.addEventListener('keydown', (event) => {
    if (event.code === 'F10' && (dialog.open || !document.querySelector('dialog[open]'))) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (!event.repeat) {
        if (dialog.open) hide();
        else open(button.getClientRects().length > 0 && getComputedStyle(button).visibility !== 'hidden');
      }
    }
  }, true);
  return { show: () => open(false), hide };
}
