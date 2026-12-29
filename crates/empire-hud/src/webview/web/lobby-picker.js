// One permanent rail. The seat is the target, the gold seal is the committed
// choice. Hover and keyboard exploration never write a match setting.
import { seal } from './heraldry.js';
import { CIVS } from './skyline.js';
import { playstyles } from './realm-start.js';
import { medal } from './field-icons.js';

export function createPicker(choose) {
  const panel = document.getElementById('picker');
  const grid = panel.querySelector('.picker-grid');
  const seat = panel.querySelector('.seat');
  const name = panel.querySelector('.pick-name');
  const mark = panel.querySelector('.pick-mark');
  const inspect = document.getElementById('inspect-civ');
  inspect.innerHTML = medal('book');
  let nations, random, target, chosen;
  function load(catalog) {
    nations = catalog.civilizations;
    random = undefined;
  }
  function tile({ id, displayName }) {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.civ = id;
    b.setAttribute('aria-label', displayName);
    b.innerHTML = seal(id || 'random', 54);
    const profile = playstyles[id];
    const detail = profile ? profile[2] + '。晋升：' + profile[0] + '。操作：' + profile[1]
      : CIVS[id]?.[0] ?? '开局随机指定文明';
    b.setAttribute('aria-description', detail);
    b.dataset.ink = displayName + ' · ' + detail;
    return b;
  }
  function preview(b) {
    name.textContent = b?.getAttribute('aria-label') ?? '';
    mark.textContent = CIVS[b?.dataset.civ]?.[1] ?? '';
  }
  function show(index, label, selected, withRandom, pending = false) {
    panel.inert = pending;
    if (random === withRandom && target === index && !panel.hidden &&
        seat.textContent === label && chosen?.dataset.civ === (selected ?? '')) return;
    if (random !== withRandom) {
      random = withRandom;
      const choices = random ? [{ id: '', displayName: '随机文明' }, ...nations] : nations;
      grid.replaceChildren(...choices.map(tile));
    }
    target = index;
    panel.hidden = false;
    seat.textContent = label;
    seat.style.setProperty('--dye', 'var(--team-' + (index % 8) + ')');
    grid.setAttribute('aria-label', label + '的文明');
    inspect.dataset.seat = index;
    inspect.dataset.civId = selected ?? '';
    chosen = null;
    for (const b of grid.children) {
      const active = b.dataset.civ === (selected ?? '');
      b.setAttribute('aria-pressed', String(active));
      if (active) chosen = b;
    }
    for (const b of grid.children) b.tabIndex = b === (chosen ?? grid.firstElementChild) ? 0 : -1;
    const book = label + ' · ' + (chosen?.dataset.civ ? chosen.getAttribute('aria-label') : '文明') + '玩法图解';
    inspect.setAttribute('aria-label', book);
    inspect.dataset.ink = book;
    preview(chosen);
  }
  function restore() {
    preview(grid.querySelector(':focus-visible') ?? chosen);
  }
  grid.addEventListener('pointerover', e => preview(e.target.closest('button') ?? chosen));
  grid.addEventListener('pointerleave', restore);
  grid.addEventListener('focusin', e => preview(e.target));
  grid.addEventListener('focusout', () => preview(chosen));
  grid.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (b && !panel.inert) choose(target, b.dataset.civ || null);
  });
  grid.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return;
    const buttons = [...grid.children];
    const step = { ArrowLeft:-1, ArrowRight:1, ArrowUp:-1, ArrowDown:1 }[e.key];
    const next = e.key === 'Home' ? buttons[0] : e.key === 'End' ? buttons.at(-1)
      : step ? buttons[(buttons.indexOf(e.target) + step + buttons.length) % buttons.length] : null;
    if (next) {
      e.preventDefault();
      next.focus({ preventScroll:true });
    } else if (e.key === 'Escape') {
      e.preventDefault();
      document.querySelector(`[${random ? 'data-pick' : 'data-net-civ'}="${target}"]`)?.focus({preventScroll:true});
    }
  });
  return { load, show, close() { panel.hidden = true; } };
}
