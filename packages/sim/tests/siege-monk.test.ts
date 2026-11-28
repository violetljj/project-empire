import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { atan2MilliDeg, milliToTile } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';

function scenario(registry = new ContentRegistry([BASE_CONTENT_PACK])): SimEngine {
  const size = 48;
  return new SimEngine(registry, {
    seed: 707,
    map: {
      formatVersion: 1, id: 'siege_trial', name: 'Siege trial', seed: 707, templateId: 'open_plains',
      width: size, height: size, elevation: Array(size * size).fill(1), terrain: Array(size * size).fill('grass'),
      playerStarts: [{ playerIndex: 0, tileX: 4, tileY: 4 }, { playerIndex: 1, tileX: 43, tileY: 41 }],
      placements: [], triggers: [],
    },
    players: ['frostwolf_jarldom', 'aegis_kingdom'].map((civId, i) => ({
      civId, playerId: i, team: i, colorIndex: i, name: civId, isAI: false,
    })),
  });
}

function advance(sim: SimEngine, ticks: number): void {
  for (let i = 0; i < ticks; i++) sim.step();
}

function until(sim: SimEngine, condition: () => boolean, maxTicks: number): void {
  for (let i = 0; i < maxTicks && !condition(); i++) sim.step();
  expect(condition(), `Condition unfulfilled at tick ${sim.tick}`).toBe(true);
}

function gather(monk: SimEntity, relic: SimEntity): SimCommand {
  return { type: 'gather', playerId: monk.ownerId, entityIds: [monk.id], resourceEntityId: relic.id };
}

function attack(unit: SimEntity, target: SimEntity): SimCommand {
  return { type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id };
}

function groundRelics(sim: SimEngine): SimEntity[] {
  return [...sim.entities.values()].filter(e => e.defId === 'relic' && e.ownerId === GAIA_PLAYER_ID
    && e.action !== 'dead' && e.garrisonedInId === undefined);
}

describe('civilization production rules', () => {
  it('rejects a banned foundation, unit and technology before spending, with a legal control for each', () => {
    const sim = scenario();
    for (const player of sim.players.values()) {
      player.age = 'imperial';
      player.resources = { food: 3000, wood: 3000, gold: 3000, stone: 3000 };
      player.researchedTechIds.add('scale_barding');
      const id = player.playerId;
      const stable = sim.spawnEntityAtTile('stable', id, 8 + id * 18, 20, true);
      const smith = sim.spawnEntityAtTile('blacksmith', id, 8 + id * 18, 24, true);
      const builder = [...sim.entities.values()].find(e => e.ownerId === id && e.defId === 'villager')!;
      const before = { ...player.resources };
      sim.step([
        { type: 'build', playerId: id, builderIds: [builder.id], buildingDefId: 'stone_wall', tileX: 7 + id * 25, tileY: 16 },
        { type: 'train', playerId: id, buildingId: stable.id, unitDefId: 'knight', count: 1 },
        { type: 'research', playerId: id, buildingId: smith.id, techId: 'chain_barding' },
      ]);
      const walls = [...sim.entities.values()].filter(e => e.ownerId === id && e.defId === 'stone_wall');
      if (id === 0) {
        expect(walls).toHaveLength(0);
        expect(stable.productionQueue).toEqual([]);
        expect(smith.productionQueue).toEqual([]);
        expect(player.resources).toEqual(before);
      } else {
        expect(walls).toHaveLength(1);
        expect(stable.productionQueue[0]?.id).toBe('knight');
        expect(smith.productionQueue[0]?.id).toBe('chain_barding');
        expect(player.resources.stone).toBeLessThan(before.stone);
      }
    }
  });

  it('requires every completed prerequisite and resolves castle exclusives from the owning civilization', () => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    const civ = pack.civilizations.find(c => c.id === 'frostwolf_jarldom')!;
    const unique = pack.techs.find(t => t.id === civ.uniqueTechIds[0])!;
    // A mod may grant a castle slot solely through the civilization's unique list.
    unique.researchedAtIds = [];
    unique.requiresTechIds = ['loom', 'wheelbarrow'];
    unique.researchTicks = 2;
    pack.techs.find(t => t.id === 'wheelbarrow')!.researchTicks = 3;
    const sim = scenario(new ContentRegistry([pack]));
    const owner = sim.players.get(0)!;
    owner.age = 'imperial';
    owner.resources = { food: 5000, wood: 5000, gold: 5000, stone: 5000 };
    owner.researchedTechIds.add('loom');
    const castle = sim.spawnEntityAtTile('castle', 0, 12, 12, true);
    const tc = [...sim.entities.values()].find(e => e.ownerId === 0 && e.defId === 'town_center')!;
    const foreign = sim.registry.getCivilization(sim.players.get(1)!.civId);
    const research = (techId: string, buildingId = castle.id): SimCommand => ({ type: 'research', playerId: 0, techId, buildingId });
    const train = (unitDefId: string): SimCommand => ({ type: 'train', playerId: 0, unitDefId, buildingId: castle.id, count: 1 });
    const before = { ...owner.resources };
    sim.step([research(unique.id), research(foreign.uniqueTechIds[0]!), train(foreign.uniqueUnitId)]);
    expect(castle.productionQueue).toHaveLength(0);
    expect(owner.resources).toEqual(before);
    sim.step([research('wheelbarrow', tc.id), research(unique.id)]);
    expect(castle.productionQueue).toHaveLength(0);
    advance(sim, 2);
    expect(owner.researchedTechIds.has('wheelbarrow')).toBe(true);
    sim.step([research(unique.id), train(civ.uniqueUnitId), train('trebuchet')]);
    expect(castle.productionQueue.map(q => q.id)).toEqual([unique.id, civ.uniqueUnitId, 'trebuchet']);
    sim.step();
    expect(owner.researchedTechIds.has(unique.id)).toBe(true);
    until(sim, () => [...sim.entities.values()].some(e => e.defId === civ.uniqueUnitId && e.ownerId === 0), 600);
  });
});

