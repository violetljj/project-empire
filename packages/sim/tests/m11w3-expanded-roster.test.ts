import { describe, expect, it } from 'vitest';
import { PassabilityDomain, type AgeId, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';
import { computeBuildingAuraBonus } from '../src/systems/building-auras.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const roster = [
  ['aegis_kingdom', 'jousting_arena', 'royal_longbowman', 'archery_range', 'militaryTrainPct', 25],
  ['steppe_khanate', 'khan_ger_fort', 'nomad_horse_archer', 'archery_range', 'militaryTrainPct', 20],
  ['xuanyao_dynasty', 'pagoda_beacon', 'treasure_junk', 'dock', 'buildSpeedPct', 30],
  ['crescent_sultanate', 'madrasa_dome', 'mamluk_dhow', 'dock', 'buildingHealPerInterval', 6],
  ['frostwolf_jarldom', 'runestone_circle', 'viking_longboat', 'dock', 'infantryHealPerInterval', 6],
  ['aurelian_empire', 'theodosian_bastion', 'dromon_fire_ship', 'dock', 'buildingHealPerInterval', 12],
  ['solaris_dominion', 'obsidian_forge', 'eagle_scout', 'barracks', 'miningGatherPct', 25],
  ['ironforge_guild', 'iron_rail_depot', 'organ_gun', 'siege_workshop', 'miningGatherPct', 35],
] as const;

function field(civs: string[], age: AgeId = 'imperial') {
  const size = 48;
  const sim = new SimEngine(registry, { seed: 114, map: {
    formatVersion: 1, id: 'roster', name: 'Roster', templateId: 'open_plains', seed: 114,
    width: size, height: size, elevation: Array(size * size).fill(0),
    terrain: Array.from({ length: size * size }, (_, i) =>
      i >= size * 32 ? 'deep_water' : i >= size * 31 ? 'shallow_water' : 'grass'),
    playerStarts: [], placements: [], triggers: [],
  }, players: civs.map((civId, id) => ({ civId, playerId: id, team: id, colorIndex: id, name: civId, isAI: false })) });
  for (const p of sim.players.values()) {
    sim.spawnEntityAtTile('town_center', p.playerId, p.playerId ? 40 : 1, 1, true);
    p.resources = { food: 5000, wood: 5000, gold: 5000, stone: 5000 };
  }
  sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true },
    ...civs.map((_, playerId): SimCommand => ({ type: 'debug_set_age', playerId, age }))]);
  return sim;
}

function find(sim: SimEngine, id: string, owner = 0) {
  return [...sim.entities.values()].find(e => e.defId === id && e.ownerId === owner && e.action !== 'dead');
}
function until(sim: SimEngine, done: () => boolean, budget: number) {
  for (let i = 0; i < budget && !done(); i++) sim.step();
  expect(done(), `condition unfulfilled at tick ${sim.tick}`).toBe(true);
}
const build = (worker: SimEntity, buildingDefId: string, tileX: number, tileY: number): SimCommand =>
  ({ type: 'build', playerId: worker.ownerId, builderIds: [worker.id], buildingDefId, tileX, tileY });
const train = (host: SimEntity, unitDefId: string): SimCommand =>
  ({ type: 'train', playerId: host.ownerId, buildingId: host.id, unitDefId, count: 1 });
const attack = (from: SimEntity, to: SimEntity): SimCommand =>
  ({ type: 'attack_target', playerId: from.ownerId, entityIds: [from.id], targetEntityId: to.id });

