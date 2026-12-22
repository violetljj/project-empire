import { performance } from 'node:perf_hooks';
import { expect, it, vi } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { NavGrid, SimEngine, type SimEntity } from '../src/index.js';
import { FlowFieldCache } from '../src/nav/flow-field.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const size = 224;
const seed = 203;
const center = (x: number, y: number) => ({ x: x * 1000 + 500, y: y * 1000 + 500 });

function grassMap(): MapDocument {
  return { formatVersion: 1, id: 'm23_provinces', name: 'Four fronts', templateId: 'open_plains', seed,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
    placements: [], triggers: [], playerStarts: [] };
}

// Four pairs of independent provinces. Fixed deployment leaves roads between buildings
// and keeps the map generator and player AI out of the measured CPU work.
function makeLateGame() {
  const civs = [...registry.civilizations.keys()];
  const players = civs.slice(0, 8).map((civId, playerId) => ({
    playerId, team: playerId < 4 ? 0 : 1, colorIndex: playerId, civId, name: 'P' + playerId, isAI: false,
  }));
  const sim = new SimEngine(registry, { seed, map: grassMap(), players, startingAge: 'imperial', retainHistory: false });
  const orders: SimCommand[] = [];
  const gates: SimEntity[] = [], sites: SimEntity[] = [], recovering: SimEntity[] = [], towers: SimEntity[] = [];
  const attackers: SimEntity[] = [], ambushers: SimEntity[] = [];
  for (const { playerId, team } of players) {
    const lane = playerId % 4, left = 112 * (lane % 2), top = 112 * Math.floor(lane / 2);
    const home = left + (team ? 77 : 4), front = left + (team ? 61 : 40);
    const spawn = (id: string, x: number, y: number, owner = playerId) => sim.spawnEntityAtTile(id, owner, x, top + y, true);
    for (let row = 0; row < 4; row++) {
      for (const [col, id] of ['war_camp', 'watch_tower', 'palisade_gate', 'market', 'house', 'barracks'].entries()) {
        const site = spawn(id, home + col * 5, 4 + row * 5);
        if (id === 'watch_tower') site.turretUpgrade = 'springald';
      }
    }
    spawn('town_center', home, 25);
    spawn('war_camp', home + 8, 24);
    const gate = spawn('stone_gate', home + 23, 24);
    gates.push(gate);
    const tower = spawn('watch_tower', left + (team ? 59 : 50), 23);
    tower.turretUpgrade = 'springald';
    towers.push(tower);

    const force: number[] = [];
    for (let i = 0; i < 24; i++) {
      const unit = spawn(['spearman', 'militia', 'archer', 'knight'][i % 4]!, front + i % 6, 28 + Math.floor(i / 6));
      attackers.push(unit);
      force.push(unit.id);
    }
    orders.push({ type: 'attack_move', playerId, entityIds: force, target: center(left + (team ? 41 : 65), top + 29) });
    for (let i = 0; i < 8; i++) {
      const patient = spawn('militia', home + 7 + i % 4, 28 + Math.floor(i / 4));
      patient.hp -= 12;
      patient.stance = 'no_attack';
      recovering.push(patient);
    }
    const mine = spawn('gold_mine', home + 12, 36, GAIA_PLAYER_ID);
    for (let i = 0; i < 8; i++) {
      const worker = spawn('villager', home + 8 + i, 39);
      orders.push({ type: 'gather', playerId, entityIds: [worker.id], resourceEntityId: mine.id });
    }
    sites.push(spawn('sacred_site', home + 10, 57, GAIA_PLAYER_ID));
    for (let i = 0; i < 4; i++) spawn('monk', home + 9 + i, 59);
    spawn('trade_waystation', home + 19, 48, GAIA_PLAYER_ID);
    for (let i = 0; i < 33; i++) spawn('spearman', home + 9 + i % 11, 44 + Math.floor(i / 11));
    spawn('militia', home + 24, 24).stance = 'no_attack';

    // An archer sits between two tree canopies. A remote scout sees this tile through
    // fog, but only half of the scouts are close enough to detect the ambusher itself.
    spawn('oak_tree', home + 9, 72, GAIA_PLAYER_ID);
    spawn('oak_tree', home + 11, 72, GAIA_PLAYER_ID);
    const ambusher = spawn('archer', home + 10, 72);
    ambusher.stance = 'no_attack';
    ambushers.push(ambusher);
    spawn('scout_cavalry', home + 10, playerId % 2 ? 77 : 75, (playerId + 4) % 8).stance = 'no_attack';
  }
  return { sim, orders, gates, sites, recovering, towers, attackers, ambushers };
}

