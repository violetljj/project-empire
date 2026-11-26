import { SIM_TPS, type BuildingAuraDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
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

export function summarizeBuildingAura(aura: BuildingAuraDef, registry?: ContentRegistry): string {
  const effects = [`半径 ${aura.radiusTiles} 格`];
  const percentages = [
    ['农田采集', aura.farmBonusPct], ['采矿', aura.miningGatherPct],
    ['军事训练速度', aura.militaryTrainPct], ['建造速度', aura.buildSpeedPct], ['单位攻击', aura.unitAttackPct],
  ] as const;
  for (const [label, value] of percentages) if (value) effects.push(`${label} +${value}%`);
  if (aura.farmGoldPerDeposit) effects.push(`农产交付每次 +${aura.farmGoldPerDeposit} 金`);
  if (aura.infantryHealPerInterval) effects.push(`步兵定期恢复 ${aura.infantryHealPerInterval} 生命`);
  if (aura.buildingHealPerInterval) effects.push(`建筑定期恢复 ${aura.buildingHealPerInterval} 耐久`);
  if (aura.passiveGoldPer40Ticks) effects.push(`每 ${40 / SIM_TPS} 秒 +${aura.passiveGoldPer40Ticks} 金`);
  if (aura.goldPerNearbyDistinctBuilding) effects.push(`周边每种建筑产金 +${aura.goldPerNearbyDistinctBuilding}`);
  if (aura.goldPerNearbyHouse) effects.push(`周边每户住宅产金 +${aura.goldPerNearbyHouse}`);
  if (aura.prestigePer60Ticks) effects.push(`每 ${60 / SIM_TPS} 秒 +${aura.prestigePer60Ticks} 威望`);
  if (aura.spawnEntityDefId && aura.spawnIntervalTicks) {
    const name = registry?.entities.get(aura.spawnEntityDefId)?.displayName ?? aura.spawnEntityDefId;
    effects.push(`每 ${aura.spawnIntervalTicks / SIM_TPS} 秒产出${name}${aura.spawnMaxNearby ? `（附近上限 ${aura.spawnMaxNearby}）` : ''}`);
  }
  if (aura.isDomesticTradeHub) effects.push('可作国内商路终点');
  if (aura.networkScalePerCopyPct) effects.push(`每增建一座，同类光环加成 +${aura.networkScalePerCopyPct}%`);
  return effects.join(' · ');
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