describe('M11 Wave 3 civilization rosters', () => {
  it.each(roster)('%s owns both unique pairs and activates its Castle Age building', (id, site, extra, host, effect, value) => {
    const sim = field([id], 'feudal');
    const builder = sim.spawnEntityAtTile('villager', 0, 17, 15, true);
    const civ = registry.getCivilization(id);
    expect(civ.extraUniqueBuildingIds).toEqual([site]);
    expect(civ.extraUniqueUnitIds).toEqual([extra]);
    expect(registry.getEntity(site).age).toBe('castle');
    sim.step([build(builder, site, 18, 16)]);
    expect(find(sim, site)).toBeUndefined();
    sim.step([{ type: 'debug_set_age', playerId: 0, age: 'castle' }]);
    const hosts = new Map<string, SimEntity>();
    for (const [i, producer] of ['castle', 'archery_range', 'siege_workshop', 'barracks'].entries()) {
      hosts.set(producer, sim.spawnEntityAtTile(producer, 0, 1 + 7 * i, 6, true));
    }
    hosts.set('dock', sim.spawnEntityAtTile('dock', 0, 12, 30, true));
    sim.step([build(builder, site, 18, 16), build(builder, civ.uniqueBuildingId!, 4, 23)]);
    expect(find(sim, site)?.isComplete).toBe(true);
    expect(find(sim, civ.uniqueBuildingId!)?.isComplete).toBe(true);

    const target = effect === 'infantryHealPerInterval' ? 'militia' : 'house';
    const inside = sim.spawnEntityAtTile(target, 0, 22, 16, true);
    const outside = sim.spawnEntityAtTile(target, 0, 35, 16, true);
    if (effect === 'buildingHealPerInterval' || effect === 'infantryHealPerInterval') {
      inside.hp -= 30;
      outside.hp -= 30;
      while (sim.tick < 40) sim.step();
      // Both receive the same civ-wide recovery. Only the nearby target also receives the building pulse.
      expect((outside.maxHp - outside.hp) - (inside.maxHp - inside.hp)).toBe(value);
    } else {
      const bonus = computeBuildingAuraBonus(sim);
      expect(bonus(inside, effect)).toBe(value);
      expect(bonus(outside, effect)).toBe(0);
    }

    sim.step([{ type: 'debug_set_age', playerId: 0, age: 'imperial' },
      { type: 'debug_set_flags', playerId: 0, instantBuild: false }]);
    const denied: SimCommand[] = [];
    for (const [foreign, foreignSite, foreignUnit, foreignHost] of roster) {
      if (foreign === id) continue;
      const other = registry.getCivilization(foreign);
      denied.push(build(builder, other.uniqueBuildingId!, 30, 22), build(builder, foreignSite, 30, 22),
        train(hosts.get('castle')!, other.uniqueUnitId), train(hosts.get(foreignHost)!, foreignUnit));
    }
    if (id === 'solaris_dominion') {
      const stable = sim.spawnEntityAtTile('stable', 0, 30, 7, true);
      denied.push(train(stable, 'hussar_raider'));
      hosts.set('stable', stable);
    }
    const wallet = { ...sim.players.get(0)!.resources };
    const count = sim.entities.size;
    sim.step(denied);
    expect(sim.players.get(0)!.resources).toEqual(wallet);
    expect(sim.entities.size).toBe(count);
    for (const producer of hosts.values()) expect(producer.productionQueue).toHaveLength(0);
    sim.step([train(hosts.get('castle')!, civ.uniqueUnitId), train(hosts.get(host)!, extra)]);
    expect(hosts.get('castle')!.productionQueue[0]?.id).toBe(civ.uniqueUnitId);
    expect(hosts.get(host)!.productionQueue[0]?.id).toBe(extra);
    if (extra === 'royal_longbowman' || extra === 'organ_gun') {
      sim.step([train(hosts.get('castle')!, extra)]);
      expect(hosts.get('castle')!.productionQueue[1]?.id).toBe(extra);
    }
  });

  it('researches both university technologies at the Madrasa Dome', () => {
    const sim = field(['crescent_sultanate'], 'castle');
    const builder = sim.spawnEntityAtTile('villager', 0, 12, 15, true);
    sim.step([build(builder, 'madrasa_dome', 13, 16)]);
    const school = find(sim, 'madrasa_dome')!;
    for (const techId of ['masonry', 'ballistics']) {
      sim.step([{ type: 'research', playerId: 0, buildingId: school.id, techId }]);
      expect(sim.players.get(0)!.researchedTechIds.has(techId)).toBe(true);
    }
  });

  it('builds the forward camp, vault and bastion and applies their distinct effects', () => {
    const sim = field(['aegis_kingdom', 'aegis_kingdom']);
    const builder = sim.spawnEntityAtTile('villager', 0, 8, 14, true);
    sim.step([build(builder, 'war_camp', 5, 14), build(builder, 'treasury_vault', 17, 14),
      build(builder, 'stone_bastion', 30, 14)]);
    const camp = find(sim, 'war_camp')!, vault = find(sim, 'treasury_vault')!, bastion = find(sim, 'stone_bastion')!;
    expect([camp.isComplete, vault.isComplete, bastion.isComplete]).toEqual([true, true, true]);
    sim.step([train(camp, 'spearman')]);
    const spear = find(sim, 'spearman')!;
    spear.hp -= 10;
    const gold = sim.players.get(0)!.resources.gold;
    while (sim.tick < 40) sim.step();
    expect(spear.hp).toBe(spear.maxHp - 8);
    expect(computeBuildingAuraBonus(sim)(spear, 'unitAttackPct')).toBe(10);
    expect(computeBuildingAuraBonus(sim)(vault, 'miningGatherPct')).toBe(15);
    expect(sim.players.get(0)!.resources.gold - gold).toBe(4);
    const enemy = sim.spawnEntityAtTile('battering_ram', 1, 37, 15, true);
    sim.step([attack(bastion, enemy)]);
    expect(sim.projectiles.filter(p => p.sourceEntityId === bastion.id && p.targetEntityId === enemy.id)).toHaveLength(3);
    until(sim, () => enemy.hp < enemy.maxHp, 60);
  });

  it.each([
    ['halberdier', 'barracks', 'knight', 1, 30, 12],
    ['shield_swordsman', 'barracks', 'archer', 4, 12, 70],
    ['hussar_raider', 'stable', 'monk', 5, 18, 50],
  ] as const)('%s trains at the %s and counters the %s', (id, producer, enemyId, gap, hit, hpLeft) => {
    const sim = field(['aegis_kingdom', 'aegis_kingdom']);
    const host = sim.spawnEntityAtTile(producer, 0, 13, 12, true);
    sim.step([train(host, id)]);
    const fighter = find(sim, id)!;
    const enemy = sim.spawnEntityAtTile(enemyId, 1, milliToTile(fighter.x) + gap, milliToTile(fighter.y), true);
    sim.step([attack(fighter, enemy), attack(enemy, fighter)]);
    until(sim, () => enemy.hp < enemy.maxHp, 100);
    expect(enemy.maxHp - enemy.hp).toBeGreaterThanOrEqual(hit);
    until(sim, () => enemy.action === 'dead', 220);
    expect(fighter.ownerId).toBe(0);
    expect(fighter.hp).toBeGreaterThan(hpLeft);
  });
});

