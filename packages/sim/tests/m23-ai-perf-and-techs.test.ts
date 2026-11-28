import { expect, it, vi } from 'vitest';
import { SIM_TPS, SimCommandSchema, type EffectHook, type PlayerView, type StatModifier, type TechDef,
  type VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { HarvestRoutes } from '../src/ai/harvest-routes.js';
import { researchOptions } from '../src/ai/research-planner.js';

const base = new ContentRegistry([BASE_CONTENT_PACK]);
const gold = { food: 0, wood: 0, gold: 20, stone: 0 };

function entity(id: number, defId: string, ownerId = 0, x = 20, y = 20,
  action: VisibleEntityView['action'] = 'idle'): VisibleEntityView {
  return { id, defId, ownerId, x: x * 1000 + 500, y: y * 1000 + 500, hp: 100, maxHp: 100, action,
    ...(ownerId === -1 ? { resourceRemaining: 900 } : {}) };
}

function view(ownEntities: VisibleEntityView[], overrides: Partial<PlayerView> = {}): PlayerView {
  return { tick: 18000, playerId: 0, civId: 'aegis_kingdom', age: 'imperial', resources: gold,
    population: 30, populationCap: 85, mapWidth: 64, mapHeight: 64, ownEntities, visibleResources: [],
    visibleEnemies: [], exploredRatio: 0.6, ...overrides };
}

function lateGameSeat(civId: string, seat: number): PlayerView {
  const x = 24 + 48 * (seat % 4), y = 56 + 88 * (seat >> 2), id = 2000 * (seat + 1);
  const buildings = ['town_center', 'lumber_camp', 'mill', 'mining_camp', 'market', 'blacksmith', 'barracks',
    'stable', 'archery_range', 'house', 'farm', 'outpost', 'house', 'farm'];
  const units = ['spearman', 'knight', 'archer', 'scout_cavalry', 'mangonel', 'militia', 'monk'];
  const resources = ['oak_tree', 'pine_tree', 'gold_mine', 'stone_mine', 'berry_bush', 'sheep', 'deer'];
  const enemies = ['archer', 'spearman', 'knight', 'watch_tower'];
  return view([
    ...Array.from({ length: 28 }, (_, i) => entity(id + i, buildings[i % buildings.length]!, seat,
      x - 12 + 4 * (i % 7), y - 12 + 4 * Math.floor(i / 7))),
    ...Array.from({ length: 80 }, (_, i) => entity(id + 100 + i, i < 36 ? 'villager' : units[i % units.length]!,
      seat, x + i % 12, y + Math.floor(i / 12), i < 26 ? 'gathering' : 'idle')),
  ], { civId, playerId: seat, mapWidth: 224, mapHeight: 224, population: 80, populationCap: 135,
    resources: { food: 4500, wood: 3800, gold: 2400, stone: 900 }, exploredRatio: 0.75,
    visibleResources: Array.from({ length: 112 }, (_, i) => entity(id + 500 + i, resources[i % resources.length]!,
      -1, x - 14 + i % 28, y - 5 + Math.floor(i / 28) * 4)),
    visibleEnemies: Array.from({ length: 48 }, (_, i) => entity(id + 800 + i, enemies[i % enemies.length]!, seat ^ 1,
      x + 12 + i % 6, y + 6 + Math.floor(i / 6), 'attacking')),
  });
}

it('staggers eight late-game seats and reproduces every legal order across independent runs', () => {
  const seats = [...base.civilizations.keys()].map(lateGameSeat);
  expect(seats).toHaveLength(8);
  const run = () => {
    const ais = seats.map(() => new HierarchicalAIController('grandmaster', base));
    const orders = [], first = new Map<number, number>();
    for (let tick = 0; tick < 3 * DIFFICULTIES.grandmaster.cadence; tick++) {
      for (const [s, input] of seats.entries()) {
        if (!ais[s]!.shouldDecide(tick, s)) continue;
        if (!first.has(s)) first.set(s, tick);
        const seen = input.visibleEnemies.map(e => ({ ...e, x: e.x + 100 * (Math.floor(tick / 10) % 3) }));
        const commands = ais[s]!.decide({ ...input, tick, visibleEnemies: seen });
        for (const command of commands) {
          SimCommandSchema.parse(command);
          expect(command.playerId).toBe(s);
          if (command.type === 'attack_target') expect([...seen, ...input.ownEntities, ...input.visibleResources]
            .some(e => e.id === command.targetEntityId)).toBe(true);
        }
        orders.push({ s, tick, commands });
      }
    }
    expect(first.size).toBe(8);
    expect(new Set(first.values()).size).toBe(8);
    expect(Math.max(...first.values())).toBeLessThan(DIFFICULTIES.grandmaster.cadence);
    expect(orders.some(o => o.commands.length > 0)).toBe(true);
    return orders;
  };
  expect(run()).toEqual(run());
});

it.each(['treaty', 'wonder'] as const)('spreads a common %s deadline and wakes all eight seats within seven ticks', event => {
  const ais = [...base.civilizations.keys()].map((civId, s) => {
    const ai = new HierarchicalAIController('grandmaster', base);
    const tick = Array.from({ length: 10 }, (_, t) => t).find(t => ai.shouldDecide(t, s))!;
    const remaining = 37 - tick;
    ai.decide(view([entity(1, 'town_center', s)], { tick, civId, playerId: s, playerTeam: 0,
      ...(event === 'treaty' ? { treatyRemainingTicks: remaining } : {
        victoryCountdown: { kind: 'wonder', ownerPlayerId: 7, ownerTeam: 0, totalTicks: 10000,
          remainingTicks: remaining + 150 * SIM_TPS },
      }) }));
    return ai;
  });
  const awake = new Set<number>();
  for (let tick = 37; tick <= 44; tick++) {
    const due = ais.flatMap((ai, s) => ai.shouldDecide(tick, s) ? [s] : []);
    expect(due.length).toBeLessThanOrEqual(2);
    for (const s of due) awake.add(s);
  }
  expect(awake.size).toBe(8);
});

it('serves 24 changing depots on a 224-square map with bounded route buffers', () => {
  let allocated = 0;
  // Count backing storage requested, independent of GC timing or other tests in a worker.
  for (const Typed of [Uint8Array, Uint16Array, Uint32Array, Int32Array]) {
    vi.stubGlobal(Typed.name, new Proxy(Typed, { construct(target, args) {
      if (typeof args[0] === 'number') allocated += args[0] * target.BYTES_PER_ELEMENT;
      return Reflect.construct(target, args);
    } }));
  }
  try {
    const routes = new HarvestRoutes(), camp = base.getEntity('lumber_camp'), tree = base.getEntity('oak_tree');
    for (let round = 0; round < 3; round++) {
      routes.begin(224, 224);
      const depots = Array.from({ length: 24 }, (_, i) => entity(i + 1, camp.id, 0,
        26 + i % 6 * 30, 26 + Math.floor(i / 6) * 30));
      const groves = depots.map((d, i) => ({ ...d, id: 50 + i, defId: tree.id, x: d.x + 5000 + round * 1000 }));
      for (const d of depots) routes.block(d, camp.footprint);
      routes.observeResources(groves, base.entities);
      routes.finish();
      for (const [i, d] of depots.entries()) {
        expect(Number.isFinite(routes.distance(d, camp, groves[i]!, tree))).toBe(true);
      }
    }
    expect(allocated).toBeLessThan(1_048_576);
  } finally {
    vi.unstubAllGlobals();
  }
});

function tech(id: string, hosts: string[], modifiers: StatModifier[] = [], hooks: EffectHook[] = []): TechDef {
  return { id, displayName: id, description: id, age: 'feudal', researchTicks: 60, cost: gold,
    researchedAtIds: hosts, requiresTechIds: [], unlocksEntityIds: [], modifiers, hooks };
}
const mod = (defId: string, stat: string, op: StatModifier['op'], value: number): StatModifier =>
  ({ id: stat, target: { defIds: [defId] }, stat, op, value });

function registry(techs: TechDef[], buildingLists: Record<string, string[]> = {}): ContentRegistry {
  return new ContentRegistry([{ ...BASE_CONTENT_PACK, techs, entities: BASE_CONTENT_PACK.entities.map(def => {
    const ids = buildingLists[def.id];
    if (!def.production && !ids) return def;
    return { ...def, production: { canAdvanceAge: false, trainableIds: [], ...def.production, researchableIds: ids ?? [] } };
  }) }]);
}

const workers = Array.from({ length: 12 }, (_, i) => entity(100 + i, 'villager', 0, 20 + i % 2, 20, 'gathering'));
const trees = [entity(500, 'oak_tree', -1)];
const housing = tech('extend_lofts', [], [mod('house', 'populationProvided', 'add', 5)]);
const timber = tech('sharpen_saws', ['lumber_camp'], [mod('villager', 'gatherer.gatherPerTickMilli.wood', 'mul', 1.25)]);
const sight = tech('observation_slits', ['outpost'], [mod('outpost', 'visionRadiusTiles', 'add', 2)]);
function orders(rules: ContentRegistry, input: PlayerView) {
  return new HierarchicalAIController('grandmaster', rules).decide(input);
}

it('buys the strongest eligible research across buildings regardless of construction order', () => {
  const rules = registry([housing, sight, timber], { house: [housing.id] });
  for (const hosts of [['outpost', 'house', 'house', 'house', 'house', 'lumber_camp'],
    ['lumber_camp', 'house', 'house', 'house', 'house', 'outpost']]) {
    const input = view([entity(1, 'town_center'), ...hosts.map((h, i) => entity(i + 2, h)), ...workers],
      { visibleResources: trees, resources: { ...gold, gold: 60 } });
    const buys = orders(rules, input).filter(c => c.type === 'research');
    expect(buys.map(c => c.techId)).toEqual([timber.id]);
    expect(buys[0]?.buildingId).toBe(2 + hosts.indexOf('lumber_camp'));
  }
});

it('discovers a building-only housing upgrade at the population limit and a tech-only landmark host', () => {
  const archive = tech('civic_archives', ['wonder'], [mod('villager', 'gatherer.gatherPerTickMilli.wood', 'mul', 1.3)]);
  const rules = registry([housing, archive], { house: [housing.id] });
  const housingTown = view([entity(1, 'town_center'), entity(2, 'house'), entity(3, 'house'), ...workers],
    { population: 39, populationCap: 40, visibleResources: trees });
  expect(orders(rules, housingTown)).toContainEqual(expect.objectContaining({
    type: 'research', buildingId: 2, techId: housing.id }));
  const landmarkTown = view([entity(1, 'town_center'), entity(2, 'wonder'), ...workers], { visibleResources: trees });
  expect(orders(rules, landmarkTown)).toContainEqual(expect.objectContaining({
    type: 'research', buildingId: 2, techId: archive.id }));
});

it.each(['dock', 'harbor_fort'])('%s researches for a working fishing fleet', host => {
  const hull = tech('reinforce_hulls', [host], [mod('fishing_boat', 'health.maxHp', 'mul', 1.3)]);
  const input = view([entity(1, 'town_center'), entity(2, host), entity(3, 'fishing_boat'), entity(4, 'fishing_boat')]);
  expect(orders(registry([hull]), input)).toContainEqual(expect.objectContaining({
    type: 'research', buildingId: 2, techId: hull.id }));
});

it('keeps the last free dock training a defender when the fleet is outnumbered', () => {
  const hull = tech('reinforce_hulls', ['dock'], [mod('fishing_boat', 'health.maxHp', 'mul', 1.3)]);
  const input = view([entity(1, 'town_center'), entity(2, 'dock'), entity(3, 'fishing_boat')], {
    resources: { food: 1500, wood: 1500, gold: 1500, stone: 0 },
    visibleEnemies: [entity(20, 'war_galley', 1, 24), entity(21, 'war_galley', 1, 25)],
  });
  const commands = orders(registry([hull]), input);
  const navalOrder = commands.find(c => c.type === 'train' && c.buildingId === 2);
  const defender = navalOrder?.type === 'train' ? base.getEntity(navalOrder.unitDefId) : undefined;
  expect(defender?.tags).toContain('ship');
  expect(defender?.combat?.weapons.length).toBeGreaterThan(0);
  expect(defender?.gatherer).toBeUndefined();
  expect(commands.some(c => c.type === 'research' && c.buildingId === 2)).toBe(false);
});

function universityOptions(techs: TechDef[], own: VisibleEntityView[], age: PlayerView['age'],
  researchTree?: TechDef[], known: string[] = []) {
  const input = view(own, { age });
  const frame: AIFrame = { view: input, rules: DIFFICULTIES.grandmaster, own, defs: base.entities, enemyDefs: base.entities,
    buildings: [...base.entities.values()].filter(e => e.kind === 'building'), workers: [], army: own.filter(e =>
      base.getEntity(e.defId).kind === 'unit' && !!base.getEntity(e.defId).combat?.weapons.length),
    home: own.find(e => e.defId === 'town_center'), budget: new OrderBudget(input, DIFFICULTIES.grandmaster, []),
    safeLeg: () => true, researched: new Set(known), disabled: new Set(), uniqueUnits: new Set(), uniqueBuildings: new Set(),
    uniqueTechs: new Set(), techs, researchTree };
  return researchOptions(frame, base.getEntity('university'), new Map()).map(t => t.id);
}

function hookOptions(event: EffectHook['event'], small: EffectHook['params'], large: EffectHook['params'],
  own: VisibleEntityView[], age: PlayerView['age'] = 'castle') {
  return universityOptions([tech('a_small', ['university'], [], [{ id: 'small', event, params: small }]),
    tech('z_large', ['university'], [], [{ id: 'large', event, params: large }])], own, age);
}

it('prices hook-only research by trade, aura coverage, construction, army and remaining ages', () => {
  const town = [entity(1, 'town_center'), entity(2, 'market'), entity(3, 'chapter_house'), entity(4, 'university'),
    { ...entity(5, 'barracks'), constructionProgress: 0.4 }, ...Array.from({ length: 8 }, (_, i) => entity(10 + i, 'knight')),
    ...Array.from({ length: 6 }, (_, i) => entity(30 + i, 'spearman')),
    ...Array.from({ length: 5 }, (_, i) => entity(50 + i, 'trade_cart'))];
  const cases: [EffectHook['event'], EffectHook['params'], EffectHook['params']][] = [
    ['onMatchStart', { tradeBonusFoodAdd: 2 }, { tradeBonusFoodAdd: 20 }],
    ['onUnitSpawn', { withinAuraOf: 'chapter_house', tagFilter: 'heavy_cavalry', goldRefund: 4 },
      { withinAuraOf: 'chapter_house', tagFilter: 'heavy_cavalry', goldRefund: 32 }],
    ['onKill', { everyNKills: 12, healAllyTag: 'infantry', healRadiusTiles: 5, healNearby: 20 },
      { everyNKills: 1, healAllyTag: 'infantry', healRadiusTiles: 5, healNearby: 20 }],
    ['periodicAura', { targetKind: 'unit', tagFilter: 'infantry', intervalTicks: 200, healAmount: 2 },
      { targetKind: 'unit', tagFilter: 'infantry', intervalTicks: 200, healAmount: 12 }],
    ['onBuildingComplete', { tagFilter: 'barracks', refundPercent: 5 }, { tagFilter: 'barracks', refundPercent: 35 }],
    ['onAgeUp', { ageUpGoldBonus: 25 }, { ageUpGoldBonus: 150 }],
  ];
  for (const [event, small, large] of cases) {
    expect(hookOptions(event, small, large, town)[0], event).toBe('z_large');
  }
  const [, spawnSmall, spawnLarge] = cases[1]!;
  expect(hookOptions('onUnitSpawn', spawnSmall, spawnLarge, town.filter(e => e.defId !== 'chapter_house'))).toEqual([]);
  expect(hookOptions('onAgeUp', { ageUpGoldBonus: 25 }, { ageUpGoldBonus: 150 }, town, 'imperial')).toEqual([]);

  const charter = tech('charter', ['university'], [], [{ id: 'grant', event: 'onAgeUp', params: { imperial: 0.6 } }]);
  const project: TechDef = { ...tech('aquifer', ['university']), age: 'imperial', cost: { ...gold, stone: 800 },
    exclusiveGroup: 'water_supply' };
  const other = { ...project, id: 'cistern' };
  const tree = [charter, project, other];
  expect(universityOptions([charter], town, 'feudal', tree)).toEqual([charter.id]);
  expect(universityOptions([charter], town, 'feudal', [charter, { ...project, exclusiveGroup: undefined }], [project.id])).toEqual([]);
  expect(universityOptions([charter], town, 'feudal', tree, [other.id])).toEqual([]);
});
