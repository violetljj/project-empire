import { performance } from 'node:perf_hooks';
import { expect, it } from 'vitest';
import { MILLI_TILE, PassabilityDomain, type SimCommand, type Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { generateStarterMap, SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const seed = 198;
const size = 160;
const ground = PassabilityDomain.LAND | PassabilityDomain.SHALLOW;

function makeBattle() {
  const map = generateStarterMap({ seed, templateId: 'twin_rivers', width: size, height: size, playerCount: 8 });
  const civs = [...registry.civilizations.keys()];
  const players = Array.from({ length: 8 }, (_, playerId) => ({
    playerId, name: 'P' + playerId, team: playerId < 4 ? 0 : 1, colorIndex: playerId, civId: civs[playerId]!, isAI: false,
  }));
  const sim = new SimEngine(registry, { seed, map, players, startingAge: 'imperial', retainHistory: false });
  const { roster } = sim.entities;
  const occupied = new Uint8Array(size * size);
  for (const e of roster.liveEntities) occupied[Math.floor(e.y / MILLI_TILE) * size + Math.floor(e.x / MILLI_TILE)] = 1;

  function spawnNear(defId: string, ownerId: number, cx: number, cy: number) {
    const def = registry.getEntity(defId);
    const width = def.footprint.tilesX ?? 1, height = def.footprint.tilesY ?? 1;
    for (let r = 0; r < size; r++) {
      for (let y = cy - r; y <= cy + r; y++) for (let x = cx - r; x <= cx + r; x++) {
        if (Math.abs(x - cx) !== r && Math.abs(y - cy) !== r) continue;
        if (!sim.nav.canPlaceBuilding(x, y, width, height)) continue;
        let free = true;
        for (let j = 0; j < height; j++) for (let i = 0; i < width; i++) {
          if (occupied[(y + j) * size + x + i]) free = false;
        }
        if (!free) continue;
        for (let j = 0; j < height; j++) occupied.fill(1, (y + j) * size + x, (y + j) * size + x + width);
        return sim.spawnEntityAtTile(defId, ownerId, x, y, true);
      }
    }
    throw new Error('No deployment tile for ' + defId);
  }

  // Reinforce four different fronts. All eight armies receive actual attack-move orders.
  const armies: SimEntity[][] = [];
  const orders: SimCommand[] = [];
  const centers: Vec2i[] = [];
  for (const { playerId, team } of players) {
    const home = map.playerStarts[playerId]!;
    const extraBuildings = Math.ceil((140 - roster.buildings.length) / (8 - playerId));
    for (let i = 0; i < extraBuildings; i++) {
      spawnNear(['house', 'barracks', 'market'][i % 3]!, playerId, home.tileX, home.tileY);
    }
    const lane = playerId % 4;
    const cx = 39 + (lane % 2) * 82 + (team ? 5 : -5), cy = 44 + Math.floor(lane / 2) * 72;
    const group: SimEntity[] = [];
    const extraUnits = Math.ceil((404 - roster.units.length) / (8 - playerId));
    for (let i = 0; i < extraUnits; i++) {
      group.push(spawnNear(['spearman', 'archer', 'militia', 'knight'][i % 4]!, playerId, cx, cy));
    }
    armies.push(group);
    centers.push({ x: group[0]!.x, y: group[0]!.y });
    for (const worker of roster.liveGatherers) {
      if (worker.ownerId !== playerId) continue;
      let nearest: SimEntity | undefined, distance = Infinity;
      for (const tree of roster.liveResourcesByType('wood')) {
        const d = (tree.x - worker.x) ** 2 + (tree.y - worker.y) ** 2;
        if (d < distance) { distance = d; nearest = tree; }
      }
      if (nearest) orders.push({ type: 'gather', playerId, entityIds: [worker.id], resourceEntityId: nearest.id });
    }
  }
  for (const { playerId } of players) {
    orders.push({ type: 'attack_move', playerId, entityIds: armies[playerId]!.map(e => e.id), target: centers[(playerId + 4) % 8]! });
  }
  return { sim, orders, armies };
}

// Independent disc-vs-tile overlap check, including the edge of a wall or river.
function touchesBlockedTile(sim: SimEngine, e: SimEntity, mask: number) {
  const radius = sim.getDefForEntity(e).footprint.radiusMilli ?? 300;
  const team = sim.players.get(e.ownerId)?.team;
  for (let y = Math.floor((e.y - radius) / MILLI_TILE); y <= Math.floor((e.y + radius) / MILLI_TILE); y++) {
    for (let x = Math.floor((e.x - radius) / MILLI_TILE); x <= Math.floor((e.x + radius) / MILLI_TILE); x++) {
      if (sim.nav.isWalkable(x, y, mask, team)) continue;
      const dx = Math.max(x * MILLI_TILE - e.x, e.x - (x + 1) * MILLI_TILE, 0);
      const dy = Math.max(y * MILLI_TILE - e.y, e.y - (y + 1) * MILLI_TILE, 0);
      if (dx * dx + dy * dy < radius * radius) return true;
    }
  }
  return false;
}

function runBattle() {
  const { sim, orders, armies } = makeBattle();
  const { roster } = sim.entities;
  const opening = { units: roster.units.length, buildings: roster.buildings.length, wildlife: roster.wildlife.length };
  const deployments = armies.flat().map(unit => ({ unit, x: unit.x, y: unit.y }));
  const times: number[] = [], hashes: number[] = [];
  let blockedAnimals = 0, blockedSoldiers = 0;
  for (let tick = 0; tick < 160; tick++) {
    const start = performance.now();
    sim.step(tick === 0 ? orders : undefined);
    if (tick >= 32) times.push(performance.now() - start);
    if (sim.tick % 32 === 0) {
      hashes.push(sim.computeStateHash());
      for (const animal of roster.wildlife) {
        if (touchesBlockedTile(sim, animal, PassabilityDomain.LAND)) blockedAnimals++;
      }
      for (const army of armies) for (const soldier of army) {
        if (soldier.action !== 'dead' && touchesBlockedTile(sim, soldier, ground)) blockedSoldiers++;
      }
    }
  }
  const woundedOrDead = deployments.filter(({ unit }) => unit.hp < unit.maxHp).length;
  const moved = deployments.filter(({ unit, x, y }) => unit.x !== x || unit.y !== y).length;
  const losses = deployments.filter(({ unit }) => unit.action === 'dead').length;
  return { opening, hashes, times, blockedAnimals, blockedSoldiers, woundedOrDead, moved, losses, finalTick: sim.tick };
}

it('replays four simultaneous imperial battles with working economies and wildlife on a twin-river map', () => {
  const first = runBattle(), replay = runBattle();
  expect(first.opening).toMatchObject({ units: 404, buildings: 140 });
  expect(first.opening.wildlife).toBeGreaterThan(0);
  expect(first.finalTick).toBe(160);
  expect(replay.hashes).toEqual(first.hashes);
  expect(first.woundedOrDead).toBeGreaterThanOrEqual(8);
  expect(first.moved).toBeGreaterThanOrEqual(100);
  expect(first.losses).toBeGreaterThan(0);
  expect(first.blockedAnimals).toBe(0);
  expect(first.blockedSoldiers).toBe(0);
  const times = [...first.times, ...replay.times].sort((a, b) => a - b);
  const q = (fraction: number) => times[Math.ceil(times.length * fraction) - 1]!.toFixed(2);
  console.info(`4v4 twin_rivers seed=${seed}, 404 units, 140 buildings, ${first.opening.wildlife} wildlife; ` +
    `${times.length} warmed ticks: avg=${(times.reduce((a, b) => a + b, 0) / times.length).toFixed(2)}, ` +
    `P95=${q(.95)}, P99=${q(.99)} ms/tick, moved=${first.moved}, casualties=${first.losses}, hash=${first.hashes.at(-1)}`);
}, 30_000);
