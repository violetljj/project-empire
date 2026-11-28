import type { EntityDef, WeaponDef } from '@empire/contracts';
import { LAND_PASSABILITY } from './entities/passability.js';

const soldier = { kind: 'unit', populationCost: 1, populationProvided: 0, buildTicks: 0 } as const;

function footprint(radiusMilli: number): EntityDef['footprint'] {
  return { shape: 'circle', radiusMilli, passabilityMask: LAND_PASSABILITY, blocksMovement: false, isGate: false };
}

const singleStrike = {
  minRangeMilli: 0, splashRadiusMilli: 0, friendlyFire: false,
  projectileSpeedMilliPerTick: 0, projectileArcHeightMilli: 0,
  burstCount: 1, usesBallistics: false, requiresUnpacked: false,
} satisfies Partial<WeaponDef>;

export const M21_UNITS: EntityDef[] = [
  {
    ...soldier, id: 'pavise_warden', name: 'Pavise Warden', displayName: '塔盾卫士', age: 'castle',
    tags: ['unit', 'military', 'infantry', 'melee', 'anti_archer', 'pavise'],
    cost: { food: 75, wood: 30, gold: 30, stone: 0 }, trainTicks: 450,
    formationRank: 0, footprint: footprint(330), visionRadiusTiles: 6,
    health: { maxHp: 110, armorByClass: { melee: 1, pierce: 8, fire: 0, infantry: 2 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 79, turnRateDegPerTick: 18 },
    combat: { aggroRangeMilli: 5500, weapons: [{
      ...singleStrike, id: 'warden_sidearm', damageByClass: { melee: 8, archer: 5 },
      maxRangeMilli: 510, reloadTicks: 48,
    }] },
    visualAssetKey: 'pavise_warden',
  },
  {
    ...soldier, id: 'carbine_dragoon', name: 'Carbine Dragoon', displayName: '火铳龙骑', age: 'imperial',
    tags: ['unit', 'military', 'cavalry', 'ranged', 'gunpowder', 'anti_siege', 'anti_cavalry'],
    cost: { food: 70, wood: 0, gold: 85, stone: 0 }, trainTicks: 560,
    formationRank: 5, footprint: footprint(365), visionRadiusTiles: 8,
    health: { maxHp: 68, armorByClass: { melee: 0, pierce: 1, fire: 0, cavalry: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 145, turnRateDegPerTick: 25 },
    combat: { aggroRangeMilli: 7500, weapons: [{
      ...singleStrike, id: 'dragoon_carbine', damageByClass: { pierce: 12, cavalry: 10, siege: 18 },
      minRangeMilli: 1200, maxRangeMilli: 5700, reloadTicks: 56, projectileSpeedMilliPerTick: 650,
      projectileArcHeightMilli: 140, usesBallistics: true,
    }] },
    visualAssetKey: 'carbine_dragoon',
  },
  {
    ...soldier, id: 'field_pioneer', name: 'Field Pioneer', displayName: '战垒工兵', age: 'castle',
    tags: ['unit', 'military', 'infantry', 'melee', 'field_engineer', 'anti_building'],
    cost: { food: 45, wood: 50, gold: 20, stone: 0 }, trainTicks: 380,
    formationRank: 3, footprint: footprint(290), visionRadiusTiles: 7,
    health: { maxHp: 62, armorByClass: { melee: 1, pierce: 1, fire: 0, infantry: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 103, turnRateDegPerTick: 24 },
    canBuildTags: ['stakes', 'outpost', 'barracks'],
    combat: { aggroRangeMilli: 5200, weapons: [{
      ...singleStrike, id: 'pioneer_mattock', damageByClass: { melee: 5, building: 24, wall: 20 },
      maxRangeMilli: 520, reloadTicks: 42,
    }] },
    visualAssetKey: 'field_pioneer',
  },
  {
    ...soldier, id: 'hospitaller_standard', name: 'Hospitaller Standard', displayName: '赭衣掌旗医官', age: 'castle',
    tags: ['unit', 'support', 'healer', 'field_medic'],
    cost: { food: 50, wood: 0, gold: 55, stone: 0 }, trainTicks: 430,
    formationRank: 8, footprint: footprint(285), visionRadiusTiles: 8,
    health: { maxHp: 42, armorByClass: { melee: 0, pierce: 1, fire: 0 }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: 105, turnRateDegPerTick: 27 },
    visualAssetKey: 'hospitaller_standard',
  },
];

// Imperial dragoons stay in ordinary training yards. Unique buildings can train listed units one age early.
export const M21_TRAINING: Readonly<Record<string, readonly string[]>> = {
  barracks: ['pavise_warden', 'field_pioneer'],
  siege_workshop: ['field_pioneer'],
  stable: ['carbine_dragoon'],
  archery_range: ['carbine_dragoon'],
  monastery: ['hospitaller_standard'],
  castle: ['hospitaller_standard'],
  mead_hall: ['pavise_warden', 'field_pioneer'],
  steam_foundry: ['field_pioneer'],
  sun_pyramid: ['hospitaller_standard'],
  madrasa_dome: ['hospitaller_standard'],
};
