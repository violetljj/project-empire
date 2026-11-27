import type { SeededRng } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';

interface Site { x: number; y: number; homeSq: number; controlGap: number; separation: number; tie: number }

// Work on the bare landscape before mining claims and forest fill. Keep an
// approach from a real villager spawn to each selected relic. Otherwise later
// protected veins can form an uncuttable enclosure around a neutral site.
function approachTree(board: RmsBoard): Int32Array {
  const { width, height, terrain, elevation, playerStarts } = board.map;
  const n = width * height;
  const parent = new Int32Array(n).fill(-1);
  const costs = new Int32Array(n).fill(0x3fffffff);
  const buckets = Array.from({ length: 6 }, (): number[] => []);
  for (const s of playerStarts) {
    const root = (s.tileY + 3) * width + s.tileX;
    parent[root] = root;
    costs[root] = 0;
    buckets[0]!.push(root);
  }
  let pending = playerStarts.length;
  let tile = 0;
  let cost = 0;
  const offer = (i: number) => {
    if (board.blocked[i] || terrain[i] === 'deep_water' ||
        Math.abs(elevation[i]! - elevation[tile]!) > 1) return;
    const next = cost + (board.woodland[i] ? 5 : 1);
    if (next >= costs[i]!) return;
    costs[i] = next;
    parent[i] = tile;
    buckets[next % 6]!.push(i);
    pending++;
  };
  for (; pending; cost++) {
    const bucket = buckets[cost % 6]!;
    while (bucket.length) {
      tile = bucket.pop()!;
      pending--;
      if (costs[tile] !== cost) continue;
      const x = tile % width;
      if (x > 0) offer(tile - 1);
      if (x + 1 < width) offer(tile + 1);
      if (tile >= width) offer(tile - width);
      if (tile + width < n) offer(tile + width);
    }
  }
  return parent;
}

/** Farthest-point placement on neutral ground. Prefer contested sites over a single player's back yard. */
export function placeRelics(board: RmsBoard, rng: SeededRng): void {
  const { width, height, playerStarts, terrain } = board.map;
  const count = playerStarts.length + 3;
  const parent = approachTree(board);
  const chosen: number[] = [];
  const shortSide = Math.min(width, height);
  const homeClearance = Math.max(9, Math.min(20, Math.floor(shortSide / 6)));
  const margin = Math.max(3, Math.floor(shortSide / 16));
  // Sample a comparable number of clearings at every epic scale; the approach tree still
  // certifies the exact route to every candidate, including mountain passes and fords.
  const step = shortSide >= 96 ? Math.max(3, Math.floor(shortSide / 32)) : 1;
  const sites: Site[] = [];
  for (let y = margin + rng.nextInt(0, step - 1); y < height - margin; y += step) {
    for (let x = margin + rng.nextInt(0, step - 1); x < width - margin; x += step) {
      const index = y * width + x;
      if (parent[index] === -1 || board.occupied[index] || board.reserved[index] || terrain[index] === 'deep_water' || terrain[index] === 'shallow_water') continue;
      let first = Number.MAX_SAFE_INTEGER;
      let second = first;
      for (const slot of playerStarts) {
        const d = (x - slot.tileX) ** 2 + (y - slot.tileY) ** 2;
        if (d < first) { second = first; first = d; }
        else second = Math.min(second, d);
      }
      if (first < homeClearance ** 2) continue;
      sites.push({ x, y, homeSq: first, controlGap: second - first, separation: width * width + height * height, tie: rng.nextUint32() });
    }
  }
  for (let n = 0; n < count; n++) {
    let best: Site | undefined;
    let bestScore = -Infinity;
    for (const site of sites) {
      if (site.separation === 0) continue;
      const centerSq = (2 * site.x - width + 1) ** 2 + (2 * site.y - height + 1) ** 2;
      const score = n === 0 ? -centerSq - Math.trunc(site.controlGap / 4)
        : 4 * site.separation + Math.min(site.homeSq, 4 * homeClearance ** 2) - Math.trunc(site.controlGap / 4);
      if (score > bestScore || (score === bestScore && site.tie < best!.tie)) { best = site; bestScore = score; }
    }
    if (!best) throw new RmsLayoutError('No neutral relic site for ' + board.map.id);
    if (!board.place('relic', best.x, best.y, true)) throw new Error('Relic candidate lost its reservation');
    chosen.push(best.y * width + best.x);
    for (const site of sites) site.separation = Math.min(site.separation, (site.x - best.x) ** 2 + (site.y - best.y) ** 2);
  }
  for (let tile of chosen) {
    while (parent[tile] !== tile) {
      board.reserved[tile] = 1;
      tile = parent[tile]!;
    }
  }
}
