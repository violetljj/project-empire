import {
  MILLI_TILE,
  PassabilityDomain,
  type MapDocument,
  type TerrainType,
  type Vec2i,
} from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';

function terrainPassability(t: TerrainType): number {
  switch (t) {
    case 'deep_water':
      return PassabilityDomain.WATER | PassabilityDomain.AIR;
    case 'shallow_water':
      return PassabilityDomain.LAND | PassabilityDomain.SHALLOW | PassabilityDomain.WATER | PassabilityDomain.AIR;
    default:
      return PassabilityDomain.LAND | PassabilityDomain.SHALLOW | PassabilityDomain.AIR;
  }
}

/**
 * Dynamic tile navigation grid.
 * Designed with clean chunk/tile hooks so Codex TASK-001 can seamlessly upgrade
 * findPath() to HPA* + FlowField + ORCA without changing engine callers.
 */
export class NavGrid {
  readonly width: number;
  readonly height: number;
  private readonly terrainMask: Uint8Array;
  private readonly obstacleCount: Uint16Array;

  constructor(map: MapDocument) {
    this.width = map.width;
    this.height = map.height;
    const total = this.width * this.height;
    this.terrainMask = new Uint8Array(total);
    this.obstacleCount = new Uint16Array(total);

    for (let i = 0; i < total; i++) {
      this.terrainMask[i] = terrainPassability(map.terrain[i] ?? 'grass');
    }
  }

  inBounds(tx: number, ty: number): boolean {
    return tx >= 0 && ty >= 0 && tx < this.width && ty < this.height;
  }

  index(tx: number, ty: number): number {
    return ty * this.width + tx;
  }

  stampObstacle(tileX: number, tileY: number, tilesX: number, tilesY: number, delta: 1 | -1): void {
    for (let dy = 0; dy < tilesY; dy++) {
      for (let dx = 0; dx < tilesX; dx++) {
        const tx = tileX + dx;
        const ty = tileY + dy;
        if (!this.inBounds(tx, ty)) continue;
        const idx = this.index(tx, ty);
        const cur = this.obstacleCount[idx] ?? 0;
        const next = cur + delta;
        this.obstacleCount[idx] = next < 0 ? 0 : next;
      }
    }
  }

  isWalkable(tx: number, ty: number, domainMask: number): boolean {
    if (!this.inBounds(tx, ty)) return false;
    const idx = this.index(tx, ty);
    if ((this.obstacleCount[idx] ?? 0) > 0) return false;
    return ((this.terrainMask[idx] ?? 0) & domainMask) !== 0;
  }

  canPlaceBuilding(tileX: number, tileY: number, tilesX: number, tilesY: number): boolean {
    for (let dy = 0; dy < tilesY; dy++) {
      for (let dx = 0; dx < tilesX; dx++) {
        if (!this.isWalkable(tileX + dx, tileY + dy, PassabilityDomain.LAND)) {
          return false;
        }
      }
    }
    return true;
  }

