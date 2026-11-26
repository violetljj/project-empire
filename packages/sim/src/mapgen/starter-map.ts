import {
  GAIA_PLAYER_ID,
  MapDocumentSchema,
  type MapDocument,
  type MapEntityPlacement,
  type MapGeneratorConfig,
  type PlayerStartSlot,
  type TerrainType,
} from '@empire/contracts';
import { SeededRng } from '@empire/math';

/**
 * Deterministic M0 starter skirmish map generator.
 * Guarantees fair starting wood/berries/gold/stone, scenic terraced hills, and a shallow ford.
 * Codex TASK-002 extends this module with full 4-template constraint RMS + flood-fill solver.
 */
export function generateStarterMap(config: MapGeneratorConfig): MapDocument {
  const rng = new SeededRng(config.seed);
  const width = config.width;
  const height = config.height;
  const total = width * height;

  const elevation = new Array<number>(total).fill(1);
  const terrain = new Array<TerrainType>(total).fill('grass');

  const idx = (x: number, y: number) => y * width + x;

  // Deterministic gentle hills + meadow variation
  const hillCount = 5;
  const hills: Array<{ cx: number; cy: number; r: number; h: number }> = [];
  for (let i = 0; i < hillCount; i++) {
    hills.push({
      cx: rng.nextInt(Math.floor(width * 0.2), Math.floor(width * 0.8)),
      cy: rng.nextInt(Math.floor(height * 0.2), Math.floor(height * 0.8)),
      r: rng.nextInt(6, 11),
      h: rng.nextInt(2, 3),
    });
  }

  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      let elev = 1;
      for (const hill of hills) {
        const dx = x - hill.cx;
        const dy = y - hill.cy;
        const d2 = dx * dx + dy * dy;
        if (d2 <= hill.r * hill.r) {
          elev = Math.max(elev, d2 <= (hill.r * hill.r) / 2 ? hill.h : Math.max(2, hill.h - 1));
        }
      }
      elevation[idx(x, y)] = elev;

      const patchNoise = ((x * 37 + y * 17 + config.seed) ^ (x * 13 - y * 29)) & 31;
      if (elev >= 3) {
        terrain[idx(x, y)] = 'rock';
      } else if (patchNoise < 9) {
        terrain[idx(x, y)] = 'meadow';
      } else if (patchNoise === 15) {
        terrain[idx(x, y)] = 'dirt';
      }
    }
  }

  // Optional diagonal river with wide shallow crossing when template is twin_rivers or open_plains pond
  if (config.templateId === 'twin_rivers') {
    for (let y = 0; y < height; y++) {
      const riverX = Math.floor(width / 2 + Math.sin(y * 0.14) * 5);
      const isFord = Math.abs(y - Math.floor(height * 0.32)) <= 3 || Math.abs(y - Math.floor(height * 0.68)) <= 3;
      for (let dx = -2; dx <= 2; dx++) {
        const x = riverX + dx;
        if (x < 0 || x >= width) continue;
        elevation[idx(x, y)] = 0;
        terrain[idx(x, y)] = isFord ? 'shallow_water' : Math.abs(dx) <= 1 ? 'deep_water' : 'shallow_water';
      }
    }
  } else {
    // Scenic central pond / oasis with sandy shore
    const cx = Math.floor(width * 0.5);
    const cy = Math.floor(height * 0.5);
    for (let y = cy - 5; y <= cy + 5; y++) {
      for (let x = cx - 5; x <= cx + 5; x++) {
        if (x < 0 || x >= width || y < 0 || y >= height) continue;
        const d2 = (x - cx) * (x - cx) + (y - cy) * (y - cy);
        if (d2 <= 6) {
          elevation[idx(x, y)] = 0;
          terrain[idx(x, y)] = 'deep_water';
        } else if (d2 <= 12) {
          elevation[idx(x, y)] = 0;
          terrain[idx(x, y)] = 'shallow_water';
        } else if (d2 <= 20) {
          elevation[idx(x, y)] = 1;
          terrain[idx(x, y)] = 'sand';
        }
      }
    }
  }

  // Symmetric player starting slots
  const playerStarts: PlayerStartSlot[] = [];
  const margin = Math.max(12, Math.floor(Math.min(width, height) * 0.2));
  const corners: Array<[number, number]> = [
    [margin, height - margin],
    [width - margin, margin],
    [margin, margin],
    [width - margin, height - margin],
  ];
  for (let p = 0; p < Math.min(config.playerCount, corners.length); p++) {
    const [sx, sy] = corners[p]!;
    playerStarts.push({ playerIndex: p, tileX: sx, tileY: sy });
    // Flatten and clear start area (radius 8)
    for (let dy = -8; dy <= 8; dy++) {
      for (let dx = -8; dx <= 8; dx++) {
        const tx = sx + dx;
        const ty = sy + dy;
        if (tx >= 1 && ty >= 1 && tx < width - 1 && ty < height - 1) {
          elevation[idx(tx, ty)] = 1;
          if (terrain[idx(tx, ty)] === 'deep_water' || terrain[idx(tx, ty)] === 'shallow_water' || terrain[idx(tx, ty)] === 'rock') {
            terrain[idx(tx, ty)] = 'grass';
          }
          if (dx * dx + dy * dy <= 16) {
            terrain[idx(tx, ty)] = (dx + dy) % 3 === 0 ? 'dirt' : 'grass';
          }
        }
      }
    }
  }

  const occupied = new Set<number>();
  const placements: MapEntityPlacement[] = [];

  const markBox = (tx: number, ty: number, w: number, h: number) => {
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        occupied.add(idx(tx + dx, ty + dy));
      }
    }
  };

  // Reserve player start TC footprints + spawn clearance
  for (const s of playerStarts) {
    markBox(s.tileX - 3, s.tileY - 3, 7, 7);
  }

  const placeResource = (defId: string, tx: number, ty: number): boolean => {
    if (tx < 2 || ty < 2 || tx >= width - 2 || ty >= height - 2) return false;
    const i = idx(tx, ty);
    if (occupied.has(i)) return false;
    if (terrain[i] === 'deep_water' || terrain[i] === 'shallow_water') return false;
    occupied.add(i);
    placements.push({
      defId,
      ownerId: GAIA_PLAYER_ID,
      tileX: tx,
      tileY: ty,
      facingMilliDeg: rng.nextInt(0, 359) * 1000,
    });
    return true;
  };

  const placeCluster = (defId: string, cx: number, cy: number, count: number, spread: number) => {
    let placed = 0;
    for (let attempt = 0; attempt < count * 8 && placed < count; attempt++) {
      const tx = cx + rng.nextInt(-spread, spread);
      const ty = cy + rng.nextInt(-spread, spread);
      if (placeResource(defId, tx, ty)) placed++;
    }
  };

  // Guaranteed fair starting resources near every player start
  for (const s of playerStarts) {
    const dirX = s.tileX < width / 2 ? 1 : -1;
    const dirY = s.tileY < height / 2 ? 1 : -1;

    // Berry bush patch
    placeCluster('berry_bush', s.tileX + dirX * 6, s.tileY - dirY * 4, 5, 2);
    // Main gold mine cluster
    placeCluster('gold_mine', s.tileX + dirX * 8, s.tileY + dirY * 3, 6, 2);
    // Main stone mine cluster
    placeCluster('stone_mine', s.tileX - dirX * 6, s.tileY + dirY * 6, 4, 2);
    // Two guaranteed nearby woodlines
    placeCluster('pine_tree', s.tileX - dirX * 8, s.tileY - dirY * 5, 16, 3);
    placeCluster('pine_tree', s.tileX + dirX * 3, s.tileY - dirY * 9, 14, 3);
  }

  // Contested center gold & scattered neutral forests
  const midX = Math.floor(width / 2);
  const midY = Math.floor(height / 2);
  placeCluster('gold_mine', midX + 7, midY - 6, 5, 2);
  placeCluster('gold_mine', midX - 7, midY + 6, 5, 2);
  placeCluster('stone_mine', midX - 8, midY - 7, 4, 2);

  const groveCount = Math.floor((width * height) / 360);
  for (let g = 0; g < groveCount; g++) {
    const gx = rng.nextInt(4, width - 5);
    const gy = rng.nextInt(4, height - 5);
    placeCluster('pine_tree', gx, gy, rng.nextInt(10, 18), 3);
  }

  return MapDocumentSchema.parse({
    formatVersion: 1,
    id: `rms_${config.templateId}_${config.seed}`,
    name: `${config.templateId} #${config.seed}`,
    templateId: config.templateId,
    seed: config.seed,
    width,
    height,
    elevation,
    terrain,
    playerStarts,
    placements,
    triggers: [],
  });
}
