import type { EntityDef, ResourceBundle } from '@empire/contracts';
import { LAND_PASSABILITY } from './passability.js';

type BuildingSpec = Pick<EntityDef, 'id' | 'name' | 'displayName' | 'tags' | 'buildTicks' |
  'buildingAura' | 'production' | 'garrison' | 'combat' | 'dropOffResources'> & {
  cost: Partial<ResourceBundle>;
  size: number;
  maxHp: number;
  armor?: NonNullable<EntityDef['health']>['armorByClass'];
  visionRadiusTiles?: number;
  populationProvided?: number;
};

function castleAgeBuilding({ cost, size, maxHp, armor, tags, ...spec }: BuildingSpec): EntityDef {
  return {
    kind: 'building', age: 'castle', trainTicks: 0, populationCost: 0, populationProvided: 0,
    formationRank: 10, visionRadiusTiles: 8, visualAssetKey: spec.id, ...spec,
    tags: ['building', 'unique_building', ...tags],
    cost: { food: 0, wood: 0, gold: 0, stone: 0, ...cost },
    footprint: { shape: 'grid', tilesX: size, tilesY: size, passabilityMask: LAND_PASSABILITY, blocksMovement: true, isGate: false },
    health: { maxHp, armorByClass: { melee: 3, pierce: 9, building: 0, ...armor }, regenPerMinute: 0 },
  };
}

function doubleVolley(id: string, pierce: number): NonNullable<EntityDef['combat']> {
  return {
    aggroRangeMilli: 9000,
    weapons: [{
      id, damageByClass: { pierce }, minRangeMilli: 1000, maxRangeMilli: 9000,
      reloadTicks: 40, splashRadiusMilli: 0, friendlyFire: false, projectileSpeedMilliPerTick: 500,
      projectileArcHeightMilli: 1400, burstCount: 2, usesBallistics: true, requiresUnpacked: false,
    }],
  };
}

export const M11W3_CIV_BUILDINGS: EntityDef[] = [
  castleAgeBuilding({
    id: 'jousting_arena', name: 'Royal Jousting Arena', displayName: '皇家比武场',
    tags: ['military', 'stable'], size: 3, cost: { wood: 175, stone: 100 }, buildTicks: 8400, maxHp: 2200,
    production: { trainableIds: ['knight', 'hussar_raider'], researchableIds: [], canAdvanceAge: false },
    buildingAura: { radiusTiles: 7, unitAttackPct: 15, militaryTrainPct: 25, prestigePer60Ticks: 2 },
  }),
  castleAgeBuilding({
    id: 'khan_ger_fort', name: 'Golden Ger Encampment', displayName: '金帐行营',
    tags: ['military'], size: 3, cost: { wood: 150, stone: 100 }, buildTicks: 8400, maxHp: 2100,
    populationProvided: 15,
    production: { trainableIds: ['steppe_mangudai', 'hussar_raider'], researchableIds: [], canAdvanceAge: false },
    buildingAura: { radiusTiles: 7, unitAttackPct: 15, militaryTrainPct: 20 },
  }),
  castleAgeBuilding({
    id: 'pagoda_beacon', name: 'Beacon Pagoda', displayName: '烽火宝塔',
    tags: ['defense', 'tower'], size: 2, cost: { wood: 125, stone: 175 }, buildTicks: 9600, maxHp: 2300,
    armor: { stone_defense: 0 }, visionRadiusTiles: 13,
    combat: doubleVolley('pagoda_bolt', 10),
    buildingAura: { radiusTiles: 7, buildSpeedPct: 30, passiveGoldPer40Ticks: 2 },
  }),
  castleAgeBuilding({
    id: 'madrasa_dome', name: 'Madrasa of Wisdom', displayName: '智慧学宫',
    tags: ['economic', 'tech'], size: 3, cost: { wood: 175, gold: 100 }, buildTicks: 8400, maxHp: 2000,
    production: { trainableIds: ['monk'], researchableIds: ['masonry', 'ballistics'], canAdvanceAge: false },
    buildingAura: { radiusTiles: 7, goldPerNearbyDistinctBuilding: 2, prestigePer60Ticks: 2, buildingHealPerInterval: 6 },
  }),
  castleAgeBuilding({
    id: 'runestone_circle', name: 'Runestone Circle', displayName: '英灵符阵',
    tags: ['military'], size: 2, cost: { wood: 100, stone: 150 }, buildTicks: 7600, maxHp: 1900,
    buildingAura: { radiusTiles: 8, infantryHealPerInterval: 6, unitAttackPct: 20, prestigePer60Ticks: 2 },
  }),
  castleAgeBuilding({
    id: 'theodosian_bastion', name: 'Theodosian Bastion', displayName: '狄奥多西重堡',
    tags: ['defense', 'tower'], size: 3, cost: { wood: 125, stone: 275 }, buildTicks: 10000, maxHp: 3200,
    armor: { melee: 6, pierce: 11, building: 6, stone_defense: 5 }, visionRadiusTiles: 10,
    combat: doubleVolley('bastion_arrow', 11),
    garrison: { capacity: 10, allowedTags: ['villager', 'infantry', 'archer'], extraArrowsPerUnit: 1, speedBonusPerUnitPercent: 0 },
    buildingAura: { radiusTiles: 7, buildingHealPerInterval: 12 },
  }),
  castleAgeBuilding({
    id: 'obsidian_forge', name: 'Obsidian Altar', displayName: '黑曜石神坛',
    tags: ['economic', 'military', 'drop_off'], size: 2, cost: { wood: 125, stone: 125 }, buildTicks: 8000, maxHp: 2000,
    dropOffResources: ['gold', 'stone'],
    buildingAura: { radiusTiles: 7, miningGatherPct: 25, unitAttackPct: 20, prestigePer60Ticks: 3 },
  }),
  castleAgeBuilding({
    id: 'iron_rail_depot', name: 'Steam Rail Depot', displayName: '蒸汽铁道矿站',
    tags: ['economic', 'drop_off'], size: 3, cost: { wood: 175, stone: 125 }, buildTicks: 8800, maxHp: 2300,
    dropOffResources: ['gold', 'stone', 'wood'],
    buildingAura: { radiusTiles: 7, miningGatherPct: 35, passiveGoldPer40Ticks: 5 },
  }),
];
