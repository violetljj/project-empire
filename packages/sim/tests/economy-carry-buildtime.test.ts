import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, SIM_TPS, type ResourceType, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimEntity } from '../src/index.js';
import { isWithinInteractReach, stepEconomySystem, type EconomyContext } from '../src/systems/economy.js';

// Speed up research queues only. Keep the real prerequisites, hosts, rates, capacities and foundation costs.
const registry = new ContentRegistry([{
  ...BASE_CONTENT_PACK, techs: BASE_CONTENT_PACK.techs.map(tech => ({ ...tech, researchTicks: 2 })),
}]);

function yard() {
  const size = 32;
  return new SimEngine(registry, {
    seed: 196,
    players: [{ playerId: 0, civId: 'aegis_kingdom', name: 'Builder', team: 0, colorIndex: 0, isAI: false }],
    map: {
      formatVersion: 1, id: 'workyard', name: 'Workyard', templateId: 'open_plains', seed: 196,
      width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
  });
}

function gather(worker: SimEntity, target: SimEntity): SimCommand {
  return { type: 'gather', playerId: worker.ownerId, entityIds: [worker.id], resourceEntityId: target.id };
}

function until(sim: SimEngine, condition: () => boolean, budget: number) {
  const end = sim.tick + budget;
  while (!condition() && sim.tick < end) sim.step();
  expect(condition(), `condition pending at tick ${sim.tick}`).toBe(true);
}

function research(sim: SimEngine, techId: string, host: SimEntity) {
  const owner = sim.players.get(0)!;
  expect(sim.getDefForEntity(host).production?.researchableIds).toContain(techId);
  sim.step([{ type: 'research', playerId: 0, buildingId: host.id, techId }]);
  until(sim, () => owner.researchedTechIds.has(techId), 4);
}

describe('villager cargo and delivery', () => {
  it('unlocks increasing real load sizes through the town center and three economic hosts', () => {
    const sim = yard(), owner = sim.players.get(0)!;
    const worker = sim.spawnEntityAtTile('villager', 0, 15, 11, true);
    const tree = sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, 16, 11, true);
    const tc = sim.spawnEntityAtTile('town_center', 0, 2, 2, true);
    const mill = sim.spawnEntityAtTile('mill', 0, 22, 22, true);
    const lumber = sim.spawnEntityAtTile('lumber_camp', 0, 10, 9, true);
    const mine = sim.spawnEntityAtTile('mining_camp', 0, 20, 18, true);
    owner.age = 'castle';
    Object.assign(owner.resources, { wood: 10000, food: 10000, gold: 10000, stone: 10000 });
    const stages = [
      { techs: [], load: 10 }, { techs: [['wheelbarrow', tc]], load: 15 },
      { techs: [['hand_cart', tc]], load: 25 },
      { techs: [['timber_sledges', lumber], ['mine_carts', mine], ['harvest_baskets', mill]], load: 33 },
    ] as const;
    for (const { techs, load } of stages) {
      for (const [id, host] of techs) research(sim, id, host);
      expect(sim.getDefForEntity(worker).gatherer?.carryCapacity).toBe(load);
      const wood = owner.resources.wood;
      sim.step([gather(worker, tree)]);
      until(sim, () => worker.action === 'returning', 1800);
      expect(worker).toMatchObject({ carryAmount: load, dropOffTargetId: lumber.id });
      expect(owner.resources.wood).toBe(wood);
      const departure = { x: worker.x, y: worker.y };
      until(sim, () => owner.resources.wood > wood, 180);
      expect(owner.resources.wood).toBe(wood + load);
      expect(worker).toMatchObject({ carryAmount: 0, gatherTargetId: tree.id });
      expect(worker.x === departure.x && worker.y === departure.y).toBe(false);
      expect(isWithinInteractReach(worker, sim.getDefForEntity(worker), lumber, sim.getDefForEntity(lumber))).toBe(true);
    }
  });

  it.each([
    ['farm', 'mill', 'food'], ['berry_bush', 'granary', 'food'], ['deer', 'town_center', 'food'],
    ['sheep', 'mill', 'food'], ['shore_fish', 'dock', 'food'], ['pine_tree', 'lumber_camp', 'wood'],
    ['gold_mine', 'mining_camp', 'gold'], ['stone_mine', 'mining_camp', 'stone'],
  ] as const)('delivers the last partial load of %s to %s', (nodeId, host, type) => {
    const sim = yard(), owner = sim.players.get(0)!;
    const worker = sim.spawnEntityAtTile('villager', 0, 15, 11, true);
    const node = sim.spawnEntityAtTile(nodeId, nodeId === 'farm' ? 0 : GAIA_PLAYER_ID, 16, 11, true);
    node.resourceRemaining = 2;
    // A closer incompatible camp must never receive this cargo.
    sim.spawnEntityAtTile(type === 'wood' ? 'mining_camp' : 'lumber_camp', 0, 16, 8, true);
    // Both berries and fish are food. The nearer dock may receive only the latter.
    if (nodeId === 'berry_bush') sim.spawnEntityAtTile('dock', 0, 14, 13, true);
    const drop = sim.spawnEntityAtTile(host, 0, 8, 10, true);
    const start = owner.resources[type];
    sim.step([gather(worker, node)]);
    until(sim, () => worker.action === 'returning', 240);
    expect(worker).toMatchObject({ carryAmount: 2, carryType: type, dropOffTargetId: drop.id });
    expect(owner.resources[type]).toBe(start);
    until(sim, () => !worker.carryAmount, 240);
    expect(owner.resources[type]).toBe(start + 2);
  });

  it('holds a full load without a depot and accepts a later manual delivery while changing jobs', () => {
    const sim = yard(), owner = sim.players.get(0)!;
    const worker = sim.spawnEntityAtTile('villager', 0, 12, 10, true);
    const tree = sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 13, 10, true);
    const mine = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 24, 10, true);
    const wrong = sim.spawnEntityAtTile('mill', 0, 9, 10, true);
    const wood = owner.resources.wood;
    sim.step([gather(worker, tree)]);
    until(sim, () => worker.carryAmount === 10, 600);
    const remaining = tree.resourceRemaining;
    sim.step([gather(worker, wrong)]);
    for (let n = 0; n < 80; n++) sim.step();
    expect(worker).toMatchObject({ carryType: 'wood', carryAmount: 10 });
    expect(tree.resourceRemaining).toBe(remaining);
    expect(owner.resources.wood).toBe(wood);
    const camp = sim.spawnEntityAtTile('lumber_camp', 0, 6, 10, true);
    sim.step([gather(worker, mine)]);
    expect(worker).toMatchObject({ carryType: 'wood', carryAmount: 10 });
    sim.step([gather(worker, camp)]);
    until(sim, () => owner.resources.wood > wood, 200);
    expect(owner.resources.wood).toBe(wood + 10);
    expect(worker).toMatchObject({ carryAmount: 0, gatherTargetId: mine.id });
    until(sim, () => worker.carryType === 'gold' && worker.carryAmount > 0, 380);
  });

  it('keeps the carried wood, but never converts a partial mining stroke into wood', () => {
    const sim = yard();
    const worker = sim.spawnEntityAtTile('villager', 0, 12, 12, true);
    const tree = sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 13, 12, true);
    const gold = sim.spawnEntityAtTile('gold_mine', GAIA_PLAYER_ID, 10, 12, true);
    sim.step([gather(worker, tree)]);
    until(sim, () => worker.carryAmount === 2, 120);
    sim.step([gather(worker, gold)]);
    until(sim, () => worker.gatherAccumMilli >= 500, 100);
    expect(worker).toMatchObject({ carryAmount: 2, carryType: 'wood' });
    sim.step([gather(worker, tree)]);
    const oneStroke = sim.getDefForEntity(worker).gatherer!.gatherPerTickMilli.wood!;
    expect(worker.gatherAccumMilli).toBeLessThanOrEqual(oneStroke);
    until(sim, () => worker.carryAmount === 3, 100);
    sim.step([gather(worker, gold)]);
    until(sim, () => worker.carryType === 'gold', 140);
    expect(worker.carryAmount).toBe(1);
  });

  it('unloads all eligible on-site builders on completion and reserves new nearby jobs', () => {
    const sim = yard(), owner = sim.players.get(0)!;
    const site = sim.spawnEntityAtTile('lumber_camp', 0, 10, 10, false);
    const tree = sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, 13, 10, true);
    const crew = [[9, 10], [10, 9], [12, 11]].map(([x, y]) => sim.spawnEntityAtTile('villager', 0, x!, y!, true));
    const cargo: [ResourceType, number][] = [['wood', 4], ['wood', 5], ['gold', 2]];
    for (const [i, worker] of crew.entries()) {
      [worker.carryType, worker.carryAmount] = cargo[i]!;
      worker.action = 'building';
      worker.targetEntityId = site.id;
    }
    const wood = owner.resources.wood, gold = owner.resources.gold;
    site.constructionWorkDone = site.constructionWorkTotal - 1;
    sim.step();
    expect(site.isComplete).toBe(true);
    expect(owner.resources.wood).toBe(wood + 9);
    expect(owner.resources.gold).toBe(gold);
    expect(sim.getMatchAnalytics().players[0]!.resourcesCollected.wood).toBe(9);
    expect(crew.map(w => w.carryAmount)).toEqual([0, 0, 2]);
    expect(crew.slice(0, 2).map(w => w.gatherTargetId)).toEqual([tree.id, tree.id]);
  });
});

