import { bridgeTileBounds, MILLI_TILE, PassabilityDomain, type EntityDef, type MapDocument, type RulesetId, type TerrainType, type Vec2i } from '@empire/contracts';
import { clampInt, milliToTile, tileToMilliCenter } from '@empire/math';
import { HpaPathfinder, CHUNK_SIZE } from './hpa-pathfinder.js';
import { terrainPassability, winterCrossings } from './winter-crossings.js';

export { isBridgeProp } from './winter-crossings.js';

export class NavGrid {
  readonly width: number;
  readonly height: number;
  readonly pathfinder: HpaPathfinder;
  readonly hasShallows: boolean;
  readonly streetTraffic: boolean;
  revision = 0;
  waterFrozen = false;

  private readonly terrainMask: Uint8Array;
  private readonly terrain: readonly TerrainType[];
  private readonly bridgeRoutes: boolean;
  private bridges?: Uint16Array;
  /** 4-bit railing edge block per tile: bit0=N(-y), bit1=W(-x), bit2=E(+x), bit3=S(+y). */
  private bridgeEdgeBlock?: Uint8Array;
  /** Axis-aligned lateral bridge railing segments in milli-tiles for exact swept-disc clearance. */
  private bridgeRailingSegments?: Array<{ left: number; top: number; right: number; bottom: number }>;
  private readonly chunkHasRailing: Uint8Array;
  private gateAccess?: Map<number, { locked: boolean; ownerTeam: number; allowedTeams: ReadonlySet<number> }>;
  private ice?: ReturnType<typeof winterCrossings>;
  /** Four terrain-domain nibbles per anchor: NW, NE, SW, SE. Blocked cells are zero. */
  private readonly openQuads: Uint16Array;
  /** Unobstructed tile bits in groups of 32, one word per ground domain. */
  private readonly rowWords: number;
  private readonly openRows: Uint32Array;
  private readonly elevation: readonly number[];
  private readonly obstacleCount: Uint32Array;
  private readonly gateTotal: Uint32Array;
  private readonly gateCount = new Map<number, Map<number, number>>();
  private readonly chunkColumns: number;
  private readonly versions: number[];
  private readonly chunkTerrain: Uint8Array;
  private readonly chunkBlocked: Uint16Array;

  constructor(map: MapDocument, ruleset?: RulesetId) {
    // Street manoeuvres change authoritative movement; unversioned replays are legacy.
    this.streetTraffic = ruleset === 'desktop_v1';
    this.width = map.width;
    this.height = map.height;
    this.elevation = map.elevation;
    this.terrain = map.terrain;
    // Recorded orders on pre-bridge maps must still choose their original shore approaches.
    this.bridgeRoutes = map.bridges !== undefined;
    const total = this.width * this.height;
    this.terrainMask = new Uint8Array(total);
    this.openQuads = new Uint16Array(total);
    this.rowWords = Math.ceil(this.width / 32);
    this.openRows = new Uint32Array(this.rowWords * this.height * 3);
    this.obstacleCount = new Uint32Array(total);
    this.gateTotal = new Uint32Array(total);
    this.chunkColumns = Math.ceil(this.width / CHUNK_SIZE);
    this.versions = new Array<number>(this.chunkColumns * Math.ceil(this.height / CHUNK_SIZE)).fill(0);
    this.chunkTerrain = new Uint8Array(this.versions.length);
    this.chunkBlocked = new Uint16Array(this.versions.length);
    this.chunkHasRailing = new Uint8Array(this.versions.length);
    let domains = 0;
    for (let i = 0; i < total; i++) {
      this.terrainMask[i] = terrainPassability(this.terrain[i]);
      domains |= this.terrainMask[i]!;
      const chunk = (Math.floor(i / this.width) >> 4) * this.chunkColumns + ((i % this.width) >> 4);
      this.chunkTerrain[chunk] = this.chunkTerrain[chunk]! | this.terrainMask[i]!;
    }
    this.hasShallows = !!(domains & PassabilityDomain.SHALLOW);
    for (let y = 0; y < this.height; y++) {
      for (let x = 0; x < this.width; x++) {
        const tile = this.index(x, y);
        let quad = this.terrainMask[tile]!;
        this.setRowBit(x, y, quad, true);
        if (x + 1 < this.width) quad |= this.terrainMask[tile + 1]! << 4;
        if (y + 1 < this.height) {
          quad |= this.terrainMask[tile + this.width]! << 8;
          if (x + 1 < this.width) quad |= this.terrainMask[tile + this.width + 1]! << 12;
        }
        this.openQuads[tile] = quad;
      }
    }
    for (const bridge of map.bridges ?? []) {
      const { minX, maxX, minY, maxY } = bridgeTileBounds(bridge);
      this.stampBridge(minX, minY, maxX - minX + 1, maxY - minY + 1);
      this.stampBridgeRailings(minX, maxX, minY, maxY, bridge.startTileY === bridge.endTileY);
    }
    this.pathfinder = new HpaPathfinder(this);
  }

