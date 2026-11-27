import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import type { SimEntity } from '../src/types.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 40;
const tile = (x: number, y: number) => ({ x: x * 1000 + 500, y: y * 1000 + 500 });
const place = (defId: string, ownerId: number, tileX: number, tileY: number, facingMilliDeg = 0) =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg });

function field(extra: MapDocument['placements'], retainHistory = true, teams = [0, 1]): SimEngine {
  const map: MapDocument = {
    formatVersion: 1, id: 'm14', name: 'Battlements', templateId: 'open_plains', seed: 132,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
    playerStarts: [], triggers: [], placements: [
      ...teams.map((_, id) => place('town_center', id, id % 2 ? 33 : 2, id === 1 ? 33 : id === 2 ? 30 : 2)),
      ...extra,
    ],
  };
  // The return archer at (19,14) is level with the battlements, isolating their pierce cover.
  map.elevation[14 * size + 19] = 2;
  return new SimEngine(registry, { seed: map.seed, map, retainHistory, players: teams.map((team, playerId) => ({
    playerId, team, civId: 'aegis_kingdom', colorIndex: playerId, name: String(playerId), isAI: false,
  })) });
}

function unit(sim: SimEngine, id: string, owner = 0): SimEntity {
  return sim.entities.roster.liveEntities.find(e => e.defId === id && e.ownerId === owner)!;
}

function waitFor(sim: SimEngine, condition: () => boolean, ticks = 100): void {
  for (let i = 0; i < ticks && !condition(); i++) sim.step();
  expect(condition(), `condition at tick ${sim.tick}`).toBe(true);
}

function attack(u: SimEntity, enemy: SimEntity): SimCommand {
  return { type: 'attack_target', playerId: u.ownerId, entityIds: [u.id], targetEntityId: enemy.id };
}

function hold(u: SimEntity): SimCommand {
  return { type: 'set_stance', playerId: u.ownerId, entityIds: [u.id], stance: 'no_attack' };
}

const callouts = (sim: SimEngine) => sim.getRenderSnapshot(-1).events.filter(e => e.type === 'tactical_callout');

function verifyReplay(sim: SimEngine, fresh: SimEngine): void {
  const replay = sim.exportReplay();
  const orders = new Map(replay.commandLog.map(bundle => [bundle.tick, bundle.commands]));
  while (fresh.tick < sim.tick) fresh.step(orders.get(fresh.tick));
  expect(fresh.exportReplay().checksums).toEqual(replay.checksums);
  expect(fresh.computeStateHash()).toBe(sim.computeStateHash());
}

describe('M14 drawn battle lines', () => {
  const troops = [place('spearman', 0, 10, 11), place('spearman', 0, 13, 11), place('spearman', 0, 16, 11)];

  it.each(['move', 'attack_move'] as const)('deploys a %s evenly and braces at its final facing on replay', type => {
    const sim = field(troops);
    const spears = sim.entities.roster.units;
    const order = { type, playerId: 0, entityIds: spears.map(e => e.id).reverse(),
      target: tile(10, 17), lineEnd: tile(16, 17), facingMilliDeg: type === 'move' ? 180000 : undefined };
    const facing = order.facingMilliDeg ?? 90000;
    sim.step([order]);
    waitFor(sim, () => spears.every(e => e.action === 'idle' && e.bracing && e.facingMilliDeg === facing), 240);
    const along = spears.map(e => e.x).sort((a, b) => a - b);
    for (const [i, x] of along.entries()) expect(Math.abs(x - tile(10 + 3 * i, 17).x)).toBeLessThan(200);
    expect(spears.every(e => Math.abs(e.y - tile(10, 17).y) < 200)).toBe(true);
    verifyReplay(sim, field(troops));
  });

  it('preserves a queued drag and places low-rank spears ahead of archers on a narrow frontage', () => {
    const placements = [...troops, place('archer', 0, 11, 10), place('archer', 0, 13, 10)];
    const run = (facingMilliDeg: number) => {
      const sim = field(placements), entityIds = sim.entities.roster.units.map(e => e.id);
      sim.step([{ type: 'move', playerId: 0, entityIds, target: tile(13, 14) },
        { type: 'attack_move', playerId: 0, entityIds, target: tile(12, 19), lineEnd: tile(14, 19),
          queued: true, facingMilliDeg }]);
      return sim;
    };
    const sim = run(90000), units = sim.entities.roster.units;
    expect(sim.computeStateHash()).not.toBe(run(270000).computeStateHash());
    waitFor(sim, () => units.every(e => e.action === 'idle' && e.facingMilliDeg === 90000 && !e.commandQueue.length), 320);
    const ranks = (defId: string) => units.filter(e => e.defId === defId).map(e => e.y);
    expect(Math.min(...ranks('spearman'))).toBeGreaterThan(Math.max(...ranks('archer')));
    verifyReplay(sim, field(placements));
  });
});

