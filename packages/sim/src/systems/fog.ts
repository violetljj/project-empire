import { FogState, type PlayerId } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';

/**
 * Dual-layer Fog of War system:
 * 0 = Unexplored, 1 = Explored (dimmed memory), 2 = Live Vision.
 */
export class FogOfWarSystem {
  readonly width: number;
  readonly height: number;
  private readonly grids = new Map<number, Uint8Array>();

  constructor(width: number, height: number, players: readonly SimPlayerState[]) {
    this.width = width;
    this.height = height;
    const teams = new Set(players.map((p) => p.team));
    for (const team of teams) {
      this.grids.set(team, new Uint8Array(width * height));
    }
  }

  getTeamGrid(team: number): Uint8Array {
    let grid = this.grids.get(team);
    if (!grid) {
      grid = new Uint8Array(this.width * this.height);
      this.grids.set(team, grid);
    }
    return grid;
  }

  update(
    entities: readonly SimEntity[],
    playersById: ReadonlyMap<PlayerId, SimPlayerState>,
    registry: ContentRegistry,
  ): void {
    // Demote previously VISIBLE tiles to EXPLORED
    for (const grid of this.grids.values()) {
      for (let i = 0; i < grid.length; i++) {
        if (grid[i] === FogState.VISIBLE) {
          grid[i] = FogState.EXPLORED;
        }
      }
    }

    for (const entity of entities) {
      if (entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
      const owner = playersById.get(entity.ownerId);
      if (!owner) continue;
      const def = owner.resolvedDefs.get(entity.defId) ?? registry.entities.get(entity.defId);
      if (!def || def.visionRadiusTiles <= 0) continue;

      const grid = this.getTeamGrid(owner.team);
      const cx = milliToTile(entity.x);
      const cy = milliToTile(entity.y);
      const r = def.visionRadiusTiles;
      const r2 = r * r;

      const minY = Math.max(0, cy - r);
      const maxY = Math.min(this.height - 1, cy + r);
      const minX = Math.max(0, cx - r);
      const maxX = Math.min(this.width - 1, cx + r);

      for (let ty = minY; ty <= maxY; ty++) {
        const dy = ty - cy;
        const rowOffset = ty * this.width;
        for (let tx = minX; tx <= maxX; tx++) {
          const dx = tx - cx;
          if (dx * dx + dy * dy <= r2) {
            grid[rowOffset + tx] = FogState.VISIBLE;
          }
        }
      }
    }
  }

  isTileVisible(team: number, tx: number, ty: number): boolean {
    if (tx < 0 || ty < 0 || tx >= this.width || ty >= this.height) return false;
    return (this.getTeamGrid(team)[ty * this.width + tx] ?? 0) === FogState.VISIBLE;
  }

  getExploredRatio(team: number): number {
    const grid = this.getTeamGrid(team);
    let count = 0;
    for (let i = 0; i < grid.length; i++) {
      if ((grid[i] ?? 0) > FogState.UNEXPLORED) count++;
    }
    return grid.length > 0 ? count / grid.length : 0;
  }
}
