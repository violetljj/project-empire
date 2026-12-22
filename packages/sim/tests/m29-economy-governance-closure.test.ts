import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type MapEntityPlacement, type PlayerView, type ResourceBundle, type VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = () => new HierarchicalAIController('hard', registry);
const place = (defId: string, tileX: number, tileY: number, ownerId = 0): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });

// Both towns can pay everyday bills. Each starts short of the investment under test.
function town(stock: ResourceBundle, hasCastle: boolean) {
  const size = 48;
  const placements = [
    place('town_center', 15, 15), place('town_center', 42, 42, 1),
    place('barracks', 10, 11), place('archery_range', 14, 10), place('mill', 19, 14), place('mining_camp', 12, 18),
    ...Array.from({ length: 5 }, (_, i) => place('house', 5 + i * 3, 7)),
    ...Array.from({ length: 24 }, (_, i) => place('villager', 13 + i % 6, 19 + Math.floor(i / 6))),
    ...Array.from({ length: 8 }, (_, i) => place('spearman', 20 + i % 4, 10 + Math.floor(i / 4))),
    ...Array.from({ length: 5 }, (_, i) => place('berry_bush', 22 + i % 3, 14 + Math.floor(i / 3), GAIA_PLAYER_ID)),
    place('stone_mine', 10, 19, GAIA_PLAYER_ID), place('gold_mine', 10, 17, GAIA_PLAYER_ID),
    ...Array.from({ length: 4 }, (_, i) => place('oak_tree', 18 + i, 24, GAIA_PLAYER_ID)),
  ];
  if (hasCastle) placements.push(place('castle', 4, 12));
  const sim = new SimEngine(registry, {
    seed: 29, players: [0, 1].map(id => ({ playerId: id, civId: 'xuanyao_dynasty', team: id,
      colorIndex: id, name: String(id), isAI: false })),
    map: { formatVersion: 1, id: 'm29-town', name: 'M29', templateId: 'open_plains', seed: 29,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [], triggers: [], placements },
  });
  sim.step([{ type: 'debug_set_age', playerId: 0, age: 'castle' }]);
  sim.players.get(0)!.resources = { ...stock };
  sim.setAIController(0, brain());
  return sim;
}

it('assigns a mining crew and finishes the first castle with delivered stone', () => {
  const bill = registry.getEntity('castle').cost!.stone;
  const sim = town({ food: 360, wood: 220, gold: 150, stone: bill - 150 }, false);
  const mine = sim.entities.roster.liveResourcesByType('stone')[0]!;
  const finished = () => sim.entities.roster.buildings.some(e => e.ownerId === 0 && e.defId === 'castle' && e.isComplete);
  let miningCrew = 0;
  while (sim.tick < 5600 && !finished()) {
    sim.step();
    if (sim.tick % 30 === 0) miningCrew = Math.max(miningCrew,
      sim.entities.roster.liveGatherers.filter(w => w.ownerId === 0 && w.gatherTargetId === mine.id).length);
  }
  expect(miningCrew).toBeGreaterThanOrEqual(2);
  const report = sim.getMatchAnalytics();
  expect(report.players[0]!.resourcesCollected.stone).toBeGreaterThanOrEqual(150);
  expect(finished()).toBe(true);
  expect(report.heroicDossiers?.some(entry => entry.kind === 'citadel' && entry.ownerId === 0 &&
    entry.title.endsWith('帝国首堡'))).toBe(true);
});

it('banks earned food and gold through production decisions and reaches Imperial', () => {
  const bill = registry.ages.get('imperial')!.advanceCost;
  const sim = town({ food: bill.food - 200, wood: 250, gold: bill.gold - 140, stone: 100 }, true);
  while (sim.tick < 7200 && sim.players.get(0)!.age !== 'imperial') sim.step();
  expect(sim.players.get(0)!.age).toBe('imperial');
  const collected = sim.getMatchAnalytics().players[0]!.resourcesCollected;
  expect(collected.food).toBeGreaterThanOrEqual(200);
  expect(collected.gold).toBeGreaterThanOrEqual(140);
});