  get hasBridgeRailings(): boolean {
    return !!this.bridgeEdgeBlock;
  }

  get railingSegments(): ReadonlyArray<{ left: number; top: number; right: number; bottom: number }> {
    return this.bridgeRailingSegments ?? [];
  }

  hasBridgeRailingsInChunk(cx: number, cy: number): boolean {
    return !!this.chunkHasRailing[cy * this.chunkColumns + cx];
  }

  edgeBlockMask(tx: number, ty: number): number {
    if (!this.bridgeEdgeBlock || !this.inBounds(tx, ty)) return 0;
    return this.bridgeEdgeBlock[this.index(tx, ty)]!;
  }

  private blockEdgePair(x1: number, y1: number, bit1: number, x2: number, y2: number, bit2: number): void {
    const mask = this.bridgeEdgeBlock ??= new Uint8Array(this.terrainMask.length);
    if (this.inBounds(x1, y1)) {
      mask[this.index(x1, y1)] = mask[this.index(x1, y1)]! | bit1;
      this.chunkHasRailing[(y1 >> 4) * this.chunkColumns + (x1 >> 4)] = 1;
    }
    if (this.inBounds(x2, y2)) {
      mask[this.index(x2, y2)] = mask[this.index(x2, y2)]! | bit2;
      this.chunkHasRailing[(y2 >> 4) * this.chunkColumns + (x2 >> 4)] = 1;
    }
  }

  /** Seal bridge side railings so land units enter/exit strictly through the two open bridgeheads. */
  private stampBridgeRailings(minX: number, maxX: number, minY: number, maxY: number, alongX: boolean): void {
    const segs = this.bridgeRailingSegments ??= [];
    if (alongX) {
      for (let x = minX; x <= maxX; x++) {
        this.blockEdgePair(x, minY, 1, x, minY - 1, 8);
        this.blockEdgePair(x, maxY, 8, x, maxY + 1, 1);
      }
      const left = minX * MILLI_TILE, right = (maxX + 1) * MILLI_TILE;
      const northY = minY * MILLI_TILE, southY = (maxY + 1) * MILLI_TILE;
      segs.push({ left, top: northY, right, bottom: northY });
      segs.push({ left, top: southY, right, bottom: southY });
    } else {
      for (let y = minY; y <= maxY; y++) {
        this.blockEdgePair(minX, y, 2, minX - 1, y, 4);
        this.blockEdgePair(maxX, y, 4, maxX + 1, y, 2);
      }
      const top = minY * MILLI_TILE, bottom = (maxY + 1) * MILLI_TILE;
      const westX = minX * MILLI_TILE, eastX = (maxX + 1) * MILLI_TILE;
      segs.push({ left: westX, top, right: westX, bottom });
      segs.push({ left: eastX, top, right: eastX, bottom });
    }
  }

  isStepBlockedByRailing(ax: number, ay: number, bx: number, by: number): boolean {
    if (!this.bridgeEdgeBlock) return false;
    const dx = bx - ax;
    const dy = by - ay;
    if (dx === 0 && dy === 0) return false;
    if (dx === 0) {
      return (this.edgeBlockMask(ax, ay) & (dy < 0 ? 1 : 8)) !== 0;
    }
    if (dy === 0) {
      return (this.edgeBlockMask(ax, ay) & (dx < 0 ? 2 : 4)) !== 0;
    }
    // Diagonal step crosses two tile borders: disallow cutting diagonally across a railing corner.
    const bitX = dx < 0 ? 2 : 4;
    const bitY = dy < 0 ? 1 : 8;
    const mA = this.edgeBlockMask(ax, ay);
    if ((mA & bitX) !== 0 || (mA & bitY) !== 0) return true;
    if ((this.edgeBlockMask(ax + dx, ay) & bitY) !== 0) return true;
    if ((this.edgeBlockMask(ax, ay + dy) & bitX) !== 0) return true;
    return false;
  }