const seconds: [string, number, number?][] = [
  ['palisade_wall', 4], ['field_stakes', 5], ['stone_wall', 7], ['farm outpost', 8], ['palisade_gate', 9],
  ['house', 14], ['lumber_camp mining_camp mill', 18], ['granary stone_gate', 20], ['war_camp', 22],
  ['barracks archery_range stable blacksmith dock', 28], ['market monastery siege_workshop university guild_hall treasury_vault arsenal', 32, 36],
  ['aqueduct_cistern ovoo_pasture mead_hall chapter_house imperial_academy caravanserai_palace steam_foundry sun_pyramid', 28, 38],
  ['khan_ger_fort runestone_circle obsidian_forge jousting_arena madrasa_dome iron_rail_depot pagoda_beacon theodosian_bastion', 38, 50],
  ['watch_tower', 36], ['keep_tower harbor_fort', 48], ['stone_bastion', 55], ['town_center', 75],
  ['castle', 95], ['wonder', 240], ['landmark_feudal_eco landmark_feudal_mil', 75],
  ['landmark_castle_eco landmark_castle_mil', 105], ['landmark_imperial_eco landmark_imperial_mil', 135],
];

// Time only construction work: all builders start on an accessible face and the clock stops
// at the completion callback. Keeping pathfinding and fog out of this loop makes a 240s wonder cheap.
function timeBuild(id: string, workers: number, sim = yard(), attend?: (tick: number, crew: SimEntity[]) => void): number {
  const site = sim.spawnEntityAtTile(id, 0, 12, 12, false);
  const width = sim.getDefForEntity(site).footprint.tilesX!;
  const height = sim.getDefForEntity(site).footprint.tilesY!;
  const faces = [
    ...Array.from({ length: width }, (_, i) => [12 + i, 11]),
    ...Array.from({ length: width }, (_, i) => [12 + i, 12 + height]),
    ...Array.from({ length: height }, (_, i) => [11, 12 + i]),
    ...Array.from({ length: height }, (_, i) => [12 + width, 12 + i]),
  ];
  const crew = faces.slice(0, workers).map(([x, y]) => {
    const worker = sim.spawnEntityAtTile('villager', 0, x!, y!, true);
    if (sim.getDefForEntity(site).resourceNode?.isFarm) {
      worker.x = site.x;
      worker.y = site.y;
    }
    worker.action = 'building';
    worker.targetEntityId = site.id;
    return worker;
  });
  let completion = 0;
  const ctx: EconomyContext = {
    candidates: crew, tick: 0, entities: sim.entities, players: sim.players, registry: sim.registry, nav: sim.nav,
    events: [], getDef: e => sim.getDefForEntity(e), auraBonus: () => 0, influenceBonusPct: () => 0,
    carriedFarmIds: new Map(), onBuildingCompleted: () => { completion = ctx.tick + 1; }, onResourceDepleted: () => {},
  };
  for (; !completion && ctx.tick < 5000; ctx.tick++) {
    attend?.(ctx.tick, crew);
    stepEconomySystem(ctx);
  }
  expect(completion, id).toBeGreaterThan(0);
  expect(site.hp).toBe(site.maxHp);
  return completion;
}