function piece(id: number, defId: string, action: VisibleEntityView['action'] = 'idle'): VisibleEntityView {
  const hp = registry.getEntity(defId).health?.maxHp ?? 1;
  return { id, defId, action, hp, maxHp: hp, ownerId: 0, x: 16000 + id * 20, y: 16000 };
}

function position(civId: string, entities: VisibleEntityView[], extra: Partial<PlayerView> = {}): PlayerView {
  return { tick: 0, playerId: 0, civId, age: 'castle', population: entities.length, populationCap: 90,
    mapWidth: 48, mapHeight: 48, exploredRatio: 0.5, resources: { food: 450, wood: 350, gold: 250, stone: 200 },
    ownEntities: [piece(1, 'town_center'), ...entities], visibleEnemies: [], visibleResources: [],
    visibleObjectives: [], economicPolicyId: 'agrarian', policyCooldownTicks: 0, researchedTechIds: [], ...extra };
}

it('does not infer wartime recruitment from a starting scout and an idle barracks', () => {
  const food = { ...piece(91, 'berry_bush'), ownerId: GAIA_PLAYER_ID, resourceRemaining: 200 };
  const crew = Array.from({ length: 6 }, (_, i) => ({ ...piece(10 + i, 'villager', 'gathering'), workTargetId: food.id }));
  const start = position('steppe_khanate', [...crew, piece(2, 'scout_cavalry')], {
    age: 'dark', visibleResources: [food], resources: { food: 125, wood: 10, gold: 100, stone: 150 },
    economicPolicyId: 'mercantile',
  });
  const idle = { ...start, ownEntities: [...start.ownEntities, piece(3, 'barracks')] };
  const raid = { ...idle, visibleEnemies: [51, 52, 53].map(id => ({ ...piece(id, 'knight'), ownerId: 1 })) };
  const policy = (view: PlayerView) => new HierarchicalAIController('standard', registry).decide(view)
    .find(c => c.type === 'set_economic_policy')?.policyId ?? view.economicPolicyId;
  expect(policy(start)).toBe('mercantile');
  expect(policy(idle)).toBe(policy(start));
  expect(policy(raid)).toBe('war_economy');
});

it('reconsiders agrarian when timber becomes the bottleneck within the same age', () => {
  const tree = { ...piece(90, 'oak_tree'), ownerId: GAIA_PLAYER_ID, resourceRemaining: 200 };
  const food = { ...piece(91, 'berry_bush'), ownerId: GAIA_PLAYER_ID, resourceRemaining: 200 };
  const workers = Array.from({ length: 12 }, (_, i) => ({ ...piece(2 + i, 'villager', 'gathering'),
    workTargetId: i < 6 ? tree.id : food.id }));
  const ai = brain();
  const view = position('steppe_khanate', workers, { age: 'feudal', visibleResources: [tree, food],
    resources: { food: 15, wood: 520, gold: 180, stone: 200 } });
  const policy = (v: PlayerView) => ai.decide(v).find(c => c.type === 'set_economic_policy')?.policyId ?? v.economicPolicyId;
  expect(policy(view)).toBe('agrarian');
  let nextDecision = 600;
  while (!ai.shouldDecide(nextDecision, 0)) nextDecision++;
  expect(policy({ ...view, tick: nextDecision, resources: { ...view.resources, food: 560, wood: 5 } })).not.toBe('agrarian');
});

it('orders conscription to reinforce an ongoing field engagement from ready yards', () => {
  const own = ['barracks', 'archery_range', 'stable'].map((id, i) => piece(2 + i, id));
  own.push(...Array.from({ length: 7 }, (_, i) =>
    ({ ...piece(10 + i, 'spearman', i < 2 ? 'attacking' : 'moving'), x: 31000 })));
  const enemies = Array.from({ length: 9 }, (_, i) => ({ ...piece(40 + i, 'knight', 'attacking'), ownerId: 1, x: 32000 }));
  const view = position('aegis_kingdom', own, { visibleEnemies: enemies, doctrineId: 'chivalry_charter', prestige: 90 });
  expect(brain().decide(view).find(c => c.type === 'enact_edict')?.edictId).toBe('edict_war_conscription');
});

