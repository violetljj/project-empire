// One caption and one dismissal path for the field's margin sheets.
import { engraving } from './engraving.js';

export const sprig = '<svg class="twig" viewBox="77 1 44 50" aria-hidden="true"><use href="#dial-wing"/></svg>';
export function sheetHeading(title, switcher = '') {
  return `<header class="sheet-heading"><h2>${sprig}${title}${sprig}</h2>${switcher}
    <button type="button" data-close aria-label="收起${title}">${engraving('controls', 'close')}</button></header>`;
}

// Rules expand in place, beside the figures they explain. The same button
// stays mounted when the game repaints those figures or a clock ticks.
export function rulesHeading(title) {
  return sheetHeading(title, `<button type="button" data-disclose aria-expanded="false"
    title="${title}规则" aria-label="${title}规则">${engraving('controls', 'helpBar')}</button>`);
}

export function toggleRules(sheet, onLayout) {
  const button = sheet.querySelector('[data-disclose]');
  button.setAttribute('aria-expanded', String(button.getAttribute('aria-expanded') !== 'true'));
  sheet.querySelector('.sheet-scroll').scrollTop = 0;
  onLayout();
}

// Keyboard activation doesn't send the outside pointerdown that usually
// folds the previous sheet. Do not leave two hit areas on top of each other.
export function openSheet(sheet, chip) {
  sheet.querySelector('[data-disclose]')?.setAttribute('aria-expanded', 'false');
  for (const other of document.querySelectorAll('.field-sheet:not([hidden]), #age-ledger:not([hidden])')) {
    if (other !== sheet) other.querySelector('[data-close]')?.click();
  }
  if (chip.matches(':focus-visible')) {
    sheet.querySelector('nav:not([hidden]) [aria-pressed=true], [data-disclose], [data-close]')?.focus({ preventScroll: true });
  }
}

export function closeSheet(sheet, chip, toggle) {
  const restore = sheet.contains(document.activeElement);
  toggle(false);
  if (restore) chip.focus({ preventScroll: true });
}

export function dismissSheet() {
  const rules = document.querySelector('.field-sheet:not([hidden]) [data-disclose][aria-expanded=true]');
  if (rules) {
    rules.click();
    rules.focus({ preventScroll: true });
    return true;
  }
  const close = document.querySelector('.field-sheet:not([hidden]) [data-close], #age-ledger:not([hidden]) [data-close]');
  if (!close) return false;
  close.click();
  return true;
}
