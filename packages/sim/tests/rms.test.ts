import { createHash } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { bridgeContainsTile, GAIA_PLAYER_ID, MapDocumentSchema, type MapDocument, type MapGeneratorConfig, type PlayerStartSlot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SeededRng } from '@empire/math';
import { RmsBoard } from '../src/mapgen/board.js';
import { ensureConnectivity } from '../src/mapgen/connectivity.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const templates = ['open_plains', 'blackwood_pass', 'golden_basin', 'twin_rivers'] as const;
const playerCounts = [2, 4, 6, 8] as const;
const water = (t: string) => t === 'deep_water' || t === 'shallow_water';
const treeIds = new Set(['pine_tree', 'oak_tree', 'palm_tree']);
const cardinal = [[1, 0], [0, 1], [-1, 0], [0, -1]] as const;

function requireMap(ok: unknown, map: MapDocument, reason: string): asserts ok {
  if (!ok) throw new Error(`${map.templateId} seed=${map.seed} ${map.width}x${map.height}: ${reason}`);
}

/** Reconstruct the actual reserved cells; the generator's connectivity cache is not an oracle. */
function battlefield(map: MapDocument) {
  const { width, height } = map;
  const n = width * height;
  requireMap(map.elevation.length === n && map.terrain.length === n, map, 'terrain dimensions');
  const ground = Uint8Array.from(map.terrain, (t, i) => Number(t !== 'deep_water' ||
    map.bridges?.some(b => bridgeContainsTile(b, i % width, Math.floor(i / width)))));
  const occupied = new Uint8Array(n);
  const kinds = new Array<string>(n).fill('');
  const index = (x: number, y: number) => x + y * width;
  function occupy(x: number, y: number, w: number, h: number, block: boolean, kind: string) {
    requireMap(x >= 0 && y >= 0 && x + w <= width && y + h <= height, map, `${kind} outside map at ${x},${y}`);
    const isFish = kind === 'shore_fish' || kind === 'deep_fish';
    for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) {
      const i = index(x + dx, y + dy);
      requireMap(!occupied[i], map, `${kind} overlaps ${kinds[i]} at ${x+dx},${y+dy}`);
      if (isFish) {
        const expected = kind === 'shore_fish' ? 'shallow_water' : 'deep_water';
        requireMap(map.terrain[i] === expected, map, `${kind} on wrong water at ${x+dx},${y+dy}`);
      } else {
        requireMap(!water(map.terrain[i]!), map, `${kind} in water at ${x+dx},${y+dy}`);
      }
      occupied[i] = 1;
      kinds[i] = kind;
      if (block) ground[i] = 0;
    }
  }
  const tc = registry.getEntity('town_center').footprint;
  for (const [i, s] of map.playerStarts.entries()) {
    requireMap(s.playerIndex === i, map, 'missing or reordered player start');
    if (map.playerStarts.length % 2 === 0) {
      requireMap(map.playerStarts.some(other => other !== s && Math.abs(other.tileX+s.tileX+1-width) <= 1 &&
        Math.abs(other.tileY+s.tileY+1-height) <= 1), map, `P${i} lacks a symmetric starting district`);
    }
    occupy(s.tileX - 2, s.tileY - 2, tc.tilesX!, tc.tilesY!, true, 'TC');
    const elevation = map.elevation[index(s.tileX, s.tileY)];
    for (let y = -6; y <= 6; y++) for (let x = -6; x <= 6; x++) {
      if (x*x + y*y > 36) continue;
      const tx = s.tileX+x, ty = s.tileY+y;
      const k = index(tx, ty);
      requireMap(tx >= 0 && tx < width && ty >= 0 && ty < height &&
        !water(map.terrain[k]!) && map.elevation[k] === elevation, map, `P${i} starting plateau at ${tx},${ty}`);
    }
  }
  for (const p of map.placements) {
    const def = registry.getEntity(p.defId);
    const footprint = def.footprint;
    occupy(p.tileX, p.tileY, footprint.tilesX ?? 1, footprint.tilesY ?? 1, footprint.blocksMovement,
      treeIds.has(p.defId) ? 'wood' : p.defId);
    if (def.resourceNode || p.defId === 'relic') requireMap(p.ownerId === GAIA_PLAYER_ID, map, `owner of ${p.defId}`);
  }
  const queue = new Int32Array(n);
  function flood(input: Uint8Array, seed: number, slopes: boolean) {
    const visited = new Uint8Array(n);
    let head = 0, tail = 0;
    if (input[seed]) { visited[seed] = 1; queue[tail++] = seed; }
    while (head < tail) {
      const cur = queue[head++]!;
      const x = cur % width, y = Math.floor(cur / width);
      for (const [dx, dy] of cardinal) {
        const tx = x + dx, ty = y + dy;
        if (tx < 0 || tx >= width || ty < 0 || ty >= height) continue;
        const next = index(tx, ty);
        if (visited[next] || !input[next]) continue;
        if (slopes && Math.abs(map.elevation[cur]! - map.elevation[next]!) > 1) continue;
        visited[next] = 1;
        queue[tail++] = next;
      }
    }
    return visited;
  }
  const first = map.playerStarts[0]!;
  const start = index(first.tileX, first.tileY + 3);
  const reachable = flood(ground, start, true);
  for (const s of map.playerStarts) {
    // These are the four actual spawning positions of the three villagers and scout.
    for (const [dx, dy] of [[-1, 3], [0, 3], [1, 3], [-1, 4]]) {
      const k = index(s.tileX + dx!, s.tileY + dy!);
      requireMap(!occupied[k] && reachable[k], map, `P${s.playerIndex} blocked unit spawn ${dx},${dy}`);
    }
    const perimeter: number[] = [];
    for (let i = -2; i <= 1; i++) {
      perimeter.push(index(s.tileX+i, s.tileY-3), index(s.tileX+i,s.tileY+2),
        index(s.tileX-3,s.tileY+i), index(s.tileX+2,s.tileY+i));
    }
    requireMap(perimeter.some(k => reachable[k]), map, `P${s.playerIndex} has no reachable TC exit`);
  }
  const isolated = ground.findIndex((walkable, k) => walkable === 1 && reachable[k] !== 1);
  requireMap(isolated === -1, map, `isolated walkable tile at ${isolated % width},${Math.floor(isolated / width)}`);
  return { kinds, reachable, index, flood, ground };
}

