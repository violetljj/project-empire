import { FogState, type PlayerId } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';

/**
 * Dual-layer Fog of War system:
 * 0 = Unexplored, 1 = Explored (dimmed memory), 2 = Live Vision.
 */
export class FogOfWarSystem {
  readonly width: number;
  readonly height: number;
  private readonly ownSight = new Map<PlayerId, Uint8Array>();
  private readonly views = new Map<PlayerId, Uint8Array>();
  private readonly teamViews = new Map<number, Uint8Array>();
  private readonly empty: Uint8Array;

  constructor(width: number, height: number, players: readonly SimPlayerState[]) {
    this.width = width;
    this.height = height;
    this.empty = new Uint8Array(width * height);
    for (const p of [...players].sort((a, b) => a.playerId - b.playerId)) {
      const view = new Uint8Array(width * height);
      this.ownSight.set(p.playerId, new Uint8Array(width * height));
      this.views.set(p.playerId, view);
      // Before diplomacy changes, all members of a starting team see the same map.
      if (!this.teamViews.has(p.team)) this.teamViews.set(p.team, view);
    }
  }

  getTeamGrid(team: number): Uint8Array {
    return this.teamViews.get(team) ?? this.empty;
  }

  getPlayerGrid(playerId: PlayerId): Uint8Array {
    return this.views.get(playerId) ?? this.empty;
  }

  update(
    entities: readonly SimEntity[],
    playersById: ReadonlyMap<PlayerId, SimPlayerState>,
    registry: ContentRegistry,
  ): void {
    for (const grid of this.ownSight.values()) {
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

      const grid = this.ownSight.get(owner.playerId)!;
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

    for (const viewer of playersById.values()) {
      const view = this.getPlayerGrid(viewer.playerId);
      const own = this.ownSight.get(viewer.playerId)!;
      for (let i = 0; i < view.length; i++) {
        // Breaking an alliance removes live vision but preserves the explored map.
        view[i] = Math.max(own[i]!, Math.min(view[i]!, FogState.EXPLORED));
      }
      for (const ally of playersById.values()) {
        if (ally === viewer || !isMutualAlly(viewer, ally)) continue;
        // Read the ally's own observations so A-B-C cannot relay C's sight into A.
        const sight = this.ownSight.get(ally.playerId)!;
        for (let i = 0; i < view.length; i++) view[i] = Math.max(view[i]!, sight[i]!);
      }
    }
  }

  isTileVisible(team: number, tx: number, ty: number): boolean {
    return this.visible(this.getTeamGrid(team), tx, ty);
  }

  isTileVisibleForPlayer(playerId: PlayerId, tx: number, ty: number): boolean {
    return this.visible(this.getPlayerGrid(playerId), tx, ty);
  }

  private visible(grid: Uint8Array, tx: number, ty: number): boolean {
    if (tx < 0 || ty < 0 || tx >= this.width || ty >= this.height) return false;
    return grid[ty * this.width + tx] === FogState.VISIBLE;
  }

  getExploredRatio(team: number): number {
    return this.exploredRatio(this.getTeamGrid(team));
  }

  getPlayerExploredRatio(playerId: PlayerId): number {
    return this.exploredRatio(this.getPlayerGrid(playerId));
  }

  private exploredRatio(grid: Uint8Array): number {
    let count = 0;
    for (let i = 0; i < grid.length; i++) {
      if ((grid[i] ?? 0) > FogState.UNEXPLORED) count++;
    }
    return grid.length > 0 ? count / grid.length : 0;
  }
}
