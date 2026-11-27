import { expect, it } from 'vitest';
import { FogState, GAIA_PLAYER_ID, type AgeId, type MapEntityPlacement, type PlayerView, type SimCommand,
  type VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { ResourceMemory } from '../src/ai/resource-memory.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = () => new HierarchicalAIController('grandmaster', registry);
const gaia = GAIA_PLAYER_ID;
const zero = { food: 0, wood: 0, gold: 0, stone: 0 };
const place = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const group = (defId: string, count: number, x: number, y: number) =>
  Array.from({ length: count }, (_, i) => place(defId, 0, x + i % 4, y + Math.floor(i / 4)));

function field(placements: MapEntityPlacement[], age: AgeId = 'imperial', civ = 'aegis_kingdom') {
  const width = 52, height = 42;
  const sim = new SimEngine(registry, {
    seed: 120, map: { formatVersion: 1, templateId: 'open_plains', id: 'field', name: 'Field', seed: 120,
      width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(1),
      playerStarts: [], triggers: [], placements: [place('town_center', 0, 4, 14), ...placements] },
    players: [civ, 'aegis_kingdom'].map((civId, id) => ({ playerId: id, name: civId, civId, isAI: false, team: id, colorIndex: id })),
  });
  sim.players.get(0)!.age = age;
  sim.players.get(0)!.resources = { ...zero };
  return sim;
}

function entity(id: number, defId: string, tx: number, ty: number, ownerId = gaia): VisibleEntityView {
  const def = registry.getEntity(defId);
  const hp = def.health?.maxHp ?? 1;
  return { id, defId, ownerId, x: tx * 1000 + 500, y: ty * 1000 + 500, hp, maxHp: hp, action: 'idle',
    resourceRemaining: def.resourceNode?.initialAmount };
}

function townView(): PlayerView {
  return { tick: 0, mapWidth: 52, mapHeight: 42, playerId: 0, civId: 'frostwolf_jarldom', age: 'feudal',
    resources: { ...zero }, population: 0, populationCap: 0, exploredRatio: 0.5,
    ownEntities: [entity(1, 'town_center', 6, 16, 0)], visibleResources: [], visibleEnemies: [] };
}

// Independent reference: compare each tile with the observed sources of sight. Remember
// stationary deposits exactly as last seen, while never retaining moving wildlife.
function slowObservation(view: PlayerView, memory: Map<number, VisibleEntityView>) {
  const observed = (node: VisibleEntityView) => view.ownEntities.some(eye => {
    const d = registry.entities.get(eye.defId);
    if (!d || d.visionRadiusTiles <= 0 || eye.action === 'dead') return false;
    const shrink = view.tick > 0 && view.tick % 2 === 0 && (d.locomotion || d.tags.includes('herdable'));
    const r = d.visionRadiusTiles - (shrink ? 2 : 0);
    const dx = Math.floor(eye.x / 1000) - Math.floor(node.x / 1000);
    const dy = Math.floor(eye.y / 1000) - Math.floor(node.y / 1000);
    return r >= 0 && dx * dx + dy * dy <= r * r;
  });
  const own = new Set(view.ownEntities.map(u => u.id)), result = new Map<number, VisibleEntityView>();
  for (const e of view.visibleResources) {
    const d = registry.entities.get(e.defId);
    if (own.has(e.id) || (d?.wildlifeBehavior && !observed(e))) continue;
    if (e.ownerId === gaia && d?.resourceNode) {
      if (!observed(e) || (e.resourceRemaining ?? 0) <= 0) continue;
      if (!d.locomotion && !d.wildlifeBehavior && !d.tags.includes('herdable') && !d.tags.includes('huntable')) {
        memory.set(e.id, { ...e });
      }
    }
    result.set(e.id, e);
  }
  for (const e of memory.values()) {
    if (result.has(e.id)) continue;
    if (own.has(e.id) || observed(e)) memory.delete(e.id);
    else result.set(e.id, e);
  }
  return [...result.values()].sort((a, b) => a.id - b.id);
}

it('matches the original visibility scan across disk edges, stale eyes, mutable deposits and ownership changes', () => {
  const base = townView();
  const trees = Array.from({ length: 180 }, (_, i) => entity(400 + i, 'oak_tree', i % 18, Math.floor(i / 18)));
  const deer = entity(50, 'deer', 8, 5), wolf = entity(49, 'gray_wolf', 11, 4);
  const school = entity(53, 'shore_fish', 2, 2), sheep = entity(51, 'sheep', 5, 5);
  const tc = entity(1, 'town_center', 0, 0, 0);
  const actual = new ResourceMemory(), reference = new Map<number, VisibleEntityView>();
  for (let tick = 0; tick < 18; tick++) {
    const x = tick < 5 ? tick : tick < 10 ? 39 : 13 - (tick - 10);
    const scout = entity(2, 'scout_cavalry', x, 5, 0);
    const ownedSheep = { ...sheep, ownerId: 0 };
    const eyes = tick < 3 ? [tc, scout] : tick < 13 ? [scout, ownedSheep] : [scout, { ...tc, action: 'dead' as const }];
    if (tick === 6) { trees[2]!.resourceRemaining = 0; trees[15]!.resourceRemaining = 5; }
    const resources = [...(tick % 3 === 1 ? trees.filter((_, i) => i % 3) : trees), sheep, school, deer, wolf].reverse();
    const view = { ...base, tick, ownEntities: eyes, visibleResources: resources };
    expect(actual.observe(view, registry.entities), 'tick ' + tick).toEqual(slowObservation(view, reference));
  }
});

it('opens a market above the old food and wood thresholds, buys the Imperial food deficit and pays for the advance', () => {
  const sim = field([place('town_center', 1, 43, 30), place('monastery', 0, 8, 6), place('siege_workshop', 0, 13, 7),
    ...[2, 6, 10, 14, 18].map(x => place('house', 0, x, 24)), ...group('villager', 24, 9, 13)],
  'castle', 'crescent_sultanate');
  const player = sim.players.get(0)!;
  player.resources = { food: 1309, wood: 930, gold: 6500, stone: 0 };
  sim.setAIController(0, brain());
  const paid = () => player.age === 'imperial' || sim.entities.roster.buildings.some(e => e.ownerId === 0 &&
    (e.productionQueue.some(job => job.kind === 'age') ||
      registry.ages.get('imperial')!.branches.some(b => b.landmarkBuildingId === e.defId)));
  while (sim.tick < 2400 && !paid()) sim.step();
  const log = sim.exportReplay().commandLog.flatMap(b => b.commands);
  const open = log.findIndex(c => c.type === 'build' && registry.getEntity(c.buildingDefId).tags.includes('market'));
  const buy = log.findIndex(c => c.type === 'market_trade' && c.action === 'buy' && c.resource === 'food');
  const advance = log.findIndex(c => c.type === 'advance_age' && c.targetAge === 'imperial');
  expect(open).toBeGreaterThanOrEqual(0);
  expect(buy).toBeGreaterThan(open);
  expect(advance).toBeGreaterThan(buy);
  expect(paid()).toBe(true);
});

it('buys stone for an Imperial siege economy even with two town centers and abundant food and timber', () => {
  const sim = field([place('town_center', 1, 44, 34), place('town_center', 0, 17, 25),
    place('market', 0, 13, 12), ...group('knight', 20, 10, 19), ...group('villager', 12, 4, 9)]);
  const player = sim.players.get(0)!;
  player.resources = { food: 2400, wood: 2100, gold: 11000, stone: 0 };
  const commands = brain().decide(sim.getPlayerView(0));
  expect(commands).toContainEqual(expect.objectContaining({ type: 'market_trade', resource: 'stone', action: 'buy' }));
  sim.step(commands);
  expect(player.resources.stone).toBeGreaterThan(0);
  expect(player.resources.gold).toBeLessThan(11000);
});

it('uses spare military population while a paid Imperial advance is still underway', () => {
  const camp = entity(3, 'war_camp', 10, 16, 0);
  const army = Array.from({ length: 48 }, (_, i) => entity(10 + i, 'militia', 12 + i % 8, 18 + Math.floor(i / 8), 0));
  const view: PlayerView = { ...townView(), age: 'castle', population: 48, populationCap: 85,
    resources: { food: 900, wood: 600, gold: 800, stone: 0 },
    ownEntities: [entity(1, 'town_center', 6, 16, 0), camp, ...army] };
  const trained = expect.objectContaining({ type: 'train', buildingId: camp.id });
  expect(brain().decide(view)).not.toContainEqual(trained);
  const landmark = registry.getAge('imperial').branches.find(branch => branch.landmarkBuildingId)!.landmarkBuildingId!;
  const foundation = { ...entity(80, landmark, 9, 9, 0), constructionProgress: 0.25 };
  expect(brain().decide({ ...view, ownEntities: [...view.ownEntities, foundation] })).toContainEqual(trained);
});

it('limits Frostwolf forward foundations by age, crew, reserve and the number already paid for', () => {
  const base = townView();
  const soldiers = [entity(12, 'militia', 27, 16, 0), entity(13, 'militia', 28, 16, 0)];
  const villagers = Array.from({ length: 12 }, (_, i) => entity(30 + i, 'villager', 8 + i % 4, 16 + Math.floor(i / 4), 0));
  const yards = [entity(52, 'barracks', 23, 14, 0), entity(53, 'barracks', 13, 26, 0)];
  const towers = [entity(54, 'outpost', 13, 21, 0), entity(55, 'outpost', 13, 32, 0)];
  const orders = (age: AgeId, sites: VisibleEntityView[], workers = 12, wood = 1200) => {
    const view: PlayerView = { ...base, age, populationCap: 90, population: workers + soldiers.length,
      resources: { food: 300, wood, gold: 80, stone: 200 },
      ownEntities: [...base.ownEntities, ...soldiers, ...villagers.slice(0, workers), ...sites],
      visibleEnemies: [entity(60, 'villager', 31, 16, 1)] };
    return brain().decide(view).filter(c => c.type === 'build' && c.builderIds.some(id => soldiers.some(s => s.id === id)));
  };
  const outpost = expect.objectContaining({ type: 'build', buildingDefId: 'outpost' });
  expect(orders('dark', [])).toEqual([]);
  expect(orders('feudal', [], 11)).toEqual([]);
  expect(orders('feudal', yards, 12, registry.getEntity('outpost').cost!.wood + 199)).toEqual([]);
  expect(orders('feudal', [...yards, { ...towers[1]!, constructionProgress: 0.2 }])).toEqual([]);
  expect(orders('feudal', [...yards, towers[0]!])).toContainEqual(outpost);
  expect(orders('feudal', [...yards, ...towers])).toEqual([]);
});

it('sweeps distinct fog sectors with independent squads and conquers the hidden producer and worker', () => {
  const sim = field([place('barracks', 1, 14, 15), place('barracks', 1, 37, 30), place('villager', 1, 40, 29),
    ...group('knight', 20, 8, 13)], 'castle', 'steppe_khanate');
  const oldBase = sim.entities.roster.buildings.find(e => e.ownerId === 1 && e.tileX === 14)!;
  oldBase.hp = 80; // The fixture starts during the fall of the first base.
  const initial = sim.getPlayerView(0);
  expect(initial.visibleEnemies.map(e => e.id)).toEqual([oldBase.id]);
  let squads = 0;
  const seen = new Set<number>();
  const ai = brain();
  sim.setAIController(0, { id: ai.id, difficulty: ai.difficulty, shouldDecide: t => ai.shouldDecide(t, 0),
    decide(view) {
      const commands = ai.decide(view);
      for (const e of view.visibleEnemies) seen.add(e.id);
      if (!view.visibleEnemies.length && oldBase.hp <= 0) {
        const searches = commands.filter(c => c.type === 'attack_move' && c.entityIds.length >= 2 && c.entityIds.length <= 5);
        const assigned = searches.flatMap(c => c.type === 'attack_move' ? c.entityIds : []);
        expect(new Set(assigned).size).toBe(assigned.length);
        const targets = new Set(searches.flatMap(c => c.type === 'attack_move' ? [c.target.x + ',' + c.target.y] : []));
        squads = Math.max(squads, targets.size);
      }
      for (const c of commands) if (c.type === 'attack_target') expect(view.visibleEnemies.some(e => e.id === c.targetEntityId)).toBe(true);
      return commands;
    } });
  while (sim.tick < 3200 && !sim.officialResult) sim.step();
  expect(squads).toBeGreaterThanOrEqual(2);
  expect(seen.size).toBeGreaterThanOrEqual(3);
  expect(sim.officialResult).toMatchObject({ reason: 'conquest', winnerTeam: 0 });
});

it('lets an escorted trebuchet fire on a visible producer while older counter-siege artillery is outside escort range', () => {
  const sim = field([place('springald', 0, 11, 14), ...group('spearman', 4, 10, 13),
    place('trebuchet', 0, 23, 16), ...group('spearman', 5, 21, 18),
    place('barracks', 1, 31, 15), place('house', 1, 30, 21), place('scout_cavalry', 0, 27, 19)]);
  const v = sim.getPlayerView(0), gun = v.ownEntities.find(e => e.defId === 'trebuchet')!;
  const counter = v.ownEntities.find(e => e.defId === 'springald')!;
  const target = v.visibleEnemies.find(e => e.defId === 'barracks')!;
  expect(target).toBeDefined();
  expect(counter.id).toBeLessThan(gun.id);
  expect(gun.x - counter.x).toBeGreaterThan(6500);
  const ai = brain();
  const orders: SimCommand[] = [];
  // Hold the dispositions through the first few observations: the manual-fire stance
  // and its safety stop each consume a decision before the firing order is available.
  for (const tick of [0, 10, 20, 30, 40]) orders.push(...ai.decide({ ...v, tick }));
  expect(orders).toContainEqual(expect.objectContaining({ type: 'attack_target', entityIds: [gun.id], targetEntityId: target.id }));
});

it.each([[40, 40], [41, 50]])('starts the opening crew after F6 at tick %i on its first decision at tick %i', (tick, firstDecision) => {
  const sim = field([place('town_center', 1, 44, 33), place('berry_bush', gaia, 10, 16),
    place('oak_tree', gaia, 7, 19), ...group('villager', 3, 6, 18)], 'dark');
  const player = sim.players.get(0)!;
  player.resources = { ...zero, food: 120, wood: 80 };
  while (sim.tick < tick) sim.step();
  const crew = sim.entities.roster.units.filter(e => e.ownerId === 0 && e.defId === 'villager');
  expect(crew.map(w => w.action)).toEqual(['idle', 'idle', 'idle']);
  const view = sim.getPlayerView(0);
  const tree = view.visibleResources.find(e => e.defId === 'oak_tree')!;
  const berries = view.visibleResources.find(e => e.defId === 'berry_bush')!;
  sim.step([{ type: 'set_player_autopilot', playerId: 0, enabled: true, difficulty: 'grandmaster', mode: 'full' }]);
  while (sim.tick <= firstDecision) {
    expect(crew.every(w => w.action === 'idle')).toBe(true);
    sim.step();
  }
  expect(crew.map(w => w.gatherTargetId).sort()).toEqual([berries.id, berries.id, tree.id].sort());
  const center = sim.entities.roster.buildings.find(e => e.ownerId === 0 && e.defId === 'town_center')!;
  expect(center.productionQueue.some(order => order.kind === 'unit' && order.id === 'villager')).toBe(true);
});

it('seeds a takeover with explored static resources and forgets an exhausted mine only when revisited', () => {
  const sim = field([place('town_center', 1, 44, 33), place('scout_cavalry', 0, 22, 17),
    place('gold_mine', gaia, 24, 18), place('deer', gaia, 25, 21)], 'castle');
  const initial = sim.getPlayerView(0);
  const mine = initial.visibleResources.find(e => e.defId === 'gold_mine')!;
  const scout = initial.ownEntities.find(e => e.defId === 'scout_cavalry')!;
  expect(initial.visibleResources.some(e => e.defId === 'deer')).toBe(true);
  sim.step([{ type: 'move', playerId: 0, entityIds: [scout.id], target: { x: 15_500, y: 6000 } }]);
  while (sim.tick < 120) sim.step();
  const midgame = sim.getPlayerView(0);
  const tileX = Math.floor(mine.x / 1000), tileY = Math.floor(mine.y / 1000);
  expect(sim.fog.getPlayerGrid(0)[tileY * midgame.mapWidth + tileX]).toBe(FogState.EXPLORED);
  expect(midgame.visibleResources.some(e => e.id === mine.id)).toBe(true);
  const memory = new ResourceMemory();
  expect(memory.observe(midgame, registry.entities)).toContainEqual(mine);
  const changed = { ...mine, resourceRemaining: 1 };
  expect(memory.observe({ ...midgame, tick: 129, visibleResources: [changed] }, registry.entities)).toContainEqual(mine);
  expect(memory.observe({ ...midgame, tick: 130, visibleResources: [] }, registry.entities)).toContainEqual(mine);
  const revisited = { ...midgame, tick: 131, ownEntities: [{ ...scout, x: mine.x, y: mine.y }], visibleResources: [] };
  expect(memory.observe(revisited, registry.entities)).not.toContainEqual(mine);
});

it('puts idle workers on remembered ore immediately and takes over untracked approaches after forty ticks', () => {
  const idle = entity(2, 'villager', 8, 18, 0), onApproach = entity(3, 'villager', 9, 18, 0);
  const gold = entity(7, 'gold_mine', 22, 18);
  const view: PlayerView = { ...townView(), tick: 600, age: 'castle', population: 2, populationCap: 8,
    ownEntities: [...townView().ownEntities, idle, { ...onApproach, action: 'gathering' }],
    visibleResources: [gold] };
  const ai = brain();
  const gatherers = (state: PlayerView) => ai.decide(state).flatMap(c =>
    c.type === 'gather' && c.resourceEntityId === gold.id ? c.entityIds : []);
  expect(gatherers(view)).toEqual([idle.id]);
  expect(gatherers({ ...view, tick: 630 })).not.toContain(onApproach.id);
  expect(gatherers({ ...view, tick: 640 })).toContain(onApproach.id);
});

it.each([false, true])('sends a real relief column across fifty tiles in a 3v3 (nearer distraction: %s)', distraction => {
  const width = 96;
  const sim = new SimEngine(registry, {
    seed: 123, map: { formatVersion: 1, id: 'relief', name: 'Relief', seed: 123, templateId: 'open_plains',
      width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
      playerStarts: [], triggers: [], placements: [
        place('town_center', 0, 8, 8), place('town_center', 1, 60, 8), place('town_center', 2, 8, 84),
        place('town_center', 3, 79, 11), place('town_center', 4, 84, 46), place('town_center', 5, 84, 83),
        place('knight', 3, 62, 14), place('knight', 3, 63, 15),
        ...Array.from({ length: 18 }, (_, i) => place('spearman', 0, 15 + i % 5, 8 + Math.floor(i / 5))),
        ...(distraction ? [place('house', 4, 19, 11)] : []),
      ] },
    players: Array.from({ length: 6 }, (_, i) => ({ playerId: i, team: Math.floor(i / 3), civId: 'aegis_kingdom',
      name: String(i), isAI: false, colorIndex: i })),
  });
  const player = sim.players.get(0)!;
  player.age = 'castle';
  player.resources = { ...zero };
  const ally = sim.entities.roster.buildings.find(e => e.ownerId === 1)!;
  const raiders = sim.entities.roster.units.filter(e => e.ownerId === 3);
  sim.step([{ type: 'attack_target', playerId: 3, targetEntityId: ally.id, entityIds: raiders.map(u => u.id) }]);
  while (sim.tick < 10) sim.step();
  const view = sim.getPlayerView(0);
  const attack = view.visibleEnemies.filter(e => e.ownerId === 3 && e.action === 'attacking');
  expect(attack).not.toHaveLength(0);
  if (distraction) expect(view.visibleEnemies.some(e => e.ownerId === 4)).toBe(true);
  expect(attack.every(e => e.x - view.ownEntities[0]!.x >= 50_000)).toBe(true);
  expect(attack.every(e => view.ownEntities.every(own => (own.x - e.x) ** 2 + (own.y - e.y) ** 2 >
    (registry.getEntity(own.defId).visionRadiusTiles * 1000) ** 2))).toBe(true);
  const memory = new ScoutMemory();
  memory.observe(view, player.resolvedDefs, registry.entities);
  const rescue = memory.campaignObjective;
  expect(attack.map(e => e.id)).toContain(rescue?.id);
  const ai = brain();
  sim.setAIController(0, ai);
  sim.step();
  const orders = sim.exportReplay().commandLog.flatMap(bundle => bundle.commands);
  expect(orders).toContainEqual(expect.objectContaining({ type: 'attack_move', target: { x: rescue!.x, y: rescue!.y } }));
});

it('places an actual domestic partner market at least fourteen tiles from the hub', () => {
  const sim = field([place('town_center', 1, 44, 33), place('caravanserai_palace', 0, 17, 14),
    place('house', 0, 10, 18), ...group('villager', 6, 2, 10)], 'feudal', 'crescent_sultanate');
  sim.players.get(0)!.resources = { ...zero, food: 650, wood: 500 };
  const hub = sim.entities.roster.buildings.find(e => e.defId === 'caravanserai_palace')!;
  const orders = brain().decide(sim.getPlayerView(0));
  expect(orders).toContainEqual(expect.objectContaining({ type: 'build', buildingDefId: 'market' }));
  sim.step(orders);
  const partner = sim.entities.roster.buildings.find(e => e.ownerId === 0 && e.defId === 'market');
  expect(partner).toBeDefined();
  expect((partner!.x - hub.x) ** 2 + (partner!.y - hub.y) ** 2).toBeGreaterThanOrEqual(14_000 ** 2);
});

it('declines a seven-tile domestic route and uses an eight-tile origin even when a shorter market is closer', () => {
  const placements = [place('town_center', 1, 44, 33), place('caravanserai_palace', 0, 17, 14),
    place('market', 0, 24, 14), place('trade_cart', 0, 25, 17)];
  const short = field(placements, 'feudal', 'crescent_sultanate');
  expect(brain().decide(short.getPlayerView(0)).some(c => c.type === 'trade')).toBe(false);
  const legal = field([...placements, place('market', 0, 9, 14)], 'feudal', 'crescent_sultanate');
  const hub = legal.entities.roster.buildings.find(e => e.defId === 'caravanserai_palace')!;
  const home = legal.entities.roster.buildings.find(e => e.defId === 'market' && e.tileX === 9)!;
  const cart = legal.entities.roster.units.find(e => e.defId === 'trade_cart')!;
  const orders = brain().decide(legal.getPlayerView(0));
  expect(orders).toContainEqual({ type: 'trade', playerId: 0, entityIds: [cart.id], targetMarketId: hub.id });
  legal.step(orders);
  expect(cart).toMatchObject({ action: 'trading', tradeHomeMarketId: home.id, tradeRemoteMarketId: hub.id });
});
