import { hudIcon } from './svg-icons.js';
import { THEMES, applyTheme, currentTheme, isReducedMotion, setReducedMotion, type ThemeId } from './theme.js';
import './settings-menu.css';

/** Top-bar style menu: live theme switch + reduced-motion toggle (F10). */
export function mountSettingsMenu(): void {
  const controls = document.querySelector<HTMLElement>('#top-bar .session-controls');
  const lobbyBtn = document.getElementById('btn-lobby');
  if (!controls || !lobbyBtn) return;

  const button = document.createElement('button');
  button.id = 'btn-settings';
  button.className = 'bar-button icon-btn';
  button.title = '界面风格（F10）';
  button.setAttribute('aria-label', '界面风格');
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-expanded', 'false');
  button.innerHTML = hudIcon('palette');
  controls.insertBefore(button, lobbyBtn);

  const popover = document.createElement('div');
  popover.id = 'settings-popover';
  popover.setAttribute('role', 'dialog');
  popover.setAttribute('aria-label', '界面风格');
  popover.hidden = true;
  popover.innerHTML = `
    <div class="sp-head"><strong>界面风格</strong><kbd>F10</kbd></div>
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
    </label>`;
  controls.appendChild(popover);

  const themeButtons = Array.from(popover.querySelectorAll<HTMLButtonElement>('.sp-theme'));
  const motion = popover.querySelector<HTMLInputElement>('#sp-motion')!;
  const syncState = () => {
    const active = currentTheme();
    for (const btn of themeButtons) btn.setAttribute('aria-checked', String(btn.dataset.themeId === active));
    motion.checked = isReducedMotion();
  };

  const setOpen = (open: boolean) => {
    if (open) {
      syncState();
      const host = controls.getBoundingClientRect();
      const anchor = button.getBoundingClientRect();
      popover.style.setProperty('--arrow-right', `${host.right - anchor.right + anchor.width / 2 - 6}px`);
    }
    popover.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
    button.classList.toggle('active', open);
    if (open) popover.querySelector<HTMLButtonElement>('.sp-theme[aria-checked="true"]')?.focus({ preventScroll: true });
  };

  button.addEventListener('click', () => setOpen(popover.hidden));
  for (const btn of themeButtons) {
    btn.addEventListener('click', () => {
      applyTheme(btn.dataset.themeId as ThemeId);
      syncState();
    });
  }
  motion.addEventListener('change', () => setReducedMotion(motion.checked));

  document.addEventListener('pointerdown', (event) => {
    if (popover.hidden) return;
    const target = event.target as Node;
    if (!popover.contains(target) && !button.contains(target)) setOpen(false);
  }, true);
  window.addEventListener('keydown', (event) => {
    if (event.code === 'F10') {
      event.preventDefault();
      setOpen(popover.hidden);
    } else if (event.key === 'Escape' && !popover.hidden) {
      event.stopImmediatePropagation();
      setOpen(false);
      button.focus({ preventScroll: true });
    }
  }, true);
}