interface Patch { kind: string; cells: number[]; accessible: boolean }

function patches(map: MapDocument, world: ReturnType<typeof battlefield>) {
  const { width, height } = map;
  const seen = new Uint8Array(width * height);
  const result: Patch[] = [];
  for (let k = 0; k < seen.length; k++) {
    const kind = world.kinds[k]!;
    if (seen[k] || !kind || kind === 'TC') continue;
    const cells = [k];
    let accessible = false;
    seen[k] = 1;
    for (let p = 0; p < cells.length; p++) {
      const cur = cells[p]!;
      accessible ||= world.reachable[cur] === 1;
      const x = cur % width, y = Math.floor(cur / width);
      for (const [dx, dy] of cardinal) {
        const tx = x + dx, ty = y + dy;
        if (tx < 0 || tx >= width || ty < 0 || ty >= height) continue;
        const id = world.index(tx, ty);
        accessible ||= world.reachable[id] === 1;
        if (!seen[id] && world.kinds[id] === kind) { seen[id] = 1; cells.push(id); }
      }
    }
    result.push({ kind, cells, accessible });
  }
  return result;
}

function distSq(cell: number, width: number, s: PlayerStartSlot) {
  return (cell % width - s.tileX) ** 2 + (Math.floor(cell / width) - s.tileY) ** 2;
}

/** Distinct physical clusters must cover all guarantees simultaneously; overlapping players' rings
 * cannot claim the same mine or woodline twice. A blocked deposit needs an accessible harvesting face. */