function runLateGame() {
  const { sim, orders, gates, sites, recovering, towers, attackers, ambushers } = makeLateGame();
  const { units, buildings } = sim.entities.roster;
  const opening = [units.length, buildings.length];
  const times: number[] = [], hashes: number[] = [];
  let fired = false;
  const detected: boolean[] = [];
  for (let tick = 0; tick < 112; tick++) {
    const start = performance.now();
    sim.step(tick === 0 ? orders : undefined);
    if (tick >= 16) times.push(performance.now() - start);
    if (sim.tick % 28 === 0) hashes.push(sim.computeStateHash());
    // Pin the actual changes at contact, not just an opaque end-state checksum.
    if (sim.tick === 28) expect(sim.players.get(0)?.lastWarContact?.[4]).toBe(14);
    if (sim.tick === 79) expect(sim.entities.get(726)).toMatchObject({ defId: 'knight', hp: 90 });
    if (sim.tick === 80) expect(sim.entities.get(707)).toMatchObject({ defId: 'spearman', hp: 4 });
    fired ||= towers.some(t => (t.turretCooldownTicks ?? 0) > 0);
    if (sim.tick === 2) for (const archer of ambushers) {
      const viewer = (archer.ownerId + 4) % 8;
      expect(archer.stealthed).toBe(true);
      expect(sim.fog.isTileVisibleForPlayer(viewer, Math.floor(archer.x / 1000), Math.floor(archer.y / 1000))).toBe(true);
      detected.push(sim.getPlayerView(viewer).visibleEnemies.some(enemy => enemy.id === archer.id));
    }
  }
  return { times, hashes, opening, detected, fired, gatesOpen: gates.every(g => g.gateOpen),
    owners: sites.map(s => s.sacredOwnerId), healed: recovering.every(u => u.hp > u.maxHp - 12),
    wounded: attackers.filter(u => u.hp < u.maxHp).length, tick: sim.tick };
}

it('keeps eight imperial armies, their auras, sacred sites, gates, forest observers and turrets deterministic', () => {
  const live = runLateGame(), replay = runLateGame();
  expect(live.opening[0]).toBe(640);
  expect(live.opening[1]).toBeGreaterThanOrEqual(224);
  expect(live.tick).toBe(112);
  // The same deployment under 42a29e38 through 4e8eecbf produced
  // [1100564149, 1346163765, 3259071565, 860274065]. Then 4ab4857e changed
  // flanking damage (5 → 4 hp), f13f2f14 added shield cover (88 → 90 hp)
  // and dc2a8fd6 included war contacts in the state hash from the first hit.
  expect(live.hashes).toEqual([2835340853, 1878121973, 2593975304, 1879770223]);
  expect(live.hashes).toEqual(replay.hashes);
  expect(live.owners).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
  expect(live.detected).toEqual([true, false, true, false, true, false, true, false]);
  expect(live).toMatchObject({ gatesOpen: true, healed: true, fired: true });
  expect(live.wounded).toBeGreaterThan(8);
  const times = [...live.times, ...replay.times].sort((a, b) => a - b);
  const q = (p: number) => times[Math.ceil(times.length * p) - 1]!.toFixed(2);
  console.info(`M23 224x224, 8 players, ${live.opening[0]} units, ${live.opening[1]} buildings; ` +
    `${times.length} warmed ticks: avg=${(times.reduce((a, b) => a + b, 0) / times.length).toFixed(2)}, ` +
    `P95=${q(.95)}, P99=${q(.99)} ms/tick, hash=${live.hashes.at(-1)}`);
}, 30_000);

it('reuses a detour and a partially expanded flow field across distant logging, then replans a local closure', () => {
  const nav = new NavGrid(grassMap());
  const land = PassabilityDomain.LAND;
  nav.stampObstacle(12, 2, 1, 12, 1);
  const search = vi.spyOn(nav.pathfinder as unknown as { search: (...args: unknown[]) => unknown }, 'search');
  const route = () => nav.findPath(center(3, 7), center(24, 7), land);
  const from = center(10, 8), goal = center(8, 8);
  const cache = new FlowFieldCache(nav);
  const first = cache.get(goal, land)!;
  const detour = route();
  expect(detour.length).toBeGreaterThan(1);
  expect(first.distance(from)).toBe(20);
  const localVersion = nav.chunkVersion(0, 0);
  for (let x = 167; x < 187; x++) {
    nav.stampObstacle(x, 189, 1, 1, 1);
    expect(route()).toEqual(detour);
    expect(cache.get(goal, land) === first).toBe(true);
    expect(first.distance(from)).toBe(20);
  }
  expect(nav.chunkVersion(0, 0)).toBe(localVersion);
  expect(search).toHaveBeenCalledTimes(1);
  nav.stampObstacle(9, 8, 1, 1, 1);
  expect(first.distance(from)).toBe(-1);
  expect(cache.get(goal, land)!.distance(from)).toBeGreaterThan(20);
  route();
  expect(search).toHaveBeenCalledTimes(2);
  nav.stampObstacle(9, 8, 1, 1, -1);
  expect(cache.get(goal, land)!.distance(from)).toBe(20);
});

