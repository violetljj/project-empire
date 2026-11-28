import type { EntityDef, WeaponDef } from '@empire/contracts';
import { LAND_PASSABILITY, WATER_PASSABILITY } from './passability.js';

type ShipSpec = Pick<EntityDef, 'id' | 'name' | 'displayName' | 'age' | 'tags' |
  'trainTicks' | 'visionRadiusTiles' | 'gatherer' | 'garrison' | 'combat'> & {
  wood: number;
  gold?: number;
  maxHp: number;
  speed: number;
  radius: number;
  armor?: NonNullable<EntityDef['health']>['armorByClass'];
};

export function ship({ wood, gold = 0, maxHp, speed, radius, armor, tags, ...def }: ShipSpec): EntityDef {
  return {
    ...def, kind: 'unit', tags: ['unit', 'naval', 'ship', ...tags],
    cost: { food: 0, wood, gold, stone: 0 },
    buildTicks: 0, populationCost: 1, populationProvided: 0, formationRank: 5,
    footprint: { shape: 'circle', radiusMilli: radius, passabilityMask: WATER_PASSABILITY, blocksMovement: false, isGate: false },
    health: { maxHp, armorByClass: { melee: 0, pierce: 0, ship: 0, ...armor }, regenPerMinute: 0 },
    locomotion: { speedMilliPerTick: speed, turnRateDegPerTick: 14 },
    visualAssetKey: def.id,
  };
}

type ArmamentSpec = Pick<WeaponDef, 'id' | 'damageByClass' | 'maxRangeMilli' | 'reloadTicks'> & Partial<WeaponDef>;

export function armament(weapon: ArmamentSpec): NonNullable<EntityDef['combat']> {
  return {
    aggroRangeMilli: weapon.maxRangeMilli,
    weapons: [{
      minRangeMilli: 0, splashRadiusMilli: 0, friendlyFire: false, projectileSpeedMilliPerTick: 0,
      projectileArcHeightMilli: 0, burstCount: 1, usesBallistics: false, requiresUnpacked: false,
      ...weapon,
    }],
  };
}

const SHIPS: EntityDef[] = [
  ship({
    id: 'fishing_boat', name: 'Fishing Boat', displayName: '渔船', age: 'dark',
    tags: ['economic', 'fishing_boat'], wood: 75, trainTicks: 600,
    maxHp: 60, speed: 118, radius: 380, visionRadiusTiles: 6,
    gatherer: { carryCapacity: 15, gatherPerTickMilli: { food: 26, wood: 1, gold: 1, stone: 1 }, buildPowerPerTick: 1 },
  }),
  ship({
    id: 'transport_ship', name: 'Transport Ship', displayName: '运输船', age: 'feudal',
    tags: ['transport'], wood: 125, trainTicks: 700,
    maxHp: 110, speed: 132, radius: 460, visionRadiusTiles: 7,
    garrison: {
      capacity: 12, allowedTags: ['villager', 'infantry', 'archer', 'cavalry', 'camel', 'monk', 'siege', 'hero'],
      extraArrowsPerUnit: 0, speedBonusPerUnitPercent: 0,
    },
  }),
  ship({
    id: 'war_galley', name: 'War Galley', displayName: '战舰', age: 'feudal',
    tags: ['military', 'ranged'], wood: 90, gold: 30, trainTicks: 400,
    maxHp: 125, armor: { pierce: 6 }, speed: 135, radius: 460, visionRadiusTiles: 9,
    combat: armament({
      id: 'galley_arrow', damageByClass: { pierce: 8, ship: 10 }, maxRangeMilli: 7000, reloadTicks: 42,
      projectileSpeedMilliPerTick: 510, projectileArcHeightMilli: 700, burstCount: 2, usesBallistics: true,
    }),
  }),
  ship({
    id: 'fire_ship', name: 'Fire Ship', displayName: '喷火战船', age: 'castle',
    tags: ['military', 'ranged'], wood: 75, gold: 45, trainTicks: 440,
    maxHp: 130, armor: { pierce: 7, ship: 6 }, speed: 130, radius: 440, visionRadiusTiles: 8,
    combat: armament({
      id: 'greek_fire_stream', damageByClass: { fire: 6, ship: 11 }, maxRangeMilli: 3200, reloadTicks: 12,
      projectileSpeedMilliPerTick: 480,
    }),
  }),
  ship({
    id: 'demolition_raft', name: 'Demolition Raft', displayName: '爆破火船', age: 'castle',
    tags: ['military', 'demolisher'], wood: 70, gold: 50, trainTicks: 380,
    maxHp: 65, speed: 158, radius: 360, visionRadiusTiles: 7,
    combat: {
      ...armament({
        id: 'raft_explosion', damageByClass: { melee: 90, ship: 145, building: 200 }, maxRangeMilli: 540,
        reloadTicks: 1, splashRadiusMilli: 2600, selfDestructOnHit: true,
      }),
      aggroRangeMilli: 900,
    },
  }),
  ship({
    id: 'cannon_galleon', name: 'Cannon Galleon', displayName: '重炮盖伦', age: 'imperial',
    tags: ['military', 'ranged', 'gunpowder'], wood: 200, gold: 150, trainTicks: 660,
    maxHp: 165, armor: { melee: 1, pierce: 7 }, speed: 108, radius: 480, visionRadiusTiles: 14,
    combat: armament({
      id: 'naval_cannonball', damageByClass: { melee: 35, building: 220, stone_defense: 150, ship: 28 },
      minRangeMilli: 3000, maxRangeMilli: 13000, reloadTicks: 140, splashRadiusMilli: 1000,
      projectileSpeedMilliPerTick: 380, projectileArcHeightMilli: 1200,
    }),
  }),
];

