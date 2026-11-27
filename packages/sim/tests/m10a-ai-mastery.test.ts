import { expect, it, vi } from 'vitest';
import { GAIA_PLAYER_ID, type AIDifficulty, type MapEntityPlacement, type PlayerView,
  type VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES } from '../src/ai/ai-context.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = (level: AIDifficulty = 'grandmaster') => new HierarchicalAIController(level, registry);
const civ = 'crescent_sultanate';
const gaia = GAIA_PLAYER_ID;

function piece(id: number, defId: string, x: number, y: number, ownerId = 0): VisibleEntityView {
  const def = registry.getEntity(defId), hp = def.health?.maxHp ?? 1;
  return { id, defId, ownerId, x, y, hp, maxHp: hp, action: 'idle', resourceRemaining: def.resourceNode?.initialAmount };
}

const home = piece(1, 'town_center', 13000, 13000);
function view(own: VisibleEntityView[], fields: Partial<PlayerView> = {}): PlayerView {
  return { tick: 0, playerId: 0, civId: civ, age: 'castle', population: own.length, populationCap: 80,
    mapWidth: 48, mapHeight: 48, exploredRatio: 0.5, resources: { food: 0, wood: 0, gold: 0, stone: 0 },
    ownEntities: [home, ...own], visibleEnemies: [], visibleResources: [], visibleObjectives: [],
    economicPolicyId: 'agrarian', policyCooldownTicks: 0, researchedTechIds: [], ...fields };
}

