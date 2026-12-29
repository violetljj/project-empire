// Local skirmish only; a seat's strategic preference is not a difficulty
// modifier, a change in its civilization or a directive to a human teammate.
import { medal } from './field-icons.js';
import { engraving } from './engraving.js';

const art = { native:'banner', merchant:'market', sentinel:'castle', aggressor:'army' };
const plans = [
  ['native', '本色', '按本国特长经营和用兵'],
  ['merchant', '商旅', '商路安全时，倾向提早发车'],
  ['sentinel', '守成', '多留兵守家，也会出征'],
  ['aggressor', '进取', '更愿派兵到前线，遇险回防'],
];
const lookup = key => plans.find(([id]) => id === key) ?? plans[0];
export const persona = key => lookup(key)[0];
function emblem(key) {
  const [id,name] = lookup(key);
  return medal(art[id]) + '<span>' + name + '</span>';
}
const caption = (seat,key) => `电脑 ${seat} 打法：${lookup(key)[1]}`;

export function personaButton(i, key) {
  return `<button type="button" class="ai-persona" data-persona="${i}" aria-haspopup="dialog"
    aria-controls="ai-manual" aria-label="${caption(i,key)}" data-ink="${caption(i,key)}">
    ${emblem(key)}<svg class="chevron" aria-hidden="true" viewBox="0 0 14 9"><path d="M1 1l6 6 6-6"/></svg>
  </button>`;
}

export function plansMenu(select) {
  const menu = document.createElement('dialog');
  menu.id = 'ai-manual';
  menu.setAttribute('aria-labelledby', 'manual-title');
  menu.innerHTML = `<header><h2 id="manual-title"></h2>
    <button type="button" aria-label="收起打法" data-ink="收起打法" data-close>${engraving('controls','close')}</button></header>
    <div role="group" aria-label="偏好">${plans.map(([id,name,tip]) =>
      `<button type="button" data-style="${id}" aria-label="${name}，${tip}">${medal(art[id])}<b>${name}</b></button>`
    ).join('')}</div>
    <p class="plan-note" aria-live="polite"></p>`;
  document.body.append(menu);
  const picks = [...menu.querySelectorAll('button[data-style]')];
  const note = menu.querySelector('.plan-note');
  function describe(target) {
    const key = target?.closest('[data-style]')?.dataset.style ?? menu.querySelector('[aria-pressed=true]')?.dataset.style;
    note.textContent = lookup(key)[2];
  }
  menu.addEventListener('focusin', e => describe(e.target));
  menu.addEventListener('pointerover', e => describe(e.target));
  menu.addEventListener('pointerleave', () => describe(document.activeElement));
  let anchor;
  menu.addEventListener('close', () => { if (anchor?.isConnected) anchor.focus({ preventScroll: true }); });
  menu.addEventListener('click', e => {
    e.stopPropagation();
    const key = e.target.closest('button')?.dataset.style;
    if (key) {
      const n = Number(anchor.dataset.persona);
      select(n, key);
      anchor.querySelector('.field-medal').remove();
      anchor.querySelector('span').remove();
      anchor.insertAdjacentHTML('afterbegin', emblem(key));
      anchor.dataset.ink = caption(n,key);
      anchor.setAttribute('aria-label', anchor.dataset.ink);
    }
    const r = menu.getBoundingClientRect();
    if (key || e.target.closest('[data-close]') || e.clientX < r.left ||
        e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) menu.close();
  });
  menu.addEventListener('keydown', e => {
    e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); menu.close(); return; }
    const index = picks.indexOf(document.activeElement);
    const step = {ArrowUp:-1,ArrowDown:1,ArrowLeft:-1,ArrowRight:1}[e.key];
    if (index >= 0 && step) {
      e.preventDefault();
      picks[(index + step + picks.length) % picks.length].focus();
    }
  });
  return (button, key) => {
    anchor = button;
    const n = button.dataset.persona;
    menu.querySelector('h2').textContent = `电脑 ${n} · 打法偏好`;
    for (const b of picks) b.setAttribute('aria-pressed', String(key === b.dataset.style));
    describe();
    menu.showModal();
    const box = button.getBoundingClientRect();
    menu.style.left = Math.max(14, Math.min(innerWidth - menu.offsetWidth - 14, box.right-menu.offsetWidth*.76))+'px';
    menu.style.top = Math.max(14, Math.min(innerHeight-menu.offsetHeight-14, box.top-menu.offsetHeight-6))+'px';
    menu.querySelector('[aria-pressed=true]').focus({ preventScroll:true });
  };
}