describe('M14 wall-top combat', () => {
  it('uses the garrisoned archer’s bow at +1 range, deals high-ground damage and takes covered return fire', () => {
    const sim = field([place('stone_wall', 0, 14, 14), place('archer', 0, 13, 14)]);
    const wall = unit(sim, 'stone_wall'), archer = unit(sim, 'archer');
    sim.step([{ type: 'garrison', playerId: 0, entityIds: [archer.id], buildingId: wall.id }]);
    waitFor(sim, () => archer.garrisonedInId === wall.id);
    const target = sim.spawnEntityAtTile('militia', 1, 21, 14, true, 180000);
    sim.step([hold(target)]);
    waitFor(sim, () => sim.projectiles.some(p => p.sourceEntityId === archer.id && p.targetEntityId === target.id));
    const shot = sim.projectiles.find(p => p.sourceEntityId === archer.id)!;
    expect(shot).toMatchObject({ kind: 'arrow', sourceElevation: 2 });
    expect(sim.getDefForEntity(archer).combat!.weapons[0]!.maxRangeMilli).toBe(6000);
    waitFor(sim, () => target.hp < target.maxHp);
    expect(target.maxHp - target.hp).toBe(6); // (6 pierce - 1 militia armor) × 125%, frontal.
    const enemy = sim.spawnEntityAtTile('archer', 1, 19, 14, true, 180000);
    sim.step([attack(enemy, archer)]);
    waitFor(sim, () => sim.fog.isTileVisibleForPlayer(1, 14, 14), 3);
    for (const viewer of [0, 1, -1]) {
      expect(sim.getRenderSnapshot(viewer).entities.find(e => e.id === archer.id), `viewer ${viewer}`).toMatchObject({
        mountedOnWallId: wall.id, x: wall.x, y: wall.y, z: wall.z + 1400,
      });
    }
    waitFor(sim, () => archer.hp < archer.maxHp);
    expect(archer.maxHp - archer.hp).toBe(3); // 6 pierce minus 3 cover at equal effective height.
  });

  it('exposes both wall archers to a ground-targeted siege blast', () => {
    const sim = field([place('stone_wall', 0, 14, 14), place('archer', 0, 13, 14),
      place('skirmisher', 0, 14, 13)]);
    const wall = unit(sim, 'stone_wall'), foot = [...sim.entities.roster.units];
    sim.step([...foot.map(hold), { type: 'garrison', playerId: 0, entityIds: foot.map(u => u.id), buildingId: wall.id }]);
    waitFor(sim, () => wall.garrisonedIds.length === 2);
    const siege = sim.spawnEntityAtTile('mangonel', 1, 19, 15, true);
    sim.step([{ type: 'attack_ground', playerId: 1, entityIds: [siege.id], target: { x: wall.x, y: wall.y } }]);
    waitFor(sim, () => wall.hp < wall.maxHp);
    expect(foot.every(u => u.hp < u.maxHp)).toBe(true);
  });

  it('admits two foot archers, rejects mounted archers, and safely ejects both survivors when a ram breaches', () => {
    const sim = field([place('stone_wall', 0, 14, 14), place('cavalry_archer', 0, 15, 14),
      place('archer', 0, 13, 14), place('skirmisher', 0, 14, 13)]);
    const wall = unit(sim, 'stone_wall'), bow = unit(sim, 'archer'), skirm = unit(sim, 'skirmisher');
    const riders = unit(sim, 'cavalry_archer'), foot = [bow, skirm];
    sim.step([hold(bow), hold(skirm), hold(riders), { type: 'garrison', playerId: 0,
      entityIds: [riders.id], buildingId: wall.id }]);
    for (let i = 0; i < 15; i++) sim.step();
    expect(wall.garrisonedIds).toEqual([]);
    sim.step([{ type: 'garrison', playerId: 0, entityIds: foot.map(e => e.id), buildingId: wall.id }]);
    waitFor(sim, () => wall.garrisonedIds.length === 2);
    expect(sim.nav.isWalkable(14, 14, PassabilityDomain.LAND)).toBe(false);
    bow.hp = 2;
    wall.hp = 1;
    const ram = sim.spawnEntityAtTile('battering_ram', 1, 14, 15, true);
    sim.step([attack(ram, wall)]);
    waitFor(sim, () => wall.action === 'dead');
    expect(callouts(sim).filter(e => e.kind === 'wall_breach')).toEqual([
      expect.objectContaining({ x: wall.x, y: wall.y }),
    ]);
    expect(bow.hp).toBe(1);
    expect(skirm.hp).toBe(skirm.maxHp - Math.floor(skirm.maxHp / 4));
    expect(sim.nav.isWalkable(14, 14, PassabilityDomain.LAND)).toBe(true);
    const snapshot = sim.getRenderSnapshot(0);
    for (const u of foot) {
      expect(u.garrisonedInId).toBeUndefined();
      expect(sim.nav.isWalkable(Math.floor(u.x / 1000), Math.floor(u.y / 1000), PassabilityDomain.LAND)).toBe(true);
      expect(snapshot.entities.find(e => e.id === u.id)?.mountedOnWallId).toBeUndefined();
    }
  });
});

