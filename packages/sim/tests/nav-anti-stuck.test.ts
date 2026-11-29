import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';
import { clearSweep } from '../src/nav/clearance.js';
import { FlowFieldCache } from '../src/nav/flow-field.js';
import { planRoute, type MarchPlanner } from '../src/nav/march.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const land = PassabilityDomain.LAND;
const center = (x: number, y: number): Vec2i => ({ x: tileToMilliCenter(x), y: tileToMilliCenter(y) });
const squared = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const pos = ({ x, y }: Vec2i): Vec2i => ({ x, y });

function map(size = 40): MapDocument {
  return {
    formatVersion: 1, id: 'nav-regression', name: 'Navigation', templateId: 'open_plains', seed: 93,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
    playerStarts: [], placements: [], triggers: [],
  };
}

function field(terrain = map(), seats = 1) {
  return new SimEngine(registry, { seed: terrain.seed, map: terrain,
    players: Array.from({ length: seats }, (_, id) => ({
      playerId: id, team: id, colorIndex: id, civId: 'aegis_kingdom', name: String(id), isAI: false,
    })),
  });
}

function move(units: SimEntity[], target: Vec2i): SimCommand {
  return { type: 'move', playerId: 0, entityIds: units.map(u => u.id), target };
}

function corridor(sim: SimEngine) {
  sim.nav.stampObstacle(16, 0, 6, 14, 1);
  sim.nav.stampObstacle(16, 16, 6, sim.map.height - 16, 1);
}

// For disjoint initial bodies, test the closest approach during each tick, not just the endpoints.
function contactCheck(sim: SimEngine, units: SimEntity[]) {
  const previous = units.map(pos);
  const radii = units.map(u => sim.getDefForEntity(u).footprint.radiusMilli!);
  return () => {
    for (let i = 0; i < units.length; i++) {
      const a = units[i]!, p = previous[i]!;
      if (!clearSweep(sim.nav, p, a, { mask: land, team: 0, radius: radii[i]! })) {
        throw new Error(`unit ${a.id} crossed terrain at tick ${sim.tick}`);
      }
      for (let j = 0; j < i; j++) {
        const b = units[j]!, q = previous[j]!;
        const x = p.x - q.x, y = p.y - q.y;
        const dx = a.x - b.x - x, dy = a.y - b.y - y;
        const v2 = dx * dx + dy * dy, t = -(x * dx + y * dy);
        const rr = (radii[i]! + radii[j]!) ** 2;
        const hit = t <= 0 ? x * x + y * y < rr : t >= v2 ? squared(a, b) < rr
          : (x * dy - y * dx) ** 2 < rr * v2;
        if (hit) throw new Error(`units ${a.id}/${b.id} overlapped at tick ${sim.tick}`);
      }
    }
    for (const [i, unit] of units.entries()) Object.assign(previous[i]!, pos(unit));
  };
}

function settle(sim: SimEngine, units: SimEntity[], budget: number, check: () => void) {
  for (let i = 0; i < budget && units.some(u => u.action !== 'idle'); i++) {
    sim.step();
    check();
  }
  expect(units.filter(u => u.action !== 'idle').map(u => [u.id, u.x, u.y])).toEqual([]);
  const parked = units.map(pos);
  for (let i = 0; i < 60; i++) sim.step();
  expect(units.map(pos)).toEqual(parked);
}