  segmentTouchesBridgeRailing(a: Vec2i, b: Vec2i): boolean {
    if (!this.bridgeEdgeBlock) return false;
    const pad = 500;
    const cx0 = Math.max(0, milliToTile(Math.min(a.x, b.x) - pad) >> 4);
    const cx1 = Math.min(this.chunkColumns - 1, milliToTile(Math.max(a.x, b.x) + pad) >> 4);
    const cy0 = Math.max(0, milliToTile(Math.min(a.y, b.y) - pad) >> 4);
    const cy1 = Math.min(Math.ceil(this.height / CHUNK_SIZE) - 1, milliToTile(Math.max(a.y, b.y) + pad) >> 4);
    for (let cy = cy0; cy <= cy1; cy++) {
      for (let cx = cx0; cx <= cx1; cx++) {
        if (this.chunkHasRailing[cy * this.chunkColumns + cx]) return true;
      }
    }
    return false;
  }

  setGateAccess(tile: number, locked: boolean, ownerTeam: number, allowedTeams: ReadonlySet<number>,
                footprint?: EntityDef['footprint'], lockChanged = false): void {
    const previous = this.gateAccess?.get(tile);
    let rightsChanged = true;
    if (previous?.ownerTeam === ownerTeam && previous.locked === locked && previous.allowedTeams.size === allowedTeams.size) {
      rightsChanged = false;
      for (const team of allowedTeams) if (!previous.allowedTeams.has(team)) { rightsChanged = true; break; }
    }
    if (!rightsChanged && !lockChanged) return;
    // Movement orders hash the nav epoch. Old replays advanced it twice per footprint refresh
    // (remove and restore), once for access rights and again for an explicit lock transition.
    const version = this.revision + (rightsChanged ? 2 : 0) + (lockChanged ? 2 : 0);
    const access = { locked, ownerTeam, allowedTeams };
    const tiles = this.gateAccess ??= new Map();
    const left = tile % this.width, top = Math.floor(tile / this.width);
    for (let y = top; y < Math.min(this.height, top + (footprint?.tilesY ?? 1)); y++) {
      for (let x = left; x < Math.min(this.width, left + (footprint?.tilesX ?? 1)); x++) {
        const index = this.index(x, y);
        tiles.set(index, access);
        if (this.gateTotal[index]) {
          this.dirtyTile(x, y, version);
          this.revision = version;
        }
      }
    }
  }

  clearGateAccess(tile: number): void {
    if (this.gateAccess?.delete(tile) && this.gateTotal[tile]) {
      this.dirtyTile(tile % this.width, Math.floor(tile / this.width), ++this.revision);
    }
  }

  inBounds(tx: number, ty: number): boolean {
    return tx >= 0 && ty >= 0 && tx < this.width && ty < this.height;
  }

  index(tx: number, ty: number): number {
    return ty * this.width + tx;
  }

  isUnfrozenShallows(tile: number): boolean {
    return !this.waterFrozen && this.terrainMask[tile] === PassabilityDomain.SHALLOW;
  }

  isBridgeTile(tile: number): boolean {
    return !!this.bridges?.[tile];
  }

  /** Uncosted shortcuts may use the deck or ice, but may not erase a chosen detour around a ford. */
  shortcutMask(mask: number): number {
    return this.bridgeRoutes && this.hasShallows && !this.waterFrozen && (mask & PassabilityDomain.LAND) && !(mask & PassabilityDomain.AIR)
      ? mask & ~PassabilityDomain.SHALLOW : mask;
  }

  hasShallowsInChunk(cx: number, cy: number): boolean {
    return !!(this.chunkTerrain[cy * this.chunkColumns + cx]! & PassabilityDomain.SHALLOW);
  }

  isWinterIce(tile: number): boolean {
    return this.waterFrozen && !!this.ice?.mask[tile] && !this.bridges?.[tile];
  }

  setWinterFreeze(frozen: boolean): void {
    if (frozen === this.waterFrozen) return;
    this.waterFrozen = frozen;
    this.ice ??= winterCrossings(this.terrain, this.width, this.height);
    this.updateLandAccess(this.ice.tiles);
  }

