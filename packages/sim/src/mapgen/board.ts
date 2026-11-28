import { GAIA_PLAYER_ID, PassabilityDomain, type MapDocument, type MapTemplateDef } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '@empire/data';
import type { SeededRng } from '@empire/math';
import { bedResource, blendResourceBeds, canSettle, habitatScore, hasHabitat } from './habitat.js';

const footprints = new Map(BASE_CONTENT_PACK.entities.map(def => [def.id, def.footprint]));

/** A valid seed can propose an infeasible layout; callers may draw another one. */
export class RmsLayoutError extends Error {}

/** Construction-time grids; only the finished MapDocument crosses the sim boundary. */
export class RmsBoard {
  readonly occupied: Uint8Array;
  readonly blocked: Uint8Array;
  readonly reserved: Uint8Array;
  readonly bridgeDeck: Uint8Array;
  readonly protected: Uint8Array;
  readonly woodland: Uint8Array;
  readonly local: Uint8Array;
  private readonly placementAt: Int32Array;

  constructor(readonly map: MapDocument, readonly template: MapTemplateDef, private readonly facing: SeededRng) {
    const { width, height } = map;
    const area = width * height;
    this.occupied = new Uint8Array(area);
    this.blocked = new Uint8Array(area);
    this.reserved = new Uint8Array(area);
    this.bridgeDeck = new Uint8Array(area);
    this.protected = new Uint8Array(area);
    this.woodland = new Uint8Array(area);
    this.local = new Uint8Array(area);
    this.placementAt = new Int32Array(area);
    const nearest = new Uint16Array(area).fill(65535);
    for (const s of map.playerStarts) {
      for (let dy = -20; dy <= 20; dy++) {
        const y = s.tileY + dy;
        if (y < 0 || y >= height) continue;
        for (let dx = -20; dx <= 20; dx++) {
          const x = s.tileX + dx;
          if (x < 0 || x >= width) continue;
          const d = dx * dx + dy * dy;
          const i = y * width + x;
          if (d <= 400 && d < nearest[i]!) {
            nearest[i] = d;
            this.local[i] = s.playerIndex + 1;
          }
          if (d <= 16 || (dy >= 3 && dy <= 5 && Math.abs(dx) <= 1)) this.reserved[i] = 1;
          // SimEngine stamps the 4x4 TC at (slot.x - 2, slot.y - 2).
          if (dx >= -2 && dx < 2 && dy >= -2 && dy < 2) {
            this.blocked[i] = 1;
            this.protected[i] = 1;
          }
        }
      }
    }
  }

  place(id: string, x: number, y: number, protect = false, allowReserved = false): boolean {
    const footprint = footprints.get(id);
    if (!footprint) throw new Error('Unknown RMS placement: ' + id);
    const w = footprint.tilesX ?? 1;
    const h = footprint.tilesY ?? 1;
    // Land movers may ford shallows, but their starting placements must be dry.
    const spawnMask = (footprint.passabilityMask & PassabilityDomain.LAND) || footprint.passabilityMask;
    const { width, height, terrain, placements } = this.map;
    if (x < 0 || y < 0 || x + w > width || y + h > height) return false;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        const i = (y + dy) * width + x + dx;
        const domain = terrain[i] === 'deep_water' ? PassabilityDomain.WATER :
          terrain[i] === 'shallow_water' ? PassabilityDomain.SHALLOW : PassabilityDomain.LAND;
        if (this.occupied[i] || this.blocked[i] || this.bridgeDeck[i] || !(spawnMask & domain)) return false;
        if (this.reserved[i] && !(allowReserved && !footprint.blocksMovement)) return false;
      }
    }
    const tile = y * width + x;
    if (hasHabitat(id)) {
      if (protect ? !canSettle(this, id, tile) : habitatScore(this, id, tile) < 0) return false;
      bedResource(this, id, tile);
    }
    placements.push({ defId: id, ownerId: GAIA_PLAYER_ID, tileX: x, tileY: y, facingMilliDeg: this.facing.nextInt(0, 359) * 1000 });
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        const i = (y + dy) * width + x + dx;
        this.placementAt[i] = placements.length;
        this.occupied[i] = 1;
        this.blocked[i] = Number(footprint.blocksMovement);
        this.protected[i] = Number(protect);
      }
    }
    return true;
  }

  clear(x: number, y: number): void {
    const { width, height, placements } = this.map;
    if (x < 0 || y < 0 || x >= width || y >= height) return;
    const i = y * width + x;
    const slot = this.placementAt[i]!;
    if (slot === 0 || this.protected[i]) return;
    const entity = placements[slot - 1]!;
    const shape = footprints.get(entity.defId)!;
    for (let dy = 0; dy < (shape.tilesY ?? 1); dy++) {
      for (let dx = 0; dx < (shape.tilesX ?? 1); dx++) {
        const j = (entity.tileY + dy) * width + entity.tileX + dx;
        this.placementAt[j] = this.occupied[j] = this.blocked[j] = this.woodland[j] = 0;
      }
    }
  }

  finish(): MapDocument {
    this.map.placements = this.map.placements.filter((p, i) => this.placementAt[p.tileY * this.map.width + p.tileX] === i + 1);
    blendResourceBeds(this);
    return this.map;
  }
}
