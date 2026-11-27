import { describe, expect, it } from 'vitest';
import {
  FogState, GAIA_PLAYER_ID, MatchAnalyticsSchema, PassabilityDomain, ReplayDocumentSchema, SIM_TPS,
  type FormationType, type MapDocument, type SimCommand, type TurretUpgradeId,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import { SimEngine } from '../src/engine.js';
import type { SimEntity, SimInitConfig } from '../src/types.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 36;
type Rules = Omit<SimInitConfig, 'seed' | 'map' | 'players'>;
type Placement = MapDocument['placements'][number];
const place = (defId: string, ownerId: number, tileX: number, tileY: number): Placement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const players = [0, 1].map(playerId => ({
  playerId, team: playerId, colorIndex: playerId, civId: 'aegis_kingdom', name: 'P' + playerId, isAI: false,
}));

function field(extra: Placement[], rules: Rules = {}, edit?: (map: MapDocument) => void): SimEngine {
  const map: MapDocument = {
    formatVersion: 1, id: 'm13_range', name: 'M13 range', templateId: 'open_plains', seed: 125,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
    playerStarts: [], placements: [place('town_center', 0, 1, 1), place('town_center', 1, 30, 30), ...extra],
    triggers: [],
  };
  edit?.(map);
  return new SimEngine(registry, { seed: map.seed, map, players, ...rules });
}

function find(sim: SimEngine, defId: string, ownerId: number): SimEntity {
  const entity = [...sim.entities.values()].find(e => e.defId === defId && e.ownerId === ownerId && e.action !== 'dead');
  if (!entity) throw new Error('Missing ' + defId + ' for player ' + ownerId);
  return entity;
}

function toTick(sim: SimEngine, tick: number): void {
  while (sim.tick < tick) sim.step();
}

function until(sim: SimEngine, done: () => boolean, budget: number): void {
  const end = sim.tick + budget;
  while (!done() && sim.tick < end) sim.step();
  expect(done(), 'condition at tick ' + sim.tick).toBe(true);
}

function replay(sim: SimEngine, fresh: SimEngine): void {
  const { commandLog, checksums } = sim.exportReplay();
  const orders = new Map(commandLog.map(entry => [entry.tick, entry.commands]));
  while (fresh.tick < sim.tick) fresh.step(orders.get(fresh.tick));
  expect(fresh.exportReplay().checksums).toEqual(checksums);
  expect(fresh.computeStateHash()).toBe(sim.computeStateHash());
}

const attack = (unit: SimEntity, target: SimEntity): SimCommand =>
  ({ type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id });
const hold = (unit: SimEntity): SimCommand =>
  ({ type: 'set_stance', playerId: unit.ownerId, entityIds: [unit.id], stance: 'no_attack' });
const formation = (unit: SimEntity, value: FormationType): SimCommand =>
  ({ type: 'set_formation', playerId: unit.ownerId, entityIds: [unit.id], formation: value });
const walk = (unit: SimEntity, tileX: number, tileY: number): SimCommand =>
  ({ type: 'move', playerId: unit.ownerId, entityIds: [unit.id],
    target: { x: tileToMilliCenter(tileX), y: tileToMilliCenter(tileY) } });

describe('M13 siege upgrades and battlefield rules', () => {
  it.each([
    ['boiling_oil', 'watch_tower', 'militia'],
    ['springald', 'castle', 'battering_ram'],
    ['cannon', 'watch_tower', 'house'],
  ] as const)('installs %s once and fires its weapon separately from the original %s weapon', (turret, buildingId, target) => {
    const make = () => field([place(buildingId, 0, 13, 14)], { startingAge: 'imperial', startingResourcesMode: 'deathmatch' });
    const sim = make(), building = find(sim, buildingId, 0);
    const owner = sim.players.get(0)!, before = { ...owner.resources };
    const definition = registry.turretUpgrades.get(turret)!;
    const order = (turretId: TurretUpgradeId): SimCommand =>
      ({ type: 'upgrade_turret', playerId: 0, buildingId: building.id, turretId });
    const other = turret === 'cannon' ? 'springald' : 'cannon';
    sim.step([order(turret), order(other)]);
    expect(building.pendingTurretUpgrade).toBe(turret);
    expect(building.turretUpgrade).toBeUndefined();
    expect(owner.resources).toEqual(Object.fromEntries(Object.entries(before)
      .map(([key, amount]) => [key, amount - definition.cost[key as keyof typeof before]])));
    expect(sim.getPlayerView(0).ownEntities.find(e => e.id === building.id)).toMatchObject({ pendingTurretUpgrade: turret });
    expect(sim.getRenderSnapshot(0).entities.find(e => e.id === building.id)).toMatchObject({
      pendingTurretUpgrade: turret, turretUpgradeProgress: expect.any(Number),
    });
    until(sim, () => building.turretUpgrade === turret, definition.researchTicks + 2);
    expect(building.pendingTurretUpgrade).toBeUndefined();
    expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({
      type: 'turret_upgraded', entityId: building.id, ownerId: 0, turretId: turret,
    }));

    sim.step([order(other), {
      type: 'debug_spawn_entity', playerId: 1, ownerId: 1, defId: target,
      tileX: buildingId === 'castle' ? 21 : 16, tileY: buildingId === 'castle' ? 16 : 14,
    }]);
    const enemy = find(sim, target, 1);
    expect(building.pendingTurretUpgrade).toBeUndefined();
    until(sim, () => (building.turretCooldownTicks ?? 0) > 0 && building.attackCooldownTicks > 0, 10);
    const shots = sim.projectiles.filter(p => p.sourceEntityId === building.id && p.targetEntityId === enemy.id);
    expect(shots.map(p => p.damageByClass)).toContainEqual(definition.weapon.damageByClass);
    expect(shots.some(p => p.damageByClass.pierce === sim.getDefForEntity(building).combat?.weapons[0]?.damageByClass.pierce)).toBe(true);
    replay(sim, make());
  });

  it('lets infantry place walkable stakes that consume a charge, slow the horse and lose durability', () => {
    const sim = field([place('militia', 0, 13, 13), place('knight', 1, 19, 14)],
      { startingAge: 'feudal', startingResourcesMode: 'high' });
    const militia = find(sim, 'militia', 0), knight = find(sim, 'knight', 1);
    sim.step([hold(militia), hold(knight), { type: 'debug_set_flags', playerId: 0, instantBuild: true }, {
      type: 'build', playerId: 0, builderIds: [militia.id], buildingDefId: 'field_stakes', tileX: 14, tileY: 14,
    }]);
    const stakes = find(sim, 'field_stakes', 0);
    expect(stakes.isComplete).toBe(true);
    expect(sim.nav.isWalkable(14, 14, PassabilityDomain.LAND)).toBe(true);
    sim.step([walk(knight, 14, 14)]);
    until(sim, () => knight.chargeReady === true, 40);
    until(sim, () => (knight.stakeSlowTicks ?? 0) > 0, 40);
    expect(knight.chargeReady).toBe(false);
    expect(knight.hp).toBe(knight.maxHp - 38);
    expect(stakes.hp).toBe(stakes.maxHp - 45);
    toTick(sim, sim.tick + 20);
    expect(knight.hp).toBe(knight.maxHp - 38);
    expect(stakes.hp).toBe(stakes.maxHp - 45);
  });

  it('shoots one tile farther downhill and sees farther from a level-three ridge', () => {
    const measure = (height: number) => {
      const sim = field([place('archer', 0, 13, 14), place('militia', 1, 20, 14)], {},
        map => { map.elevation[14 * size + 13] = height; });
      const archer = find(sim, 'archer', 0), target = find(sim, 'militia', 1);
      sim.step([hold(target), attack(archer, target)]);
      return {
        shot: sim.projectiles.some(p => p.sourceEntityId === archer.id && p.targetEntityId === target.id),
        scoutTile: sim.fog.isTileVisibleForPlayer(0, 22, 14),
      };
    };
    expect(measure(1)).toEqual({ shot: false, scoutTile: false });
    expect(measure(2)).toEqual({ shot: true, scoutTile: false });
    expect(measure(3)).toEqual({ shot: true, scoutTile: true });
  });

  it('penalizes wading, supports bridges and gives box and flank distinct movement and armor', () => {
    const run = (terrain: 'land' | 'shallows' | 'bridge', line: FormationType) => {
      const sim = field([place('archer', 0, 19, 16), place('militia', 1, 14, 16), place('villager', 0, 11, 23)], {}, map => {
        if (terrain !== 'land') for (let x = 10; x < 17; x++) {
          map.terrain[16 * size + x] = 'shallow_water';
          map.terrain[23 * size + x] = 'shallow_water';
          if (terrain === 'bridge') map.placements.push(
            place('prop_bridge_wood', GAIA_PLAYER_ID, x, 16), place('prop_bridge_stone', GAIA_PLAYER_ID, x, 23),
          );
        }
      });
      const victim = find(sim, 'militia', 1), shooter = find(sim, 'archer', 0), walker = find(sim, 'villager', 0);
      const start = walker.x;
      sim.step([hold(victim), formation(victim, line), formation(walker, line),
        attack(shooter, victim), walk(walker, 16, 23)]);
      toTick(sim, 14);
      const distance = walker.x - start;
      until(sim, () => victim.hp < victim.maxHp, 15);
      return { distance, damage: victim.maxHp - victim.hp };
    };
    const ground = run('land', 'line'), shallows = run('shallows', 'line'), bridge = run('bridge', 'line');
    const box = run('land', 'box'), flank = run('land', 'flank');
    expect(shallows.distance).toBeGreaterThan(0);
    expect(shallows.distance).toBeLessThan(ground.distance);
    expect(shallows.damage).toBe(ground.damage + 1);
    expect(bridge).toEqual(ground);
    expect(box.damage).toBe(ground.damage - 1);
    expect(box.distance).toBeLessThan(ground.distance);
    expect(flank.distance).toBeGreaterThan(ground.distance);
  });

  it('conceals infantry and archers beyond 3.5 tiles and spends the 25% bonus on the first attack', () => {
    const run = (woods: boolean) => {
      const sim = field([place('archer', 0, 13, 16), place('archer', 1, 18, 16), ...(woods ? [
        place('oak_tree', GAIA_PLAYER_ID, 13, 15), place('pine_tree', GAIA_PLAYER_ID, 13, 17),
        place('villager', 0, 12, 15),
      ] : [])]);
      const shooter = find(sim, 'archer', 0), victim = find(sim, 'archer', 1);
      sim.step([hold(shooter), hold(victim)]);
      expect(sim.fog.isTileVisibleForPlayer(1, 13, 16)).toBe(true);
      expect(sim.getPlayerView(1).visibleEnemies.some(e => e.id === shooter.id)).toBe(!woods);
      expect(sim.getRenderSnapshot(1).entities.some(e => e.id === shooter.id)).toBe(!woods);
      expect(!!shooter.stealthed).toBe(woods);
      sim.step([attack(shooter, victim)]);
      expect(shooter.stealthed).toBeFalsy();
      expect(sim.getPlayerView(1).visibleEnemies.some(e => e.id === shooter.id)).toBe(true);
      until(sim, () => victim.hp < victim.maxHp, 25);
      const damage = victim.maxHp - victim.hp;
      if (woods) {
        const tree = find(sim, 'oak_tree', GAIA_PLAYER_ID), worker = find(sim, 'villager', 0);
        tree.resourceRemaining = 1;
        sim.step([{ type: 'stop', playerId: 0, entityIds: [shooter.id] }, {
          type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: tree.id,
        }]);
        until(sim, () => tree.action === 'dead', 120);
        toTick(sim, sim.tick + 51);
        expect(shooter.stealthed).toBeFalsy();
        expect(sim.getPlayerView(1).visibleEnemies.some(e => e.id === shooter.id)).toBe(true);
      }
      return damage;
    };
    expect(run(true)).toBe(Math.trunc(run(false) * 125 / 100));
  });

  it('reduces a direct splash impact by 35% in staggered formation', () => {
    const run = (value: FormationType) => {
      const sim = field([place('mangonel', 0, 13, 16), place('knight', 1, 19, 16)]);
      const siege = find(sim, 'mangonel', 0), victim = find(sim, 'knight', 1);
      sim.step([hold(victim), formation(victim, value), attack(siege, victim)]);
      until(sim, () => victim.hp < victim.maxHp, 30);
      return victim.maxHp - victim.hp;
    };
    expect(run('staggered')).toBe(Math.trunc(run('line') * 65 / 100));
  });
});

