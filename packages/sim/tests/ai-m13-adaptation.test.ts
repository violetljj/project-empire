import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, SIM_TPS, type AgeId, type MapDocument, type MapEntityPlacement,
  type ResourceBundle, type SimCommand, type TurretUpgradeId } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { auditArmor } from '../../../tools/balance-lab/src/audit-armor.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';
import type { SimInitConfig } from '../src/types.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = () => new HierarchicalAIController('grandmaster', registry);
const stocked = { food: 1650, wood: 1700, gold: 1400, stone: 750 };
const at = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const crew = (unit: string, n: number, x: number, y: number) =>
  Array.from({ length: n }, (_, i) => at(unit, 0, x + i % 4, y + Math.floor(i / 4)));
const distance2 = (a: { x: number; y: number }, b: { x: number; y: number }) =>
  (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const offensive = (c: SimCommand) => c.type === 'attack_target' || c.type === 'attack_move' || c.type === 'attack_ground';

function field(placements: MapEntityPlacement[], rules: Partial<SimInitConfig> = {}, sea = false) {
  const width = 60, height = 42;
  const map: MapDocument = {
    formatVersion: 1, id: 'm13', name: 'M13', templateId: 'open_plains', seed: 128, width, height,
    terrain: Array.from({ length: width * height }, (_, i) => {
      const x = i % width;
      if (!sea || x < 21 || x >= 24) return 'grass';
      return x === 22 ? 'deep_water' : 'shallow_water';
    }),
    elevation: Array(width * height).fill(0), playerStarts: [], triggers: [],
    placements: [at('town_center', 0, 8, 16), at('town_center', 1, 50, 27), ...placements],
  };
  const civId = 'aegis_kingdom';
  return new SimEngine(registry, { seed: map.seed, map,
    players: [0, 1].map(playerId => ({ playerId, civId, name: String(playerId), team: playerId,
      colorIndex: playerId, isAI: false })), ...rules });
}

function resources(sim: SimEngine, stock: ResourceBundle) {
  sim.players.get(0)!.resources = { ...stock };
}

const log = (sim: SimEngine) => sim.exportReplay().commandLog;
const orders = (sim: SimEngine) => log(sim).flatMap(entry => entry.commands);

it.each([
  ['feudal', 'watch_tower', 'militia', 21, 'boiling_oil'],
  ['castle', 'castle', 'mangonel', 25, 'springald'],
  ['imperial', 'castle', 'mangonel', 25, 'cannon'],
] satisfies ReadonlyArray<readonly [AgeId, string, string, number, TurretUpgradeId]>)(
  'fits a %s-age %s with the appropriate turret against %s', (age, fort, enemy, enemyX, turret) => {
    const sim = field([at(fort, 0, 15, 16), at('archer', 0, 21, 20), ...crew('villager', 6, 8, 24),
      ...[15, 17, 19].map(y => at(enemy, 1, enemyX, y))], { startingAge: age });
    const target = sim.entities.roster.buildings.find(e => e.ownerId === 0 && e.defId === fort)!;
    for (const rival of sim.entities.roster.units.filter(e => e.ownerId === 1)) rival.stance = 'no_attack';
    const view = sim.getPlayerView(0);
    expect(view.age).toBe(age);
    expect(view.visibleEnemies.filter(e => e.defId === enemy)).toHaveLength(3);
    resources(sim, { food: 0, wood: 0, gold: 0, stone: 0 });
    expect(brain().decide(sim.getPlayerView(0)).some(c => c.type === 'upgrade_turret')).toBe(false);
    resources(sim, { food: 4400, wood: 2000, gold: 3600, stone: 800 });
    sim.setAIController(0, brain());
    const timeout = registry.turretUpgrades.get(turret)!.researchTicks + 140;
    while (!target.turretUpgrade && sim.tick < timeout) sim.step();
    expect(orders(sim).filter(c => c.type === 'upgrade_turret' && c.buildingId === target.id)).toEqual([
      { type: 'upgrade_turret', playerId: 0, buildingId: target.id, turretId: turret },
    ]);
    expect(target.turretUpgrade).toBe(turret);
  });

it('lays only a small screen of stakes toward visible cavalry and counts existing stakes toward the cap', () => {
  const positions = [at('watch_tower', 0, 15, 16), ...crew('villager', 12, 9, 22),
    at('house', 0, 6, 22), at('house', 0, 6, 26), ...[17, 19, 21].map(y => at('knight', 1, 23, y))];
  const make = (extra: MapEntityPlacement[] = []) => field([...positions, ...extra], { startingAge: 'feudal' });
  const sim = make();
  resources(sim, stocked);
  for (const rival of sim.entities.roster.units.filter(e => e.ownerId === 1)) rival.stance = 'no_attack';
  const seen = sim.getPlayerView(0);
  expect(seen.visibleEnemies.filter(e => e.defId === 'knight')).toHaveLength(3);
  const stakeOrders = (cmds: SimCommand[]) =>
    cmds.filter(c => c.type === 'build' && registry.getEntity(c.buildingDefId).tags.includes('stakes'));
  expect(stakeOrders(brain().decide({ ...seen, age: 'dark' }))).toHaveLength(0);
  expect(stakeOrders(brain().decide({ ...seen, visibleEnemies: [] }))).toHaveLength(0);
  expect(stakeOrders(brain().decide({ ...seen, resources: { ...stocked, wood: 30 } }))).toHaveLength(0);
  const capped = make([9, 10, 11, 12].map(x => at('field_stakes', 0, x, 14)));
  resources(capped, stocked);
  expect(stakeOrders(brain().decide(capped.getPlayerView(0)))).toHaveLength(0);
  sim.setAIController(0, brain());
  while (sim.tick < 600) sim.step();
  const tower = seen.ownEntities.find(e => e.defId === 'watch_tower')!;
  const stakes = sim.entities.roster.buildings.filter(e => e.ownerId === 0 && e.defId === 'field_stakes');
  expect(stakes.length).toBeGreaterThan(0);
  expect(stakes.length).toBeLessThanOrEqual(4);
  expect(log(sim).every(entry => stakeOrders(entry.commands).length <= 3)).toBe(true);
  expect(stakes.some(e => e.isComplete && e.x > tower.x && distance2(e, tower) <= 6500 ** 2)).toBe(true);
});

it('develops during a treaty, assembles before expiry and attacks once peace expires', () => {
  const sim = field([at('house', 1, 26, 17), at('barracks', 0, 11, 26), at('house', 0, 7, 22),
    at('berry_bush', GAIA_PLAYER_ID, 12, 13), at('oak_tree', GAIA_PLAYER_ID, 6, 18),
    ...crew('villager', 12, 10, 21), ...crew('militia', 20, 16, 16)],
  { startingAge: 'feudal', treatyMinutes: 1 });
  resources(sim, stocked);
  const start = sim.getPlayerView(0);
  const deadline = 60 * SIM_TPS;
  expect(start.treatyRemainingTicks).toBe(deadline);
  const soldiers = new Set(start.ownEntities.filter(e => e.defId === 'militia').map(e => e.id));
  sim.setAIController(0, brain());
  while (sim.tick <= deadline + 320) sim.step();
  const bundles = log(sim);
  const peace = bundles.filter(b => b.tick < deadline).flatMap(b => b.commands);
  expect(peace.some(offensive)).toBe(false);
  expect(peace.some(c => c.type === 'gather')).toBe(true);
  expect(peace.some(c => c.type === 'train' && registry.getEntity(c.unitDefId).gatherer)).toBe(true);
  expect(peace.some(c => c.type === 'advance_age' || c.type === 'build' && registry.getEntity(c.buildingDefId).production?.canAdvanceAge)).toBe(true);
  expect(bundles.some(b => b.tick >= deadline - 30 * SIM_TPS && b.tick < deadline &&
    b.commands.some(c => c.type === 'move' && c.entityIds.filter(id => soldiers.has(id)).length >= 8))).toBe(true);
  expect(bundles.some(b => b.tick >= deadline && b.tick <= deadline + 120 &&
    b.commands.some(c => offensive(c) && 'entityIds' in c && c.entityIds.filter(id => soldiers.has(id)).length >= 4))).toBe(true);
}, 20_000);

it('spends a Castle deathmatch opening on parallel production and military research', () => {
  const sim = field([...crew('villager', 22, 13, 18), at('villager', 0, 7, 14),
    at('villager', 0, 18, 27), at('villager', 0, 8, 25), at('house', 0, 8, 20),
    at('house', 0, 7, 23), at('house', 0, 13, 27),
    at('blacksmith', 0, 6, 13), ...crew('scout_cavalry', 2, 14, 13)],
  { startingAge: 'castle', startingResourcesMode: 'deathmatch' });
  const start = sim.getPlayerView(0);
  expect(start.age).toBe('castle');
  expect(start.startingAge).toBe('castle');
  expect(start.startingResourcesMode).toBe('deathmatch');
  expect(start.resources.food).toBeGreaterThanOrEqual(3000);
  expect(start.resources.wood).toBeGreaterThanOrEqual(3000);
  const militaryBuilding = (defId: string) => registry.getEntity(defId).production?.trainableIds
    .some(id => registry.getEntity(id).tags.includes('military'));
  sim.setAIController(0, brain());
  while (sim.tick < 1000) sim.step();
  const parallelStarts = log(sim).some(b => b.tick <= 80 && new Set(b.commands.flatMap(c =>
    c.type === 'build' && militaryBuilding(c.buildingDefId) ? [c.tileX + '/' + c.tileY] : [])).size >= 2);
  expect(parallelStarts).toBe(true);
  const troopLines = new Set(orders(sim).flatMap(c => c.type === 'train' &&
    registry.getEntity(c.unitDefId).tags.includes('military') ? [c.buildingId] : []));
  expect(troopLines.size).toBeGreaterThanOrEqual(2);
  const smith = start.ownEntities.find(e => e.defId === 'blacksmith')!;
  expect(orders(sim).some(c => c.type === 'research' && c.buildingId === smith.id)).toBe(true);
}, 20_000);

it('uses visible frozen water as a land opportunity and keeps the ferry plan in the warm control', () => {
  const sim = field([at('dock', 0, 18, 19), at('deep_fish', GAIA_PLAYER_ID, 22, 20),
    at('house', 1, 29, 18), at('war_galley', 0, 22, 19),
    at('house', 0, 8, 11), at('house', 0, 11, 11), at('house', 0, 15, 11),
    ...crew('militia', 12, 15, 17)],
  { startingAge: 'castle', seasonsEnabled: true }, true);
  resources(sim, stocked);
  for (const unit of sim.entities.roster.units) unit.stance = 'no_attack';
  const warm = sim.getPlayerView(0);
  expect(warm.visibleEnemies.some(e => e.defId === 'house')).toBe(true);
  expect(warm.visibleResources.some(e => e.defId === 'deep_fish')).toBe(true);
  expect(warm.waterFrozen).toBe(false);
  expect(warm.populationCap - warm.population).toBeGreaterThanOrEqual(registry.getEntity('transport_ship').populationCost);
  expect(sim.nav.isWalkable(22, 18, PassabilityDomain.LAND)).toBe(false);
  const transports = (cmds: SimCommand[]) => cmds.filter(c => c.type === 'train' &&
    registry.getEntity(c.unitDefId).tags.includes('transport'));
  expect(transports(brain().decide(warm))).toHaveLength(1);
  // Jump to a scheduled decision inside the winter interval. The pipeline
  // performs the season transition and exposes the frozen state to the AI.
  sim.tick = 15129;
  sim.step();
  const frozen = sim.getPlayerView(0);
  expect(frozen).toMatchObject({ season: 'winter', waterFrozen: true });
  expect(sim.nav.isWalkable(22, 18, PassabilityDomain.LAND)).toBe(true);
  const winter = brain().decide(frozen);
  expect(transports(winter)).toHaveLength(0);
  const walkers = new Set(warm.ownEntities.filter(e => e.defId === 'militia').map(e => e.id));
  const expedition = winter.find(c => c.type === 'attack_move' && c.entityIds.filter(id => walkers.has(id)).length >= 4 &&
    c.target.x > 24_000);
  expect(expedition).toBeDefined();
  sim.step([expedition!]);
  const crossed = () => sim.entities.roster.units.some(e => walkers.has(e.id) && e.x >= 24_500);
  while (!crossed() && sim.tick < 15480) sim.step();
  expect(crossed()).toBe(true);
});

it('has no foreign armor-class damage leaks in any civilization’s resolved roster', () => {
  expect(registry.civilizations.size).toBe(8);
  for (const civId of registry.civilizations.keys()) {
    const roster = [...registry.entities.keys()].map(defId =>
      registry.resolveEntityDef(defId, civId, 'imperial', new Set()));
    expect(auditArmor(roster), civId).toContain('0 处特攻护甲泄露');
  }
});