describe('anti-stuck navigation', () => {
  it('keeps a shared queue through same-direction orders and drops it on a turnaround', () => {
    const prepare = () => {
      const sim = field();
      corridor(sim);
      const march = (sim as unknown as { state: { march: MarchPlanner } }).state.march;
      const units = Array.from({ length: 48 }, (_, i) =>
        sim.spawnEntityAtTile('spearman', 0, 3 + i % 8, 11 + Math.floor(i / 8), true));
      const ids = units.map(u => u.id);
      sim.step([move(units, center(30, 15))]);
      for (let i = 0; i < 10; i++) sim.step();
      const last = units.at(-1)!;
      const original = march.orders.get(last.id)!;
      const route = last.waypoints;
      sim.step([move(units, center(31, 21))]);
      expect(march.orders.get(last.id)).toBe(original);
      expect(last.waypoints).toBe(route);
      expect(original.afterPassage?.order.group.target).toEqual(center(31, 21));
      sim.step([{ type: 'set_formation', playerId: 0, entityIds: ids, formation: 'staggered' }]);
      expect(march.orders.get(last.id)).toBe(original);
      expect(last.waypoints).toBe(route);
      expect(original.afterPassage?.order.group.target).toEqual(center(31, 21));
      return { sim, march, units, last };
    };
    const forward = prepare();
    const reachedExit = new Set<number>();
    for (let i = 0; i < 2000 && forward.units.some(u => u.action !== 'idle'); i++) {
      forward.sim.step();
      for (const unit of forward.units) {
        if (unit.x >= 22000 + 300) reachedExit.add(unit.id);
        const order = forward.march.orders.get(unit.id)!;
        if (order.group.target.x === 31500) expect(reachedExit.has(unit.id)).toBe(true);
      }
    }
    expect(forward.units.every(u => u.action === 'idle' && u.x > 22000)).toBe(true);
    expect(forward.units.every(u => !forward.march.orders.get(u.id)?.afterPassage)).toBe(true);

    const returning = prepare();
    returning.sim.step([move(returning.units, center(14, 25))]);
    expect(returning.march.orders.get(returning.last.id)?.group.target).toEqual(center(14, 25));
    expect(returning.units.every(u => !returning.march.orders.get(u.id)?.afterPassage)).toBe(true);
    expect(returning.units.every(u => returning.march.orders.get(u.id)!.goal.x <= 16000 - 300)).toBe(true);
  });

  it('passes two opposing eight-person columns through the same two-tile corridor', () => {
    const sim = field();
    corridor(sim);
    const groups = [11, 26].map(x => Array.from({ length: 8 }, (_, i) =>
      sim.spawnEntityAtTile('spearman', 0, x + i % 2, 13 + (i >> 1), true)));
    const [eastbound, westbound] = [groups[0]!, groups[1]!];
    const units = [...eastbound, ...westbound], check = contactCheck(sim, units);
    sim.step([move(eastbound, center(27, 15)), move(westbound, center(10, 15))]);
    check();
    settle(sim, units, 800, check);
    expect(eastbound.every(u => u.x > 22000)).toBe(true);
    expect(westbound.every(u => u.x < 16000)).toBe(true);
  });

  it('asks a stationary friendly guard to yield, without changing his stance or leaving him in motion', () => {
    const sim = field();
    corridor(sim);
    const guard = sim.spawnEntityAtTile('knight', 0, 18, 14, true);
    guard.y = 15000; // A centered knight leaves less than one knight diameter on either side.
    const initial = pos(guard);
    const riders = Array.from({ length: 4 }, (_, i) => sim.spawnEntityAtTile('knight', 0, 10 + i % 2, 14 + (i >> 1), true));
    const check = contactCheck(sim, [guard, ...riders]);
    sim.step([{ type: 'set_stance', playerId: 0, entityIds: [guard.id], stance: 'stand_ground' }, move(riders, center(27, 15))]);
    let maxYield = 0;
    settle(sim, riders, 700, () => { check(); maxYield = Math.max(maxYield, squared(initial, guard)); });
    expect(maxYield).toBeGreaterThan(100 ** 2);
    expect(riders.every(u => u.x > 22000)).toBe(true);
    expect(guard).toMatchObject({ action: 'idle', stance: 'stand_ground', waypoints: [] });
    const end = pos(guard);
    for (let i = 0; i < 24; i++) sim.step();
    expect(pos(guard)).toEqual(end);
  });

  it('brings back two loads per villager from a recessed mine and woodline', () => {
    const sim = field();
    sim.spawnEntityAtTile('town_center', 0, 8, 14, true);
    // The deposit sits inside a U-shaped stand. Its mouth faces the drop-off to the west.
    for (const y of [13, 18]) sim.nav.stampObstacle(19, y, 6, 1, 1);
    sim.nav.stampObstacle(24, 14, 1, 4, 1);
    const nodes = ['gold_mine', 'oak_tree'].map((id, i) => sim.spawnEntityAtTile(id, GAIA_PLAYER_ID, 22, 14 + 3 * i, true));
    const workers = Array.from({ length: 6 }, (_, i) => sim.spawnEntityAtTile('villager', 0, 14 + i % 2, 14 + (i >> 1), true));
    const check = contactCheck(sim, workers);
    const commands: SimCommand[] = nodes.map((node, i) => ({ type: 'gather', playerId: 0,
      entityIds: workers.slice(3 * i, 3 * i + 3).map(w => w.id), resourceEntityId: node.id }));
    const stock = sim.players.get(0)!.resources, initial = { ...stock };
    const loads = workers.map(() => 0), previous = workers.map(() => 0);
    for (let i = 0; i < 2000 && loads.some(count => count < 2); i++) {
      sim.step(i === 0 ? commands : []);
      check();
      workers.forEach((w, j) => {
        if (previous[j]! > 0 && w.carryAmount === 0) loads[j]!++;
        previous[j] = w.carryAmount;
      });
    }
    expect(loads.every(count => count >= 2), JSON.stringify(loads)).toBe(true);
    const capacity = registry.getEntity('villager').gatherer!.carryCapacity;
    expect(stock.gold - initial.gold).toBeGreaterThanOrEqual(6 * capacity);
    expect(stock.wood - initial.wood).toBeGreaterThanOrEqual(6 * capacity);
  });

  it('parks all 25 foot and mounted troops at a building corner and stays settled', () => {
    const sim = field();
    sim.spawnEntityAtTile('town_center', 0, 20, 20, true);
    const units = Array.from({ length: 25 }, (_, i) =>
      sim.spawnEntityAtTile(i % 3 ? 'militia' : 'knight', 0, 8 + i % 5, 13 + Math.floor(i / 5), true));
    const corner = { x: 20000, y: 20000 }, check = contactCheck(sim, units);
    sim.step([move(units, corner)]);
    check();
    settle(sim, units, 650, check);
    expect(Math.max(...units.map(u => squared(u, corner)))).toBeLessThan(4500 ** 2);
  });

  it('gets ten swordsmen from one side into striking range on all four exposed faces', () => {
    const sim = field(map(), 2);
    const target = sim.spawnEntityAtTile('town_center', 1, 20, 16, true);
    target.stance = 'no_attack';
    // Establish sight of the target before the order reaches those at the rear.
    sim.spawnEntityAtTile('scout_cavalry', 0, 22, 12, true).stance = 'no_attack';
    sim.step();
    expect(sim.fog.isTileVisibleForPlayer(0, target.x / 1000, target.y / 1000)).toBe(true);
    const units = Array.from({ length: 10 }, (_, i) =>
      sim.spawnEntityAtTile('militia', 0, 14 + i % 2, 15 + (i >> 1), true));
    const check = contactCheck(sim, units), struck = new Set<number>();
    const hp = target.hp;
    for (let t = 0; t < 550 && struck.size < units.length; t++) {
      sim.step(t === 0 ? [{ type: 'attack_target', playerId: 0, entityIds: units.map(u => u.id), targetEntityId: target.id }] : []);
      check();
      for (const unit of units) if (unit.targetEntityId === target.id && unit.attackCooldownTicks > 0) struck.add(unit.id);
    }
    expect([...struck].sort((a, b) => a - b)).toEqual(units.map(u => u.id));
    expect(target.hp).toBeLessThan(hp);
    const meleeReach = registry.getEntity('militia').combat!.weapons[0]!.maxRangeMilli;
    const faces = new Set(units.map(u => {
      const dx = u.x - target.x, dy = u.y - target.y;
      const edgeSq = Math.max(0, Math.abs(dx) - 2000) ** 2 + Math.max(0, Math.abs(dy) - 2000) ** 2;
      expect([u.action, u.targetEntityId]).toEqual(['attacking', target.id]);
      expect(edgeSq).toBeLessThanOrEqual(meleeReach ** 2);
      return Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? 'west' : 'east') : (dy < 0 ? 'north' : 'south');
    }));
    expect(faces.size).toBe(4);
  });

  it('closes melee infantry right up against a 3x3 building edge instead of striking thin air', () => {
    const sim = field(map(), 2);
    const pyramid = sim.spawnEntityAtTile('sun_pyramid', 1, 20, 16, true);
    const spear = sim.spawnEntityAtTile('spearman', 0, 15, 16, true);
    const halberd = sim.spawnEntityAtTile('halberdier', 0, 25, 16, true);
    const sword = sim.spawnEntityAtTile('militia', 0, 20, 11, true);
    const attackers = [spear, halberd, sword];
    sim.step(); // Establish shared fog sight from the 3-sided squad before ordering the assault.
    const hpBefore = pyramid.hp;
    const struck = new Set<number>();
    for (let t = 0; t < 240 && struck.size < attackers.length; t++) {
      sim.step(t === 0 ? [{ type: 'attack_target', playerId: 0, entityIds: attackers.map(u => u.id), targetEntityId: pyramid.id }] : []);
      for (const u of attackers) if (u.attackCooldownTicks > 0) struck.add(u.id);
    }
    expect(struck.size).toBe(attackers.length);
    expect(pyramid.hp).toBeLessThan(hpBefore);
    for (const u of attackers) {
      const dx = Math.max(0, Math.abs(u.x - pyramid.x) - 1500);
      const dy = Math.max(0, Math.abs(u.y - pyramid.y) - 1500);
      expect(dx * dx + dy * dy).toBeLessThanOrEqual(430 ** 2);
    }
  });

  it('routes distinct cross-map orders on 224² in under 3 ms on average and replays the march', () => {
    const terrain = map(224);
    for (let y = 0; y < 224; y++) if (y !== 129 && y !== 130) {
      for (let x = 104; x < 106; x++) terrain.terrain[y * 224 + x] = 'deep_water';
    }
    terrain.placements.push({ defId: 'scout_cavalry', ownerId: 0, tileX: 7, tileY: 69, facingMilliDeg: 0 });
    const sim = field(terrain);
    const profile = { mask: land, team: 0, radius: 520 };
    const queries = Array.from({ length: 24 }, (_, i) => ({
      from: center(6 + i, 48 + i), to: center(212 + i % 7, 80 + i % 9),
    }));
    // Warm up the code on an unrelated small grid. The 224² grid's chunks and paths are still cold.
    const practice = field();
    corridor(practice);
    for (let i = 0; i < 12; i++) planRoute(practice.nav, center(3 + i, 5), center(30, 7 + i), profile);
    const cpuBefore = process.cpuUsage();
    const startTime = process.hrtime.bigint();
    const routes = queries.map(({ from, to }) => planRoute(sim.nav, from, to, profile));
    const cpuDelta = process.cpuUsage(cpuBefore);
    const cpuMeanMs = (cpuDelta.user + cpuDelta.system) / (1000 * queries.length);
    const wallMeanMs = Number(process.hrtime.bigint() - startTime) / (1_000_000 * queries.length);
    for (const [i, route] of routes.entries()) {
      let from = queries[i]!.from;
      expect(route.at(-1)).toEqual(queries[i]!.to);
      for (const next of route) {
        expect(clearSweep(sim.nav, from, next, profile)).toBe(true);
        from = next;
      }
    }
    // Use per-thread CPU time for the strict 3 ms budget so parallel vitest scheduling doesn't flake.
    expect(cpuMeanMs).toBeLessThan(3);
    expect(wallMeanMs).toBeLessThan(12);
    const scout = Array.from(sim.entities.values())[0]!, goal = queries[0]!.to;
    const flow = new FlowFieldCache(sim.nav).get(goal, land, 0)!;
    const next = flow.next(scout, false)!;
    expect(flow.distance(next)).toBeGreaterThanOrEqual(0);
    expect(flow.distance(next)).toBeLessThan(flow.distance(scout));
    sim.step([move([scout], goal)]);
    for (let t = 0; t < 2600 && scout.action !== 'idle'; t++) sim.step();
    expect(scout.action).toBe('idle');
    expect(squared(scout, goal)).toBeLessThan(200 ** 2);
    const replay = field(terrain), log = sim.exportReplay();
    const commands = new Map(log.commandLog.map(entry => [entry.tick, entry.commands]));
    for (let t = 0; t < sim.tick; t++) replay.step(commands.get(t));
    expect(replay.exportReplay().checksums).toEqual(log.checksums);
    expect(replay.computeStateHash()).toBe(sim.computeStateHash());
  });
});
