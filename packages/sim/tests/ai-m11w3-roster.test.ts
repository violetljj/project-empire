import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type AgeId, type MapEntityPlacement, type ResourceBundle, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = () => new HierarchicalAIController('grandmaster', registry);
const place = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const crew = (n: number) => Array.from({ length: n }, (_, i) => place('villager', 0, 16 + i % 3, 20 + Math.floor(i / 3)));
const rich = { food: 1100, wood: 1300, gold: 800, stone: 850 };

function field(civId: string, age: AgeId, extra: MapEntityPlacement[], funds: ResourceBundle, coast = false) {
  const width = 64, height = 48;
  const sim = new SimEngine(registry, { seed: 117, players: [civId, 'aegis_kingdom'].map((id, i) =>
    ({ playerId: i, civId: id, team: i, colorIndex: i, name: id, isAI: false })), map: {
    formatVersion: 1, templateId: 'open_plains', id: 'roster', name: 'Roster', seed: 117, width, height,
    terrain: Array.from({ length: width * height }, (_, i) => {
      const x = i % width;
      if (!coast || x < 21 || x >= 40) return 'grass';
      return x < 24 || x >= 37 ? 'shallow_water' : 'deep_water';
    }), elevation: Array(width * height).fill(0), playerStarts: [], triggers: [],
    placements: [place('town_center', 0, 10, 18), place('town_center', 1, 51, 36),
      place('house', 0, 6, 13), place('house', 0, 10, 13), place('house', 0, 14, 13), ...extra],
  } });
  const seat = sim.players.get(0)!;
  seat.age = age;
  seat.resources = { ...funds };
  return sim;
}

const orders = (sim: SimEngine) => sim.exportReplay().commandLog.flatMap(b => b.commands);
const built = (log: SimCommand[]) => log.flatMap(c => c.type === 'build' ? [c.buildingDefId] : []);
const trained = (log: SimCommand[]) => log.flatMap(c => c.type === 'train' ? [c.unitDefId] : []);
const allSecondary = new Set([...registry.civilizations.values()].flatMap(c => c.extraUniqueBuildingIds ?? []));

function town(civId: string, age: AgeId = 'castle', extra: MapEntityPlacement[] = [], funds = rich) {
  const civ = registry.getCivilization(civId);
  return field(civId, age, [place(civ.uniqueBuildingId!, 0, 7, 24), place('barracks', 0, 13, 25),
    place('mining_camp', 0, 20, 18), place('gold_mine', GAIA_PLAYER_ID, 22, 19), ...crew(12), ...extra], funds);
}

it.each(['aegis_kingdom', 'steppe_khanate', 'xuanyao_dynasty', 'crescent_sultanate',
  'frostwolf_jarldom', 'aurelian_empire', 'solaris_dominion', 'ironforge_guild'])(
  '%s builds its declared second signature in Castle and never orders a foreign one', civId => {
    const civ = registry.getCivilization(civId), signature = civ.extraUniqueBuildingIds![0]!;
    const sim = town(civId);
    sim.setAIController(0, brain());
    const completed = () => [...sim.entities.roster.buildings].find(e => e.ownerId === 0 && e.defId === signature && e.isComplete);
    while (sim.tick < 1600 && !completed()) sim.step();
    const sites = built(orders(sim)).filter(id => allSecondary.has(id));
    expect(sites).toEqual([signature]);
    expect(completed()).toBeDefined();
    if (civId === 'ironforge_guild') {
      const mine = sim.getPlayerView(0).visibleResources.find(e => e.defId === 'gold_mine')!;
      const site = completed()!, radius = registry.getEntity(signature).buildingAura!.radiusTiles * 1000;
      expect((site.x - mine.x) ** 2 + (site.y - mine.y) ** 2).toBeLessThanOrEqual(radius ** 2);
    }
  });

it('does not reserve the same stone twice for a bastion and a castle', () => {
  const sim = town('aurelian_empire');
  const defense = registry.getCivilization('aurelian_empire').extraUniqueBuildingIds![0]!;
  const castle = registry.getEntity('castle').cost!, bill = registry.getEntity(defense).cost!;
  expect(rich.stone).toBeGreaterThanOrEqual(Math.max(castle.stone, bill.stone));
  expect(rich.stone).toBeLessThan(castle.stone + bill.stone);
  sim.setAIController(0, brain());
  for (let i = 0; i < 40; i++) sim.step();
  expect(built(orders(sim)).filter(id => id === defense || id === 'castle')).toEqual([defense]);
  expect(sim.getPlayerView(0).ownEntities.some(e => e.defId === defense)).toBe(true);
});

it('defers new signatures while the town is Feudal, poor, or racing the victory clock', () => {
  const civ = 'ironforge_guild';
  const feudal = town(civ, 'feudal').getPlayerView(0), castle = town(civ).getPlayerView(0);
  for (const view of [feudal, { ...castle, resources: { food: 20, wood: 60, stone: 30, gold: 40 } },
    { ...castle, victoryCountdown: { kind: 'wonder' as const, ownerPlayerId: 1, ownerTeam: 1, totalTicks: 6000, remainingTicks: 400 } }]) {
    expect(built(brain().decide(view)).filter(id => allSecondary.has(id))).toEqual([]);
  }
});

