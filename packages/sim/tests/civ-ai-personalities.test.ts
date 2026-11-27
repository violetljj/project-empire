import { expect, it } from 'vitest';
import {
  CivAIProfileSchema, GAIA_PLAYER_ID, type AIDifficulty, type CivAIProfile,
  type PlayerView, type SimCommand, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { CIV_AI_PROFILES } from '../../data/src/packs/base/civ-ai-profiles.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
type Build = Extract<SimCommand, { type: 'build' }>;

function at(id: number, defId: string, x: number, y: number, ownerId = 0): VisibleEntityView {
  const def = registry.getEntity(defId), hp = def.health?.maxHp ?? 1;
  return { id, defId, x: x * 1000, y: y * 1000, hp, maxHp: hp, action: 'idle', ownerId,
    resourceRemaining: def.resourceNode?.initialAmount };
}
const workers = (count = 12) => Array.from({ length: count }, (_, i) =>
  at(30 + i, 'villager', 10 + i % 4, 17 + Math.floor(i / 4)));
const home = at(1, 'town_center', 10, 14);
const yard = at(2, 'barracks', 15, 12);

function position(civId: string, own: VisibleEntityView[], fields: Partial<PlayerView> = {}): PlayerView {
  return { tick: 0, age: 'feudal', playerId: 0, civId, population: 18, populationCap: 80,
    mapWidth: 48, mapHeight: 48, exploredRatio: 0.55, resources: { food: 390, wood: 600, gold: 200, stone: 200 },
    ownEntities: [home, ...own], visibleEnemies: [], visibleObjectives: [], visibleResources: [],
    economicPolicyId: 'agrarian', researchedTechIds: [], ...fields };
}
const decide = (v: PlayerView, level: AIDifficulty = 'grandmaster', rules = registry) =>
  new HierarchicalAIController(level, rules).decide(v);
const built = (commands: SimCommand[]) => commands.filter(c => c.type === 'build');
const trained = (commands: SimCommand[]) => commands.filter(c => c.type === 'train').map(c => c.unitDefId);
function center(order: Build) {
  const fp = registry.getEntity(order.buildingDefId).footprint;
  return { x: (order.tileX + (fp.tilesX ?? 1) / 2) * 1000, y: (order.tileY + (fp.tilesY ?? 1) / 2) * 1000 };
}
function distance(a: { x: number; y: number }, b: { x: number; y: number }) {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

it('Aegis plants a paying farm at the chapter house and fields heavy cavalry', () => {
  const chapter = at(4, 'chapter_house', 16, 17);
  const state = position('aegis_kingdom', [yard, chapter, ...workers()], { age: 'castle' });
  const orders = decide(state), farm = built(orders).find(c => c.buildingDefId === 'farm');
  expect(farm, JSON.stringify(orders)).toBeDefined();
  expect(distance(center(farm!), chapter)).toBeLessThanOrEqual((registry.getEntity(chapter.defId).buildingAura!.radiusTiles * 1000) ** 2);
  expect(trained(orders).some(id => registry.getEntity(id).tags.includes('heavy_cavalry'))).toBe(true);
});

it('redirects the same recruitment budget from a knight to a ranged counter when a spear screen appears', () => {
  const cavalry = Array.from({ length: 4 }, (_, i) => at(10 + i, 'knight', 11 + i, 12));
  const spearScreen = Array.from({ length: 4 }, (_, i) => at(70 + i, 'spearman', 17, 11 + i, 1));
  const state = position('aegis_kingdom', [at(3, 'chapter_house', 15, 15), at(4, 'archery_range', 8, 10), ...cavalry], {
    age: 'castle', resources: { food: 120, wood: 80, gold: 115, stone: 0 },
  });
  expect(trained(decide(state))).toContain('knight');
  const orders = decide({ ...state, visibleEnemies: spearScreen }), reinforcements = trained(orders);
  expect(reinforcements.some(id => registry.getEntity(id).tags.includes('ranged'))).toBe(true);
  expect(reinforcements.filter(id => registry.getEntity(id).tags.includes('cavalry'))).toEqual([]);
  expect(orders).toContainEqual(expect.objectContaining({ type: 'set_economic_policy', policyId: 'war_economy' }));
});

it('Steppe sends horse archers around a visible wall to raid an exposed villager', () => {
  const wing = [at(10, 'steppe_mangudai', 20, 16), at(11, 'steppe_mangudai', 20, 17)];
  const wall = at(80, 'stone_wall', 24, 16, 1), villager = at(81, 'villager', 28, 16, 1);
  const v = position('steppe_khanate', wing, { age: 'castle', visibleEnemies: [wall, villager] });
  const ai = new HierarchicalAIController('grandmaster', registry);
  const orders = [...ai.decide(v), ...ai.decide({ ...v, tick: 10 })];
  const flank = orders.find(c => c.type === 'move' && c.formation === 'flank' && c.entityIds.includes(wing[0]!.id));
  expect(flank, JSON.stringify(orders)).toBeDefined();
  if (flank?.type === 'move') expect(Math.abs(flank.target.y - wall.y)).toBeGreaterThanOrEqual(2000);
  expect(orders.some(c => c.type === 'attack_target' && c.targetEntityId === wall.id)).toBe(false);
});

it('Xuanyao adds a missing building type within the academy aura', () => {
  const academy = at(4, 'imperial_academy', 15, 17), existing = [home, yard, academy, at(5, 'house', 11, 19)];
  const order = built(decide(position('xuanyao_dynasty', [...existing.slice(1), ...workers()])))[0];
  expect(order).toBeDefined();
  const radius = registry.getEntity(academy.defId).buildingAura!.radiusTiles * 1000;
  const types = existing.filter(e => distance(e, academy) <= radius ** 2).map(e => e.defId);
  expect(types).not.toContain(order!.buildingDefId);
  expect(distance(center(order!), academy)).toBeLessThanOrEqual(radius ** 2);
});

it('Crescent opens the second end of its domestic route and directs a cart to the bazaar', () => {
  const hub = at(4, 'caravanserai_palace', 16, 17), cart = at(9, 'trade_cart', 8, 21);
  const state = position('crescent_sultanate', [yard, hub, ...workers()]);
  expect(built(decide(state)).map(c => c.buildingDefId)).toContain('market');
  const orders = decide({ ...state, ownEntities: [...state.ownEntities, cart, at(5, 'market', 8, 22)] });
  expect(orders).toContainEqual(expect.objectContaining({ type: 'trade', entityIds: [cart.id], targetMarketId: hub.id }));
});

it('Frostwolf builds a forward barracks with its field infantry', () => {
  const soldiers = [at(12, 'militia', 22, 16), at(13, 'militia', 22, 17), at(14, 'militia', 23, 17)];
  const v = position('frostwolf_jarldom', [yard, ...workers(12), ...soldiers], { visibleEnemies: [at(80, 'villager', 28, 16, 1)] });
  const orders = decide(v), order = built(orders).find(c => registry.getEntity(c.buildingDefId).tags.includes('barracks') &&
    c.builderIds.some(id => soldiers.some(s => s.id === id)));
  expect(order, JSON.stringify(orders)).toBeDefined();
  expect(order!.builderIds.every(id => soldiers.some(s => s.id === id))).toBe(true);
  expect(distance(center(order!), home)).toBeGreaterThanOrEqual(7000 ** 2);
});

it('Aurelian expands a two-cistern settlement and reinforces spears against cavalry', () => {
  const cisterns = [at(3, 'aqueduct_cistern', 9, 20), at(4, 'aqueduct_cistern', 10, 9)];
  const state = position('aurelian_empire', [yard, ...cisterns, at(7, 'farm', 19, 18), ...workers()]);
  const orders = decide(state), next = built(orders).find(c => c.buildingDefId === 'aqueduct_cistern');
  expect(next).toBeDefined();
  expect(cisterns.every(c => distance(center(next!), c) > 2000 ** 2)).toBe(true);
  const defense = decide({ ...state, visibleEnemies: [0, 1, 2].map(i => at(80 + i, 'knight', 16, 15 + i, 1)) });
  expect(trained(defense)).toContain('spearman');
  expect(defense).toContainEqual(expect.objectContaining({ type: 'set_economic_policy', policyId: 'war_economy' }));
});

it('Solaris reinforces its eagle and jaguar infantry with a monk for an observed sacred site', () => {
  const temple = at(3, 'sun_pyramid', 12, 13), site = at(80, 'sacred_site', 21, 17, GAIA_PLAYER_ID);
  const army = [at(10, 'eagle_scout', 18, 16), at(11, 'jaguar_warrior', 16, 18)];
  const state = position('solaris_dominion', [temple, ...army], { age: 'castle', visibleObjectives: [site] });
  expect(trained(decide(state))).toContain('monk');
  const monk = at(9, 'monk', 16, 17);
  const escort = decide({ ...state, ownEntities: [...state.ownEntities, monk] });
  expect(escort.some(c => c.type === 'move' && c.entityIds.includes(monk.id) && distance(c.target, site) <= 3000 ** 2)).toBe(true);
});

it('Ironforge places the blast foundry by a stone mine and commits its imperial workshop to gunpowder', () => {
  const mine = at(85, 'stone_mine', 19, 16, GAIA_PLAYER_ID);
  const settlement = position('ironforge_guild', [yard, ...workers(8), at(9, 'spearman', 16, 17)], { visibleResources: [mine] });
  const foundry = built(decide(settlement)).find(c => c.buildingDefId === 'steam_foundry');
  expect(foundry).toBeDefined();
  expect(distance(center(foundry!), mine)).toBeLessThanOrEqual((registry.getEntity('steam_foundry').buildingAura!.radiusTiles * 1000) ** 2);
  const state = position('ironforge_guild', [at(4, 'siege_workshop', 14, 12), at(5, 'steam_foundry', 14, 18),
    at(10, 'militia', 16, 12), at(11, 'militia', 16, 13)], {
    age: 'imperial', resources: { food: 500, wood: 850, gold: 700, stone: 250 },
  });
  expect(trained(decide(state))).toContain('bombard_cannon');
});

it('honors explicit profiles on a renamed mod civilization and keeps the shared baseline independent of them', () => {
  for (const civ of BASE_CONTENT_PACK.civilizations) expect(CivAIProfileSchema.safeParse(CIV_AI_PROFILES[civ.id]).success).toBe(true);
  const state = position('mod_civ', [yard, at(3, 'house', 14, 18), ...workers(20)], {
    age: 'dark', resources: { food: 550, wood: 0, gold: 240, stone: 0 },
  });
  function rules(focus: 'economy' | 'military') {
    const pack = structuredClone(BASE_CONTENT_PACK), civ = pack.civilizations.find(c => c.id === 'aegis_kingdom')!;
    civ.id = state.civId;
    const source: CivAIProfile = CIV_AI_PROFILES['aegis_kingdom']!;
    civ.aiProfile = { ...source, ageUpFocus: { ...source.ageUpFocus, feudal: focus } };
    return new ContentRegistry([pack]);
  }
  const economy = rules('economy'), military = rules('military');
  const focus = (ruleset: ContentRegistry) => {
    const age = decide(state, 'grandmaster', ruleset).find(c => c.type === 'advance_age');
    return ruleset.getAge('feudal').branches.find(b => b.id === age?.branchId)?.focus;
  };
  expect([focus(economy), focus(military)]).toEqual(['economy', 'military']);
  for (const level of ['casual', 'standard'] as const) {
    const baseline = decide(state, level, economy);
    expect(baseline.length).toBeGreaterThan(0);
    expect(baseline).toEqual(decide(state, level, military));
  }
});

it('assigns every starting villager a legal job on the first casual and standard decision', () => {
  const seed = 1000;
  const map = generateStarterMap({ seed, templateId: 'open_plains', width: 64, height: 64, playerCount: 2 });
  for (const level of ['casual', 'standard'] as const) {
    const sim = new SimEngine(registry, { seed, map, players: ['aegis_kingdom', 'steppe_khanate'].map((civId, playerId) =>
      ({ playerId, civId, team: playerId, name: civId, colorIndex: playerId, isAI: false })) });
    const start = sim.getPlayerView(0), crew = start.ownEntities.filter(e => registry.getEntity(e.defId).gatherer);
    expect(crew).toHaveLength(3);
    expect(crew.every(w => w.action === 'idle')).toBe(true);
    sim.setAIController(0, new HierarchicalAIController(level, registry));
    sim.step();
    const legalSources = new Set([...start.visibleResources, ...start.ownEntities].filter(e =>
      (e.resourceRemaining ?? 0) > 0).map(e => e.id));
    for (const worker of crew) {
      expect(legalSources.has(sim.entities.get(worker.id)!.gatherTargetId!), level).toBe(true);
    }
  }
});

it('repeats a live personalized opening and reproduces its state from recorded commands', () => {
  const size = 40;
  function match() {
    return new SimEngine(registry, { seed: 89, map: { formatVersion: 1, id: 'personalities', name: 'Personalities',
      seed: 89, templateId: 'open_plains', width: size, height: size, terrain: Array(size * size).fill('grass'),
      elevation: Array(size * size).fill(1), playerStarts: [], triggers: [],
      placements: [at(1, 'town_center', 9, 13), at(2, 'barracks', 12, 17), at(3, 'chapter_house', 15, 13),
        ...workers(8), at(98, 'town_center', 34, 33, 1)].map(e => ({ defId: e.defId, ownerId: e.ownerId,
          tileX: e.x / 1000, tileY: e.y / 1000, facingMilliDeg: 0 })) },
      players: ['aegis_kingdom', 'ironforge_guild'].map((civId, playerId) =>
        ({ playerId, civId, team: playerId, name: civId, colorIndex: playerId, isAI: false })) });
  }
  function run() {
    const sim = match();
    sim.setAIController(0, new HierarchicalAIController('grandmaster', registry));
    for (let tick = 0; tick < 120; tick++) sim.step(tick === 0 ? [{ type: 'debug_set_age', playerId: 0, age: 'feudal' }] : []);
    return { log: sim.exportReplay().commandLog, hash: sim.computeStateHash() };
  }
  const live = run();
  expect(live.log.some(bundle => bundle.commands.some(c => c.type === 'build' || c.type === 'train'))).toBe(true);
  expect(run()).toEqual(live);
  const replay = match();
  for (let t = 0; t < 120; t++) replay.step(live.log.find(bundle => bundle.tick === t)?.commands);
  expect(replay.computeStateHash()).toBe(live.hash);
});
