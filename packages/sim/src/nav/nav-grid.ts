import { MILLI_TILE, PassabilityDomain, type MapDocument, type TerrainType, type Vec2i } from '@empire/contracts';
import { clampInt, milliToTile, tileToMilliCenter } from '@empire/math';
import { HpaPathfinder, CHUNK_SIZE } from './hpa-pathfinder.js';

function terrainPassability(terrain: TerrainType): number {
  if (terrain === 'deep_water') return PassabilityDomain.WATER;
  if (terrain === 'shallow_water') return PassabilityDomain.SHALLOW;
  return PassabilityDomain.LAND;
}

export class NavGrid {
  readonly width: number;
  readonly height: number;
  readonly pathfinder: HpaPathfinder;
  revision = 0;

  private readonly terrainMask: Uint8Array;
  private readonly elevation: readonly number[];
  private readonly obstacleCount: Uint32Array;
  private readonly gateTotal: Uint32Array;
  private readonly gateCount = new Map<number, Map<number, number>>();
  private readonly chunkColumns: number;
  private readonly versions: number[];
  private readonly chunkTerrain: Uint8Array;
  private readonly chunkBlocked: Uint16Array;

  constructor(map: MapDocument) {
    this.width = map.width;
    this.height = map.height;
    this.elevation = map.elevation;
    const total = this.width * this.height;
    this.terrainMask = new Uint8Array(total);
    this.obstacleCount = new Uint32Array(total);
    this.gateTotal = new Uint32Array(total);
    this.chunkColumns = Math.ceil(this.width / CHUNK_SIZE);
    this.versions = new Array<number>(this.chunkColumns * Math.ceil(this.height / CHUNK_SIZE)).fill(0);
    this.chunkTerrain = new Uint8Array(this.versions.length);
    this.chunkBlocked = new Uint16Array(this.versions.length);
    for (let i = 0; i < total; i++) {
      this.terrainMask[i] = terrainPassability(map.terrain[i] ?? 'grass');
      const chunk = (Math.floor(i / this.width) >> 4) * this.chunkColumns + ((i % this.width) >> 4);
      this.chunkTerrain[chunk] = this.chunkTerrain[chunk]! | this.terrainMask[i]!;
    }
    this.pathfinder = new HpaPathfinder(this);
  }

  inBounds(tx: number, ty: number): boolean {
    return tx >= 0 && ty >= 0 && tx < this.width && ty < this.height;
  }

  index(tx: number, ty: number): number {
    return ty * this.width + tx;
  }

  chunkVersion(cx: number, cy: number): number {
    return this.versions[cy * this.chunkColumns + cx] ?? 0;
  }

  /** Sufficient test for an open chunk. Gates still use the team-aware tile checks. */
  openChunk(cx: number, cy: number, mask: number): boolean {
    const id = cy * this.chunkColumns + cx;
    return (mask & PassabilityDomain.AIR) !== 0
      || (this.chunkBlocked[id] === 0 && (this.chunkTerrain[id]! & ~mask) === 0);
  }

  /** Border portals depend on both incident chunks, interior distances only on their own chunk. */
  private dirtyTile(tx: number, ty: number, version: number): void {
    const cx = tx >> 4;
    const cy = ty >> 4;
    const chunk = cy * this.chunkColumns + cx;
    this.versions[chunk] = version;
    if (tx % CHUNK_SIZE === 0 && tx > 0) this.versions[chunk - 1] = version;
    if (tx % CHUNK_SIZE === CHUNK_SIZE - 1 && tx + 1 < this.width) this.versions[chunk + 1] = version;
    if (ty % CHUNK_SIZE === 0 && ty > 0) this.versions[chunk - this.chunkColumns] = version;
    if (ty % CHUNK_SIZE === CHUNK_SIZE - 1 && ty + 1 < this.height) this.versions[chunk + this.chunkColumns] = version;
  }

  stampObstacle(tileX: number, tileY: number, tilesX: number, tilesY: number, delta: 1 | -1, gateTeam?: number): void {
    const version = this.revision + 1;
    for (let y = Math.max(0, tileY); y < Math.min(this.height, tileY + tilesY); y++) {
      for (let x = Math.max(0, tileX); x < Math.min(this.width, tileX + tilesX); x++) {
        const tile = this.index(x, y);
        const total = this.obstacleCount[tile]!;
        if (gateTeam !== undefined) {
          const owners = this.gateCount.get(tile) ?? new Map<number, number>();
          const next = (owners.get(gateTeam) ?? 0) + delta;
          if (next < 0) continue;
          if (next === 0) owners.delete(gateTeam);
          else owners.set(gateTeam, next);
          this.gateTotal[tile] = this.gateTotal[tile]! + delta;
          if (owners.size === 0) this.gateCount.delete(tile);
          else this.gateCount.set(tile, owners);
        } else if (total === this.gateTotal[tile] && delta < 0) {
          continue;
        }
        this.obstacleCount[tile] = total + delta;
        if (total === 0 || total + delta === 0) {
          const chunk = (y >> 4) * this.chunkColumns + (x >> 4);
          this.chunkBlocked[chunk] = this.chunkBlocked[chunk]! + delta;
        }
        this.dirtyTile(x, y, version);
        this.revision = version;
      }
    }
  }

