import { SIM_TPS, type BuildingAuraDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { getCivCrestSvg } from './svg-icons.js';
import './campaign-dialogs.css';

const HERALDRY: Readonly<Record<string, { specialty: string; image: string }>> = {
  aegis_kingdom: { specialty: '铁壁重骑', image: new URL('./campaign-art/aegis_kingdom.webp', import.meta.url).href },
  steppe_khanate: { specialty: '游牧弓骑', image: new URL('./campaign-art/steppe_khanate.webp', import.meta.url).href },
  xuanyao_dynasty: { specialty: '连弩科技', image: new URL('./campaign-art/xuanyao_dynasty.webp', import.meta.url).href },
  crescent_sultanate: { specialty: '绿洲商贸', image: new URL('./campaign-art/crescent_sultanate.webp', import.meta.url).href },
  frostwolf_jarldom: { specialty: '狂战步兵', image: new URL('./campaign-art/frostwolf_jarldom.webp', import.meta.url).href },
  aurelian_empire: { specialty: '帝都城防', image: new URL('./campaign-art/aurelian_empire.webp', import.meta.url).href },
  solaris_dominion: { specialty: '丛林步战', image: new URL('./campaign-art/solaris_dominion.webp', import.meta.url).href },
  ironforge_guild: { specialty: '火药攻城', image: new URL('./campaign-art/ironforge_guild.webp', import.meta.url).href },
};

export function specialty(civId: string): string {
  return HERALDRY[civId]?.specialty ?? '';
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
  const art = HERALDRY[civId]?.image;
  return art ? `<img class="campaign-portrait" src="${art}" alt="" decoding="async">` : getCivCrestSvg(civId);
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