it('bounds work on a distant soldier when adding 24 remote groups of emitters, gates, turrets and sacred sites', () => {
  function readsWithGroups(groups: number): number {
    const { sim, recovering } = makeLateGame();
    for (let i = 0; i < groups; i++) {
      const x = 4 + (i % 8) * 12, y = 82 + Math.floor(i / 8) * 10;
      sim.spawnEntityAtTile('stone_gate', 0, x, y, true);
      sim.spawnEntityAtTile('war_camp', 0, x + 2, y, true);
      sim.spawnEntityAtTile('watch_tower', 4, x + 5, y, true).turretUpgrade = 'springald';
      sim.spawnEntityAtTile('sacred_site', GAIA_PLAYER_ID, x + 9, y, true);
      sim.spawnEntityAtTile('monk', 0, x + 9, y + 2, true);
    }
    const sentry = recovering[0]!;
    let x = sentry.x, reads = 0;
    Object.defineProperty(sentry, 'x', { configurable: true, enumerable: true,
      get: () => { reads++; return x; }, set: (value: number) => { x = value; } });
    // Count reads during the phase in which all camps pulse on their first uncontested site tick.
    sim.tick = 39;
    sim.step();
    return reads;
  }
  const baseline = readsWithGroups(0);
  const expanded = readsWithGroups(24);
  expect(expanded).toBeLessThanOrEqual(baseline + 8);
  console.info(`M23 distant soldier X reads on aura pulse: ${baseline} with baseline districts, ${expanded} with 24 extra districts`);
});

it('builds at most one detector roster per player view and observes a same-tick scout relocation', () => {
  const { sim } = makeLateGame(), archers: SimEntity[] = [], scouts: SimEntity[] = [];
  for (let i = 0; i < 16; i++) {
    const x = 5 + (i % 8) * 12, y = 84 + Math.floor(i / 8) * 14;
    sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, x - 1, y, true);
    sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, x + 1, y, true);
    const archer = sim.spawnEntityAtTile('archer', 4, x, y, true);
    const scout = sim.spawnEntityAtTile('scout_cavalry', 0, x, y + 5, true);
    archer.stance = scout.stance = 'no_attack';
    archers.push(archer);
    scouts.push(scout);
  }
  sim.step();
  sim.step();
  expect(archers.every(a => a.stealthed && sim.fog.isTileVisibleForPlayer(0, Math.floor(a.x / 1000), Math.floor(a.y / 1000)))).toBe(true);
  const builds = vi.spyOn(sim.entities.roster, 'sightSources', 'get');
  const first = new Set(sim.getPlayerView(0).visibleEnemies.map(e => e.id));
  expect(archers.every(a => !first.has(a.id))).toBe(true);
  expect(builds.mock.calls.length).toBeLessThanOrEqual(1);
  scouts[0]!.y -= 2000;
  const second = new Set(sim.getPlayerView(0).visibleEnemies.map(e => e.id));
  expect(archers.filter(a => second.has(a.id))).toEqual([archers[0]]);
  expect(builds.mock.calls.length).toBeLessThanOrEqual(2);
});

it('keeps transferable fog private and rates current state across same-tick player and observer snapshots', () => {
  const map = grassMap();
  map.width = map.height = 32;
  map.terrain.length = map.elevation.length = map.width * map.height;
  const players = [0, 1].map(playerId => ({ playerId, civId: 'aegis_kingdom', name: 'P' + playerId,
    colorIndex: playerId, team: playerId, isAI: false }));
  const sim = new SimEngine(registry, { seed, map, players, retainHistory: false });
  const town = sim.spawnEntityAtTile('town_center', 0, 2, 2, true);
  sim.spawnEntityAtTile('town_center', 1, 25, 25, true);
  const soldier = sim.spawnEntityAtTile('archer', 0, 7, 3, true);
  sim.step();
  const snapshot = (viewer: number) => {
    const result = sim.getRenderSnapshot(viewer);
    expect(result.stateHash).toBe(sim.computeStateHash());
    return result;
  };
  const first = snapshot(0), fog = first.fogGrid.slice();
  const previous = first.players.find(p => p.playerId === 0)!.powerRating!;
  const transferred = structuredClone(first.fogGrid, { transfer: [first.fogGrid.buffer as ArrayBuffer] });
  transferred.fill(255);
  soldier.hp = Math.floor(soldier.maxHp / 3);
  soldier.garrisonedInId = town.id;
  town.garrisonedIds.push(soldier.id);
  sim.players.get(0)!.resources.gold += 250;
  const own = snapshot(0), enemy = snapshot(1), observer = snapshot(GAIA_PLAYER_ID);
  expect(first.fogGrid.byteLength).toBe(0);
  expect(own.fogGrid).toEqual(fog);
  expect(enemy.fogGrid).not.toEqual(own.fogGrid);
  expect(own.tick).toBe(first.tick);
  expect(own.stateHash).not.toBe(first.stateHash);
  expect(own.entities.some(e => e.id === soldier.id)).toBe(false);
  expect(observer.entities.find(e => e.id === soldier.id)?.hp).toBe(soldier.hp);
  for (const view of [own, enemy, observer]) {
    const rating = view.players.find(p => p.playerId === 0)!.powerRating!;
    expect(rating.economy).toBe(previous.economy + 10);
    expect(rating.military).toBeLessThan(previous.military);
    expect(rating.military).toBeGreaterThan(0);
  }
});
