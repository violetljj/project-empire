import { describe, expect, it, vi } from 'vitest';
import {
  GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain,
  type MapDocument, type SimCommand, type Vec2i,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { distMilli, tileToMilliCenter } from '@empire/math';
import { SimEngine, type SimEntity } from '../src/index.js';
import { FlowFieldCache } from '../src/nav/flow-field.js';
import { FormationPlanner } from '../src/nav/formation.js';
import { clearSweep } from '../src/nav/clearance.js';
import { NavGrid } from '../src/nav/nav-grid.js';

const { LAND, WATER, SHALLOW, AIR } = PassabilityDomain;
const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function flatMap(width = 48, height = 48): MapDocument {
  return {
    formatVersion: 1, id: 'navigation-test', name: 'Navigation', templateId: 'navigation-test',
    seed: 41, width, height, terrain: Array(width * height).fill('grass'),
    elevation: Array(width * height).fill(1), playerStarts: [], placements: [], triggers: [],
  };
}

function createSim(map = flatMap()) {
  return new SimEngine(registry, {
    seed: map.seed, map,
    players: [{ playerId: 0, name: 'Test', civId: 'aegis_kingdom', team: 1, colorIndex: 0, isAI: false }],
  });
}

function center(tx: number, ty: number): Vec2i {
  return { x: tileToMilliCenter(tx), y: tileToMilliCenter(ty) };
}

function order(units: readonly SimEntity[], target: Vec2i, type: 'move' | 'attack_move' = 'move'): SimCommand {
  return { type, playerId: 0, target, entityIds: units.map(u => u.id) };
}

function nextUntilIdle(sim: SimEngine, units: readonly SimEntity[], budget: number) {
  for (let t = 0; t < budget && units.some(u => u.action !== 'idle'); t++) sim.step();
  expect(units.filter(u => u.action !== 'idle').map(u => ({ id: u.id, x: u.x, y: u.y }))).toEqual([]);
}

function positions(units: readonly SimEntity[]) {
  return units.map(({ x, y }) => ({ x, y }));
}

function averageNearestDistance(units: readonly SimEntity[]) {
  let total = 0;
  for (const unit of units) {
    let nearest = Infinity;
    for (const other of units) {
      if (other.id !== unit.id) nearest = Math.min(nearest, distMilli(unit.x, unit.y, other.x, other.y));
    }
    total += nearest;
  }
  return Math.trunc(total / units.length);
}

// Squared distance to the closest point on a solid, axis-aligned wall rectangle.
function distanceToWallSquared(x: number, y: number, left: number, top: number, right: number, bottom: number) {
  const dx = Math.max(left - x, 0, x - right);
  const dy = Math.max(top - y, 0, y - bottom);
  return dx * dx + dy * dy;
}

describe('deterministic navigation', () => {
  it('sweeps short steps past tangent walls and enforces corner permissions', () => {
    const nav = new NavGrid(flatMap());
    nav.stampObstacle(6, 5, 1, 1, 1, 1);
    const enemy = { mask: LAND, team: 0, radius: 0 };
    const ally = { ...enemy, team: 1 };
    const a = center(5, 5), b = center(6, 6);
    expect(clearSweep(nav, a, b, enemy)).toBe(false);
    expect(clearSweep(nav, a, b, ally)).toBe(true);
    expect(clearSweep(nav, a, b, { ...ally, excludedTiles: new Set([nav.index(5, 6)]) })).toBe(false);
    const from = { x: 5650, y: 5400 }, to = { x: 5650, y: 5600 };
    expect(clearSweep(nav, from, to, { ...enemy, radius: 350 })).toBe(true);
    expect(clearSweep(nav, from, to, { ...enemy, radius: 351 })).toBe(false);
  });

  it('moves 40 units around a wall and through its two-tile opening, then stays at rest', () => {
    const sim = createSim();
    const goal = center(36, 10);
    // The gate lies ten tiles below the straight line to the goal. It straddles two wall faces.
    sim.nav.stampObstacle(21, 0, 2, 21, 1);
    sim.nav.stampObstacle(21, 23, 2, 25, 1);
    const units = Array.from({ length: 40 }, (_, i) =>
      sim.spawnEntityAtTile('spearman', 0, 5 + (i % 8), 8 + Math.floor(i / 8), true));
    const crossed = new Set<number>();
    const radius = registry.getEntity('spearman').footprint.radiusMilli!;
    const speed = registry.getEntity('spearman').locomotion!.speedMilliPerTick;
    const previous = positions(units);
    for (let t = 0; t < 1500; t++) {
      sim.step(t === 0 ? [order(units, goal)] : []);
      for (const [i, u] of units.entries()) {
        const p = previous[i]!;
        // Also catches teleports over either face of the gate between samples.
        if (distMilli(p.x, p.y, u.x, u.y) > speed + 2) {
          throw new Error(`unit ${u.id} exceeded its speed at tick ${sim.tick}`);
        }
        for (let j = 0; j < i; j++) {
          const other = units[j]!;
          const q = previous[j]!;
          const x = p.x - q.x;
          const y = p.y - q.y;
          const vx = (u.x - other.x) - x;
          const vy = (u.y - other.y) - y;
          const speedSquared = vx * vx + vy * vy;
          const along = -(x * vx + y * vy);
          const diameterSquared = (2 * radius) ** 2;
          // Exact closest approach of this pair over the entire tick, including both endpoints.
          const intersects = along <= 0 ? x * x + y * y < diameterSquared
            : along >= speedSquared ? (x + vx) ** 2 + (y + vy) ** 2 < diameterSquared
            : (x * vy - y * vx) ** 2 < diameterSquared * speedSquared;
          if (intersects) throw new Error(`units ${u.id}/${other.id} intersected at tick ${sim.tick}`);
        }
        const clearanceSquared = Math.min(
          distanceToWallSquared(u.x, u.y, 21000, 0, 23000, 21000),
          distanceToWallSquared(u.x, u.y, 21000, 23000, 23000, 48000),
        );
        if (clearanceSquared < (radius - 2) ** 2) {
          throw new Error(`unit ${u.id} intersected wall at tick ${sim.tick}: ${u.x},${u.y}`);
        }
        if (u.x >= 21500 && u.x <= 22500 && u.y >= 21000 && u.y < 23000) crossed.add(u.id);
      }
      for (const [i, u] of units.entries()) {
        previous[i]!.x = u.x;
        previous[i]!.y = u.y;
      }
      if (units.every(u => u.action === 'idle')) break;
    }
    expect(crossed.size).toBe(40);
    const stragglers = units.filter(u => u.action !== 'idle' || distMilli(u.x, u.y, goal.x, goal.y) > 5 * MILLI_TILE);
    expect(stragglers.map(u => ({ id: u.id, x: u.x, y: u.y }))).toEqual([]);
    const settled = positions(units);
    for (let t = 0; t < 80; t++) sim.step();
    expect(positions(units)).toEqual(settled);
  });

  it('opens an impassable forest after villagers deplete two trees, leaving distant chunks untouched', () => {
    const sim = createSim(flatMap(80, 64));
    const start = center(8, 7);
    const goal = center(61, 8);
    sim.nav.stampObstacle(32, 0, 1, 29, 1);
    sim.nav.stampObstacle(32, 31, 1, 33, 1);
    const trees = [29, 30].map(y => sim.spawnEntityAtTile('pine_tree', GAIA_PLAYER_ID, 32, y, true));
    const cutters = [29, 30].map(y => sim.spawnEntityAtTile('villager', 0, 31, y, true));
    for (const tree of trees) tree.resourceRemaining = 1;
    expect(sim.nav.findPath(start, goal, LAND)).toEqual([]);
    const fields = new FlowFieldCache(sim.nav);
    expect(fields.get(goal, LAND)!.distance(start)).toBe(-1);
    const remoteVersion = sim.nav.chunkVersion(4, 3);
    const nearVersion = sim.nav.chunkVersion(2, 1);
    const commands: SimCommand[] = cutters.map((u, i) => ({
      type: 'gather', playerId: 0, entityIds: [u.id], resourceEntityId: trees[i]!.id,
    }));
    for (let t = 0; t < 80 && trees.some(tree => tree.resourceRemaining !== 0); t++) {
      sim.step(t === 0 ? commands : []);
    }
    expect(trees.map(tree => tree.resourceRemaining)).toEqual([0, 0]);
    expect(sim.nav.chunkVersion(2, 1)).toBeGreaterThan(nearVersion);
    expect(sim.nav.chunkVersion(4, 3)).toBe(remoteVersion);
    expect(fields.get(goal, LAND)!.distance(start)).toBeGreaterThan(0);
    const path = sim.nav.findPath(start, goal, LAND);
    expect(path.at(-1)).toEqual(goal);
    let from = start;
    for (const to of path) {
      expect(sim.nav.canTravel(from, to, LAND)).toBe(true);
      from = to;
    }
    const house = sim.spawnEntityAtTile('house', GAIA_PLAYER_ID, 32, 29, false);
    expect(house.isComplete).toBe(false);
    expect(sim.nav.findPath(start, goal, LAND)).toEqual([]);
    expect(fields.get(goal, LAND)!.distance(start)).toBe(-1);
    const attacker = sim.spawnEntityAtTile('spearman', 0, 34, 30, true);
    attacker.x = house.x + 1400;
    house.hp = 1;
    sim.step([{ type: 'attack_target', playerId: 0, entityIds: [attacker.id], targetEntityId: house.id }]);
    expect(house.action).toBe('dead');
    expect(sim.nav.findPath(start, goal, LAND).at(-1)).toEqual(goal);
    expect(fields.get(goal, LAND)!.distance(start)).toBeGreaterThan(0);
  });

  it('gets a 210-member army through a two-tile gate and into its formation', () => {
    const sim = createSim(flatMap(64, 48));
    sim.nav.stampObstacle(27, 0, 2, 22, 1);
    sim.nav.stampObstacle(27, 24, 2, 24, 1);
    const units = Array.from({ length: 210 }, (_, i) =>
      sim.spawnEntityAtTile('spearman', 0, 3 + i % 15, 9 + Math.floor(i / 15), true));
    const goal = center(47, 20);
    const def = registry.getEntity('spearman');
    const slots = [...FormationPlanner.plan(units.map(u => ({
      id: u.id, x: u.x, y: u.y, rank: def.formationRank, radius: def.footprint.radiusMilli!,
    })), goal, 'box').values()];
    const crossed = new Set<number>();
    for (let t = 0; t < 4000; t++) {
      sim.step(t === 0 ? [order(units, goal)] : []);
      for (const u of units) {
        if (u.x >= 27500 && u.x <= 28500 && u.y >= 22000 && u.y < 24000) crossed.add(u.id);
      }
      if (units.every(u => u.action === 'idle')) break;
    }
    expect(crossed.size).toBe(units.length);
    expect(units.filter(u => u.action !== 'idle').map(u => u.id)).toEqual([]);
    // Identical spearmen may exchange berths, but every planned slot must be occupied.
    for (const slot of slots) {
      const occupants = units.filter(u => (u.x - slot.x) ** 2 + (u.y - slot.y) ** 2 <= 200 ** 2);
      expect(occupants, `slot ${slot.x},${slot.y}`).toHaveLength(1);
    }
    const settled = positions(units);
    for (let i = 0; i < 80; i++) sim.step();
    expect(positions(units)).toEqual(settled);
  }, 60000);

  it('places six infantry ahead of six archers on an eastward march; staggered opens the spacing', () => {
    const sim = createSim();
    // Start the archers in front and issue them first so ID order alone cannot pass.
    const archers = Array.from({ length: 6 }, (_, i) =>
      sim.spawnEntityAtTile('archer', 0, 10 + (i % 2), 14 + Math.floor(i / 2), true));
    const infantry = Array.from({ length: 6 }, (_, i) =>
      sim.spawnEntityAtTile('spearman', 0, 6 + (i % 2), 14 + Math.floor(i / 2), true));
    const army = [...archers, ...infantry];
    const boxGoal = center(25, 15);
    sim.step([order(army, boxGoal)]);
    nextUntilIdle(sim, army, 650);
    expect(army.every(u => distMilli(u.x, u.y, boxGoal.x, boxGoal.y) < 4000)).toBe(true);
    expect(Math.min(...infantry.map(u => u.x))).toBeGreaterThan(Math.max(...archers.map(u => u.x)));
    const compactSpacing = averageNearestDistance(army);

    sim.step([{ type: 'set_formation', playerId: 0, entityIds: army.map(u => u.id), formation: 'staggered' }]);
    const spreadGoal = center(37, 15);
    sim.step([order(army, spreadGoal)]);
    nextUntilIdle(sim, army, 650);
    expect(army.every(u => u.formation === 'staggered' && distMilli(u.x, u.y, spreadGoal.x, spreadGoal.y) < 6000)).toBe(true);
    expect(averageNearestDistance(army)).toBeGreaterThan(Math.trunc(compactSpacing * 13 / 10));
    expect(Math.min(...infantry.map(u => u.x))).toBeGreaterThan(Math.max(...archers.map(u => u.x)));
  });

  it('separates gate permissions, overlapping obstructions and movement domains', () => {
    const map = flatMap();
    map.terrain[7 * map.width + 7] = 'deep_water';
    map.terrain[7 * map.width + 8] = 'shallow_water';
    const nav = new NavGrid(map);
    expect(nav.isWalkable(7, 7, LAND)).toBe(false);
    expect(nav.isWalkable(7, 7, WATER)).toBe(true);
    expect(nav.isWalkable(8, 7, SHALLOW)).toBe(true);
    nav.stampObstacle(16, 0, 1, 48, 1);
    nav.stampObstacle(16, 12, 1, 1, 1, 1);
    expect(nav.isWalkable(16, 12, LAND, 1)).toBe(false);
    nav.stampObstacle(16, 12, 1, 1, -1);
    const start = center(6, 7);
    const goal = center(36, 8);
    expect(nav.findPath(start, goal, LAND, undefined, 1).at(-1)).toEqual(goal);
    expect(nav.findPath(start, goal, LAND, undefined, 2)).toEqual([]);
    expect(nav.findPath(start, goal, AIR, undefined, 2).at(-1)).toEqual(goal);
    nav.stampObstacle(16, 12, 1, 1, -1, 1);
    expect(nav.findPath(start, goal, LAND, undefined, 2).at(-1)).toEqual(goal);
  });

  it('resumes a wide siege unit’s existing order when a one-tile tunnel widens to two', () => {
    const sim = createSim();
    sim.nav.stampObstacle(16, 0, 4, 16, 1);
    sim.nav.stampObstacle(16, 17, 4, 31, 1);
    const cart = sim.spawnEntityAtTile('trebuchet', 0, 7, 16, true);
    const goal = center(32, 16);
    expect(registry.getEntity('trebuchet').footprint.radiusMilli! * 2).toBeGreaterThan(MILLI_TILE);
    sim.step([order([cart], goal)]);
    for (let t = 0; t < 180; t++) sim.step();
    expect(cart.x).toBeLessThan(16 * MILLI_TILE);
    sim.nav.stampObstacle(16, 17, 4, 1, -1);
    for (let t = 0; t < 650; t++) {
      sim.step();
      if (cart.action === 'idle' && cart.x > 20 * MILLI_TILE) break;
    }
    expect(cart.action).toBe('idle');
    expect(distMilli(cart.x, cart.y, goal.x, goal.y)).toBeLessThan(200);
  });

  it('widens the line across its direction of advance and leaves a central lane between the flanks', () => {
    const units = Array.from({ length: 16 }, (_, i) => ({
      id: i + 1, ...center(8 + i % 4, 8 + Math.floor(i / 4)), rank: 1, radius: 300,
    }));
    const goal = center(24, 24);
    const north = { x: 0, y: -1000 };
    const box = [...FormationPlanner.plan(units, goal, 'box', north).values()];
    const line = [...FormationPlanner.plan(units, goal, 'line', north).values()];
    const flank = [...FormationPlanner.plan(units, goal, 'flank', north).values()];
    const width = (slots: Vec2i[]) => Math.max(...slots.map(s => s.x)) - Math.min(...slots.map(s => s.x));
    expect(width(line)).toBeGreaterThan(width(box));
    expect(new Set(line.map(p => p.y)).size).toBeLessThan(new Set(box.map(p => p.y)).size);
    const halfLane = (slots: Vec2i[]) => Math.min(...slots.map(p => Math.abs(p.x - goal.x)));
    expect(halfLane(flank)).toBeGreaterThan(halfLane(box));
    expect(flank.filter(p => p.x < goal.x)).toHaveLength(8);
    expect(flank.filter(p => p.x > goal.x)).toHaveLength(8);
  });

  it('switches to a shared field at twelve unique units, including attack-move orders', () => {
    const sim = createSim();
    const army = Array.from({ length: 12 }, (_, i) =>
      sim.spawnEntityAtTile('militia', 0, 6 + i % 3, 8 + Math.floor(i / 3), true));
    sim.nav.stampObstacle(16, 0, 2, 17, 1);
    const flow = vi.spyOn(FlowFieldCache.prototype, 'get');
    try {
      const eleven = army.slice(0, 11);
      sim.step([order([...eleven, eleven[0]!], center(32, 8))]);
      expect(flow).not.toHaveBeenCalled();
      sim.step([order(army, center(32, 8), 'attack_move')]);
      expect(flow).toHaveBeenCalled();
      const fields = flow.mock.results.map(r => r.value);
      expect(fields[0]).toBeTruthy();
      expect(new Set(fields).size).toBe(1);
    } finally {
      flow.mockRestore();
    }
  });

  it('reuses sub-tile destinations and evicts the least recently used field', () => {
    const cache = new FlowFieldCache(new NavGrid(flatMap()), 2);
    const a = center(12, 12);
    const b = center(18, 18);
    const fieldA = cache.get(a, LAND);
    const fieldB = cache.get(b, LAND);
    expect(cache.get({ x: a.x + 100, y: a.y - 100 }, LAND)).toBe(fieldA);
    cache.get(center(24, 24), LAND);
    expect(cache.get(a, LAND)).toBe(fieldA);
    expect(cache.get(b, LAND)).not.toBe(fieldB);
  });

  it('replays an interrupted group order at every checkpoint with opposite entity insertion order', () => {
    function run(reverse: boolean) {
      const sim = createSim();
      sim.nav.stampObstacle(16, 0, 1, 17, 1);
      const units = Array.from({ length: 12 }, (_, i) =>
        sim.spawnEntityAtTile('spearman', 0, 7 + i % 3, 7 + Math.floor(i / 3), true));
      if (reverse) {
        sim.entities.clear();
        for (const u of [...units].reverse()) sim.entities.set(u.id, u);
      }
      const checkpoints: number[] = [];
      for (let t = 0; t < 360; t++) {
        const commands: SimCommand[] = [];
        if (t === 0) commands.push(order(units, center(30, 8)));
        if (t === 75) commands.push(order(units.slice(0, 5), center(7, 25)));
        if (t === 125) commands.push({ type: 'stop', playerId: 0, entityIds: [units[0]!.id] });
        sim.step(commands);
        if (sim.tick % 30 === 0) checkpoints.push(sim.computeStateHash());
      }
      return checkpoints;
    }
    expect(run(true)).toEqual(run(false));
  });

  it('steers two head-on units past each other without exchanging sides through a collision', () => {
    const sim = createSim();
    const a = sim.spawnEntityAtTile('spearman', 0, 12, 18, true);
    const b = sim.spawnEntityAtTile('spearman', 0, 22, 18, true);
    const goalA = { x: b.x, y: b.y };
    const goalB = { x: a.x, y: a.y };
    let closest = Infinity;
    for (let t = 0; t < 360; t++) {
      sim.step(t === 0 ? [order([a], goalA), order([b], goalB)] : []);
      closest = Math.min(closest, distMilli(a.x, a.y, b.x, b.y));
      if (a.action === 'idle' && b.action === 'idle') break;
    }
    const diameter = 2 * registry.getEntity('spearman').footprint.radiusMilli!;
    expect(closest).toBeGreaterThanOrEqual(diameter - 2);
    expect([a.action, b.action]).toEqual(['idle', 'idle']);
    expect(distMilli(a.x, a.y, goalA.x, goalA.y)).toBeLessThan(200);
    expect(distMilli(b.x, b.y, goalB.x, goalB.y)).toBeLessThan(200);
  });
});