describe('M14 battlefield signals', () => {
  it('reports the forest ambush and the cavalry impact on stakes', () => {
    const sim = field([place('archer', 0, 13, 16), place('archer', 1, 18, 16),
      place('oak_tree', GAIA_PLAYER_ID, 13, 15), place('pine_tree', GAIA_PLAYER_ID, 13, 17),
      place('field_stakes', 0, 14, 25), place('knight', 1, 19, 25)]);
    const bow = unit(sim, 'archer'), enemy = unit(sim, 'archer', 1), rider = unit(sim, 'knight', 1);
    sim.step([hold(bow), hold(enemy), hold(rider)]);
    expect(bow.stealthed).toBe(true);
    sim.step([attack(bow, enemy), { type: 'move', playerId: 1, entityIds: [rider.id], target: tile(14, 25) }]);
    waitFor(sim, () => !!rider.stakeSlowTicks && enemy.hp < enemy.maxHp);
    expect(callouts(sim).map(e => e.kind).sort()).toEqual(['ambush', 'stakes']);
  });

  it.each([0, 180000])('reports a real charge against a spear facing %i, including a successful brace', facing => {
    const sim = field([place('knight', 0, 14, 23), place('spearman', 1, 19, 23, facing)]);
    const horse = unit(sim, 'knight'), spear = unit(sim, 'spearman', 1);
    sim.step([hold(spear), hold(horse), { type: 'move', playerId: 0, entityIds: [horse.id], target: tile(19, 23) }]);
    waitFor(sim, () => !!horse.chargeReady);
    expect(callouts(sim)).toEqual([]);
    sim.step([attack(horse, spear)]);
    waitFor(sim, () => spear.hp < spear.maxHp);
    const kinds = callouts(sim).map(e => e.kind);
    if (facing === 0) expect(kinds).toEqual(['charge']);
    else {
      expect(kinds).toContain('brace');
      expect(horse.hp).toBeLessThan(horse.maxHp);
    }
  });

  it('throttles nearby breaches for 40 ticks while distant breaches and batch state stay independent', () => {
    const walls = [place('stone_wall', 0, 9, 9), place('stone_wall', 0, 10, 9),
      place('stone_wall', 0, 28, 28), place('stone_wall', 0, 11, 9)];
    const live = field(walls), batch = field(walls, false);
    const ids = live.entities.roster.liveBuildings.filter(e => e.defId === 'stone_wall').map(e => e.id);
    const step = (orders: SimCommand[] = []) => { live.step(orders); batch.step(orders); };
    step([{ type: 'debug_kill_entities', playerId: 0, entityIds: ids.slice(0, 3) }]);
    expect(callouts(live)).toHaveLength(2);
    while (live.tick < 40) step();
    step([{ type: 'debug_kill_entities', playerId: 0, entityIds: ids.slice(3) }]);
    expect(callouts(live).map(e => e.tick)).toEqual([0, 0, 40]);
    expect(callouts(batch)).toEqual([]);
    expect(live.computeStateHash()).toBe(batch.computeStateHash());
    verifyReplay(live, field(walls));
  });

  it('shares recent intents only with mutual allies, hashes their payload and expires them after 1200 ticks', () => {
    const make = (retainHistory = true) => field([], retainHistory, [0, 0, 2]);
    const sim = make(), batch = make(false), alternate = make();
    const flare = { type: 'map_flare', playerId: 0, intent: 'defend', note: '守住河口', target: tile(11, 8) } as const;
    const issue = (commands: SimCommand[] = []) => { sim.step(commands); batch.step(commands); };
    issue([flare, { type: 'map_flare', playerId: 0, target: tile(7, 7) }]);
    alternate.step([{ ...flare, note: '改守西门' }, { type: 'map_flare', playerId: 0, target: tile(7, 7) }]);
    expect(sim.computeStateHash()).not.toBe(alternate.computeStateHash());
    const get = (id: number) => sim.getPlayerView(id).alliedFlares ?? [];
    expect(get(1)).toEqual([
      { tick: 0, playerId: 0, ...tile(11, 8), intent: 'defend', note: '守住河口' },
      expect.objectContaining({ tick: 0, playerId: 0, ...tile(7, 7), intent: 'ping' }),
    ]);
    expect(get(0)).toEqual([]);
    expect(get(2)).toEqual([]);
    expect(sim.getRenderSnapshot(1).events).toContainEqual(expect.objectContaining({
      type: 'map_flare', playerId: 0, intent: 'defend', note: '守住河口',
    }));
    expect(batch.getPlayerView(1).alliedFlares).toEqual(get(1));
    issue([{ type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' }]);
    expect(get(1)).toEqual([]);
    issue([{ type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'ally' },
      { type: 'set_diplomacy', playerId: 0, targetPlayerId: 2, stance: 'ally' },
      { type: 'set_diplomacy', playerId: 2, targetPlayerId: 0, stance: 'ally' }]);
    expect(get(2)).toEqual([]); // Joining an alliance cannot reveal signals sent before it.
    while (sim.tick < 1199) issue();
    expect(get(1)).toHaveLength(2);
    issue();
    expect(get(1)).toEqual([]);
    expect(batch.computeStateHash()).toBe(sim.computeStateHash());
    verifyReplay(sim, make());
  });
});