describe('construction time in simulation ticks', () => {
  it('advances the age through an actual 75-second Feudal landmark order', () => {
    const sim = yard(), owner = sim.players.get(0)!;
    const tc = sim.spawnEntityAtTile('town_center', 0, 2, 2, true);
    sim.spawnEntityAtTile('house', 0, 9, 4, true);
    sim.spawnEntityAtTile('mill', 0, 12, 2, true);
    const worker = sim.spawnEntityAtTile('villager', 0, 14, 10, true);
    Object.assign(owner.resources, { food: 10000, gold: 10000 });
    sim.step([{
      type: 'advance_age', playerId: 0, buildingId: tc.id, targetAge: 'feudal', branchId: 'feudal_eco_charter',
      landmarkTile: { x: 15, y: 10 }, builderIds: [worker.id],
    }]);
    const site = [...sim.entities.values()].find(e => e.defId === 'landmark_feudal_eco')!;
    expect(site).toBeDefined();
    until(sim, () => site.constructionWorkDone > 0, 120);
    const firstTick = sim.tick - 1;
    until(sim, () => owner.age === 'feudal', 1500);
    expect(site.isComplete).toBe(true);
    expect(sim.tick - firstTick).toBe(75 * SIM_TPS);
  });

  it('finishes all standard, unique and age-up foundations inside their one-villager budgets', () => {
    for (const [ids, min, max = min] of seconds) {
      for (const id of ids.split(' ')) {
        const ticks = timeBuild(id, 1);
        expect(ticks, id).toBeGreaterThanOrEqual(min * SIM_TPS);
        expect(ticks, id).toBeLessThanOrEqual(max * SIM_TPS);
      }
    }
  });

  it('uses thirds for additional builders, including fractional work and the large foundations', () => {
    for (const workers of [1, 2, 3, 4, 7]) {
      expect(timeBuild('house', workers)).toBe(Math.ceil(280 * 3 / (workers + 2)));
    }
    for (const age of ['feudal', 'castle', 'imperial'] as const) {
      for (const route of ['eco', 'mil']) {
        const solo = { feudal: 75, castle: 105, imperial: 135 }[age] * SIM_TPS;
        for (const workers of [3, 4]) {
          expect(timeBuild(`landmark_${age}_${route}`, workers)).toBe(solo * 3 / (workers + 2));
        }
      }
    }
    expect(timeBuild('town_center', 4)).toBe(750);
    expect(timeBuild('castle', 5)).toBe(815);
    expect(timeBuild('wonder', 6)).toBe(1800);
  });

  it('applies the engineering technology as exactly 25% more work over time', () => {
    const sim = yard(), owner = sim.players.get(0)!;
    owner.age = 'castle';
    Object.assign(owner.resources, { food: 10000, wood: 10000, gold: 10000, stone: 10000 });
    const host = sim.spawnEntityAtTile('university', 0, 1, 1, true);
    research(sim, 'pulley_scaffolding', host);
    expect(timeBuild('house', 1, sim)).toBe(224);
  });

  it('credits identical work to intermittent helpers regardless of which ticks they attend', () => {
    // 252 full builder-ticks and 84 helper-ticks exactly complete 2,800 work.
    for (const phase of [0, 1, 2]) {
      expect(timeBuild('house', 2, yard(), (tick, crew) => {
        crew[1]!.action = tick % 3 === phase ? 'building' : 'idle';
      })).toBe(252);
    }
  });
});