function place(defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement {
  return { defId, ownerId, tileX, tileY, facingMilliDeg: 0 };
}

function field(extra: MapEntityPlacement[] = []) {
  const width = 36;
  return new SimEngine(registry, {
    seed: 84, players: [0, 1].map(id => ({ playerId: id, civId: civ, team: id, colorIndex: id, name: String(id), isAI: false })),
    map: { formatVersion: 1, id: 'mastery', name: 'Mastery', seed: 84, templateId: 'open_plains',
      width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
      playerStarts: [], triggers: [], placements: [place('town_center', 0, 7, 10), place('town_center', 1, 29, 29), ...extra] },
  });
}

it('skips player views at the declared cadence and replays the identical nonempty command stream', () => {
  for (const level of ['casual', 'standard', 'hard', 'grandmaster'] as const) {
    const ai = brain(level), cadence = DIFFICULTIES[level].cadence;
    const ticks = Array.from({ length: cadence * 2 + 1 }, (_, t) => t);
    expect(ticks.filter(t => ai.shouldDecide(t))).toEqual([0, cadence, 2 * cadence]);
  }
  const placements = [place('villager', 0, 11, 12), place('berry_bush', gaia, 12, 12)];
  const fast = field(placements), polled = field(placements), replay = field(placements);
  const live = brain('hard'), unhinted = brain('hard');
  fast.setAIController(0, live);
  polled.setAIController(0, { id: live.id, difficulty: unhinted.difficulty, decide: v => unhinted.decide(v) });
  const fastViews = vi.spyOn(fast, 'getPlayerView'), slowViews = vi.spyOn(polled, 'getPlayerView');
  const ticks = DIFFICULTIES.hard.cadence * 4;
  for (let t = 0; t < ticks; t++) { fast.step(); polled.step(); }
  expect(fastViews).toHaveBeenCalledTimes(4);
  expect(slowViews).toHaveBeenCalledTimes(ticks);
  const log = fast.exportReplay().commandLog;
  expect(log.some(frame => frame.commands.length)).toBe(true);
  expect(log).toEqual(polled.exportReplay().commandLog);
  for (let t = 0; t < ticks; t++) replay.step(log.find(frame => frame.tick === t)?.commands);
  expect([polled.computeStateHash(), replay.computeStateHash()]).toEqual([fast.computeStateHash(), fast.computeStateHash()]);
});

it('switches from a trading economy to war and back after the cooldown on standard', () => {
  const ai = brain('standard'), market = piece(2, 'market', 11000, 16000);
  const peace = view([market], { prosperityTier: 2, age: 'feudal' });
  const policy = (state: PlayerView) => ai.decide(state).find(c => c.type === 'set_economic_policy')?.policyId;
  const invasion = [0, 1, 2].map(i => piece(90 + i, 'knight', 16300, 13700 + i * 400, 1));
  expect(policy(peace)).toBe('mercantile');
  const crisis = { ...peace, economicPolicyId: 'mercantile', visibleEnemies: invasion };
  expect(policy({ ...crisis, tick: 30, policyCooldownTicks: 2 })).toBeUndefined();
  expect(policy({ ...crisis, tick: 600 })).toBe('war_economy');
  expect(policy({ ...peace, tick: 1830, economicPolicyId: 'war_economy' })).toBe('mercantile');
  expect(policy({ ...view([], { age: 'feudal' }), tick: 2460, economicPolicyId: 'mercantile' })).toBe('agrarian');
  expect(brain('casual').decide(crisis).some(c => c.type === 'set_economic_policy')).toBe(false);
});

it('adopts a Castle doctrine for the fielded army only when its prestige cost can be paid', () => {
  for (const [unit, doctrine] of [['knight', 'chivalry_charter'], ['battering_ram', 'fortress_engineers'],
    ['archer', 'grand_guild_league']] as const) {
    const cost = registry.doctrines.get(doctrine)!.prestigeCost;
    const state = view(Array.from({ length: 8 }, (_, i) => piece(10 + i, unit, 12000 + i * 200, 17000)),
      { prestige: cost });
    const choose = (fields: Partial<PlayerView>) => brain().decide({ ...state, ...fields }).find(c => c.type === 'adopt_doctrine');
    expect(choose({})?.doctrineId).toBe(doctrine);
    expect(choose({ age: 'feudal' })).toBeUndefined();
    expect(choose({ prestige: cost - 1 })).toBeUndefined();
    expect(choose({ doctrineId: doctrine })).toBeUndefined();
  }
});

it('places the physical age landmark 4–8 tiles from the TC, away from a visible raiding force', () => {
  const extras = [place('house', 0, 7, 7), place('barracks', 0, 13, 5),
    ...Array.from({ length: 12 }, (_, i) => place('villager', 0, 5 + i % 3, 13 + Math.floor(i / 3))),
    ...Array.from({ length: 3 }, (_, i) => place('scout_cavalry', 1, 15, 10 + i))];
  const sim = field(extras), player = sim.players.get(0)!;
  player.resources = { food: 550, wood: 0, gold: 0, stone: 0 };
  const start = sim.getPlayerView(0), ai = brain('hard');
  expect(start.visibleEnemies).toHaveLength(3);
  const orders = ai.decide(start), order = orders.find(c => c.type === 'advance_age');
  expect(order?.landmarkTile).toBeDefined();
  const branch = registry.ages.get('feudal')!.branches.find(b => b.id === order!.branchId)!;
  expect(branch.focus).toBe('military');
  const def = registry.getEntity(branch.landmarkBuildingId!), tile = order!.landmarkTile!;
  const dx = tile.x * 1000 + def.footprint.tilesX! * 500 - start.ownEntities[0]!.x;
  const dy = tile.y * 1000 + def.footprint.tilesY! * 500 - start.ownEntities[0]!.y;
  expect(dx).toBeLessThan(0);
  expect(dx * dx + dy * dy).toBeGreaterThanOrEqual(4000 ** 2);
  expect(dx * dx + dy * dy).toBeLessThanOrEqual(8000 ** 2);
  expect(new Set(order!.builderIds).size).toBeGreaterThanOrEqual(2);
  expect(order!.builderIds!.length).toBeLessThanOrEqual(4);
  sim.step(orders);
  expect(sim.getPlayerView(0).ownEntities.some(e => e.defId === def.id && (e.constructionProgress ?? 1) < 1)).toBe(true);
});

it('chooses an army specialization once across two blacksmiths and honors completed choices on takeover', () => {
  const alternatives = ['spec_heavy_phalanx', 'spec_swift_raiders'];
  const smith = registry.getEntity('blacksmith').production!;
  const known = [...registry.techs.values()].filter(t => !t.exclusiveGroup && t.age !== 'imperial' &&
    (smith.researchableIds.includes(t.id) || t.researchedAtIds.includes('blacksmith'))).map(t => t.id);
  const buildings = [piece(2, 'blacksmith', 9500, 16500), piece(3, 'blacksmith', 9500, 20500)];
  function situation(unit: string) {
    return view([...buildings, ...Array.from({ length: 12 }, (_, i) => piece(10 + i, unit, 11000 + 200 * i, 17500))],
      { researchedTechIds: known, resources: { food: 1000, wood: 0, gold: 900, stone: 0 } });
  }
  for (const [unit, best] of [['militia', alternatives[0]!], ['knight', alternatives[1]!]] as const) {
    const state = situation(unit), ai = brain();
    const research = (controller: HierarchicalAIController, v: PlayerView) =>
      controller.decide(v).filter(c => c.type === 'research').map(c => c.techId);
    expect(research(ai, state)).toEqual([best]);
    expect(research(ai, { ...state, tick: 40 })).toEqual([]);
    expect(research(brain(), { ...state, researchedTechIds: [...known, best] })).toEqual([]);
  }
});

it('diverts part of an active caravan to scarce timber and restores gold after recovery', () => {
  const carts = Array.from({ length: 4 }, (_, i) => ({ ...piece(10 + i, 'trade_cart', 16500, 16500 + i * 150),
    action: 'trading' as const, tradeCargoResource: 'gold' as const }));
  const market = piece(2, 'market', 9500, 15500), ai = brain('standard');
  const state = view([market, ...carts], { resources: { food: 380, wood: 0, gold: 650, stone: 260 } });
  const diverted = ai.decide(state).filter(c => c.type === 'set_trade_cargo')
    .filter(c => c.resource === 'wood').flatMap(c => c.entityIds);
  expect(diverted.length).toBeGreaterThan(0);
  expect(diverted.length).toBeLessThan(carts.length);
  const own = carts.map(c => ({ ...c, tradeCargoResource: diverted.includes(c.id) ? 'wood' as const : 'gold' as const }));
  const recovery = ai.decide({ ...state, tick: 630, ownEntities: [home, market, ...own],
    resources: { food: 400, wood: 580, gold: 140, stone: 200 } });
  const restored = recovery.filter(c => c.type === 'set_trade_cargo')
    .filter(c => c.resource === 'gold').flatMap(c => c.entityIds);
  expect(restored.sort()).toEqual(diverted.sort());
});

it('captures a visible waystation from outside its radius and opens a trade route to it', () => {
  const sim = field([place('market', 0, 8, 16), place('trade_cart', 0, 11, 16),
    ...[0, 1, 2, 3].map(i => place('militia', 0, 15, 11 + i)), place('trade_waystation', gaia, 20, 12)]);
  const ai = brain(), start = sim.getPlayerView(0);
  const station = start.visibleObjectives!.find(e => e.defId === 'trade_waystation')!;
  expect(station).toBeDefined();
  expect(start.ownEntities.filter(e => e.defId === 'militia').every(e => (e.x - station.x) ** 2 + (e.y - station.y) ** 2 > 4500 ** 2)).toBe(true);
  const cart = start.ownEntities.find(e => e.defId === 'trade_cart')!;
  sim.setAIController(0, ai);
  for (let t = 0; t < 400 && (sim.entities.get(station.id)!.waystationOwnerId !== 0 ||
      sim.entities.get(cart.id)!.tradeRemoteMarketId !== station.id); t++) sim.step();
  expect(sim.entities.get(station.id)!.waystationOwnerId).toBe(0);
  expect(sim.entities.get(cart.id)!.tradeRemoteMarketId).toBe(station.id);
});

it('prefers a slightly farther 180% mine, then takes the safe vein when the rich face is guarded', () => {
  const worker = piece(10, 'villager', 13100, 14800);
  for (const material of ['gold', 'stone']) {
    const nearby = piece(80, material + '_mine', 9500, 13500, gaia);
    const rich = piece(81, 'rich_' + material + '_mine', 18000, 13500, gaia);
    expect(registry.getEntity(rich.defId).gatherRateMultiplierPct).toBe(180);
    const decide = (enemies: VisibleEntityView[]) => brain('standard').decide(view([worker], {
      visibleResources: [nearby, rich], visibleEnemies: enemies,
    })).find(c => c.type === 'gather' && c.entityIds.includes(worker.id));
    expect(decide([])).toMatchObject({ resourceEntityId: rich.id });
    expect(decide([piece(90, 'knight', rich.x + 100, rich.y, 1)])).toMatchObject({ resourceEntityId: nearby.id });
  }
});

it('adds a distinct building inside the prosperity radius when local houses have exhausted their score', () => {
  const houses = [[4, 10], [4, 13], [6, 6], [9, 6]].map(([x, y]) => place('house', 0, x!, y!));
  const villagers = Array.from({ length: 8 }, (_, i) => place('villager', 0, 11 + i % 3, 13 + Math.floor(i / 3)));
  const sim = field([...houses, ...villagers, place('market', 0, 11, 7), place('barracks', 0, 3, 15),
    place('berry_bush', gaia, 12, 17), place('oak_tree', gaia, 14, 15)]);
  sim.step([{ type: 'debug_set_age', playerId: 0, age: 'feudal' }]);
  const player = sim.players.get(0)!, ai = brain();
  player.resources = { food: 250, wood: 550, gold: 0, stone: 0 };
  const town = sim.getPlayerView(0).ownEntities.find(e => e.defId === 'town_center')!;
  const originalKinds = new Set(sim.getPlayerView(0).ownEntities.map(e => e.defId));
  sim.setAIController(0, ai);
  for (let tick = 0; tick < 350 && player.prosperityTier! < 2; tick++) sim.step();
  expect(player.prosperityTier).toBeGreaterThanOrEqual(2);
  const districts = sim.getPlayerView(0).ownEntities.filter(e => !originalKinds.has(e.defId) &&
    registry.getEntity(e.defId).prosperityPoints && (e.constructionProgress ?? 1) >= 1 &&
    (e.x - town.x) ** 2 + (e.y - town.y) ** 2 <= 9000 ** 2);
  expect(districts.length).toBeGreaterThan(0);
});