it('adopts different permanent doctrines for cavalry and a fortified siege economy before mass recruitment', () => {
  const choice = (civId: string, yards: string[]) => brain().decide(position(civId,
    yards.map((id, i) => piece(10 + i, id)), { prestige: 60 })).find(c => c.type === 'adopt_doctrine')?.doctrineId;
  expect(choice('aegis_kingdom', ['stable'])).toBe('chivalry_charter');
  expect(choice('ironforge_guild', ['castle', 'siege_workshop', 'watch_tower'])).toBe('fortress_engineers');
});

it('invests in the missing ranged yard and trains its archers under a treaty', () => {
  const workers = Array.from({ length: 16 }, (_, i) => piece(10 + i, 'villager'));
  const owned = [piece(2, 'barracks'), piece(3, 'blacksmith'), piece(4, 'house'), ...workers];
  const cost = registry.getEntity('archery_range').cost!;
  const view = position('xuanyao_dynasty', owned, { age: 'feudal', treatyRemainingTicks: 5000,
    resources: { food: 180, wood: cost.wood, gold: 110, stone: 50 } });
  const orders = brain().decide(view);
  expect(orders.filter(c => c.type === 'build').map(c => c.buildingDefId)).toContain('archery_range');
  const open = { ...view, ownEntities: [...view.ownEntities, piece(50, 'archery_range')] };
  expect(brain().decide(open).filter(c => c.type === 'train' && c.buildingId === 50)
    .some(c => c.type === 'train' && registry.getEntity(c.unitDefId).tags.includes('archer'))).toBe(true);
});

it('values returning trade gold for the golden charter only with operating caravans', () => {
  const charter = (trading: boolean) => {
    const entities = [piece(2, 'market'), ...Array.from({ length: 4 }, (_, i) =>
      ({ ...piece(10 + i, 'trade_cart', trading ? 'trading' : 'idle'), tradeCargoResource: 'gold' as const }))];
    const view = position('crescent_sultanate', entities, { prestige: 80, doctrineId: 'grand_guild_league' });
    return brain().decide(view).find(c => c.type === 'enact_edict')?.edictId;
  };
  expect(charter(false)).not.toBe('edict_golden_charter');
  expect(charter(true)).toBe('edict_golden_charter');
});

it('keeps food policy at an idle market and adopts commerce once trade is working', () => {
  const market = piece(2, 'market');
  const farmers = Array.from({ length: 4 }, (_, i) =>
    ({ ...piece(10 + i, 'villager', 'returning'), carryType: 'food' as const, carryAmount: 12 }));
  const carts = Array.from({ length: 4 }, (_, i) => piece(20 + i, 'trade_cart'));
  const idle = position('crescent_sultanate', [market, ...farmers, ...carts], { age: 'feudal',
    resources: { food: 10, wood: 250, gold: 150, stone: 220 }, prosperityTier: 0 });
  const policy = (v: PlayerView) => brain().decide(v).find(c => c.type === 'set_economic_policy')?.policyId ?? v.economicPolicyId;
  expect(policy(idle)).toBe('agrarian');
  const working = carts.map(c => ({ ...c, action: 'trading' as const }));
  expect(policy({ ...idle, ownEntities: [piece(1, 'town_center'), market, ...farmers, ...working],
    resources: { ...idle.resources, food: 350 }, prosperityTier: 2 })).toBe('mercantile');
});

it('chooses commerce for an inland trade route and the maritime charter for an operating fishing port', () => {
  const town = [piece(2, 'market'), piece(3, 'barracks'), piece(4, 'stable'), piece(5, 'spearman'),
    piece(6, 'trade_cart', 'trading'), piece(7, 'trade_cart', 'trading')];
  const policy = (port: VisibleEntityView[]) => {
    const view = position('crescent_sultanate', [...town, ...port], { prosperityTier: 1 });
    return brain().decide(view).find(c => c.type === 'set_economic_policy')?.policyId;
  };
  const dock = piece(8, 'dock');
  expect(policy([])).toBe('mercantile');
  expect(policy([{ ...dock, constructionProgress: 0.5 }])).toBe('mercantile');
  expect(policy([dock, piece(9, 'fishing_boat', 'gathering')])).toBe('maritime_charter');
});