describe('siege and defensive fire', () => {
  it.each(['mangonel', 'trebuchet'])('enforces the exact minimum range for explicit and automatic %s targets', defId => {
    const sim = scenario();
    const siege = sim.spawnEntityAtTile(defId, 0, 15, 20, true);
    const tooClose = sim.spawnEntityAtTile('battering_ram', 1, 16, 20, true);
    const min = sim.getDefForEntity(siege).combat!.weapons[0]!.minRangeMilli;
    tooClose.stance = 'no_attack';
    tooClose.x = siege.x + min - 1;
    siege.stance = 'stand_ground';
    sim.step([attack(siege, tooClose)]);
    expect(sim.projectiles.filter(p => p.sourceEntityId === siege.id)).toHaveLength(0);
    const atMinimum = sim.spawnEntityAtTile('battering_ram', 1, 15, 26, true);
    atMinimum.stance = 'no_attack';
    atMinimum.y = siege.y + min;
    sim.step([{ type: 'stop', playerId: 0, entityIds: [siege.id] }]);
    if (sim.getDefForEntity(siege).combat!.weapons[0]!.requiresUnpacked) {
      expect(siege.targetEntityId).toBe(atMinimum.id);
      expect(sim.projectiles.some(p => p.sourceEntityId === siege.id)).toBe(false);
      until(sim, () => sim.projectiles.some(p => p.sourceEntityId === siege.id), 20);
    }
    expect(sim.projectiles.filter(p => p.sourceEntityId === siege.id).map(p => p.targetEntityId)).toEqual([atMinimum.id]);
  });

  it('applies full and 60% splash damage at exact integer boundaries and resolves casualties by ID', () => {
    const sim = scenario();
    const siege = sim.spawnEntityAtTile('mangonel', 0, 15, 20, true);
    const center = sim.spawnEntityAtTile('knight', 1, 20, 20, true);
    center.stance = 'no_attack';
    sim.step([attack(siege, center)]);
    const shot = sim.projectiles.find(p => p.sourceEntityId === siege.id)!;
    const radius = shot.splashRadiusMilli;
    advance(sim, shot.totalTicks - 1);
    const place = (dx: number, dy: number) => {
      const unit = sim.spawnEntityAtTile('knight', 1, 20, 20, true);
      unit.x = shot.targetX + dx;
      unit.y = shot.targetY + dy;
      unit.stance = 'no_attack';
      return unit;
    };
    const half = place(radius / 2, 0);
    const outer = place(-radius / 2 - 1, 0);
    const edge = place(0, radius);
    const outside = place(0, -radius - 1);
    const first = place(0, 100);
    const second = place(0, -100);
    first.hp = second.hp = 1;
    // Deliberately permute storage order before the impact.
    sim.entities.delete(first.id);
    sim.entities.set(first.id, first);
    sim.step();
    const full = center.maxHp - center.hp;
    expect(full).toBeGreaterThan(3);
    expect(half.maxHp - half.hp).toBe(full);
    expect(outer.maxHp - outer.hp).toBe(Math.trunc(full * 60 / 100));
    expect(edge.maxHp - edge.hp).toBe(Math.trunc(full * 60 / 100));
    expect(outside.hp).toBe(outside.maxHp);
    const deaths = sim.getRenderSnapshot(0).events.flatMap(e => e.type === 'entity_died' ? [e.entityId] : []);
    expect(deaths).toEqual([first.id, second.id]);
  });

  it('auto-fires from a tower on reload and grants one extra arrow per garrisoned villager', () => {
    const sim = scenario();
    const tower = sim.spawnEntityAtTile('watch_tower', 0, 20, 20, true);
    const villagers = [19, 21].map(y => sim.spawnEntityAtTile('villager', 0, 19, y, true));
    const target = sim.spawnEntityAtTile('battering_ram', 1, 26, 20, true);
    target.stance = 'no_attack';
    const weapon = sim.getDefForEntity(tower).combat!.weapons[0]!;
    const arrows = () => sim.projectiles.filter(p => p.sourceEntityId === tower.id);
    until(sim, () => arrows().length > 0, 3);
    expect(arrows().map(p => p.targetEntityId)).toEqual([target.id]);
    const firstId = arrows()[0]!.id;
    sim.step([{ type: 'garrison', playerId: 0, entityIds: villagers.map(v => v.id), buildingId: tower.id }]);
    advance(sim, weapon.reloadTicks - 2);
    expect(tower.garrisonedIds).toHaveLength(2);
    expect(arrows().some(p => p.id > firstId)).toBe(false);
    sim.step();
    expect(arrows().map(p => p.targetEntityId)).toEqual([target.id, target.id, target.id]);
    sim.step([{ type: 'ungarrison', playerId: 0, buildingId: tower.id }]);
    expect(tower.garrisonedIds).toHaveLength(0);
    expect(villagers.every(v => v.garrisonedInId === undefined)).toBe(true);
  });

  it('counts distant garrison orders only on arrival and lets survivors march after a tower collapses', () => {
    const sim = scenario();
    const tower = sim.spawnEntityAtTile('watch_tower', 0, 20, 20, true);
    const villager = sim.spawnEntityAtTile('villager', 0, 10, 20, true);
    const target = sim.spawnEntityAtTile('battering_ram', 1, 26, 20, true);
    target.stance = 'no_attack';
    const startX = villager.x;
    sim.step([{ type: 'garrison', playerId: 0, entityIds: [villager.id], buildingId: tower.id }]);
    const arrows = () => sim.projectiles.filter(p => p.sourceEntityId === tower.id);
    expect(arrows()).toHaveLength(1);
    advance(sim, 40);
    expect(villager.x).toBeGreaterThan(startX);
    expect(tower.garrisonedIds).toHaveLength(0);
    expect(arrows()).toHaveLength(1);
    until(sim, () => villager.garrisonedInId === tower.id, 200);
    until(sim, () => arrows().length === 2, 50);

    const raider = sim.spawnEntityAtTile('militia', 1, 21, 20, true);
    raider.stance = 'no_attack';
    tower.hp = 1;
    sim.step([attack(raider, tower)]);
    until(sim, () => tower.action === 'dead', 20);
    expect(villager.garrisonedInId).toBeUndefined();
    expect(villager.hp).toBeGreaterThan(0);
    expect(sim.nav.isWalkable(milliToTile(villager.x), milliToTile(villager.y), PassabilityDomain.LAND)).toBe(true);
    const goal = { x: 12_500, y: 18_500 };
    sim.step([{ type: 'move', playerId: 0, entityIds: [villager.id], target: goal }]);
    until(sim, () => (villager.x - goal.x) ** 2 + (villager.y - goal.y) ** 2 < 500 ** 2, 240);
  });

  it.each(['town_center', 'watch_tower', 'castle'])('%s fires a full volley only at visible, exposed enemies', defId => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    // Make part of the firing range dependent on an allied spotter.
    pack.entities.find(e => e.id === defId)!.visionRadiusTiles = 2;
    const sim = scenario(new ContentRegistry([pack]));
    const fort = sim.spawnEntityAtTile(defId, 0, 17, 17, true);
    const friend = sim.spawnEntityAtTile('villager', 0, 14, 18, true);
    const enemy = sim.spawnEntityAtTile('villager', 1, 23, 19, true);
    const shelter = sim.spawnEntityAtTile('watch_tower', 1, 24, 19, true);
    shelter.stance = 'no_attack';
    const arrows = () => sim.projectiles.filter(p => p.sourceEntityId === fort.id);
    sim.step([attack(fort, friend)]);
    sim.step([attack(fort, enemy)]);
    expect(arrows()).toHaveLength(0);

    const spotter = sim.spawnEntityAtTile('scout_cavalry', 0, 21, 23, true);
    spotter.stance = 'no_attack';
    until(sim, () => arrows().length > 0, 5);
    const weapon = sim.getDefForEntity(fort).combat!.weapons[0]!;
    expect(arrows()).toHaveLength(weapon.burstCount);
    expect(arrows().every(p => p.targetEntityId === enemy.id)).toBe(true);
    sim.step([{ type: 'garrison', playerId: 1, entityIds: [enemy.id], buildingId: shelter.id }]);
    expect(enemy.garrisonedInId).toBe(shelter.id);
    advance(sim, weapon.reloadTicks - 1);
    expect(enemy.hp).toBe(enemy.maxHp);
    expect(arrows().map(p => p.targetEntityId)).toEqual(Array(weapon.burstCount).fill(shelter.id));
  });
});