  isWalkable(tx: number, ty: number, domainMask: number, team?: number, excludedTiles?: ReadonlySet<number>): boolean {
    if (!this.inBounds(tx, ty)) return false;
    if ((domainMask & PassabilityDomain.AIR) !== 0) return true;
    const tile = this.index(tx, ty);
    if (excludedTiles?.has(tile)) return false;
    if ((this.terrainMask[tile]! & domainMask) === 0) return false;
    const blocked = this.obstacleCount[tile]!;
    return blocked === 0 || (team !== undefined && this.gateCount.get(tile)?.get(team) === blocked);
  }

  canPlaceBuilding(tileX: number, tileY: number, tilesX: number, tilesY: number): boolean {
    let lowest = Infinity, highest = -Infinity;
    for (let dy = 0; dy < tilesY; dy++) {
      for (let dx = 0; dx < tilesX; dx++) {
        const x = tileX + dx, y = tileY + dy;
        if (!this.isWalkable(x, y, PassabilityDomain.LAND)) return false;
        const height = this.elevation[this.index(x, y)]!;
        lowest = Math.min(lowest, height);
        highest = Math.max(highest, height);
        if (highest - lowest > 1) return false;
      }
    }
    return true;
  }

  findNearestWalkableTile(tx: number, ty: number, domainMask: number, maxRadius = 8, team?: number): Vec2i | null {
    if (this.isWalkable(tx, ty, domainMask, team)) return { x: tx, y: ty };
    let best: Vec2i | null = null;
    let bestCost = Number.MAX_SAFE_INTEGER;
    for (let r = 1; r <= maxRadius && r * r <= bestCost; r++) {
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          if (Math.abs(dx) !== r && Math.abs(dy) !== r) continue;
          const cost = dx * dx + dy * dy;
          if (cost >= bestCost || !this.isWalkable(tx + dx, ty + dy, domainMask, team)) continue;
          best = { x: tx + dx, y: ty + dy };
          bestCost = cost;
        }
      }
    }
    return best;
  }

  resolveGoal(goal: Vec2i, domainMask: number, team?: number): Vec2i | null {
    const x = clampInt(goal.x, 1, this.width * MILLI_TILE - 1);
    const y = clampInt(goal.y, 1, this.height * MILLI_TILE - 1);
    const tx = milliToTile(x);
    const ty = milliToTile(y);
    if (this.isWalkable(tx, ty, domainMask, team)) return { x, y };
    const tile = this.findNearestWalkableTile(tx, ty, domainMask, 8, team);
    return tile && { x: tileToMilliCenter(tile.x), y: tileToMilliCenter(tile.y) };
  }

  /** Exact integer grid traversal. A diagonal through a corner requires both side cells to be free. */
  canTravel(from: Vec2i, to: Vec2i, mask: number, team?: number, excludedTiles?: ReadonlySet<number>): boolean {
    let x = milliToTile(from.x);
    let y = milliToTile(from.y);
    const endX = milliToTile(to.x);
    const endY = milliToTile(to.y);
    if (!this.isWalkable(x, y, mask, team, excludedTiles) || !this.isWalkable(endX, endY, mask, team, excludedTiles)) return false;
    const stepX = Math.sign(to.x - from.x);
    const stepY = Math.sign(to.y - from.y);
    const dx = Math.abs(to.x - from.x);
    const dy = Math.abs(to.y - from.y);
    let crossX = Math.abs((x + (stepX > 0 ? 1 : 0)) * MILLI_TILE - from.x) * dy;
    let crossY = Math.abs((y + (stepY > 0 ? 1 : 0)) * MILLI_TILE - from.y) * dx;
    while (x !== endX || y !== endY) {
      const advanceX = x !== endX && (y === endY || crossX <= crossY);
      const advanceY = y !== endY && (x === endX || crossY <= crossX);
      if (advanceX && advanceY &&
        (!this.isWalkable(x + stepX, y, mask, team, excludedTiles) || !this.isWalkable(x, y + stepY, mask, team, excludedTiles))) return false;
      if (advanceX) { x += stepX; crossX += MILLI_TILE * dy; }
      if (advanceY) { y += stepY; crossY += MILLI_TILE * dx; }
      if (!this.isWalkable(x, y, mask, team, excludedTiles)) return false;
    }
    return true;
  }

  findPath(start: Vec2i, goal: Vec2i, domainMask: number, maxExpansions?: number, team?: number, smooth = true): Vec2i[] {
    return this.pathfinder.findPath(start, goal, domainMask, maxExpansions, team, smooth);
  }
}