it.each([
  ['frostwolf_jarldom', 'viking_longboat', 'castle'],
  ['crescent_sultanate', 'mamluk_dhow', 'castle'],
  ['aurelian_empire', 'dromon_fire_ship', 'castle'],
  ['xuanyao_dynasty', 'treasure_junk', 'imperial'],
] as const)('%s builds a working dock and launches %s in %s', (civId, ship, age) => {
  const sightings = ship === 'treasure_junk' ? [place('dock', 1, 38, 21), place('fishing_boat', 0, 33, 22)] : [];
  // The Dromon's crew initially sees only the near-bank school across a three-tile shoal.
  const deepFish = ship === 'dromon_fire_ship' ? place('deep_fish', GAIA_PLAYER_ID, 26, 24) :
    place('deep_fish', GAIA_PLAYER_ID, 24, 20);
  const sim = field(civId, age, [...crew(6), place('shore_fish', GAIA_PLAYER_ID, 22, 21),
    deepFish, ...sightings], { food: 0, wood: 2400, gold: 1200, stone: 0 }, true);
  if (ship === 'dromon_fire_ship') expect(sim.getPlayerView(0).visibleResources.some(e => e.defId === 'deep_fish')).toBe(false);
  sim.setAIController(0, brain());
  const harbor = () => sim.entities.roster.buildings.find(e => e.ownerId === 0 && e.defId === 'dock' && e.isComplete);
  while (sim.tick < 1400 && !harbor()) sim.step();
  const dock = harbor()!;
  expect(dock, JSON.stringify(orders(sim).filter(c => c.type === 'build').map(c => [c.buildingDefId, c.tileX, c.tileY]))).toBeDefined();
  if (ship === 'dromon_fire_ship') {
    // An enemy galley pair enters a newly opened harbor's sight. Its fire-ship counter
    // must come from the same dock the AI just built.
    for (const y of [dock.tileY!, dock.tileY! + 2]) sim.spawnEntityAtTile('war_galley', 1, 25, y, true).stance = 'no_attack';
    expect(sim.getPlayerView(0).visibleEnemies.filter(e => e.defId === 'war_galley')).toHaveLength(2);
  }
  const launched = () => [...sim.entities.roster.units].some(e => e.ownerId === 0 && e.defId === ship);
  while (sim.tick < 3600 && !launched()) sim.step();
  expect(launched(), trained(orders(sim)).join(', ')).toBe(true);
  expect(built(orders(sim))).toContain('dock');
  expect(orders(sim)).toContainEqual(expect.objectContaining({ type: 'train', buildingId: dock.id, unitDefId: ship }));
  const foreign = [...registry.civilizations.values()].filter(c => c.id !== civId).flatMap(c => c.extraUniqueUnitIds ?? [])
    .filter(id => registry.getEntity(id).tags.includes('ship'));
  expect(trained(orders(sim)).filter(id => foreign.includes(id))).toEqual([]);
});

it.each([
  ['aegis_kingdom', 'imperial', 'barracks', 'knight', 'halberdier', 0],
  ['frostwolf_jarldom', 'imperial', 'stable', 'monk', 'hussar_raider', 0],
  ['frostwolf_jarldom', 'castle', 'barracks', 'archer', 'shield_swordsman', 200],
  ['aegis_kingdom', 'castle', 'archery_range', 'keep_tower', 'royal_longbowman', 200],
  ['ironforge_guild', 'castle', 'siege_workshop', 'archer', 'organ_gun', 200],
] as const)('%s trains %s-age reinforcements from %s against visible %s: %s', (civId, age, host, enemy, unit, gold) => {
  const opponents = enemy === 'keep_tower' ? [place(enemy, 1, 24, 22)] :
    Array.from({ length: 5 }, (_, i) => place(enemy, 1, 21 + i % 2, 18 + Math.floor(i / 2)));
  const sim = field(civId, age, [place(host, 0, 13, 24), place('militia', 0, 20, 22), ...opponents],
    { food: 240, wood: 180, gold, stone: 0 });
  const view = sim.getPlayerView(0), producer = view.ownEntities.find(e => e.defId === host)!;
  expect(view.visibleEnemies.filter(e => e.defId === enemy)).toHaveLength(opponents.length);
  const decision = brain().decide(view);
  expect(decision).toContainEqual(expect.objectContaining({ type: 'train', buildingId: producer.id, unitDefId: unit }));
  sim.step(decision);
  expect(sim.entities.get(producer.id)?.productionQueue[0]?.id).toBe(unit);
});

it('invests in public mining income and an Imperial bastion when stone is abundant', () => {
  const civId = 'ironforge_guild', secondary = registry.getCivilization(civId).extraUniqueBuildingIds![0]!;
  const sim = town(civId, 'imperial', [place(secondary, 0, 6, 30), place('castle', 0, 7, 5)],
    { food: 850, wood: 1100, gold: 600, stone: 1250 });
  sim.setAIController(0, brain());
  const investments = ['treasury_vault', 'stone_bastion'];
  const started = () => investments.every(id => [...sim.entities.roster.buildings].some(e => e.ownerId === 0 && e.defId === id));
  while (sim.tick < 550 && !started()) sim.step();
  expect(built(orders(sim))).toEqual(expect.arrayContaining(investments));
  expect(started()).toBe(true);
});
