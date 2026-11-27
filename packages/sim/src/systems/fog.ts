import { FogState, GAIA_PLAYER_ID, type PlayerId } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';

interface PlayerSight {
  player: SimPlayerState;
  personalMemory: Uint8Array;
  grid: Uint8Array;
  visibleTiles: number[];
  recipients: PlayerSight[];
  exploredCount: number;
}

interface SightSource {
  id: number;
  x: number;
  y: number;
  radius: number;
  owner: PlayerSight;
}

/** Players remember their allies' discoveries, but can relay only their own observations. */
export class FogOfWarSystem {
  private readonly players = new Map<PlayerId, PlayerSight>();
  private readonly teams = new Map<number, PlayerSight>();
  private readonly sources: SightSource[] = [];
  private readonly discWidths = new Map<number, number[]>();
  private readonly empty: Uint8Array;

  constructor(readonly width: number, readonly height: number, players: readonly SimPlayerState[]) {
    this.empty = new Uint8Array(width * height);
    for (const player of [...players].sort((a, b) => a.playerId - b.playerId)) {
      const sight: PlayerSight = { player, personalMemory: new Uint8Array(this.empty.length),
        grid: new Uint8Array(this.empty.length), visibleTiles: [], recipients: [], exploredCount: 0 };
      this.players.set(player.playerId, sight);
      if (!this.teams.has(player.team)) this.teams.set(player.team, sight);
    }
  }

  getTeamGrid(team: number): Uint8Array {
    return this.teams.get(team)?.grid ?? this.empty;
  }

  getPlayerGrid(playerId: PlayerId): Uint8Array {
    return this.players.get(playerId)?.grid ?? this.empty;
  }

  update(entities: Iterable<SimEntity>, playersById: ReadonlyMap<PlayerId, SimPlayerState>, registry: ContentRegistry): void {
    let changed = false;
    for (const owner of this.players.values()) {
      for (const viewer of this.players.values()) {
        const sharing = owner === viewer || isMutualAlly(owner.player, viewer.player);
        const index = owner.recipients.indexOf(viewer);
        if (sharing === (index >= 0)) continue;
        changed = true;
        if (sharing) {
          owner.recipients.push(viewer);
          owner.recipients.sort((a, b) => a.player.playerId - b.player.playerId);
          // Newly allied players also learn terrain explored before the alliance.
          if (owner !== viewer) {
            for (let i = 0; i < owner.personalMemory.length; i++) {
              if (owner.personalMemory[i] && viewer.grid[i] === FogState.UNEXPLORED) {
                viewer.grid[i] = FogState.EXPLORED;
                viewer.exploredCount++;
              }
            }
          }
        } else {
          owner.recipients.splice(index, 1);
        }
      }
    }

    let count = 0;
    for (const entity of entities) {
      if (entity.ownerId === GAIA_PLAYER_ID && entity.waystationOwnerId === undefined) continue;
      if (entity.action === 'dead' || entity.garrisonedInId !== undefined) continue;
      const ownerId = entity.waystationOwnerId ?? entity.ownerId;
      const owner = this.players.get(ownerId);
      if (!owner) continue;
      const def = playersById.get(ownerId)?.resolvedDefs.get(entity.defId) ?? registry.entities.get(entity.defId);
      if (!def || def.visionRadiusTiles <= 0) continue;
      const x = milliToTile(entity.x), y = milliToTile(entity.y), radius = def.visionRadiusTiles;
      const old = this.sources[count];
      if (!old || old.id !== entity.id || old.owner !== owner || old.x !== x || old.y !== y || old.radius !== radius) {
        this.sources[count] = { id: entity.id, x, y, radius, owner };
        changed = true;
      }
      count++;
    }
    if (!changed && count === this.sources.length) return;
    this.sources.length = count;
    this.sources.sort((a, b) => a.id - b.id);

    for (const viewer of this.players.values()) {
      for (const cell of viewer.visibleTiles) viewer.grid[cell] = FogState.EXPLORED;
      viewer.visibleTiles.length = 0;
    }
    for (const { x, y, radius, owner } of this.sources) {
      let widths = this.discWidths.get(radius);
      if (!widths) {
        widths = [];
        let dx = radius;
        for (let dy = 0; dy <= radius; dy++) {
          while (dx * dx + dy * dy > radius * radius) dx--;
          widths.push(dx);
        }
        this.discWidths.set(radius, widths);
      }
      const minY = Math.max(0, y - radius), maxY = Math.min(this.height - 1, y + radius);
      for (let ty = minY; ty <= maxY; ty++) {
        const extent = widths[Math.abs(ty - y)]!;
        const start = ty * this.width + Math.max(0, x - extent);
        const end = ty * this.width + Math.min(this.width - 1, x + extent);
        owner.personalMemory.fill(1, start, end + 1);
        for (const viewer of owner.recipients) {
          for (let i = start; i <= end; i++) {
            const previous = viewer.grid[i];
            if (previous === FogState.VISIBLE) continue;
            if (previous === FogState.UNEXPLORED) viewer.exploredCount++;
            viewer.grid[i] = FogState.VISIBLE;
            viewer.visibleTiles.push(i);
          }
        }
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
    return tx >= 0 && ty >= 0 && tx < this.width && ty < this.height && grid[ty * this.width + tx] === FogState.VISIBLE;
  }

  getExploredRatio(team: number): number {
    return (this.teams.get(team)?.exploredCount ?? 0) / (this.empty.length || 1);
  }

  getPlayerExploredRatio(playerId: PlayerId): number {
    return (this.players.get(playerId)?.exploredCount ?? 0) / (this.empty.length || 1);
  }
}
