import { BASE_CONTENT_PACK } from '@empire/data';
import { cosDegMilli, sinDegMilli } from '@empire/math';
import { RmsLayoutError, type RmsBoard } from './board.js';
import { isCompactBlackForest } from './extreme-land.js';
import { placeCulturalSites } from './cultural-maps.js';
import { canSettle, hasHabitat } from './habitat.js';

const objectives = BASE_CONTENT_PACK.entities.filter(def =>
  def.isTradeWaystation || (def.gatherRateMultiplierPct ?? 100) > 100);

/** Preserve a walkable apron all around each overland trade stop and mineral deposit. */
function clear(board: RmsBoard, x: number, y: number, w: number, h: number): boolean {
  const { width, height, terrain } = board.map;
  if (x < 1 || y < 1 || x + w >= width || y + h >= height) return false;
  for (let dy = -1; dy <= h; dy++) for (let dx = -1; dx <= w; dx++) {
    const i = (y + dy) * width + x + dx;
    if (board.occupied[i] || board.blocked[i] || terrain[i] === 'deep_water' || terrain[i] === 'shallow_water') return false;
    if (dx >= 0 && dx < w && dy >= 0 && dy < h && board.reserved[i]) return false;
  }
  return true;
}

/** Search out from a design anchor. The reflected footprint must fit the same terrain rules. */
function landmark(board: RmsBoard, id: string, w: number, h: number, anchorX: number, anchorY: number, pair: boolean,
  qualifies?: (x: number, y: number) => boolean): void {
  const { width, height, playerStarts } = board.map;
  const clearance = Math.max(7, Math.min(23, Math.floor(Math.min(width, height) / 9)));
  const awayFromHome = (x: number, y: number) => playerStarts.every(s =>
    (x + (w >> 1) - s.tileX) ** 2 + (y + (h >> 1) - s.tileY) ** 2 >= clearance ** 2);
  function stamp(x: number, y: number): void {
    board.place(id, x, y, true);
    for (let row = y - 1; row <= y + h; row++) {
      board.reserved.fill(1, row * width + x - 1, row * width + x + w + 1);
    }
  }
  const fits = (x: number, y: number) => clear(board, x, y, w, h) && awayFromHome(x, y) &&
    (!hasHabitat(id) || canSettle(board, id, y * width + x)) && (!qualifies || qualifies(x, y));
  for (let ring = 0; ring < width + height; ring++) {
    for (let dx = -ring; dx <= ring; dx++) {
      const x = anchorX + dx, dy = ring - Math.abs(dx);
      for (const y of dy === 0 ? [anchorY] : [anchorY - dy, anchorY + dy]) {
        if (!fits(x, y)) continue;
        const mx = width - w - x, my = height - h - y;
        if (pair && (Math.abs(x - mx) < w + 2 && Math.abs(y - my) < h + 2 ||
            !fits(mx, my))) continue;
        stamp(x, y);
        if (pair) stamp(mx, my);
        return;
      }
    }
  }
  throw new RmsLayoutError('No neutral ground for ' + id + ' on ' + board.map.id);
}

export function placeStrategicSites(board: RmsBoard): void {
  const { width, height, playerStarts, templateId } = board.map;
  const span = Math.min(width, height), seats = playerStarts.length;
  const cx = Math.floor(width / 2), cy = Math.floor(height / 2);
  const desert = templateId === 'silk_road_oasis', crown = templateId === 'imperial_crown', river = templateId === 'twin_rivers';
  // The oasis keeps the traditional west/east caravan termini. Other trade routes run diagonally.
  const edgeX = Math.max(2, Math.floor(width / 16)), edgeY = Math.max(2, Math.floor(height / 16));
  landmark(board, 'neutral_market', 2, 2, edgeX, desert ? cy - 2 : edgeY, true);
  if (isCompactBlackForest(board)) {
    landmark(board, 'sacred_site', 1, 1, cx, cy, false);
    return;
  }
  if (seats >= 5 || span >= 144) {
    landmark(board, 'neutral_market', 2, 2, desert ? cx - 1 : width - edgeX - 2, edgeY, true);
  }
  if (placeCulturalSites(board, (...args) => landmark(board, ...args))) return;

  // One pair in the central arena; larger battles also have a second set in the outer valleys.
  const rings = seats >= 6 || span >= 128 ? 2 : 1;
  for (let ring = 0; ring < rings; ring++) {
    for (const [index, def] of objectives.entries()) {
      const radius = ring ? Math.floor(span * 5 / 16) : Math.floor(span / (crown ? 15 : 6));
      const bearing = Math.floor(180 * index / objectives.length) + ring * 45;
      let dx = Math.trunc(radius * cosDegMilli(bearing) / 1000);
      let dy = Math.trunc(radius * sinDegMilli(bearing) / 1000);
      if (river && !ring) {
        // Mirror the island's gold, stone and toll stations along its long axis.
        const along = Math.max(4, Math.floor(span * (index + 1) / 18));
        if (height >= width) { dx = index - 1; dy = along; }
        else { dx = along; dy = index - 1; }
      }
      landmark(board, def.id, def.footprint.tilesX ?? 1, def.footprint.tilesY ?? 1, cx + dx, cy - dy, true);
    }
  }
  // The holy site occupies the island/summit even in a small duel. Crowded small maps keep three objectives.
  if (seats >= 5 || river || crown) landmark(board, 'sacred_site', 1, 1, cx, cy, false);
  landmark(board, 'sacred_site', 1, 1, cx - Math.floor(width / 6), cy - Math.floor(height / 8), true);
  if (seats >= 5 && span >= 96) {
    landmark(board, 'sacred_site', 1, 1, cx + Math.floor(width / 5), cy - Math.floor(height / 5), true);
  }
}