export const NAVAL_ENTITIES: EntityDef[] = [
  {
    id: 'dock', name: 'Dock', displayName: '码头', kind: 'building', age: 'dark',
    tags: ['building', 'economic', 'military', 'dock', 'naval', 'drop_off'],
    cost: { food: 0, wood: 150, gold: 0, stone: 0 },
    trainTicks: 0, buildTicks: 5600, populationCost: 0, populationProvided: 0, formationRank: 10,
    footprint: {
      shape: 'grid', tilesX: 3, tilesY: 3, passabilityMask: LAND_PASSABILITY | WATER_PASSABILITY,
      blocksMovement: true, isGate: false, placementRule: 'coastal',
    },
    health: { maxHp: 1500, armorByClass: { melee: 1, pierce: 8, building: 0 }, regenPerMinute: 0 },
    dropOffResources: ['food'],
    buildingAura: { radiusTiles: 6, shipRepairPerInterval: 10 },
    production: {
      trainableIds: [...SHIPS.map(s => s.id), 'treasure_junk', 'mamluk_dhow', 'viking_longboat', 'dromon_fire_ship'],
      researchableIds: ['careening', 'dry_dock', 'shipwright'], canAdvanceAge: false,
    },
    visionRadiusTiles: 8, visualAssetKey: 'dock',
  },
  {
    id: 'harbor_fort', name: 'Harbor Fort', displayName: '海防炮台', kind: 'building', age: 'castle',
    tags: ['building', 'defense', 'tower', 'naval', 'harbor_fort'],
    cost: { food: 0, wood: 100, gold: 0, stone: 200 },
    trainTicks: 0, buildTicks: 9600, populationCost: 0, populationProvided: 0, formationRank: 10,
    footprint: {
      shape: 'grid', tilesX: 2, tilesY: 2, passabilityMask: LAND_PASSABILITY,
      blocksMovement: true, isGate: false, placementRule: 'shore_land',
    },
    health: { maxHp: 2400, armorByClass: { melee: 5, pierce: 10, building: 0, stone_defense: 0 }, regenPerMinute: 0 },
    combat: armament({
      id: 'harbor_bolt', damageByClass: { pierce: 14, ship: 28 }, maxRangeMilli: 11000, reloadTicks: 52,
      projectileSpeedMilliPerTick: 520, projectileArcHeightMilli: 800, usesBallistics: true,
    }),
    garrison: {
      capacity: 8, allowedTags: ['villager', 'infantry', 'archer'], extraArrowsPerUnit: 1, speedBonusPerUnitPercent: 0,
    },
    visionRadiusTiles: 13, visualAssetKey: 'harbor_fort',
  },
  ...SHIPS,
];
