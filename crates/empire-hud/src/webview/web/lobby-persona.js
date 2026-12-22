// Local skirmish only; a seat's strategic preference is not a difficulty
// modifier, a change in its civilization or a directive to a human teammate.
const plans = [
  ['native', '本色', '按本国特长经营和用兵'],
  ['merchant', '商旅', '商路安全时，倾向提早发车'],
  ['sentinel', '守成', '多留兵守家，也会出征'],
  ['aggressor', '进取', '更愿派兵到前线，遇险回防'],
];
const lookup = key => plans.find(([id]) => id === key) ?? plans[0];
export const persona = key => lookup(key)[0];
const label = key => lookup(key)[1];

export function personaButton(i, key) {
  return `<button type="button" class="ai-persona" data-persona="${i}" aria-haspopup="dialog"
    aria-controls="ai-manual" aria-label="电脑 ${i} 打法：${label(key)}">
    <span>${label(key)}</span><svg aria-hidden="true" viewBox="0 0 14 9"><path d="M1 1l6 6 6-6"/></svg>
  </button>`;
}

export function plansMenu(select) {
  const menu = document.createElement('dialog');
  menu.id = 'ai-manual';
  menu.setAttribute('aria-labelledby', 'manual-title');
  menu.innerHTML = `<header><h2 id="manual-title"></h2>
    <button type="button" aria-label="收起打法" data-close>×</button></header>
    <div role="group" aria-label="偏好">${plans.map(([id,name,tip]) =>
      `<button type="button" data-style="${id}"><b>${name}</b><span>${tip}</span></button>`
    ).join('')}</div>
    <p>不改难度或资源。遇险时仍会调整打法。</p>`;
  document.body.append(menu);
  const picks = [...menu.querySelectorAll('button[data-style]')];
  let anchor;
  menu.addEventListener('close', () => { if (anchor?.isConnected) anchor.focus({ preventScroll: true }); });
  menu.addEventListener('click', e => {
    e.stopPropagation();
    const key = e.target.closest('button')?.dataset.style;
    if (key) {
      const n = Number(anchor.dataset.persona);
      select(n, key);
      anchor.querySelector('span').textContent = label(key);
      anchor.setAttribute('aria-label', `电脑 ${n} 打法：${label(key)}`);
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
    menu.showModal();
    const box = button.getBoundingClientRect();
    menu.style.left = Math.max(14, Math.min(innerWidth - menu.offsetWidth - 14, box.right-menu.offsetWidth*.76))+'px';
    menu.style.top = Math.max(14, Math.min(innerHeight-menu.offsetHeight-14, box.top-menu.offsetHeight-6))+'px';
    menu.querySelector('[aria-pressed=true]').focus({ preventScroll:true });
  };
}