describe('M13 seasons, skirmish options and analytics', () => {
  it('rotates all seasons, regenerates berries, crosses a frozen river and thaws to a safe shore on replay', () => {
    const make = () => field([place('villager', 0, 14, 17), place('berry_bush', GAIA_PLAYER_ID, 4, 10)],
      { seasonsEnabled: true }, map => {
        for (let y = 0; y < size; y++) {
          map.terrain[y * size + 16] = 'shallow_water';
          map.terrain[y * size + 17] = 'deep_water';
          map.terrain[y * size + 18] = 'shallow_water';
          for (let x = 23; x <= 26; x++) map.terrain[y * size + x] = 'deep_water';
        }
      });
    const ready = () => {
      const sim = make();
      const berries = find(sim, 'berry_bush', GAIA_PLAYER_ID);
      berries.resourceRemaining! -= 17;
      return sim;
    };
    const sim = ready(), worker = find(sim, 'villager', 0), berries = find(sim, 'berry_bush', GAIA_PLAYER_ID);
    expect(sim.getPlayerView(0).season).toBe('spring');
    const stock = berries.resourceRemaining!;
    toTick(sim, 201);
    expect(berries.resourceRemaining).toBe(stock + 5);
    for (const [tick, season] of [[4801, 'summer'], [9601, 'autumn'], [14401, 'winter']] as const) {
      toTick(sim, tick);
      const snapshot = sim.getRenderSnapshot(0);
      expect(snapshot).toMatchObject({ season, waterFrozen: false, seasonProgress: expect.any(Number) });
      expect(snapshot.events).toContainEqual(expect.objectContaining({ type: 'season_changed', season }));
    }
    const crossable = () => sim.nav.isWalkable(17, 17, PassabilityDomain.LAND);
    expect(crossable()).toBe(false);
    toTick(sim, 15122);
    expect(sim.getPlayerView(0)).toMatchObject({ season: 'winter', waterFrozen: true });
    expect(crossable()).toBe(true);
    expect(sim.nav.isWalkable(24, 17, PassabilityDomain.LAND)).toBe(false);
    sim.step([walk(worker, 17, 17)]);
    until(sim, () => milliToTile(worker.x) === 17, 100);
    toTick(sim, 18723);
    expect(sim.getRenderSnapshot(0).waterFrozen).toBe(false);
    expect(crossable()).toBe(false);
    const x = milliToTile(worker.x), y = milliToTile(worker.y);
    expect(sim.nav.isWalkable(x, y, PassabilityDomain.LAND)).toBe(true);
    expect(sim.map.terrain[y * size + x]).toBe('grass');
    replay(sim, ready());
  }, 20_000);

  it('starts in Castle with Deathmatch supplies and protects combat and conversion until the truce ends', () => {
    const sim = field([place('archer', 0, 13, 15), place('monk', 0, 13, 17),
      place('knight', 1, 18, 15), place('mangonel', 0, 13, 13)], {
      startingAge: 'castle', startingResourcesMode: 'deathmatch', revealMode: 'explored', treatyMinutes: 5,
      victoryMode: 'conquest', diplomacyLocked: true, maxPopulationCap: 300,
    }, map => {
      map.placements.splice(0, 2);
      map.playerStarts = [{ playerIndex: 0, tileX: 4, tileY: 4 }, { playerIndex: 1, tileX: 30, tileY: 29 }];
    });
    const owner = sim.players.get(0)!;
    expect(owner).toMatchObject({ age: 'castle', resources: { food: 10_000, wood: 10_000, gold: 8000, stone: 4000 } });
    expect(find(sim, 'barracks', 0).isComplete).toBe(true);
    const initialView = sim.getPlayerView(0);
    expect(initialView.exploredRatio).toBe(1);
    expect(sim.getRenderSnapshot(0).fogGrid).toContain(FogState.EXPLORED);
    const archer = find(sim, 'archer', 0), monk = find(sim, 'monk', 0), siege = find(sim, 'mangonel', 0);
    const knight = find(sim, 'knight', 1);
    const initial = 5 * 60 * SIM_TPS;
    expect(initialView.treatyRemainingTicks).toBe(initial);
    sim.step([hold(knight), hold(archer), attack(archer, knight), attack(monk, knight), {
      type: 'attack_ground', playerId: 0, entityIds: [siege.id], target: { x: knight.x, y: knight.y },
    }]);
    toTick(sim, 100);
    expect(archer.targetEntityId).toBeUndefined();
    expect(monk.convertTargetId).toBeUndefined();
    expect(knight.hp).toBe(knight.maxHp);
    expect(knight.ownerId).toBe(1);
    toTick(sim, initial + 2);
    expect(sim.getPlayerView(0).treatyRemainingTicks).toBe(0);
    expect(sim.getRenderSnapshot(0).events).toContainEqual(expect.objectContaining({ type: 'treaty_ended' }));
    sim.step([attack(archer, knight)]);
    until(sim, () => knight.hp < knight.maxHp, 30);
    expect(ReplayDocumentSchema.parse(sim.exportReplay())).toMatchObject({
      maxPopulationCap: 300, victoryMode: 'conquest', diplomacyLocked: true, startingAge: 'castle',
      startingResourcesMode: 'deathmatch', revealMode: 'explored', treatyMinutes: 5, finalTick: sim.tick,
    });
  });

  it('renders all live entities for observers without draining player events or altering the simulation hash', () => {
    const sim = field([place('archer', 1, 29, 29), place('oak_tree', GAIA_PLAYER_ID, 28, 28)]);
    const enemy = find(sim, 'archer', 1);
    const hash = sim.computeStateHash();
    const observer = sim.getRenderSnapshot(-1, true);
    expect(observer.fogGrid.every(tile => tile === FogState.VISIBLE)).toBe(true);
    expect(observer.entities.some(e => e.id === enemy.id)).toBe(true);
    expect(sim.computeStateHash()).toBe(hash);
    const player = sim.getRenderSnapshot(0);
    expect(player.fogGrid).toContain(FogState.UNEXPLORED);
    expect(player.entities.some(e => e.id === enemy.id)).toBe(false);
    expect(player.events).toContainEqual(expect.objectContaining({ type: 'entity_spawned', entityId: enemy.id }));
    expect(sim.computeStateHash()).toBe(hash);
  });

  it('accounts for real deposits, trade and losses while sampling tick zero, 600 and the final battle', () => {
    const make = (retainHistory: boolean) => field([
      place('villager', 0, 6, 4), place('mill', 0, 7, 5), place('berry_bush', GAIA_PLAYER_ID, 6, 5),
      place('market', 0, 5, 12), place('neutral_market', GAIA_PLAYER_ID, 19, 12), place('trade_cart', 0, 7, 11),
      place('militia', 0, 22, 22), place('villager', 1, 23, 22), place('house', 1, 22, 24),
    ], { retainHistory, startingAge: 'castle', victoryMode: 'conquest' });
    const run = (sim: SimEngine) => {
      const worker = find(sim, 'villager', 0), berries = find(sim, 'berry_bush', GAIA_PLAYER_ID);
      const fighter = find(sim, 'militia', 0), enemy = find(sim, 'villager', 1), house = find(sim, 'house', 1);
      const cart = find(sim, 'trade_cart', 0), market = find(sim, 'neutral_market', GAIA_PLAYER_ID);
      enemy.hp = house.hp = 1;
      sim.step([hold(enemy), attack(fighter, enemy),
        { type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: berries.id },
        { type: 'trade', playerId: 0, entityIds: [cart.id], targetMarketId: market.id }]);
      until(sim, () => enemy.action === 'dead', 20);
      sim.step([attack(fighter, house)]);
      until(sim, () => house.action === 'dead', 180);
      toTick(sim, 640);
      const remaining = [...sim.entities.values()].filter(e => e.ownerId === 1 && e.action !== 'dead');
      sim.step([{ type: 'debug_kill_entities', playerId: 1, entityIds: remaining.map(e => e.id) }]);
      expect(sim.officialResult?.reason).toBe('conquest');
      return sim.computeStateHash();
    };
    const normal = make(true), fast = make(false);
    expect(run(normal)).toBe(run(fast));
    const analytics = MatchAnalyticsSchema.parse(normal.getMatchAnalytics());
    expect(analytics.sampleIntervalTicks).toBe(600);
    const team = analytics.players.find(p => p.playerId === 0)!;
    const opponent = analytics.players.find(p => p.playerId === 1)!;
    expect(team.unitsKilled).toBe(1);
    expect(opponent.unitsLost).toBe(1);
    expect(team.buildingsDestroyed).toBe(1);
    expect(opponent.buildingsLost).toBeGreaterThanOrEqual(1);
    expect(team.resourcesCollected.food).toBeGreaterThan(0);
    expect(team.tradeGoldEarned).toBeGreaterThan(0);
    expect(team.ageReachedTicks.castle).toBe(0);
    expect(team.timeline.map(sample => sample.tick)).toEqual([0, 600, normal.officialResult!.tick]);
    expect(team.peakPopulation).toBeGreaterThanOrEqual(team.timeline[0]!.population);
    expect(fast.getMatchAnalytics().players.every(p => p.timeline.length === 0)).toBe(true);
  });
});
