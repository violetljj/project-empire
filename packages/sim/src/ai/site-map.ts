import { MILLI_TILE, type EntityDef, type ResourceType, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import { shoreRule } from './site-placement.js';

const VISION = 1;
const OCCUPIED = 2;
const AISLE = 4;
const HAUL = 8;
const EXIT = 16;
const BLOCKED = 32;
export const MARKET_CORNER_UNCERTAINTY = 1_000_000_000_000;

/** A local raster built from the player's own sight and observed footprints. */
export class SiteMap {
  private readonly cells: Uint8Array;
  private readonly wordStride: number;
  private readonly plain: Uint32Array;
  private readonly fields: Uint32Array;
  private readonly validWords: Uint8Array;
  private readonly workFaces = new Map<ResourceType, Set<number>>();

  constructor(readonly width: number, readonly height: number) {
    this.cells = new Uint8Array(width * height);
    this.wordStride = Math.ceil(width / 32) + 1;
    this.plain = new Uint32Array(this.wordStride * height);
    this.fields = new Uint32Array(this.plain.length);
    this.validWords = new Uint8Array(this.plain.length);
  }

  reset(): void {
    this.cells.fill(0);
    this.validWords.fill(0);
    for (const faces of this.workFaces.values()) faces.clear();
  }

  private mark(x: number, y: number, flag: number): void {
    if (x < 0 || x >= this.width || y < 0 || y >= this.height) return;
    const i = y * this.width + x;
    this.cells[i] = this.cells[i]! | flag;
    if (flag & (OCCUPIED | AISLE | EXIT)) this.validWords[y * this.wordStride + (x >>> 5)] = 0;
  }

  vision(e: VisibleEntityView, def: EntityDef, freshSight: boolean): void {
    const cx = milliToTile(e.x), cy = milliToTile(e.y);
    // Moving observers can cross a tile between the engine's two sight updates.
    const radius = Math.max(0, def.visionRadiusTiles - (def.locomotion && !freshSight ? 2 : 0));
    // Sight is painted before occupancy. A whole visible row is one native fill.
    let dx = radius;
    for (let dy = 0; dy <= radius; dy++) {
      while (dx * dx + dy * dy > radius * radius) dx--;
      const left = Math.max(0, cx - dx), right = Math.min(this.width, cx + dx + 1);
      const row = cy + dy;
      if (row < this.height) this.cells.fill(VISION, row * this.width + left, row * this.width + right);
      if (dy && cy >= dy) this.cells.fill(VISION, (cy - dy) * this.width + left, (cy - dy) * this.width + right);
    }
  }

  footprint(e: Vec2i, def: EntityDef, busyYard = false): void {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = def.footprint.shape === 'grid' ? milliToTile(e.x - w * 500) : milliToTile(e.x);
    const y = def.footprint.shape === 'grid' ? milliToTile(e.y - h * 500) : milliToTile(e.y);
    const gap = def.kind === 'building' && def.footprint.blocksMovement ? 1 : 0;
    for (let j = -gap; j < h + gap; j++) {
      for (let i = -gap; i < w + gap; i++) {
        this.mark(x + i, y + j, i < 0 || j < 0 || i >= w || j >= h ? AISLE :
          OCCUPIED | (def.footprint.blocksMovement ? BLOCKED : 0));
      }
    }
    // Single-file alleys work for pathfinding but jam when a siege train meets
    // returning villagers. Leave passing space around the busiest land buildings.
    if (busyYard && gap) {
      for (let i = -2; i <= w + 1; i++) {
        this.mark(x + i, y - 2, HAUL);
        this.mark(x + i, y + h + 1, HAUL);
      }
      for (let j = -1; j <= h; j++) {
        this.mark(x - 2, y + j, HAUL);
        this.mark(x + w + 1, y + j, HAUL);
      }
    }
    // Training exits face south in the host. Keep the first two rows outside clear.
    if (def.production?.trainableIds.length) {
      const exit = x + Math.floor(w / 2);
      for (let dy = 0; dy < (busyYard ? 4 : 2); dy++) {
        for (let dx = -1; dx <= 1; dx++) this.mark(exit + dx, y + h + dy, EXIT);
      }
    }
  }

  /** These face tiles let a worker harvest a solid deposit and deliver to an adjacent camp
   * without taking a single step. An observed villager on the face is a temporary occupant. */
  recordWorkFaces(node: VisibleEntityView, def: EntityDef): void {
    if (!def.resourceNode || (node.resourceRemaining ?? 0) <= 0 || def.footprint.shape !== 'grid' ||
        !def.footprint.blocksMovement) return;
    const type = def.resourceNode.resourceType;
    let faces = this.workFaces.get(type);
    if (!faces) {
      faces = new Set();
      this.workFaces.set(type, faces);
    }
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(node.x - w * 500), y = milliToTile(node.y - h * 500);
    for (const i of this.perimeter(x, y, w, h)) {
      if (!(this.cells[i]! & BLOCKED)) faces.add(i);
    }
  }

  private *perimeter(x: number, y: number, w: number, h: number): Iterable<number> {
    for (let i = x; i < x + w; i++) {
      if (y > 0) yield (y - 1) * this.width + i;
      if (y + h < this.height) yield (y + h) * this.width + i;
    }
    for (let j = y; j < y + h; j++) {
      if (x > 0) yield j * this.width + x - 1;
      if (x + w < this.width) yield j * this.width + x + w;
    }
  }

  reserveWorkingFaces(drop: VisibleEntityView, def: EntityDef): void {
    const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
    const x = milliToTile(drop.x - w * 500), y = milliToTile(drop.y - h * 500);
    for (const resource of def.dropOffResources ?? []) {
      const uncovered = this.workFaces.get(resource);
      if (!uncovered) continue;
      for (const i of this.perimeter(x, y, w, h)) {
        // Keep live lanes clear and only credit new camps for previously unserved faces.
        if (uncovered.delete(i)) this.cells[i] = this.cells[i]! | HAUL;
      }
    }
  }

  campFaces(x: number, y: number, w: number, h: number, accepts: readonly ResourceType[]): number {
    let faces = 0;
    for (const i of this.perimeter(x, y, w, h)) {
      if (!(this.cells[i]! & BLOCKED) && accepts.some(resource => this.workFaces.get(resource)?.has(i))) faces++;
    }
    return Math.min(4, faces);
  }

  /** Several villagers walking through a one-tile mouth can jam before any of them
   * reaches the foundation. Look for two adjacent lanes two cells deep on each side. */
  buildingApproaches(x: number, y: number, w: number, h: number): number {
    const walkable = (tx: number, ty: number) => tx >= 0 && tx < this.width && ty >= 0 && ty < this.height &&
      (this.cells[ty * this.width + tx]! & (VISION | BLOCKED)) === VISION;
    const clear = (sx: number, sy: number, dx: number, dy: number, width: number) => {
      let previous = false;
      for (let i = 0; i < width; i++) {
        const tx = sx + Math.abs(dy) * i, ty = sy + Math.abs(dx) * i;
        const open = walkable(tx, ty) && walkable(tx + dx, ty + dy);
        if (open && (previous || width === 1)) return true;
        previous = open;
      }
      return false;
    };
    return (clear(x - 1, y, -1, 0, h) ? 1 : 0) | (clear(x + w, y, 1, 0, h) ? 2 : 0) |
      (clear(x, y - 1, 0, -1, w) ? 4 : 0) | (clear(x, y + h, 0, 1, w) ? 8 : 0);
  }

  haulLane(from: Vec2i, to: Vec2i): void {
    const x = milliToTile(from.x), y = milliToTile(from.y);
    const dx = milliToTile(to.x) - x, dy = milliToTile(to.y) - y;
    const n = Math.max(Math.abs(dx), Math.abs(dy), 1);
    for (let s = 0; s <= n; s++) {
      this.mark(x + Math.round(dx * s / n), y + Math.round(dy * s / n), HAUL);
    }
  }

  observedLine(from: Vec2i, tileX: number, tileY: number, solidBlocks: boolean): boolean {
    const x = milliToTile(from.x), y = milliToTile(from.y);
    const dx = tileX - x, dy = tileY - y;
    const mask = solidBlocks ? VISION | BLOCKED : VISION;
    const steps = Math.max(Math.abs(dx), Math.abs(dy), 1);
    for (let i = 0; i <= steps; i++) {
      const tx = x + Math.round(dx * i / steps), ty = y + Math.round(dy * i / steps);
      if ((this.cells[ty * this.width + tx]! & mask) !== VISION) return false;
    }
    return true;
  }

  /** A landmark cannot be moved once paid for. Trace the builder's route to
   * the nearest perimeter tile through observed ground and solid footprints. */
  clearWorkApproach(worker: Vec2i, x: number, y: number, w: number, h: number): boolean {
    const sx = milliToTile(worker.x), sy = milliToTile(worker.y);
    const dockX = Math.max(x - 1, Math.min(x + w, sx));
    const dockY = Math.max(y - 1, Math.min(y + h, sy));
    if (dockX >= x && dockX < x + w && dockY >= y && dockY < y + h) return false;
    return this.observedLine(worker, dockX, dockY, true);
  }

  private word(y: number, col: number, farm: boolean): number {
    const index = y * this.wordStride + col;
    if (!this.validWords[index]) {
      let plain = 0, fields = 0;
      const x = col * 32, from = y * this.width + x, count = Math.min(32, this.width - x);
      for (let i = 0; i < count; i++) {
        const cell = this.cells[from + i]!;
        if ((cell & (VISION | OCCUPIED | EXIT)) !== VISION) continue;
        fields |= 1 << i;
        if (!(cell & AISLE)) plain |= 1 << i;
      }
      this.plain[index] = plain;
      this.fields[index] = fields;
      this.validWords[index] = 1;
    }
    return (farm ? this.fields : this.plain)[index]!;
  }

  /** Check a whole search row (at most 25 origins) with shifts and ANDs.
   * Markets additionally allow a fogged corner, checked by footprintPenalty. */
  legalStarts(y: number, left: number, right: number, w: number, h: number, farm: boolean, market: boolean): number {
    if (left > right) return 0;
    let mask = (1 << (right - left + 1)) - 1;
    if (market) return mask;
    for (let dy = 0; dy < h && mask; dy++) {
      for (let dx = 0; dx < w && mask; dx++) {
        const at = left + dx, shift = at & 31, col = at >>> 5;
        const lo = this.word(y + dy, col, farm) >>> shift;
        const hi = shift && (this.word(y + dy, col + 1, farm) << (32 - shift));
        mask &= lo | hi;
      }
    }
    return mask;
  }

  footprintPenalty(x: number, y: number, w: number, h: number, producer: boolean, farm: boolean, market: boolean): number {
    let penalty = 0;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        const cell = this.cells[(y + dy) * this.width + x + dx]!;
        // Fields are walkable. They may abut the mill or TC, but leave training exits open.
        if (cell & (OCCUPIED | EXIT) || (!farm && cell & AISLE)) return Infinity;
        if (!(cell & VISION)) {
          // Circular sight sometimes clips one corner of a distant market's lot.
          // Prefer completely observed lots. The engine still validates the footprint.
          if (!market || w < 3 || h < 3 || penalty >= MARKET_CORNER_UNCERTAINTY ||
              (dx !== 0 && dx !== w - 1) || (dy !== 0 && dy !== h - 1)) return Infinity;
          penalty += MARKET_CORNER_UNCERTAINTY;
        }
        if (!farm && cell & HAUL) penalty += 100_000_000;
      }
    }
    if (producer) {
      const exitX = x + Math.floor(w / 2);
      const exitY = y + h;
      if (exitY >= this.height - 1) return Infinity;
      for (let dy = 0; dy < 2; dy++) {
        const cell = this.cells[(exitY + dy) * this.width + exitX]!;
        if (!(cell & VISION) || cell & OCCUPIED) return Infinity;
      }
    }
    return penalty;
  }
}

