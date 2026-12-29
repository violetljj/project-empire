// Difficulty and strategic preference are independent and belong to one AI seat.
import { medal } from './field-icons.js';

const plans = [
  ['native', '本色', 'banner', '按本国特长经营和用兵'],
  ['merchant', '商旅', 'market', '商路安全时，倾向提早发车'],
  ['sentinel', '守成', 'castle', '多留兵守家，也会出征'],
  ['aggressor', '进取', 'army', '更愿派兵到前线，遇险回防'],
];
export const persona = key => plans.find(([id]) => id === key)?.[0] ?? 'native';

export function planStrip(seat, chosen) {
  const title = '电脑 ' + seat + ' 打法';
  const buttons = plans.map(([id, name, icon, tip]) =>
    `<button type="button" role="radio" data-style="${id}" aria-checked="${chosen === id}"
      tabindex="${chosen === id ? 0 : -1}" aria-label="${name}" aria-description="${tip}"
      data-ink="${title} · ${name}　${tip}">${medal(icon)}<span>${name}</span></button>`);
  return `<div class="plans" data-persona="${seat}" role="radiogroup" aria-label="${title}">${buttons.join('')}</div>`;
}

export function selectPlan(button) {
  for (const other of button.parentElement.children) {
    other.setAttribute('aria-checked', String(other === button));
    other.tabIndex = other === button ? 0 : -1;
  }
}
