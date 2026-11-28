import { FogState, GAIA_PLAYER_ID, type DiplomaticStance, type PlayerId, type RevealMode } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';
import { highGroundSight } from './tactics-m10b.js';
import { isInsideGarrison } from './wall-battlements.js';

/** The sim exposes its diplomacy maps, so direct writes must also invalidate shared vision. */
export class VersionedDiplomacy extends Map<PlayerId, DiplomaticStance> {
  revision = 0;

  constructor(initial?: ReadonlyMap<PlayerId, DiplomaticStance>) {
    super();
    if (initial) for (const [id, stance] of initial) super.set(id, stance);
  }

  override set(id: PlayerId, stance: DiplomaticStance): this {
    if (this.get(id) !== stance) {
      super.set(id, stance);
      this.revision++;
    }
    return this;
  }

  override delete(id: PlayerId): boolean {
    const removed = super.delete(id);
    if (removed) this.revision++;
    return removed;
  }

  override clear(): void {
    if (this.size) this.revision++;
    super.clear();
  }
}

interface PlayerSight {
  player: SimPlayerState;
  personalMemory: Uint8Array;
  grid: Uint8Array;
  coverage: Uint32Array;
  recipients: PlayerSight[];
  exploredTiles: number[];
  diplomacy?: ReadonlyMap<PlayerId, DiplomaticStance>;
  diplomacyRevision?: number;
  defeated?: boolean;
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
  private alwaysVisible = false;

  constructor(readonly width: number, readonly height: number, players: readonly SimPlayerState[],
    private readonly elevation?: readonly number[]) {
    this.empty = new Uint8Array(width * height);
    for (const player of [...players].sort((a, b) => a.playerId - b.playerId)) {
      const sight: PlayerSight = { player, personalMemory: new Uint8Array(this.empty.length),
        grid: new Uint8Array(this.empty.length), coverage: new Uint32Array(this.empty.length), recipients: [], exploredTiles: [] };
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

  /** Initialize exploration before any observers have taken a PlayerView. */
  setInitialReveal(mode: RevealMode): void {
    if (mode === 'normal') return;
    this.alwaysVisible = mode === 'visible';
    for (const sight of this.players.values()) {
      for (let i = 0; i < sight.grid.length; i++) {
        if (sight.grid[i] !== FogState.UNEXPLORED) continue;
        sight.exploredTiles.push(i);
        sight.grid[i] = FogState.EXPLORED;
      }
      if (this.alwaysVisible) sight.grid.fill(FogState.VISIBLE);
    }
  }

  private refreshSharing(): void {
    let dirty = this.updateNumber === 0;
    for (const sight of this.players.values()) {
      const diplomacy = sight.player.diplomacy;
      const revision = diplomacy instanceof VersionedDiplomacy ? diplomacy.revision : undefined;
      // Callers may supply or replace a plain Map. Its entries still need checking on each update.
      if (sight.diplomacy !== diplomacy || sight.diplomacyRevision !== revision || sight.defeated !== sight.player.defeated ||
          (diplomacy !== undefined && revision === undefined)) dirty = true;
      sight.diplomacy = diplomacy;
      sight.diplomacyRevision = revision;
      sight.defeated = sight.player.defeated;
    }
    if (!dirty) return;
    let changed = false;
    this.teams.clear();
    for (const owner of this.players.values()) {
      const representative = this.teams.get(owner.player.team);
      if (!representative || (representative.player.defeated && !owner.player.defeated)) {
        this.teams.set(owner.player.team, owner);
      }
      for (const viewer of this.players.values()) {
        const sharing = !owner.player.defeated && !viewer.player.defeated &&
          (owner === viewer || isMutualAlly(owner.player, viewer.player));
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
                viewer.exploredTiles.push(i);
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
  }

  update(entities: Iterable<SimEntity>, playersById: ReadonlyMap<PlayerId, SimPlayerState>, registry: ContentRegistry): void {
    if (this.alwaysVisible) return;
    this.refreshSharing();
    const update = ++this.updateNumber;
    let count = 0;
    for (const entity of entities) {
      if (entity.ownerId === GAIA_PLAYER_ID && entity.waystationOwnerId === undefined) continue;
      if (entity.action === 'dead' || isInsideGarrison(entity)) continue;
      const ownerId = entity.waystationOwnerId ?? entity.ownerId;
      const owner = this.players.get(ownerId);
      if (!owner || owner.player.defeated) continue;
      const def = playersById.get(ownerId)?.resolvedDefs.get(entity.defId) ?? registry.entities.get(entity.defId);
      if (!def || def.visionRadiusTiles <= 0) continue;
      const x = milliToTile(entity.x), y = milliToTile(entity.y);
      const ground = this.elevation?.[y * this.width + x];
      const elevation = ground === undefined ? Math.trunc(entity.z / 750) : ground + Number(entity.mountedOnWallId !== undefined);
      const radius = def.visionRadiusTiles + highGroundSight(elevation);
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
            if (viewer.grid[i] === FogState.UNEXPLORED) viewer.exploredTiles.push(i);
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
    return (this.teams.get(team)?.exploredTiles.length ?? 0) / (this.empty.length || 1);
  }

  getPlayerExploredCount(playerId: PlayerId): number {
    return this.players.get(playerId)?.exploredTiles.length ?? 0;
  }

  /** The tiles first explored after a previous count occupy the suffix starting at that count. */
  getPlayerExploredTiles(playerId: PlayerId): readonly number[] {
    return this.players.get(playerId)?.exploredTiles ?? [];
  }

  getPlayerExploredRatio(playerId: PlayerId): number {
    return this.getPlayerExploredCount(playerId) / (this.empty.length || 1);
  }
}