  stampBridge(tileX: number, tileY: number, width = 1, height = 1, delta: 1 | -1 = 1): void {
    const bridges = this.bridges ??= new Uint16Array(this.terrainMask.length);
    const tiles: number[] = [];
    for (let y = Math.max(0, tileY); y < Math.min(this.height, tileY + height); y++) {
      for (let x = Math.max(0, tileX); x < Math.min(this.width, tileX + width); x++) {
        const tile = this.index(x, y);
        const old = bridges[tile]!;
        if (old === 0 && delta < 0) continue;
        bridges[tile] = old + delta;
        if (old === 0 || old + delta === 0) tiles.push(tile);
      }
    }
    this.updateLandAccess(tiles);
  }

  private updateLandAccess(tiles: readonly number[]): void {
    const chunks = new Set<number>();
    const version = this.revision + 1;
    for (const tile of tiles) {
      const native = terrainPassability(this.terrain[tile]);
      const next = this.isWinterIce(tile) ? PassabilityDomain.LAND
        : this.bridges?.[tile] ? PassabilityDomain.LAND : native;
      const previous = this.terrainMask[tile]!;
      if (next === previous) continue;
      this.terrainMask[tile] = next;
      const x = tile % this.width, y = Math.floor(tile / this.width);
      if (!this.obstacleCount[tile]) {
        this.updateQuads(x, y, tile, next);
        for (let changed = previous ^ next; changed; changed &= changed - 1) {
          const bit = changed & -changed;
          this.setRowBit(x, y, bit, (next & bit) !== 0);
        }
      }
      chunks.add((y >> 4) * this.chunkColumns + (x >> 4));
      this.dirtyTile(x, y, version);
    }
    for (const chunk of chunks) {
      const x0 = (chunk % this.chunkColumns) * CHUNK_SIZE;
      const y0 = Math.floor(chunk / this.chunkColumns) * CHUNK_SIZE;
      let domain = 0;
      for (let y = y0; y < Math.min(this.height, y0 + CHUNK_SIZE); y++) {
        for (let x = x0; x < Math.min(this.width, x0 + CHUNK_SIZE); x++) domain |= this.terrainMask[this.index(x, y)]!;
      }
      // HPA keeps extra bank portals when either incident chunk contains a ford,
      // even if the changed shallow tile itself sits in the chunk interior.
      if ((domain ^ this.chunkTerrain[chunk]!) & PassabilityDomain.SHALLOW) {
        if (x0 > 0) this.versions[chunk - 1] = version;
        if (x0 + CHUNK_SIZE < this.width) this.versions[chunk + 1] = version;
        if (y0 > 0) this.versions[chunk - this.chunkColumns] = version;
        if (y0 + CHUNK_SIZE < this.height) this.versions[chunk + this.chunkColumns] = version;
      }
      this.chunkTerrain[chunk] = domain;
    }
    if (chunks.size) this.revision = version;
  }

  chunkVersion(cx: number, cy: number): number {
    return this.versions[cy * this.chunkColumns + cx] ?? 0;
  }

  /** Latest terrain/portal edit in a millitile rectangle, including both endpoints. */
  areaRevision(left: number, top: number, right: number, bottom: number): number {
    const minX = Math.max(0, milliToTile(left) >> 4), minY = Math.max(0, milliToTile(top) >> 4);
    const maxX = Math.min(this.chunkColumns - 1, milliToTile(right) >> 4);
    const maxY = Math.min((this.height - 1) >> 4, milliToTile(bottom) >> 4);
    let version = 0;
    for (let y = minY; y <= maxY; y++) {
      const row = y * this.chunkColumns;
      for (let x = minX; x <= maxX; x++) version = Math.max(version, this.versions[row + x]!);
    }
    return version;
  }

  changedChunksSince(chunks: readonly number[], revision: number): boolean {
    for (const id of chunks) if (this.versions[id]! > revision) return true;
    return false;
  }

  /** Sufficient test for an open chunk. Gates and bridge railings still use tile/edge checks. */
  openChunk(cx: number, cy: number, mask: number): boolean {
    const id = cy * this.chunkColumns + cx;
    return (mask & PassabilityDomain.AIR) !== 0
      || (this.chunkBlocked[id] === 0 && this.chunkHasRailing[id] === 0 && (this.chunkTerrain[id]! & ~mask) === 0);
  }