function certifyResources(map: MapDocument, world: ReturnType<typeof battlefield>, deposits: Patch[]) {
  // Four sheep / four deer and the guaranteed starting mine sizes are exact.
  // The base scripts choose five bushes and eight trees for each nearby woodline.
  const requirements = [
    ['berry_bush', 5, 6, 10], ['sheep', 4, 4, 6], ['deer', 4, 9, 15],
    ['wood', 8, 7, 13], ['wood', 8, 7, 13], ['gold_mine', 7, 8, 13],
    ['gold_mine', 4, 15, 22], ['stone_mine', 5, 10, 16],
  ] as const;
  const candidates = map.playerStarts.flatMap(s => requirements.map(([kind, count, min, max]) => {
    const matches: number[] = [];
    for (const [i, patch] of deposits.entries()) {
      if (kind !== patch.kind || !patch.accessible || patch.cells.length < count) continue;
      if (kind !== 'wood' && kind !== 'berry_bush' && patch.cells.length !== count) continue;
      if (patch.cells.every(k => { const d = distSq(k, map.width, s); return d >= min*min && d <= max*max; })) matches.push(i);
    }
    requireMap(matches.length > 0, map, `P${s.playerIndex} lacks a reachable ${kind} patch of ${count} in ${min}..${max}`);
    return matches;
  }));
  const claims = new Int32Array(deposits.length).fill(-1);
  const assign = (slot: number, seen: Set<number>): boolean => {
    for (const p of candidates[slot]!) {
      if (seen.has(p)) continue;
      seen.add(p);
      if (claims[p] === -1 || assign(claims[p]!, seen)) { claims[p] = slot; return true; }
    }
    return false;
  };
  for (let i = 0; i < candidates.length; i++) requireMap(assign(i, new Set()), map, 'players would have to share a guaranteed cluster');
  const relics = map.placements.filter(p => p.defId === 'relic');
  requireMap(relics.length === map.playerStarts.length + 3, map, 'wrong relic count');
  const shortSide = Math.min(map.width, map.height);
  const baseClearance = Math.max(9, Math.min(20, Math.floor(shortSide / 6)));
  const separation = Math.max(4, Math.floor(shortSide / (2 * relics.length)));
  for (const [i, r] of relics.entries()) {
    const k = world.index(r.tileX, r.tileY);
    requireMap(world.reachable[k] && map.playerStarts.every(s => distSq(k, map.width, s) >= baseClearance ** 2), map, 'relic is inaccessible or in a starting base');
    for (const other of relics.slice(0, i)) {
      requireMap((other.tileX - r.tileX) ** 2 + (other.tileY - r.tileY) ** 2 >= separation ** 2, map, 'neutral relics are concentrated in one site');
    }
  }
}

function certify(map: MapDocument, playerCount: number) {
  requireMap(map.playerStarts.length === playerCount, map, 'incorrect number of starting positions');
  const world = battlefield(map);
  const deposits = patches(map, world);
  certifyResources(map, world, deposits);
  return world;
}