  findNearestWalkableTile(tx: number, ty: number, domainMask: number, maxRadius = 8): Vec2i | null {
    if (this.isWalkable(tx, ty, domainMask)) return { x: tx, y: ty };
    for (let r = 1; r <= maxRadius; r++) {
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          if (Math.abs(dx) !== r && Math.abs(dy) !== r) continue;
          const nx = tx + dx;
          const ny = ty + dy;
          if (this.isWalkable(nx, ny, domainMask)) return { x: nx, y: ny };
        }
      }
    }
    return null;
  }

  /**
   * Deterministic bounded 8-directional integer A* (M0 baseline; upgraded by TASK-001 to HPA* + FlowFields).
   */
  findPath(startMilli: Vec2i, goalMilli: Vec2i, domainMask: number, maxExpansions = 1600): Vec2i[] {
    const sx = Math.max(0, Math.min(this.width - 1, milliToTile(startMilli.x)));
    const sy = Math.max(0, Math.min(this.height - 1, milliToTile(startMilli.y)));
    let gx = Math.max(0, Math.min(this.width - 1, milliToTile(goalMilli.x)));
    let gy = Math.max(0, Math.min(this.height - 1, milliToTile(goalMilli.y)));

    if (!this.isWalkable(gx, gy, domainMask)) {
      const alt = this.findNearestWalkableTile(gx, gy, domainMask, 6);
      if (!alt) return [];
      gx = alt.x;
      gy = alt.y;
    }

    if (sx === gx && sy === gy) {
      return [{ x: goalMilli.x, y: goalMilli.y }];
    }

    const total = this.width * this.height;
    const startIdx = this.index(sx, sy);
    const goalIdx = this.index(gx, gy);

    const gScore = new Int32Array(total);
    gScore.fill(0x3fffffff);
    const cameFrom = new Int32Array(total);
    cameFrom.fill(-1);
    const closed = new Uint8Array(total);

    // Simple deterministic binary min-heap on (fScore, idx)
    const heapIdx: number[] = [];
    const heapF: number[] = [];

    const push = (idx: number, f: number) => {
      heapIdx.push(idx);
      heapF.push(f);
      let i = heapIdx.length - 1;
      while (i > 0) {
        const p = (i - 1) >> 1;
        const pf = heapF[p]!;
        const pi = heapIdx[p]!;
        if (f < pf || (f === pf && idx < pi)) {
          heapIdx[i] = pi;
          heapF[i] = pf;
          heapIdx[p] = idx;
          heapF[p] = f;
          i = p;
        } else {
          break;
        }
      }
    };

    const pop = (): number => {
      const top = heapIdx[0]!;
      const lastIdx = heapIdx.pop()!;
      const lastF = heapF.pop()!;
      if (heapIdx.length > 0) {
        heapIdx[0] = lastIdx;
        heapF[0] = lastF;
        let i = 0;
        const n = heapIdx.length;
        while (true) {
          const l = (i << 1) + 1;
          const r = l + 1;
          let best = i;
          if (
            l < n &&
            (heapF[l]! < heapF[best]! ||
              (heapF[l]! === heapF[best]! && heapIdx[l]! < heapIdx[best]!))
          ) {
            best = l;
          }
          if (
            r < n &&
            (heapF[r]! < heapF[best]! ||
              (heapF[r]! === heapF[best]! && heapIdx[r]! < heapIdx[best]!))
          ) {
            best = r;
          }
          if (best === i) break;
          const ti = heapIdx[i]!;
          const tf = heapF[i]!;
          heapIdx[i] = heapIdx[best]!;
          heapF[i] = heapF[best]!;
          heapIdx[best] = ti;
          heapF[best] = tf;
          i = best;
        }
      }
      return top;
    };

    const heuristic = (ax: number, ay: number, bx: number, by: number): number => {
      const dx = Math.abs(bx - ax);
      const dy = Math.abs(by - ay);
      return 10 * (dx + dy) - 6 * Math.min(dx, dy);
    };

    gScore[startIdx] = 0;
    push(startIdx, heuristic(sx, sy, gx, gy));

    const dirs: ReadonlyArray<readonly [number, number, number]> = [
      [1, 0, 10],
      [-1, 0, 10],
      [0, 1, 10],
      [0, -1, 10],
      [1, 1, 14],
      [-1, 1, 14],
      [1, -1, 14],
      [-1, -1, 14],
    ];

    let bestNode = startIdx;
    let bestH = heuristic(sx, sy, gx, gy);
    let expansions = 0;

    while (heapIdx.length > 0 && expansions < maxExpansions) {
      const cur = pop();
      if (closed[cur] === 1) continue;
      closed[cur] = 1;
      expansions++;

      if (cur === goalIdx) {
        bestNode = cur;
        break;
      }

      const cx = cur % this.width;
      const cy = Math.floor(cur / this.width);
      const curG = gScore[cur]!;

      for (const [dx, dy, stepCost] of dirs) {
        const nx = cx + dx;
        const ny = cy + dy;
        if (!this.isWalkable(nx, ny, domainMask)) continue;
        // Prevent corner cutting across diagonal blocked tiles
        if (dx !== 0 && dy !== 0) {
          if (
            !this.isWalkable(cx + dx, cy, domainMask) ||
            !this.isWalkable(cx, cy + dy, domainMask)
          ) {
            continue;
          }
        }
        const nIdx = this.index(nx, ny);
        if (closed[nIdx] === 1) continue;
        const nextG = curG + stepCost;
        if (nextG < gScore[nIdx]!) {
          gScore[nIdx] = nextG;
          cameFrom[nIdx] = cur;
          const h = heuristic(nx, ny, gx, gy);
          if (h < bestH) {
            bestH = h;
            bestNode = nIdx;
          }
          push(nIdx, nextG + h);
        }
      }
    }

    const tiles: Vec2i[] = [];
    let node = bestNode;
    while (node !== -1 && node !== startIdx) {
      tiles.push({
        x: tileToMilliCenter(node % this.width),
        y: tileToMilliCenter(Math.floor(node / this.width)),
      });
      node = cameFrom[node]!;
    }
    tiles.reverse();

    // Preserve sub-tile precision on final waypoint if destination tile was reached
    if (bestNode === goalIdx && tiles.length > 0) {
      const clampedX = Math.max(200, Math.min(this.width * MILLI_TILE - 200, goalMilli.x));
      const clampedY = Math.max(200, Math.min(this.height * MILLI_TILE - 200, goalMilli.y));
      tiles[tiles.length - 1] = { x: clampedX, y: clampedY };
    }
    return tiles;
  }
}