function busyYard(frame: AIFrame, def: EntityDef): boolean {
  return frame.rules.microDepth >= 2 && frame.workers.length + frame.army.length >= 10 &&
    !shoreRule(def) && (!!def.dropOffResources?.length || !!def.production?.trainableIds.length);
}

export function markNewFoundations(sites: SiteMap, frame: AIFrame, from: number): void {
  const commands = frame.budget.commands;
  for (let i = from; i < commands.length; i++) {
    const cmd = commands[i]!;
    if (cmd.type !== 'build') continue;
    const def = frame.defs.get(cmd.buildingDefId)!;
    sites.footprint({ x: cmd.tileX * MILLI_TILE + (def.footprint.tilesX ?? 2) * 500,
      y: cmd.tileY * MILLI_TILE + (def.footprint.tilesY ?? 2) * 500 }, def, busyYard(frame, def));
  }
}

export function observeSites(sites: SiteMap, frame: AIFrame, freshSight: boolean): void {
  const { view, defs } = frame;
  sites.reset();
  for (const e of frame.own) {
    const def = defs.get(e.defId);
    if (def) sites.vision(e, def, freshSight);
  }
  for (const group of [frame.own, view.visibleResources, view.visibleEnemies, view.visibleObjectives ?? []]) {
    for (const e of group) {
      const def = defs.get(e.defId);
      if (def) sites.footprint(e, def, e.ownerId === view.playerId && busyYard(frame, def));
    }
  }
  for (const node of view.visibleResources) {
    const def = defs.get(node.defId);
    if (def) sites.recordWorkFaces(node, def);
  }
  for (const drop of frame.own) {
    const def = defs.get(drop.defId);
    const accepts = def?.dropOffResources;
    if (!accepts) continue;
    sites.reserveWorkingFaces(drop, def);
    const nearby = spatialFor(frame).near('resources', drop, 14_000);
    for (const resource of accepts) {
      let nearest: VisibleEntityView | undefined, best = Infinity;
      for (const node of nearby) {
        if (defs.get(node.defId)?.resourceNode?.resourceType !== resource) continue;
        const d = (drop.x - node.x) ** 2 + (drop.y - node.y) ** 2;
        if (d < best || (d === best && nearest && node.id < nearest.id)) { best = d; nearest = node; }
      }
      if (nearest) sites.haulLane(drop, nearest);
    }
  }
}
