import type { EntityDef, WeaponDef } from '@empire/contracts';
import { LAND_PASSABILITY } from './passability.js';

const building = { kind: 'building', trainTicks: 0, populationCost: 0, populationProvided: 0, formationRank: 10 } as const;
const soldier = { kind: 'unit', buildTicks: 0, populationCost: 1, populationProvided: 0 } as const;

function foundation(size: number): EntityDef['footprint'] {
  return { shape: 'grid', tilesX: size, tilesY: size, passabilityMask: LAND_PASSABILITY, blocksMovement: true, isGate: false };
}

function body(radiusMilli: number): EntityDef['footprint'] {
  return { shape: 'circle', radiusMilli, passabilityMask: LAND_PASSABILITY, blocksMovement: false, isGate: false };
}

function meleeWeapon(id: string, damageByClass: WeaponDef['damageByClass'], maxRangeMilli: number, reloadTicks: number): WeaponDef {
  return {
    id, damageByClass, maxRangeMilli, reloadTicks, minRangeMilli: 0, splashRadiusMilli: 0, friendlyFire: false,
    projectileSpeedMilliPerTick: 0, projectileArcHeightMilli: 0, burstCount: 1, usesBallistics: false, requiresUnpacked: false,
  };
}

export const M11W3_GENERIC_ENTITIES: EntityDef[] = [
  {
    ...building,
    id: 'war_camp', name: 'War Camp', displayName: '前线军帐', age: 'feudal',
    tags: ['building', 'military', 'war_camp'],
    cost: { food: 0, wood: 110, gold: 0, stone: 0 }, buildTicks: 4400, footprint: foundation(2),
    health: { maxHp: 950, armorByClass: { melee: 1, pierce: 7, building: 0 }, regenPerMinute: 0 },
    production: { trainableIds: ['militia', 'spearman'], researchableIds: [], canAdvanceAge: false },
    buildingAura: { radiusTiles: 6, unitAttackPct: 10, infantryHealPerInterval: 2 },
    visionRadiusTiles: 6, visualAssetKey: 'war_camp',
  },
  {
    ...building,
    id: 'treasury_vault', name: 'Treasury Vault', displayName: '帝国国库', age: 'castle',
    tags: ['building', 'economic', 'treasury_vault', 'drop_off'],
    cost: { food: 0, wood: 150, gold: 0, stone: 125 }, buildTicks: 6800, footprint: foundation(3),
    health: { maxHp: 2400, armorByClass: { melee: 4, pierce: 10, building: 0 }, regenPerMinute: 0 },
    prosperityPoints: 5, dropOffResources: ['gold', 'stone'],
    buildingAura: { radiusTiles: 6, passiveGoldPer40Ticks: 4, miningGatherPct: 15 },
    visionRadiusTiles: 6, visualAssetKey: 'treasury_vault',
  },
  {
    ...building,
    id: 'stone_bastion', name: 'Stone Bastion', displayName: '重型棱堡', age: 'imperial',
    tags: ['building', 'defense', 'tower', 'stone_bastion'],
    cost: { food: 0, wood: 150, gold: 0, stone: 300 }, buildTicks: 11000, footprint: foundation(3),
    health: { maxHp: 3400, armorByClass: { melee: 6, pierce: 11, building: 5, stone_defense: 5 }, regenPerMinute: 0 },
    combat: {
      aggroRangeMilli: 10000,
      weapons: [{
        id: 'bastion_volley', damageByClass: { pierce: 11, siege: 6 }, minRangeMilli: 1000, maxRangeMilli: 10000,
        reloadTicks: 40, splashRadiusMilli: 0, friendlyFire: false, projectileSpeedMilliPerTick: 500,
        projectileArcHeightMilli: 1500, burstCount: 3, usesBallistics: true, requiresUnpacked: false,
      }],
    },
    garrison: { capacity: 12, allowedTags: ['villager', 'archer', 'infantry'], extraArrowsPerUnit: 1, speedBonusPerUnitPercent: 0 },
    visionRadiusTiles: 12, visualAssetKey: 'stone_bastion',
  },
  {
    ...soldier,
    id: 'shield_swordsman', name: 'Shield Swordsman', displayName: '重盾剑士', age: 'castle',
    tags: ['unit', 'military', 'infantry', 'melee', 'anti_archer'],
    cost: { food: 65, wood: 0, gold: 30, stone: 0 }, trainTicks: 340, formationRank: 1, footprint: body(310),
    health: { maxHp: 86, armorByClass: { melee: 2, pierce: 5, infantry: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 92, turnRateDegPerTick: 24 },
    combat: { aggroRangeMilli: 6000, weapons: [meleeWeapon('shield_sword', { melee: 10, archer: 4, building: 3 }, 450, 42)] },
    visionRadiusTiles: 6, visualAssetKey: 'shield_swordsman',
  },
  {
    ...soldier,
    id: 'halberdier', name: 'Halberdier', displayName: '重戟禁卫', age: 'imperial',
    tags: ['unit', 'military', 'infantry', 'melee', 'anti_cavalry'],
    cost: { food: 40, wood: 30, gold: 0, stone: 0 }, trainTicks: 310, formationRank: 1, footprint: body(300),
    health: { maxHp: 68, armorByClass: { melee: 1, pierce: 1, infantry: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 100, turnRateDegPerTick: 24 },
    combat: { aggroRangeMilli: 6000, weapons: [meleeWeapon('guard_halberd', { melee: 7, cavalry: 28, camel: 20 }, 560, 46)] },
    visionRadiusTiles: 6, visualAssetKey: 'halberdier',
  },
  {
    ...soldier,
    id: 'hussar_raider', name: 'Hussar Raider', displayName: '轻翼骠骑', age: 'imperial',
    tags: ['unit', 'military', 'cavalry', 'light_cavalry', 'melee'],
    cost: { food: 80, wood: 0, gold: 0, stone: 0 }, trainTicks: 360, formationRank: 2, footprint: body(365),
    health: { maxHp: 94, armorByClass: { melee: 1, pierce: 3, cavalry: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 162, turnRateDegPerTick: 26 },
    combat: { aggroRangeMilli: 7500, weapons: [meleeWeapon('hussar_saber', { melee: 9, monk: 12, siege: 8 }, 510, 46)] },
    visionRadiusTiles: 9, visualAssetKey: 'hussar_raider',
  },
];
