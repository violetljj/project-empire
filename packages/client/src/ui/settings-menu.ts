import { game, sound } from '../app/game-state.js';
import { isVoiceLanguage } from '../audio/reverb-bus.js';
import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';
import { THEMES, applyTheme, currentTheme, isReducedMotion, setReducedMotion, type ThemeId } from './theme.js';
import './settings-menu.css';

/** A single settings dialog shared by the home screen and the in-game toolbar. */
export function mountSettingsMenu(onHome: () => void, onSave?: () => void): { show(): void; hide(): void } {
  const controls = document.querySelector<HTMLElement>('#top-bar .session-controls')!;
  const lobbyBtn = document.getElementById('btn-lobby')!;

  const muteButton = controls.querySelector<HTMLButtonElement>('#btn-mute');
  if (muteButton) {
    const muted = sound.isMuted();
    muteButton.innerHTML = hudIcon(muted ? 'soundOff' : 'soundOn');
    muteButton.setAttribute('aria-pressed', String(muted));
    muteButton.setAttribute('aria-label', muted ? '开启音效' : '静音');
  }

  const button = document.createElement('button');
  button.id = 'btn-settings';
  button.className = 'bar-button icon-btn';
  button.title = '界面与音频设置（F10）';
  button.setAttribute('aria-label', '界面与音频设置');
  button.setAttribute('aria-controls', 'settings-dialog');
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-expanded', 'false');
  button.innerHTML = hudIcon('palette');
  controls.insertBefore(button, lobbyBtn);

  const dialog = campaignDialog('settings-dialog', 'settings-title', () => dialog.close());
  const popover = document.createElement('section');
  popover.id = 'settings-popover';
  popover.innerHTML = `
    <div class="sp-head"><strong id="settings-title">音画与主题设置</strong>
      <button type="button" class="campaign-close" aria-label="关闭设置">${hudIcon('close')}</button></div>
    <div class="sp-themes" role="radiogroup" aria-label="色调">
      ${THEMES.map((t) => `
        <button type="button" class="sp-theme" role="radio" data-theme-id="${t.id}">
          <span class="sp-swatch" style="--sw-a:${t.swatch[0]};--sw-b:${t.swatch[1]};--sw-c:${t.swatch[2]}"><i></i><i></i><i></i></span>
          <span class="sp-theme-text"><b>${t.name}</b><small>${t.motto}</small></span>
          <span class="sp-check" aria-hidden="true">✓</span>
        </button>`).join('')}
    </div>
    <label class="sp-toggle">
      <span><b>减弱动效</b><small>关闭界面过渡、闪烁与扫光</small></span>
      <input type="checkbox" role="switch" id="sp-motion" /><i aria-hidden="true"></i>
    </label>
    <fieldset class="sp-audio">
      <legend>音频</legend>
      <label class="sp-toggle">
        <span><b>史诗配乐</b></span>
        <input type="checkbox" role="switch" id="sp-music-enabled" /><i aria-hidden="true"></i>
      </label>
      <div class="sp-volume">
        <label for="sp-music-volume">配乐音量</label>
        <input type="range" id="sp-music-volume" min="0" max="100" step="1" />
        <output for="sp-music-volume" aria-hidden="true"></output>
        <label for="sp-sfx-volume">音效音量</label>
        <input type="range" id="sp-sfx-volume" min="0" max="100" step="1" />
        <output for="sp-sfx-volume" aria-hidden="true"></output>
        <label for="sp-voice-language">语音语言</label>
        <select id="sp-voice-language">
          <option value="zh" lang="zh">中文</option><option value="en" lang="en">English</option>
          <option value="ja" lang="ja">日本語</option><option value="off">关闭</option>
        </select>
        <label for="sp-voice-volume">语音音量</label>
        <input type="range" id="sp-voice-volume" min="0" max="100" step="1" />
        <output for="sp-voice-volume" aria-hidden="true"></output>
      </div>
    </fieldset>
    <footer class="sp-actions">
      <button type="button" data-save-match hidden>保存进度</button>
      <button type="button" data-home>返回主页</button>
    </footer>`;
  dialog.appendChild(popover);
  const save = popover.querySelector<HTMLButtonElement>('[data-save-match]')!;
  save.addEventListener('click', () => { dialog.close(); onSave?.(); });

  const themeButtons = Array.from(popover.querySelectorAll<HTMLButtonElement>('.sp-theme'));
  const motion = popover.querySelector<HTMLInputElement>('#sp-motion')!;
  const enabled = popover.querySelector<HTMLInputElement>('#sp-music-enabled')!;
  const language = popover.querySelector<HTMLSelectElement>('#sp-voice-language')!;
  const musicVolume = popover.querySelector<HTMLInputElement>('#sp-music-volume')!;
  const sfxVolume = popover.querySelector<HTMLInputElement>('#sp-sfx-volume')!;
  const voiceVolume = popover.querySelector<HTMLInputElement>('#sp-voice-volume')!;
  function showVolume(input: HTMLInputElement): void {
    const percent = `${input.value}%`;
    popover.querySelector<HTMLOutputElement>(`output[for="${input.id}"]`)!.value = percent;
    input.setAttribute('aria-valuetext', percent);
  }
  const syncState = () => {
    const active = currentTheme();
    for (const btn of themeButtons) btn.setAttribute('aria-checked', String(btn.dataset.themeId === active));
    motion.checked = isReducedMotion();
    const prefs = sound.getVolumes();
    enabled.checked = prefs.musicEnabled;
    language.value = sound.getVoiceLanguage();
    voiceVolume.disabled = language.value === 'off';
    for (const [input, value] of [[musicVolume, prefs.music], [sfxVolume, prefs.sfx], [voiceVolume, sound.getVoiceVolume()]] as const) {
      input.value = String(Math.round(100 * value));
      showVolume(input);
    }
  };

  function open(inGame: boolean): void {
    if (dialog.open) return;
    dialog.dataset.location = inGame ? 'game' : 'home';
    save.hidden = !inGame || !onSave || game.multiplayer;
    if (inGame) {
      const host = controls.getBoundingClientRect();
      const anchor = button.getBoundingClientRect();
      dialog.style.setProperty('--settings-top', `${anchor.bottom + 12}px`);
      dialog.style.setProperty('--settings-right', `${Math.max(8, window.innerWidth - host.right)}px`);
    }
    popover.querySelector<HTMLElement>('.sp-actions')!.hidden = !inGame;
    syncState();
    dialog.showModal();
    button.setAttribute('aria-expanded', 'true');
    button.classList.add('active');
    popover.querySelector<HTMLButtonElement>('.sp-theme[aria-checked="true"]')?.focus({ preventScroll: true });
  }

  dialog.addEventListener('close', () => {
    button.setAttribute('aria-expanded', 'false');
    button.classList.remove('active');
  });
  const hide = () => dialog.close();
  button.addEventListener('click', () => open(true));
  popover.querySelector('.campaign-close')!.addEventListener('click', hide);
  popover.querySelector('[data-home]')!.addEventListener('click', () => { hide(); onHome(); });
  for (const btn of themeButtons) {
    btn.addEventListener('click', () => {
      applyTheme(btn.dataset.themeId as ThemeId);
      syncState();
    });
  }
  motion.addEventListener('change', () => setReducedMotion(motion.checked));
  enabled.addEventListener('change', () => sound.setMusicEnabled(enabled.checked));
  language.addEventListener('change', () => {
    if (isVoiceLanguage(language.value)) sound.setVoiceLanguage(language.value);
    voiceVolume.disabled = language.value === 'off';
  });
  for (const [input, setVolume] of [
    [musicVolume, (v: number) => sound.setMusicVolume(v)],
    [sfxVolume, (v: number) => sound.setSfxVolume(v)],
    [voiceVolume, (v: number) => sound.setVoiceVolume(v)],
  ] as const) {
    input.addEventListener('input', () => {
      setVolume(input.valueAsNumber / 100);
      showVolume(input);
    });
  }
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