  /** One high bit per blocked tile in a rectangle of at most 2x2 tiles. */
  blockedQuad(x0: number, y0: number, x1: number, y1: number, mask: number, team?: number, excluded?: ReadonlySet<number>): number {
    if (x0 >= 0 && y0 >= 0 && x1 < this.width && y1 < this.height) {
      if (mask & PassabilityDomain.AIR) return 0;
      const lanes = this.openQuads[this.index(x0, y0)]! & ((mask & 7) * 0x1111);
      // Adding seven sets each nibble's high bit iff it matched a ground domain.
      const needed = y1 === y0 ? (x1 === x0 ? 0x8 : 0x88) : (x1 === x0 ? 0x808 : 0x8888);
      const blocked = ~(lanes + 0x7777) & needed;
      if (!excluded) {
        if (!blocked || !this.gateCount.size || team === undefined) return blocked;
        const tile = this.index(x0, y0);
        let result = blocked;
        for (let bits = blocked; bits; bits &= bits - 1) {
          const bit = 31 - Math.clz32(bits & -bits);
          const id = tile + ((bit >> 2) & 1) + (bit >> 3) * this.width;
          if (this.gateTotal[id] && this.walkableIndex(id, mask & 7, team)) result ^= 1 << bit;
        }
        return result;
      }
    }
    let blocked = 0;
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        if (!this.isWalkable(x, y, mask, team, excluded)) blocked |= 8 << (8 * (y - y0) + 4 * (x - x0));
      }
    }
    return blocked;
  }

  private setRowBit(x: number, y: number, terrain: number, open: boolean): void {
    const word = 3 * (y * this.rowWords + (x >>> 5)) + (terrain >>> 1);
    const bit = 1 << (x & 31);
    const old = this.openRows[word]!;
    this.openRows[word] = open ? old | bit : old & ~bit;
  }

  /** Blocked tiles in the given in-bounds row word. Requested bits select its X range. */
  blockedRow(wordX: number, y: number, requested: number, mask: number, team?: number, excluded?: ReadonlySet<number>): number {
    if (mask & PassabilityDomain.AIR) return 0;
    const word = 3 * (y * this.rowWords + wordX);
    let open = mask & PassabilityDomain.LAND ? this.openRows[word]! : 0;
    if (mask & PassabilityDomain.SHALLOW) open |= this.openRows[word + 1]!;
    if (mask & PassabilityDomain.WATER) open |= this.openRows[word + 2]!;
    let blocked = requested & ~open;
    const start = y * this.width + wordX * 32;
    if (team !== undefined && this.gateCount.size) {
      for (let bits = blocked; bits; bits &= bits - 1) {
        const bit = bits & -bits, id = start + 31 - Math.clz32(bit);
        if (this.gateTotal[id] && this.walkableIndex(id, mask & 7, team)) blocked ^= bit;
      }
    }
    if (excluded) {
      for (let bits = requested & ~blocked; bits; bits &= bits - 1) {
        const bit = bits & -bits;
        if (excluded.has(start + 31 - Math.clz32(bit))) blocked |= bit;
      }
    }
    return blocked;
  }

  private updateQuads(x: number, y: number, tile: number, domain: number): void {
    const quads = this.openQuads;
    quads[tile] = (quads[tile]! & 0xfff0) | domain;
    if (x) quads[tile - 1] = (quads[tile - 1]! & 0xff0f) | (domain << 4);
    if (y) {
      const north = tile - this.width;
      quads[north] = (quads[north]! & 0xf0ff) | (domain << 8);
      if (x) quads[north - 1] = (quads[north - 1]! & 0x0fff) | (domain << 12);
    }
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
          this.updateQuads(x, y, tile, total === 0 ? 0 : this.terrainMask[tile]!);
          for (let domains = this.terrainMask[tile]!; domains; domains &= domains - 1) {
            this.setRowBit(x, y, domains & -domains, total + delta === 0);
          }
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
    return this.walkableIndex(this.index(tx, ty), domainMask & 7, team, excludedTiles);
  }

  private walkableIndex(tile: number, mask: number, team?: number, excludedTiles?: ReadonlySet<number>): boolean {
    if (excludedTiles?.has(tile)) return false;
    if (this.openQuads[tile]! & mask) return true;
    if (team === undefined || this.gateTotal[tile]! === 0 || (this.terrainMask[tile]! & mask) === 0) return false;
    const access = this.gateAccess?.get(tile);
    if (access) {
      if (access.locked || !access.allowedTeams.has(team)) return false;
      return this.gateCount.get(tile)?.get(access.ownerTeam) === this.obstacleCount[tile];
    }
    return this.gateCount.get(tile)?.get(team) === this.obstacleCount[tile];
  }

  canPlaceBuilding(tileX: number, tileY: number, tilesX: number, tilesY: number,
                   placementRule: EntityDef['footprint']['placementRule'] = 'land'): boolean {
    const water = PassabilityDomain.WATER | PassabilityDomain.SHALLOW;
    const coastal = placementRule === 'coastal';
    const mask = coastal ? PassabilityDomain.LAND | water : PassabilityDomain.LAND;
    let touchesLand = false, coversWater = false;
    let lowest = Infinity, highest = -Infinity;
    for (let dy = 0; dy < tilesY; dy++) {
      for (let dx = 0; dx < tilesX; dx++) {
        const x = tileX + dx, y = tileY + dy;
        if (!this.isWalkable(x, y, mask)) return false;
        const index = this.index(x, y);
        if (this.bridgeRoutes && this.isBridgeTile(index)) return false;
        if (this.waterFrozen && !coastal && this.isWinterIce(index)) return false;
        const height = this.elevation[index]!;
        lowest = Math.min(lowest, height);
        highest = Math.max(highest, height);
        if (highest - lowest > 1) return false;
        if (coastal) {
          if (height > 1) return false;
          const nativeWater = terrainPassability(this.terrain[index]) & water;
          touchesLand ||= !nativeWater;
          coversWater ||= !!nativeWater;
        }
      }
    }
    if (placementRule === 'land') return true;
    if (coastal && !coversWater) return false;
    const margin = coastal ? 1 : 2;
    let launchWater = false;
    for (let y = tileY - margin; y < tileY + tilesY + margin; y++) {
      for (let x = tileX - margin; x < tileX + tilesX + margin; x++) {
        if (x >= tileX && x < tileX + tilesX && y >= tileY && y < tileY + tilesY) continue;
        if (coastal) {
          touchesLand ||= this.isWalkable(x, y, PassabilityDomain.LAND) &&
            !(terrainPassability(this.terrain[this.index(x, y)]) & water);
          launchWater ||= this.isWalkable(x, y, PassabilityDomain.WATER);
          if (touchesLand && launchWater) return true;
        } else if (this.isWalkable(x, y, water)) return true;
      }
    }
    return false;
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
    if (!this.inBounds(x, y) || !this.inBounds(endX, endY)) return false;
    if ((mask & PassabilityDomain.AIR) !== 0) return true;
    mask &= 7;
    let tile = this.index(x, y);
    const last = this.index(endX, endY);
    if (!this.walkableIndex(tile, mask, team, excludedTiles)) return false;
    if (tile === last) return true;
    if (!this.walkableIndex(last, mask, team, excludedTiles)) return false;
    const stepX = Math.sign(to.x - from.x);
    const stepY = Math.sign(to.y - from.y);
    const dx = Math.abs(to.x - from.x);
    const dy = Math.abs(to.y - from.y);
    const rowStep = stepY * this.width;
    let crossX = Math.abs((x + (stepX > 0 ? 1 : 0)) * MILLI_TILE - from.x) * dy;
    let crossY = Math.abs((y + (stepY > 0 ? 1 : 0)) * MILLI_TILE - from.y) * dx;
    while (tile !== last) {
      const advanceX = x !== endX && (y === endY || crossX <= crossY);
      const advanceY = y !== endY && (x === endX || crossY <= crossX);
      const nextX = advanceX ? x + stepX : x;
      const nextY = advanceY ? y + stepY : y;
      if (this.bridgeEdgeBlock && this.isStepBlockedByRailing(x, y, nextX, nextY)) return false;
      if (advanceX && advanceY &&
        (!this.walkableIndex(tile + stepX, mask, team, excludedTiles) || !this.walkableIndex(tile + rowStep, mask, team, excludedTiles))) return false;
      if (advanceX) { x += stepX; tile += stepX; crossX += MILLI_TILE * dy; }
      if (advanceY) { y += stepY; tile += rowStep; crossY += MILLI_TILE * dx; }
      if (!this.walkableIndex(tile, mask, team, excludedTiles)) return false;
    }
    return true;
  }

  findPath(start: Vec2i, goal: Vec2i, domainMask: number, maxExpansions?: number, team?: number, smooth = true): Vec2i[] {
    return this.pathfinder.findPath(start, goal, domainMask, maxExpansions, team, smooth);
  }
}
