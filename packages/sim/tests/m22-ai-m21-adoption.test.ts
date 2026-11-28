import { expect, it } from 'vitest';
import { GAIA_PLAYER_ID, SIM_TPS, type AgeId, type MapEntityPlacement } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const rules = new ContentRegistry([BASE_CONTENT_PACK]);
const seed = 1000;
const opening = generateStarterMap({ seed, templateId: 'open_plains', playerCount: 2, width: 64, height: 64 });
const seat = (civId: string, playerId = 0) => ({
  playerId, name: civId, civId, team: playerId, colorIndex: playerId,
  isAI: playerId === 0, aiDifficulty: 'standard' as const,
});
const place = (defId: string, x: number, y: number, ownerId = 0): MapEntityPlacement =>
  ({ defId, ownerId, tileX: x, tileY: y, facingMilliDeg: 0 });
const group = (defId: string, count: number, x: number, y: number, ownerId = 0) =>
  Array.from({ length: count }, (_, i) => place(defId, x + i % 3, y + Math.floor(i / 3), ownerId));

function town(civId: string, age: AgeId, placements: MapEntityPlacement[]) {
  const width = 48, height = 48;
  const sim = new SimEngine(rules, {
    seed, players: [{ ...seat(civId), aiDifficulty: 'grandmaster' }, seat('aegis_kingdom', 1)],
    map: { formatVersion: 1, templateId: 'open_plains', id: 'm22', name: 'M22', seed, width, height,
      terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(0),
      playerStarts: [], triggers: [], placements: [place('town_center', 6, 12), place('town_center', 41, 41, 1),
        ...Array.from({ length: 8 }, (_, i) => place('house', 2 + i * 4, 3)), ...placements] },
  });
  // A developed scenario with normal training times and no pre-granted age-kit technologies.
  const owner = sim.players.get(0)!;
  owner.age = age;
  owner.resources = { food: 6000, wood: 6000, gold: 6000, stone: 4000 };
  return sim;
}

it.each([...rules.civilizations.keys()])('%s completes a standard Dark opening with a working age transition', civ => {
  const sim = new SimEngine(rules, { seed, map: opening, players: [seat(civ)] });
  const owner = sim.players.get(0)!;
  const unstarted = new Map<number, number>();
  let cisterns = 0, longestWait = 0;
  // Same map, seed, slot, native starts and difficulty as the 8-civ economy lab.
  while (owner.age === 'dark' && sim.tick < 3 * 60 * SIM_TPS) {
    sim.step();
    if (sim.tick % SIM_TPS !== 0) continue;
    let count = 0;
    for (const b of sim.entities.roster.buildings) {
      if (b.ownerId !== 0) continue;
      if (b.defId === 'aqueduct_cistern') count++;
      if (b.isComplete || b.constructionWorkDone || !rules.getEntity(b.defId).tags.includes('age_landmark')) continue;
      const start = unstarted.get(b.id) ?? sim.tick;
      unstarted.set(b.id, start);
      longestWait = Math.max(longestWait, sim.tick - start);
    }
    cisterns = Math.max(cisterns, count);
  }
  expect(owner.age).toBe('feudal');
  expect(cisterns, 'Dark age cisterns on the same opening').toBeLessThanOrEqual(1);
  expect(longestWait, 'ticks with zero work at a paid age landmark').toBeLessThan(30 * SIM_TPS);
}, 30_000);

it.each([
  ['pavise_warden', 'castle', 'barracks', 'archer'],
  ['field_pioneer', 'castle', 'barracks', 'stone_wall'],
  ['carbine_dragoon', 'imperial', 'stable', 'knight'],
  ['carbine_dragoon', 'imperial', 'stable', 'mangonel'],
] as const)('trains %s in %s from its %s after sighting %s', (unit, age, yard, target) => {
  const sim = town('xuanyao_dynasty', age, [place(yard, 10, 23), place('scout_cavalry', 22, 19),
    ...group(target, target === 'stone_wall' ? 1 : 4, 24, 19, 1)]);
  expect(sim.getPlayerView(0).visibleEnemies.some(e => e.defId === target)).toBe(true);
  const producer = sim.entities.roster.buildings.find(b => b.defId === yard)!;
  while (sim.tick < 5 * SIM_TPS && !producer.productionQueue.some(q => q.id === unit)) sim.step();
  expect(producer.productionQueue.map(q => q.id)).toContain(unit);
});

it('trains a field medic into a wounded column and restores a soldier’s actual hit points', () => {
  const sim = town('aegis_kingdom', 'castle', [place('monastery', 13, 13), ...group('militia', 6, 16, 15)]);
  const wounded = sim.entities.roster.units.filter(u => u.defId === 'militia');
  for (const u of wounded) u.hp = 10;
  const healed = () => wounded.some(u => u.hp > 10);
  while (sim.tick < 1200 && !healed()) sim.step();
  const medic = sim.entities.roster.units.find(u => u.defId === 'hospitaller_standard');
  expect(medic).toBeDefined();
  expect(sim.exportReplay().commandLog.some(({ commands }) => commands.some(c => c.type === 'attack_target' &&
    c.entityIds.includes(medic!.id) && wounded.some(u => u.id === c.targetEntityId)))).toBe(true);
  expect(healed()).toBe(true);
});

it('researches transport, construction and one cavalry reform in an established working town', () => {
  const targets = ['hand_cart', 'harvest_baskets', 'timber_sledges', 'mine_carts', 'pulley_scaffolding'];
  const sim = town('aegis_kingdom', 'imperial', [place('lumber_camp', 6, 22), place('mill', 12, 22),
    place('mining_camp', 17, 22), place('university', 23, 22), place('stable', 7, 32),
    ...group('knight', 8, 10, 27), ...group('villager', 18, 9, 17),
    place('berry_bush', 14, 19, GAIA_PLAYER_ID), place('oak_tree', 6, 21, GAIA_PLAYER_ID),
    place('gold_mine', 20, 22, GAIA_PLAYER_ID)]);
  const owner = sim.players.get(0)!;
  const choices = ['m21_shock_saddles', 'm21_remount_posts'];
  const complete = () => targets.every(id => owner.researchedTechIds.has(id)) && choices.some(id => owner.researchedTechIds.has(id));
  while (sim.tick < 6000 && !complete()) sim.step();
  expect([...owner.researchedTechIds]).toEqual(expect.arrayContaining(targets));
  expect(choices.filter(id => owner.researchedTechIds.has(id))).toHaveLength(1);
}, 30_000);

it.each([
  ['aegis_kingdom', 'ut_estate_lances'], ['steppe_khanate', 'ut_kurultai_spoils'],
  ['xuanyao_dynasty', 'ut_arsenal_rotations'], ['crescent_sultanate', 'ut_caravan_bonds'],
  ['frostwolf_jarldom', 'ut_hearth_muster'], ['aurelian_empire', 'ut_cistern_rolls'],
  ['solaris_dominion', 'ut_dawn_procession'], ['ironforge_guild', 'ut_furnace_gauges'],
])('%s commissions its legal M21 civilization research %s', (civId, techId) => {
  const sim = town(civId, 'imperial', [place('castle', 12, 24), ...group(rules.getCivilization(civId).uniqueUnitId!, 5, 15, 18)]);
  const commissioned = () => sim.entities.roster.buildings.find(b =>
    b.ownerId === 0 && b.productionQueue.some(q => q.kind === 'tech' && q.id === techId));
  while (sim.tick < 4000 && !commissioned()) sim.step();
  expect(rules.getTech(techId).researchedAtIds).toContain(commissioned()?.defId);
});
