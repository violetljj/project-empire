import { FogState, GAIA_PLAYER_ID, type PlayerId } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';

interface PlayerSight {
  player: SimPlayerState;
  personalMemory: Uint8Array;
  grid: Uint8Array;
  coverage: Uint32Array;
  recipients: PlayerSight[];
  exploredCount: number;
}

interface SightSource {
  seenOnUpdate: number;
  x: number;
  y: number;
  radius: number;
  owner: PlayerSight;
}

/** Players remember their allies' discoveries, but can relay only their own observations. */
export class FogOfWarSystem {
  private readonly players = new Map<PlayerId, PlayerSight>();
  private readonly teams = new Map<number, PlayerSight>();
  private readonly sources = new Map<number, SightSource>();
  private updateNumber = 0;
  private readonly discWidths = new Map<number, number[]>();
  private readonly empty: Uint8Array;

  constructor(readonly width: number, readonly height: number, players: readonly SimPlayerState[]) {
    this.empty = new Uint8Array(width * height);
    for (const player of [...players].sort((a, b) => a.playerId - b.playerId)) {
      const sight: PlayerSight = { player, personalMemory: new Uint8Array(this.empty.length),
        grid: new Uint8Array(this.empty.length), coverage: new Uint32Array(this.empty.length), recipients: [], exploredCount: 0 };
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

    // An alliance change alters which viewers receive every existing source.
    // Keep explored terrain, then rebuild live coverage with the new recipients.
    if (changed) {
      this.sources.clear();
      for (const viewer of this.players.values()) {
        viewer.coverage.fill(0);
        for (let i = 0; i < viewer.grid.length; i++) {
          if (viewer.grid[i] === FogState.VISIBLE) viewer.grid[i] = FogState.EXPLORED;
        }
      }
    }

    const update = ++this.updateNumber;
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
      count++;
      const old = this.sources.get(entity.id);
      if (old) {
        old.seenOnUpdate = update;
        if (old.owner === owner && old.x === x && old.y === y && old.radius === radius) continue;
        this.coverDisc(old, false);
        old.x = x;
        old.y = y;
        old.owner = owner;
        old.radius = radius;
        this.coverDisc(old, true);
      } else {
        const source = { x, y, radius, owner, seenOnUpdate: update };
        this.sources.set(entity.id, source);
        this.coverDisc(source, true);
      }
    }
    if (count === this.sources.size) return;
    for (const [id, source] of this.sources) {
      if (source.seenOnUpdate === update) continue;
      this.coverDisc(source, false);
      this.sources.delete(id);
    }
  }

  private coverDisc({ x, y, radius, owner }: SightSource, add: boolean): void {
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
      if (add) owner.personalMemory.fill(1, start, end + 1);
      for (const viewer of owner.recipients) {
        if (add) {
          for (let i = start; i <= end; i++) {
            if (viewer.coverage[i]!++ > 0) continue;
            if (viewer.grid[i] === FogState.UNEXPLORED) viewer.exploredCount++;
            viewer.grid[i] = FogState.VISIBLE;
          }
        } else {
          for (let i = start; i <= end; i++) {
            if (--viewer.coverage[i]! === 0) viewer.grid[i] = FogState.EXPLORED;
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