describe('civilization flagships', () => {
  it.each([
    ['xuanyao_dynasty', 'treasure_junk', 'imperial', 112, 9, 'cannonball', 2],
    ['crescent_sultanate', 'mamluk_dhow', 'castle', 155, 6, 'arrow', 3],
    ['frostwolf_jarldom', 'viking_longboat', 'feudal', 152, 6, 'arrow', 4],
    ['aurelian_empire', 'dromon_fire_ship', 'castle', 132, 4, 'fire_stream', 1],
  ] as const)('%s launches, sails and fires its %s', (civ, id, age, speed, range, kind, burst) => {
    const sim = field([civ, 'aegis_kingdom'], age);
    const dock = sim.spawnEntityAtTile('dock', 0, 12, 30, true);
    sim.step([train(dock, id)]);
    const ship = find(sim, id)!;
    expect(sim.nav.isWalkable(milliToTile(ship.x), milliToTile(ship.y), PassabilityDomain.WATER | PassabilityDomain.SHALLOW)).toBe(true);
    expect(sim.getDefForEntity(ship).locomotion?.speedMilliPerTick).toBe(speed);
    const target = { x: tileToMilliCenter(20), y: tileToMilliCenter(37) };
    sim.step([{ type: 'move', playerId: 0, entityIds: [ship.id], target }]);
    until(sim, () => (ship.x - target.x) ** 2 + (ship.y - target.y) ** 2 < 100 ** 2, 180);
    const victim = sim.spawnEntityAtTile('transport_ship', 1, 20 + range, 37, true);
    sim.spawnEntityAtTile('fishing_boat', 0, 20 + range, 39, true);
    sim.step([attack(ship, victim)]);
    until(sim, () => sim.projectiles.some(p => p.sourceEntityId === ship.id), 4);
    expect(sim.projectiles.filter(p => p.sourceEntityId === ship.id && p.targetEntityId === victim.id)
      .map(p => p.kind)).toEqual(Array(burst).fill(kind));
    until(sim, () => victim.hp < victim.maxHp, 60);
  });

  it('rechecks an inherited dock queue before launching a flagship', () => {
    const sim = field(['xuanyao_dynasty', 'aegis_kingdom']);
    const dock = sim.spawnEntityAtTile('dock', 0, 12, 30, true);
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: false },
      train(dock, 'treasure_junk'), train(dock, 'fishing_boat')]);
    expect(dock.productionQueue.map(q => q.id)).toEqual(['treasure_junk', 'fishing_boat']);
    dock.ownerId = 1;
    sim.step([{ type: 'debug_set_flags', playerId: 0, instantBuild: true }]);
    until(sim, () => !!find(sim, 'fishing_boat', 1), 3);
    expect(find(sim, 'treasure_junk', 1)).toBeUndefined();
    expect(dock.productionQueue).toHaveLength(0);
  });
});