describe('monks and relics', () => {
  it('heals only living friendly biological units, including the 4000-milli boundary, every ten ticks', () => {
    const sim = scenario();
    const monk = sim.spawnEntityAtTile('monk', 0, 20, 20, true);
    const patient = sim.spawnEntityAtTile('villager', 0, 20, 24, true);
    const distant = sim.spawnEntityAtTile('villager', 0, 16, 20, true);
    distant.x--;
    const enemy = sim.spawnEntityAtTile('villager', 1, 20, 19, true);
    const siege = sim.spawnEntityAtTile('mangonel', 0, 22, 20, true);
    const building = sim.spawnEntityAtTile('house', 0, 18, 17, true);
    const fallen = sim.spawnEntityAtTile('militia', 0, 20, 18, true);
    fallen.hp = 0;
    fallen.action = 'dead';
    const ineligible = [distant, enemy, siege, building];
    for (const e of ineligible) { e.hp -= 5; e.stance = 'no_attack'; }
    patient.hp -= 5;
    advance(sim, 10);
    expect(patient.hp).toBe(patient.maxHp - 2);
    expect(monk.facingMilliDeg).toBe(atan2MilliDeg(patient.y - monk.y, patient.x - monk.x));
    advance(sim, 10);
    expect(patient.hp).toBe(patient.maxHp);
    expect(fallen.hp).toBe(0);
    expect(ineligible.map(e => e.maxHp - e.hp)).toEqual([5, 5, 5, 5]);

    const remote = sim.spawnEntityAtTile('villager', 0, 28, 24, true);
    remote.hp -= 3;
    sim.step([attack(monk, remote)]);
    until(sim, () => remote.hp === remote.maxHp, 180);
    expect((remote.x - monk.x) ** 2 + (remote.y - monk.y) ** 2).toBeLessThanOrEqual(4000 ** 2);
  });

  it('transports two relics to the nearest complete own monastery, pays per relic and drops both on destruction', () => {
    const sim = scenario();
    const monastery = sim.spawnEntityAtTile('monastery', 0, 17, 20, true);
    const farOwn = sim.spawnEntityAtTile('monastery', 0, 4, 29, true);
    const foundation = sim.spawnEntityAtTile('monastery', 0, 30, 20, false);
    const enemyMonastery = sim.spawnEntityAtTile('monastery', 1, 28, 24, true);
    const monks = [18, 23].map(y => sim.spawnEntityAtTile('monk', 0, 36, y, true));
    const relics = [18, 23].map(y => sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 28, y, true));
    sim.step(monks.map((m, i) => gather(m, relics[i]!)));
    expect(groundRelics(sim)).toHaveLength(2);
    until(sim, () => monks[0]!.carryingRelicId === relics[0]!.id, 240);
    expect(groundRelics(sim).map(e => e.id)).not.toContain(relics[0]!.id);
    until(sim, () => monastery.relicCount === 2, 500);
    expect(monks.map(m => m.carryingRelicId)).toEqual([undefined, undefined]);
    expect([farOwn, foundation, enemyMonastery].map(b => b.relicCount ?? 0)).toEqual([0, 0, 0]);
    expect(groundRelics(sim)).toHaveLength(0);

    const ownGold = sim.players.get(0)!.resources.gold;
    const enemyGold = sim.players.get(1)!.resources.gold;
    for (let period = 1; period <= 3; period++) {
      advance(sim, 40);
      expect(sim.players.get(0)!.resources.gold).toBe(ownGold + 2 * period);
      expect(sim.players.get(1)!.resources.gold).toBe(enemyGold);
    }
    const raider = sim.spawnEntityAtTile('militia', 1, 16, 21, true);
    monastery.hp = 1;
    sim.step([attack(raider, monastery)]);
    until(sim, () => monastery.action === 'dead', 60);
    const drops = groundRelics(sim);
    expect(drops).toHaveLength(2);
    const tiles = drops.map(r => [milliToTile(r.x), milliToTile(r.y)] as const);
    expect(new Set(tiles.map(([x, y]) => y * sim.map.width + x)).size).toBe(2);
    for (const [x, y] of tiles) {
      expect(sim.nav.isWalkable(x, y, PassabilityDomain.LAND)).toBe(true);
      expect(Math.abs(x - milliToTile(monastery.x)) + Math.abs(y - milliToTile(monastery.y))).toBeLessThanOrEqual(5);
    }
    const afterDestruction = sim.players.get(0)!.resources.gold;
    const enemyMonk = sim.spawnEntityAtTile('monk', 1, 14, 21, true);
    sim.step([gather(enemyMonk, drops[0]!)]);
    until(sim, () => enemyMonastery.relicCount === 1, 500);
    expect(sim.players.get(0)!.resources.gold).toBe(afterDestruction);
    expect(groundRelics(sim)).toHaveLength(1);
  });

  it('awards a contested relic once and returns it to walkable ground when its carrier dies', () => {
    const sim = scenario();
    const monks = [19, 21].map(x => sim.spawnEntityAtTile('monk', 0, x, 20, true));
    const relic = sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 20, 20, true);
    sim.step([gather(monks[1]!, relic), gather(monks[0]!, relic)]);
    until(sim, () => monks.some(m => m.carryingRelicId === relic.id), 40);
    const carriers = monks.filter(m => m.carryingRelicId === relic.id);
    expect(carriers).toHaveLength(1);
    expect(groundRelics(sim)).toHaveLength(0);
    const carrier = carriers[0]!;
    const raider = sim.spawnEntityAtTile('militia', 1, milliToTile(carrier.x), milliToTile(carrier.y) - 1, true);
    carrier.hp = 1;
    sim.step([attack(raider, carrier)]);
    until(sim, () => carrier.action === 'dead', 50);
    const drops = groundRelics(sim);
    expect(drops).toHaveLength(1);
    expect(sim.nav.isWalkable(milliToTile(drops[0]!.x), milliToTile(drops[0]!.y), PassabilityDomain.LAND)).toBe(true);
  });

  it('hashes carried and deposited relics and reproduces siege and relic commands at every replay checkpoint', () => {
    const setup = () => {
      const sim = scenario();
      const monk = sim.spawnEntityAtTile('monk', 0, 18, 20, true);
      const relic = sim.spawnEntityAtTile('relic', GAIA_PLAYER_ID, 22, 20, true);
      const monastery = sim.spawnEntityAtTile('monastery', 0, 9, 20, true);
      const siege = sim.spawnEntityAtTile('mangonel', 0, 16, 32, true);
      const target = sim.spawnEntityAtTile('battering_ram', 1, 22, 32, true);
      target.stance = 'no_attack';
      return { sim, monk, relic, monastery, siege, target };
    };
    const live = setup();
    const initial = live.sim.computeStateHash();
    live.monk.carryingRelicId = live.relic.id;
    expect(live.sim.computeStateHash()).not.toBe(initial);
    live.monk.carryingRelicId = undefined;
    live.monastery.relicCount = 1;
    expect(live.sim.computeStateHash()).not.toBe(initial);
    live.monastery.relicCount = undefined;
    expect(live.sim.computeStateHash()).toBe(initial);
    live.sim.step([gather(live.monk, live.relic), attack(live.siege, live.target)]);
    expect(live.sim.projectiles.some(p => p.sourceEntityId === live.siege.id)).toBe(true);
    advance(live.sim, 349);
    expect(live.monastery.relicCount).toBe(1);
    const log = live.sim.exportReplay();
    const commands = new Map(log.commandLog.map(bundle => [bundle.tick, bundle.commands]));
    const replay = setup();
    while (replay.sim.tick < live.sim.tick) replay.sim.step(commands.get(replay.sim.tick));
    expect(log.checksums).toHaveLength(4);
    expect(replay.sim.exportReplay().checksums).toEqual(log.checksums);
    expect(replay.sim.computeStateHash()).toBe(live.sim.computeStateHash());
    expect(replay.monastery.relicCount).toBe(1);
  });
});
