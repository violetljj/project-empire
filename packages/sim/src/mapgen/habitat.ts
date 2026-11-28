import { SeededRng } from '@empire/math';
import type { RmsBoard } from './board.js';

const trees = new Set(['oak_tree', 'pine_tree', 'palm_tree', 'bamboo_grove', 'sakura_tree']);
const grazers = new Set(['sheep', 'deer', 'wild_boar']);
const ores = new Set(['gold_mine', 'stone_mine', 'rich_gold_mine', 'rich_stone_mine']);
const fertile = (ground: string) => ground === 'grass' || ground === 'meadow';
export const hasHabitat = (id: string) => trees.has(id) || grazers.has(id) || ores.has(id) ||
  id === 'berry_bush' || id === 'desert_lion' || id === 'brown_bear' || id === 'gray_wolf';

/** Relief at the four incident edges, without wrapping at rectangular map boundaries. */
function relief(board: RmsBoard, t: number): number {
  const { width: w, elevation: z } = board.map;
  const h = z[t]!, x = t % w;
  return Math.max(x ? Math.abs(z[t-1]! - h) : 0, x+1 < w ? Math.abs(z[t+1]! - h) : 0,
    t >= w ? Math.abs(z[t-w]! - h) : 0, t+w < z.length ? Math.abs(z[t+w]! - h) : 0);
}

/** Negative means the unmodified ground is unsuitable. Scores rank candidates
 * within the solver's existing economic distance bands. Dirt is also the road material. */
export function habitatScore(board: RmsBoard, id: string, t: number): number {
  const { terrain, elevation, width } = board.map;
  if (t < 0 || t >= terrain.length) return -1;
  const ground = terrain[t];
  if (!ground || ground === 'dirt' || ground === 'shallow_water' || ground === 'deep_water') return -1;
  const green = fertile(ground);
  if (id === 'berry_bush') return green && relief(board, t) === 0 ? 4 : -1;
  if (ores.has(id)) {
    if (ground === 'rock') return 6;
    const x = t % width;
    const seam = x > 0 && terrain[t-1] === 'rock' || x+1 < width && terrain[t+1] === 'rock' ||
      t >= width && terrain[t-width] === 'rock' || t+width < terrain.length && terrain[t+width] === 'rock';
    return seam ? 5 : elevation[t]! > 1 || relief(board, t) === 1 ? 3 : 1;
  }
  if (trees.has(id)) {
    if (relief(board, t) > 1) return -1;
    if (id === 'pine_tree') return ground === 'snow' || green && elevation[t]! > 1 ? 4 : green ? 2 : -1;
    if (id === 'palm_tree') {
      const biome = board.template.biome;
      if (biome !== 'archipelago' && biome !== 'desert' && biome !== 'desert_oasis') return -1;
      return ground === 'sand' || green ? 3 : -1;
    }
    return green ? 3 : -1;
  }
  if (grazers.has(id) || id === 'brown_bear' || id === 'gray_wolf') {
    return green ? 4 : ground === 'snow' && id !== 'sheep' ? 2 : -1;
  }
  if (id === 'desert_lion') return ground === 'sand' ? 4 : green ? 2 : -1;
  return 0;
}

/** Guaranteed village patches may establish pasture or a woodlot on dry soil.
 * They never reclaim water, grade a cliff, or interrupt a surveyed road. */
export function canSettle(board: RmsBoard, id: string, t: number): boolean {
  if (t < 0 || t >= board.map.terrain.length) return false;
  const ground = board.map.terrain[t];
  if (!ground || ground === 'dirt' || ground === 'deep_water' || ground === 'shallow_water') return false;
  if (id === 'berry_bush') return relief(board, t) === 0;
  if (trees.has(id)) return relief(board, t) <= 1;
  return true;
}

/** Establish the actual substrate only after a successful placement. */
export function bedResource(board: RmsBoard, id: string, t: number): void {
  const ground = board.map.terrain[t]!;
  if (ores.has(id)) board.map.terrain[t] = 'rock';
  else if (id === 'berry_bush' || (trees.has(id) || grazers.has(id)) && habitatScore(board, id, t) < 0) {
    if (!fertile(ground)) board.map.terrain[t] = 'meadow';
  }
}

/** Feather the exposed shoulders once all road, resource, and harvest reservations
 * are final. Changing only dry surface materials preserves height and passability. */
export function blendResourceBeds(board: RmsBoard): void {
  const { placements, terrain, width, height, elevation } = board.map;
  const grain = new SeededRng(board.map.seed).fork(8);
  for (const p of placements) {
    const ore = ores.has(p.defId);
    if (!ore && p.defId !== 'berry_bush') continue;
    const center = p.tileY * width + p.tileX;
    for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
      const distance = dx*dx + dy*dy;
      if (!distance || distance > (ore ? 4 : 2)) continue;
      const x = p.tileX + dx, y = p.tileY + dy, t = y * width + x;
      if (x < 0 || x >= width || y < 0 || y >= height || board.occupied[t] ||
          board.blocked[t] || elevation[t] !== elevation[center]) continue;
      if (grain.nextInt(0, 15) >= (distance === 1 ? 10 : 4)) continue;
      const ground = terrain[t]!;
      if (ore && (fertile(ground) || ground === 'sand' || ground === 'snow')) terrain[t] = 'rock';
      if (!ore && ground !== 'dirt' && ground !== 'deep_water' && ground !== 'shallow_water' && ground !== 'rock') terrain[t] = 'meadow';
    }
  }
}
