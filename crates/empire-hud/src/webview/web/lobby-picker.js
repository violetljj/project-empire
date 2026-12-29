// The pin belongs to the committed seat. Arrowing through the other
// countries previews them without touching that seat until confirmation.
import { regalia } from './lobby-regalia.js';
import { seal } from './heraldry.js';
import { CIVS, stageRealms } from './skyline.js';
import { playstyles } from './realm-start.js';
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';

export function createPicker({ esc, choose }) {
  const panel = document.getElementById('picker');
  const grid = panel.querySelector('.picker-grid');
  const title = panel.querySelector('.picker-title .seat');
  const portrait = panel.querySelector('.portrait');
  const badge = panel.querySelector('.investiture');
  const closeButton = panel.querySelector('#close-picker');
  const inspect = panel.querySelector('#inspect-civ');
  inspect.innerHTML = medal('book') + '玩法图解';
  const pace = document.createElement('dl');
  pace.className = 'pick-pace';
  portrait.append(pace);
  let setScene, seat, chosen, timer;

  const reading = (icon, label, value) => `<div tabindex="0" data-ink="${label}">
    <dt aria-label="${label}">${engraving('controls',icon)}</dt><dd>${esc(value)}</dd></div>`;

  function preview(button, opening = false) {
    clearTimeout(timer);
    if (!button || button.classList.contains('previewing') || panel.hidden) return;
    grid.querySelector('.previewing')?.classList.remove('previewing');
    button.classList.add('previewing');
    panel.classList.toggle('inspecting', button !== chosen);
    const key = button.dataset.civ || 'random';
    const [line, mark] = Object.hasOwn(CIVS, key) ? CIVS[key] : ['', ''];
    badge.innerHTML = regalia(key) + seal(key, 112);
    const name = button.querySelector('.pick-name').textContent;
    portrait.querySelector('.realm-display').textContent = name;
    inspect.setAttribute('aria-label', button.dataset.civ ? name + '玩法图解' : '探索文明玩法图解');
    inspect.dataset.ink = button.dataset.civ ? '探索' + name : '探索各文明';
    portrait.querySelector('.pick-line').textContent = playstyles[key]?.[2] ?? line;
    portrait.querySelector('.pick-mark').textContent = mark;
    const profile = playstyles[key];
    pace.innerHTML = profile
      ? reading('ageUp', '晋升条件', profile[0]) + reading('gear', '操作强度与侧重', profile[1])
      : reading('dice', '随机文明', '开局会提示本国的第一笔收益');
    if (!opening && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      portrait.getAnimations().forEach(transition => transition.cancel());
      portrait.animate([{ opacity:.28, transform:'translateY(5px)' }, { opacity:1, transform:'translateY(0)' }],
        { duration:210, easing:'ease-out' });
    }
    setScene(button.dataset.civ, opening);
  }

  function open(index, who, current, nations, random = true) {
    seat = index;
    inspect.dataset.seat = index;
    setScene ??= stageRealms(panel.querySelector('.theatre'));
    title.textContent = who;
    title.style.setProperty('--dye', `var(--team-${seat % 8})`);
    const choices = random ? [{ id: null, displayName: '随机文明' }, ...nations] : nations;
    grid.innerHTML = choices.map(c => {
      const [line] = Object.hasOwn(CIVS, c.id ?? 'random') ? CIVS[c.id ?? 'random'] : ['', ''];
      const style = playstyles[c.id];
      return `<button type="button" class="pick${c.id === current ? ' chosen' : ''}" data-civ="${esc(c.id ?? '')}"
          aria-pressed="${c.id === current}" aria-label="${esc(c.displayName + '，' + (style ? style[2] + '，晋升靠' + style[0] + '，操作' + style[1] : line))}">
        <span class="crest">${seal(c.id ?? 'random', 76)}</span>
        <span class="pick-name">${esc(c.displayName)}</span>
        <svg class="pin" viewBox="0 0 20 20" aria-hidden="true">
          <path fill="currentColor" d="M10 0 20 10 10 20 0 10Z"/>
          <path fill="none" stroke="var(--night)" stroke-width="2" d="m5 10 3 3 6-6"/>
        </svg>
      </button>`;
    }).join('');
    for (const el of panel.parentElement.children) if (el !== panel) el.inert = true;
    panel.hidden = false;
    chosen = grid.querySelector('.chosen') ?? grid.firstElementChild;
    preview(chosen, true);
    chosen.focus({ preventScroll: true });
  }

  function close() {
    if (panel.hidden) return;
    clearTimeout(timer);
    panel.hidden = true;
    for (const el of panel.parentElement.children) el.inert = false;
    const attr = panel.parentElement.dataset.session === 'room' ? 'data-net-civ' : 'data-pick';
    document.querySelector(`[${attr}="${seat}"]`)?.focus({ preventScroll: true });
  }

  // Delay only a sweep, never a click or a keyboard step. Moving from a
  // seal to its own name should not restart the animation.
  grid.addEventListener('pointerover', e => {
    const item = e.target.closest('.pick');
    if (e.pointerType !== 'mouse' || !item || item.contains(e.relatedTarget)) return;
    clearTimeout(timer);
    timer = setTimeout(() => preview(item), 62);
  });
  grid.addEventListener('focusin', e => preview(e.target.closest('.pick')));
  // Keep the inspected country on screen on the way to 玩法图解.
  // The notch stays on the committed seat until the player explicitly chooses.
  grid.addEventListener('pointerleave', () => clearTimeout(timer));
  closeButton.addEventListener('click', close);
  panel.addEventListener('click', e => {
    if (e.target === panel) return close();
    const pick = e.target.closest('.pick');
    if (!pick) return;
    choose(seat, pick.dataset.civ || null);
    close();
  });

  panel.addEventListener('keydown', e => {
    if (e.isComposing) return;
    e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); close(); return; }
    if (e.key === 'Tab') {
      e.preventDefault();
      const controls = [...panel.querySelectorAll('button, [tabindex="0"]')].filter(b=>b.getClientRects().length);
      const i = controls.indexOf(e.target);
      controls[(i + (e.shiftKey ? -1 : 1) + controls.length) % controls.length].focus();
      return;
    }
    const delta = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (!e.target.matches('.pick') || e.altKey || e.ctrlKey || e.metaKey) return;
    // Mixed mouse and keyboard use: Enter must accept the heraldry on
    // screen, not the tile which happened to have focus on entering.
    const shown = grid.querySelector('.previewing') ?? e.target;
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (!e.repeat) shown.click();
      return;
    }
    const choices = [...grid.children];
    const next = e.key === 'Home' ? choices[0] : e.key === 'End' ? choices.at(-1)
      : delta ? choices[(choices.indexOf(shown) + delta + choices.length) % choices.length] : null;
    if (!next) return;
    next.focus({ preventScroll: true });
    preview(next);
    e.preventDefault();
  });
  return { open, close };
}
