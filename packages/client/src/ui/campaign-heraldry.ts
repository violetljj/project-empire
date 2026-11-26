import { getCivCrestSvg } from './svg-icons.js';
import './campaign-dialogs.css';

// Columns and rows follow the project's painted unique-unit plate.
const HERALDRY: Record<string, readonly [number, number, string]> = {
  aegis_kingdom: [0, 0, '铁壁重骑'],
  steppe_khanate: [1, 0, '游牧弓骑'],
  xuanyao_dynasty: [2, 0, '连弩科技'],
  crescent_sultanate: [3, 0, '绿洲商贸'],
  frostwolf_jarldom: [0, 1, '狂战步兵'],
  aurelian_empire: [1, 1, '帝都城防'],
  solaris_dominion: [2, 1, '丛林步战'],
  ironforge_guild: [3, 1, '火药攻城'],
};

export function specialty(civId: string): string {
  return HERALDRY[civId]?.[2] ?? '';
}

export function campaignPortrait(civId: string): string {
  const plate = HERALDRY[civId];
  if (!plate) return getCivCrestSvg(civId);
  return `<span aria-hidden="true" class="campaign-portrait" style="--plate-x:${(plate[0] * 100) / 3}%;--plate-y:${plate[1] * 100}%"></span>`;
}

export function campaignDialog(id: string, titleId: string, close: () => void): HTMLDialogElement {
  const dialog = document.createElement('dialog');
  dialog.id = id;
  dialog.className = 'campaign-screen';
  dialog.setAttribute('aria-labelledby', titleId);
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) close();
  });
  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    close();
  });
  dialog.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  });
  document.body.appendChild(dialog);
  return dialog;
}
