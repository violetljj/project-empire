import type { EntityDef } from '@empire/contracts';
import { armament, ship } from './naval.js';
import { LAND_PASSABILITY } from './passability.js';

export const M11W3_CIV_UNITS: EntityDef[] = [
  {
    id: 'royal_longbowman', name: 'Royal Longbowman', displayName: '皇家重长弓', age: 'castle', kind: 'unit',
    tags: ['unit', 'military', 'archer', 'ranged', 'unique'],
    cost: { food: 0, wood: 45, gold: 45, stone: 0 },
    trainTicks: 580, buildTicks: 0, populationCost: 1, populationProvided: 0, formationRank: 6,
    footprint: { shape: 'circle', radiusMilli: 290, passabilityMask: LAND_PASSABILITY, blocksMovement: false, isGate: false },
    health: { maxHp: 46, armorByClass: { melee: 0, pierce: 1, archer: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 96, turnRateDegPerTick: 24 },
    combat: armament({
      id: 'royal_longbow_arrow', damageByClass: { pierce: 10 }, maxRangeMilli: 8000, reloadTicks: 46,
      projectileSpeedMilliPerTick: 500, projectileArcHeightMilli: 1000, usesBallistics: true,
    }),
    visionRadiusTiles: 9, visualAssetKey: 'royal_longbowman',
  },
  ship({
    id: 'treasure_junk', name: 'Treasure Junk', displayName: '郑和巨型宝船', age: 'imperial',
    tags: ['military', 'ranged', 'gunpowder', 'unique'], wood: 220, gold: 160, trainTicks: 1000,
    maxHp: 240, armor: { melee: 2, pierce: 8, ship: 3 }, speed: 112, radius: 480, visionRadiusTiles: 12,
    combat: armament({
      id: 'junk_cannonball', damageByClass: { melee: 24, ship: 34, building: 160 }, maxRangeMilli: 10000, reloadTicks: 120,
      projectileSpeedMilliPerTick: 380, projectileArcHeightMilli: 1150, burstCount: 2, splashRadiusMilli: 800,
    }),
  }),
  ship({
    id: 'mamluk_dhow', name: 'Mamluk Dhow', displayName: '新月商战帆船', age: 'castle',
    tags: ['military', 'ranged', 'unique'], wood: 95, gold: 55, trainTicks: 660,
    maxHp: 145, armor: { melee: 1, pierce: 7, ship: 2 }, speed: 155, radius: 440, visionRadiusTiles: 9,
    combat: armament({
      id: 'dhow_arrow', damageByClass: { pierce: 7, ship: 11 }, maxRangeMilli: 7500, reloadTicks: 48,
      projectileSpeedMilliPerTick: 540, projectileArcHeightMilli: 650, burstCount: 3, usesBallistics: true,
    }),
  }),
  ship({
    id: 'viking_longboat', name: 'Viking Longboat', displayName: '维京龙头长船', age: 'feudal',
    tags: ['military', 'ranged', 'unique'], wood: 85, gold: 40, trainTicks: 620,
    maxHp: 135, armor: { melee: 1, pierce: 6, ship: 1 }, speed: 152, radius: 440, visionRadiusTiles: 8,
    combat: armament({
      id: 'longboat_arrow', damageByClass: { pierce: 6, ship: 9 }, maxRangeMilli: 6500, reloadTicks: 54,
      projectileSpeedMilliPerTick: 510, projectileArcHeightMilli: 780, burstCount: 4, usesBallistics: true,
    }),
  }),
  ship({
    id: 'dromon_fire_ship', name: 'Dromon Fire Ship', displayName: '拜占庭喷火德罗蒙', age: 'castle',
    tags: ['military', 'ranged', 'unique'], wood: 110, gold: 70, trainTicks: 720,
    maxHp: 175, armor: { melee: 2, pierce: 8, ship: 8 }, speed: 132, radius: 470, visionRadiusTiles: 8,
    combat: armament({
      id: 'dromon_greek_fire', damageByClass: { fire: 9, ship: 16, building: 12 }, maxRangeMilli: 4600, reloadTicks: 11,
      projectileSpeedMilliPerTick: 480,
    }),
  }),
  {
    id: 'organ_gun', name: 'Organ Gun', displayName: '风琴连发火炮', age: 'castle', kind: 'unit',
    tags: ['unit', 'military', 'siege', 'ranged', 'gunpowder', 'unique'],
    cost: { food: 0, wood: 90, gold: 85, stone: 0 },
    trainTicks: 800, buildTicks: 0, populationCost: 1, populationProvided: 0, formationRank: 8,
    footprint: { shape: 'circle', radiusMilli: 480, passabilityMask: LAND_PASSABILITY, blocksMovement: false, isGate: false },
    health: { maxHp: 75, armorByClass: { melee: 2, pierce: 5, siege: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 78, turnRateDegPerTick: 14 },
    combat: armament({
      id: 'organ_gun_shot', damageByClass: { pierce: 5, infantry: 5 }, maxRangeMilli: 7000, reloadTicks: 70,
      projectileSpeedMilliPerTick: 560, projectileArcHeightMilli: 340, burstCount: 5,
    }),
    visionRadiusTiles: 8, visualAssetKey: 'organ_gun',
  },
];