function checkScript(map: MapDocument, world: ReturnType<typeof battlefield>) {
  const { width, height, terrain, elevation } = map;
  const woods = world.kinds.filter(k => k === 'wood').length;
  const ratio = woods / (width * height);
  if (map.templateId === 'open_plains') {
    requireMap(terrain.includes('shallow_water') && terrain.filter(water).length < width*height/8, map, 'expected scattered small pools');
    requireMap(new Set(elevation).size >= 2, map, 'missing hills');
  } else if (map.templateId === 'blackwood_pass') {
    requireMap(ratio > 0.15, map, 'expected a heavily wooded battlefield');
    const forest = patches(map, world).filter(p => p.kind === 'wood');
    requireMap(forest.some(p => p.cells.length >= 32), map, 'no connected forest larger than a starting woodline');
  } else if (map.templateId === 'golden_basin') {
    const radius = Math.floor(Math.min(width, height) / 6);
    const middle = map.placements.filter(p =>
      (2 * p.tileX - width + 1) ** 2 + (2 * p.tileY - height + 1) ** 2 <= (2 * radius) ** 2);
    requireMap(middle.filter(p => p.defId === 'gold_mine').length >= 7 &&
      middle.filter(p => p.defId === 'stone_mine').length >= 5, map, 'missing contested central gold and stone');
    const centralGround = middle.map(p => elevation[world.index(p.tileX, p.tileY)]!);
    requireMap(centralGround.some(h => h !== elevation[world.index(map.playerStarts[0]!.tileX, map.playerStarts[0]!.tileY)]),
      map, 'central mineral field has no relief relative to the home plateaus');
  } else if (map.templateId === 'twin_rivers') {
    const vertical = height >= width;
    const length = vertical ? height : width;
    const across = vertical ? width : height;
    let corridors = 0, fordWidth = 0;
    for (let i = 0; i < length; i++) {
      let runs = 0, previousWet = false;
      const crossedByShallows: boolean[] = [];
      for (let j = 0; j < across; j++) {
        const t = terrain[vertical ? i * width + j : j * width + i]!;
        const wet = water(t);
        if (wet && !previousWet) { runs++; crossedByShallows.push(true); }
        if (t === 'deep_water') crossedByShallows[runs - 1] = false;
        previousWet = wet;
      }
      requireMap(runs === 2, map, `expected two bank-separated rivers at section ${i}, found ${runs}`);
      // One shelf of shallows on the bank is impassable while a deep channel still divides it.
      requireMap(crossedByShallows[0] === crossedByShallows[1], map, `unpaired ford at section ${i}`);
      if (crossedByShallows[0]) {
        if (!fordWidth) corridors++;
        fordWidth++;
      } else if (fordWidth) {
        requireMap(fordWidth >= 3, map, `ford too narrow at section ${i}`);
        fordWidth = 0;
      }
    }
    requireMap((corridors === 2 || corridors === 3) && (!fordWidth || fordWidth >= 3), map, `incorrect ford count/width: ${corridors}, ${fordWidth}`);
  }
  return ratio;
}

function digest(text: string) { return createHash('sha256').update(text).digest('hex'); }
function timed(config: MapGeneratorConfig) {
  const start = process.hrtime.bigint();
  const map = generateStarterMap(config);
  return { map, ms: Number(process.hrtime.bigint() - start) / 1e6 };
}

function stats(samples: number[]) {
  const sorted = [...samples].sort((a, b) => a - b);
  const pos = (p: number) => sorted[Math.ceil(p * sorted.length) - 1]!.toFixed(2);
  return `min=${sorted[0]!.toFixed(2)} median=${pos(0.5)} p95=${pos(0.95)} max=${pos(1)} ms`;
}

describe('random map scripts', () => {
  it('certifies 100 distinct 128² seeds, replays every map byte for byte and checks each generation time', () => {
    const seen = new Set<number>();
    const all: number[] = [];
    const woodland = new Map<string, number>();
    const slow: Array<{ templateId: string; seed: number; playerCount: number; ms: number }> = [];
    for (const [templateIndex, templateId] of templates.entries()) {
      const samples: number[] = [];
      const layouts = new Set<string>();
      let woodSum = 0;
      for (let i = 0; i < 25; i++) {
        const seed = Math.imul(1 + i + 25 * templateIndex, 0x9e3779b1);
        const playerCount = playerCounts[(i + templateIndex) % 4]!;
        const config = { templateId, seed, width: 128, height: 128, playerCount };
        const a = timed(config);
        const b = timed(config);
        samples.push(a.ms, b.ms);
        seen.add(seed);
        for (const ms of [a.ms, b.ms]) {
          if (ms >= 150) slow.push({ templateId, seed, playerCount, ms });
        }
        const json = JSON.stringify(a.map);
        const repeat = JSON.stringify(b.map);
        expect(digest(repeat)).toBe(digest(json));
        requireMap(json === repeat, a.map, 'serialized maps differ');
        requireMap(MapDocumentSchema.safeParse(a.map).success, a.map, 'MapDocumentSchema validation failed');
        expect([a.map.templateId, a.map.seed, a.map.width, a.map.height]).toEqual([templateId, seed, 128, 128]);
        woodSum += checkScript(a.map, certify(a.map, playerCount));
        // Ignore display names, seeds and orientation jitter when checking layout diversity.
        layouts.add(digest(JSON.stringify([a.map.elevation, a.map.terrain, a.map.placements.map(p => [p.defId, p.tileX, p.tileY])])));
      }
      expect(layouts.size).toBe(25);
      woodland.set(templateId, woodSum / 25);
      console.info(`RMS ${templateId}: 25 maps, 50 builds, first=${samples[0]!.toFixed(2)} ms, ${stats(samples)}`);
      all.push(...samples);
    }
    expect(seen.size).toBe(100);
    expect(woodland.get('blackwood_pass')!).toBeGreaterThan(woodland.get('open_plains')! + 0.10);
    console.info(`RMS total: 100 independent seeds, 200 timed builds, ${stats(all)}`);
    expect(slow, 'Every measured generation must finish within 150 ms').toEqual([]);
  }, 60000);

  it.each([
    ['open_plains', 48, 48, 8], ['blackwood_pass', 256, 256, 8],
    ['golden_basin', 48, 113, 6], ['twin_rivers', 139, 48, 4],
  ] as const)('preserves resource and movement guarantees on %s at %ix%i for %i players', (templateId, width, height, playerCount) => {
    const map = generateStarterMap({ templateId, width, height, playerCount, seed: 0 });
    expect(MapDocumentSchema.safeParse(map).success).toBe(true);
    certify(map, playerCount);
  });

  it('cuts a traversable three-tile corridor through an initially impassable forest and cliff belt', () => {
    const width = 64, height = 48;
    const map: MapDocument = {
      formatVersion: 1, id: 'trapped', name: 'Trapped', templateId: 'blackwood_pass', seed: 91, width, height,
      terrain: Array(width*height).fill('grass'), elevation: Array(width*height).fill(1),
      playerStarts: [{ playerIndex: 0, tileX: 11, tileY: 24 }, { playerIndex: 1, tileX: 52, tileY: 23 }],
      placements: [], triggers: [],
    };
    const board = new RmsBoard(map, registry.mapTemplates.get('blackwood_pass')!, new SeededRng(map.seed));
    // An empty pocket contains neither a start nor a resource. Both TCs are
    // already connected, so a check of strategic destinations alone would pass.
    for (let y = 7; y <= 9; y++) for (let x = 19; x <= 21; x++) {
      if (x !== 20 || y !== 8) expect(board.place('pine_tree', x, y)).toBe(true);
    }
    expect(() => battlefield(map)).toThrow(/isolated walkable tile at 20,8/);
    for (let y = 0; y < height; y++) for (let x = 27; x <= 31; x++) {
      expect(board.place('pine_tree', x, y)).toBe(true);
    }
    // Inject the cliff after planting: the ecology-aware placement API rejects cliff edges.
    for (let y = 0; y < height; y++) map.elevation.fill(4, y*width+27, y*width+32);
    expect(board.place('gold_mine', 18, 20, true)).toBe(true);
    expect(() => battlefield(map)).toThrow(/blocked unit spawn/);
    ensureConnectivity(board);
    const result = board.finish();
    const world = battlefield(result);
    expect(world.reachable[world.index(20, 8)]).toBe(1);
    // A centreline passes this erosion only if all nine cells in its cross-section are open.
    const wide = new Uint8Array(width * height);
    for (let y = 1; y + 1 < height; y++) for (let x = 1; x + 1 < width; x++) {
      const i = world.index(x, y);
      let clear = true;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const near = world.index(x+dx, y+dy);
        clear &&= !!world.ground[near] && Math.abs(result.elevation[i]! - result.elevation[near]!) <= 1;
      }
      wide[i] = Number(clear);
    }
    const reachable = world.flood(wide, world.index(17, 24), true);
    expect(reachable[world.index(45, 24)]).toBe(1);
    expect(result.placements.some(p => p.defId === 'gold_mine' && p.tileX === 18 && p.tileY === 20)).toBe(true);
    expect(result.placements.filter(p => p.defId === 'pine_tree').length).toBeGreaterThan(0);
  });
});
