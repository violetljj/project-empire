import {
  FogState, GAIA_PLAYER_ID, type EntityDef, type EntityId, type PlayerId, type VisibleEntityView,
} from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { diplomacyObservations, type DiplomacyObservation } from '../ai/diplomacy-agent.js';
import { visibleAttackers } from '../systems/combat.js';
import { alliedFlares, getStance, isHostile, isMutualAlly } from '../systems/diplomacy.js';
import { createStealthQuery, tacticsObservation } from '../systems/tactics-m10b.js';
import { isInsideGarrison } from '../systems/wall-battlements.js';
import type { SimEntity, SimPlayerView } from '../types.js';
import type { EngineState } from './engine-state.js';

function observed(e: SimEntity, remembered = false): VisibleEntityView {
  return {
    id: e.id, defId: e.defId, ownerId: e.ownerId, x: e.x, y: e.y,
    hp: remembered ? e.maxHp : e.hp, maxHp: e.maxHp, action: remembered ? 'idle' : e.action,
    resourceRemaining: remembered ? undefined : e.resourceRemaining,
    constructionProgress: remembered || e.isComplete ? 1 : e.constructionWorkDone / Math.max(1, e.constructionWorkTotal),
  };
}

function isMapObjective(def: EntityDef): boolean {
  return !!def.isTradeWaystation || def.tags.includes('sacred_site') || def.tags.includes('neutral_market');
}

function tileIndex(e: SimEntity, width: number): number {
  return milliToTile(e.y) * width + milliToTile(e.x);
}

function indexById(list: readonly { id: EntityId }[], id: EntityId): number {
  let low = 0, high = list.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (list[mid]!.id < id) low = mid + 1;
    else high = mid;
  }
  return low;
}

function mergeById<T extends { id: EntityId }>(base: readonly T[], extra: readonly T[]): readonly T[] {
  if (!extra.length) return base;
  if (!base.length) return extra;
  if (base[base.length - 1]!.id < extra[0]!.id) return base.concat(extra);
  if (extra[extra.length - 1]!.id < base[0]!.id) return extra.concat(base);
  // Both sources are disjoint and already ID-ordered; insertions would shift a growing tail.
  const merged: T[] = [];
  let i = 0, j = 0;
  while (i < base.length && j < extra.length) {
    merged.push(base[i]!.id < extra[j]!.id ? base[i++]! : extra[j++]!);
  }
  while (i < base.length) merged.push(base[i++]!);
  while (j < extra.length) merged.push(extra[j++]!);
  return merged;
}

interface StaticObservation {
  entity: SimEntity;
  defId: string;
  tile: number;
  view?: VisibleEntityView;
}

interface PlayerStaticCache {
  revision: number;
  exploredCount: number;
  visible: readonly VisibleEntityView[];
}

/** Share the tile index across viewers. Each player remembers only their own explored resources. */
class StaticResourceViews {
  private readonly entries = new Map<EntityId, StaticObservation>();
  private readonly tiles = new Map<number, Set<EntityId>>();
  private readonly players = new Map<PlayerId, PlayerStaticCache>();
  readonly owned: SimEntity[] = [];
  private revision = -1;

  refresh(engine: SimEngine): void {
    const revision = engine.entities.staticResourceMutationVersion;
    if (this.revision === revision) return;
    const changes = engine.entities.staticResourceChangesSince(this.revision);
    if (changes) {
      for (const id of changes) {
        const entity = engine.entities.get(id);
        this.index(engine, id, entity && engine.entities.isLiveStaticResource(entity) ? entity : undefined);
      }
    } else {
      this.entries.clear();
      this.tiles.clear();
      this.owned.length = 0;
      for (const entity of engine.entities.roster.liveStaticResources) {
        if (entity.action !== 'dead') this.index(engine, entity.id, entity);
      }
    }
    this.revision = revision;
  }

  private index(engine: SimEngine, id: EntityId, entity?: SimEntity): void {
    const before = this.entries.get(id);
    const tile = entity ? tileIndex(entity, engine.map.width) : -1;
    if (before && before.entity === entity && before.defId === entity.defId &&
        before.tile === tile && entity.ownerId === GAIA_PLAYER_ID) return;
    if (before) {
      const bucket = this.tiles.get(before.tile)!;
      bucket.delete(id);
      if (!bucket.size) this.tiles.delete(before.tile);
      this.entries.delete(id);
    }
    const at = indexById(this.owned, id);
    if (this.owned[at]?.id === id) {
      if (entity === this.owned[at] && entity.ownerId !== GAIA_PLAYER_ID) return;
      this.owned.splice(at, 1);
    }
    if (!entity) return;
    if (entity.ownerId !== GAIA_PLAYER_ID) {
      this.owned.splice(at, 0, entity);
      return;
    }
    if (isMapObjective(engine.getDefForEntity(entity))) return;
    let bucket = this.tiles.get(tile);
    if (!bucket) this.tiles.set(tile, bucket = new Set());
    bucket.add(id);
    this.entries.set(id, { entity, defId: entity.defId, tile });
  }

  private observe(engine: SimEngine, fog: Uint8Array, id: EntityId): VisibleEntityView | undefined {
    const node = this.entries.get(id);
    if (!node || (fog[node.tile] ?? FogState.UNEXPLORED) === FogState.UNEXPLORED) return;
    const e = node.entity;
    engine.entities.observeStaticStock(e);
    if (e.action === 'dead' || e.garrisonedInId !== undefined || (e.resourceRemaining ?? 0) <= 0) return;
    const v = node.view;
    const progress = e.isComplete ? 1 : e.constructionWorkDone / Math.max(1, e.constructionWorkTotal);
    if (v && v.x === e.x && v.y === e.y && v.resourceRemaining === e.resourceRemaining && v.action === e.action && v.hp === e.hp &&
        v.maxHp === e.maxHp && v.constructionProgress === progress) return v;
    return node.view = Object.freeze(observed(e));
  }

  forPlayer(engine: SimEngine, playerId: PlayerId, fog: Uint8Array): readonly VisibleEntityView[] {
    const exploredCount = engine.fog.getPlayerExploredCount(playerId);
    const cache = this.players.get(playerId);
    if (cache?.revision === this.revision && cache.exploredCount === exploredCount) return cache.visible;

    const changes = cache && engine.entities.staticResourceChangesSince(cache.revision);
    let visible: readonly VisibleEntityView[];
    if (!cache || !changes) {
      const discovered: VisibleEntityView[] = [];
      for (const e of engine.entities.roster.liveStaticResources) {
        const view = this.observe(engine, fog, e.id);
        if (view) discovered.push(view);
      }
      visible = Object.freeze(discovered);
    } else {
      const explored = engine.fog.getPlayerExploredTiles(playerId);
      for (let i = cache.exploredCount; i < exploredCount; i++) {
        const bucket = this.tiles.get(explored[i]!);
        if (bucket) for (const id of bucket) changes.add(id);
      }
      let updated: VisibleEntityView[] | undefined;
      for (const id of changes) {
        const view = this.observe(engine, fog, id);
        const current = updated ?? cache.visible;
        const index = indexById(current, id);
        const existing = current[index]?.id === id ? current[index] : undefined;
        if (view === existing) continue;
        updated ??= cache.visible.slice();
        if (view && existing) updated[index] = view;
        else if (view) updated.splice(index, 0, view);
        else updated.splice(index, 1);
      }
      visible = updated ? Object.freeze(updated) : cache.visible;
    }
    this.players.set(playerId, { revision: this.revision, exploredCount, visible });
    return visible;
  }
}

const staticViews = new WeakMap<SimEngine, StaticResourceViews>();

export function campaignArmyCount(engine: SimEngine, playerId: PlayerId): number {
  let count = 0;
  for (const unit of engine.entities.roster.militaryUnits) {
    if (unit.ownerId === playerId && unit.action !== 'dead' && unit.hp > 0) count++;
  }
  return count;
}

export function getPlayerView(engine: SimEngine, state: EngineState, playerId: PlayerId): SimPlayerView & DiplomacyObservation {
  const player = engine.players.get(playerId);
  if (!player) throw new Error(`Unknown playerId: ${playerId}`);
  const fogGrid = engine.fog.getPlayerGrid(playerId);
  const visible = createStealthQuery(engine);
  const ownEntities: VisibleEntityView[] = [];
  const visibleEnemies: VisibleEntityView[] = [];
  const dynamicResources: VisibleEntityView[] = [];
  const visibleObjectives: VisibleEntityView[] = [];
  const { liveEntities, liveActors, mapObjectives } = engine.entities.roster;
  const width = engine.map.width;
  let statics = staticViews.get(engine);
  if (!statics) staticViews.set(engine, statics = new StaticResourceViews());
  statics.refresh(engine);

  const actors = playerId === GAIA_PLAYER_ID ? liveEntities : mergeById(liveActors, statics.owned);
  for (const e of actors) {
    if (e.action === 'dead' || isInsideGarrison(e)) continue;
    const def = engine.getDefForEntity(e);
    let list: VisibleEntityView[];
    if (e.ownerId === playerId) {
      list = ownEntities;
    } else {
      const fog = fogGrid[tileIndex(e, width)] ?? FogState.UNEXPLORED;
      if (fog === FogState.UNEXPLORED) continue;
      const live = fog === FogState.VISIBLE;
      if (e.ownerId === GAIA_PLAYER_ID) {
        if (isMapObjective(def) || (def.wildlifeBehavior && !e.resourceFelled && !live)) continue;
        if (live && def.wildlifeBehavior?.temperament === 'aggressive') list = visibleEnemies;
        else if ((e.resourceRemaining ?? 0) > 0 || (live && def.tags.includes('relic'))) list = dynamicResources;
        else continue;
      } else {
        const owner = engine.players.get(e.ownerId);
        if (!live || !owner || !isHostile(player, owner) || def.tags.includes('herdable') ||
            (e.stealthed && !visible(player, e))) continue;
        list = visibleEnemies;
      }
    }
    const item = observed(e);
    if (list === ownEntities && def.kind === 'unit') {
      if (def.gatherer) {
        item.workTargetId = e.action === 'returning' ? e.dropOffTargetId
          : e.action === 'building' ? e.targetEntityId : e.gatherTargetId;
        item.carryType = e.carryType;
        item.carryAmount = e.carryAmount;
      }
      if (def.combat) item.attackCooldownTicks = e.attackCooldownTicks;
    }
    if (e.turretUpgrade || e.pendingTurretUpgrade || e.stealthed) Object.assign(item, tacticsObservation(e));
    if (list !== dynamicResources && def.tags.includes('trade')) item.tradeCargoResource = e.tradeCargoResource ?? 'gold';
    list.push(item);
  }

  // An explored landmark remains known even if it died beyond sight. Only current sight reveals a waystation owner.
  for (const e of mapObjectives) {
    if (e.ownerId !== GAIA_PLAYER_ID || e.ownerId === playerId) continue;
    const def = engine.getDefForEntity(e);
    const sacred = def.tags.includes('sacred_site');
    const fog = fogGrid[tileIndex(e, width)] ?? FogState.UNEXPLORED;
    if (fog === FogState.UNEXPLORED && !(sacred && state.victoryCountdown?.kind === 'sacred_sites')) continue;
    const live = fog === FogState.VISIBLE;
    if (def.wildlifeBehavior && !e.resourceFelled && !live) continue;
    if (live && (e.action === 'dead' || e.garrisonedInId !== undefined)) continue;
    const item = observed(e, !live);
    if (sacred) {
      item.sacredOwnerId = e.sacredOwnerId;
      item.sacredCaptureProgress = (e.sacredCaptureProgress ?? 0) / 100;
    }
    if (live && def.isTradeWaystation) {
      item.waystationOwnerId = e.waystationOwnerId;
      item.waystationCaptureProgress = (e.waystationCaptureProgress ?? 0) / 100;
    }
    visibleObjectives.push(item);
  }

  const otherPlayers = [...engine.players.values()]
    .filter(other => other.playerId !== playerId && other.playerId !== GAIA_PLAYER_ID)
    .sort((a, b) => a.playerId - b.playerId)
    .map(other => ({
      playerId: other.playerId, civId: other.civId, team: other.team, age: other.age,
      score: other.score, defeated: other.defeated,
      ourStance: getStance(player, other.playerId), theirStance: getStance(other, playerId),
    }));

  return {
    tick: engine.tick,
    playerId,
    playerTeam: player.team,
    civId: player.civId,
    age: player.age,
    resources: { ...player.resources },
    population: player.population,
    populationCap: player.populationCap,
    prestige: player.prestige ?? 0,
    activeEdictId: player.activeEdictId,
    edictCooldownTicks: player.edictCooldownTicks ?? 0,
    economicPolicyId: player.economicPolicyId,
    policyCooldownTicks: player.policyCooldownTicks ?? 0,
    doctrineId: player.doctrineId,
    prosperityScore: player.prosperityScore ?? 0,
    prosperityTier: player.prosperityTier ?? 0,
    researchedTechIds: [...player.researchedTechIds].sort(),
    chosenAgeBranches: { ...player.chosenAgeBranches },
    mapWidth: engine.map.width,
    mapHeight: engine.map.height,
    ownEntities,
    ...(player.campaignDirective && {
      campaignDirective: { ...player.campaignDirective },
      campaignArmyCount: campaignArmyCount(engine, playerId),
    }),
    militaryDelegated: player.isAI || (!!player.autopilotEnabled && player.autopilotMode !== 'economy'),
    diplomacyLocked: state.diplomacyLocked,
    otherPlayers,
    ...(!state.diplomacyLocked && otherPlayers.length >= 2 && {
      [diplomacyObservations]: { ownScore: player.score, visibleAttackers: visibleAttackers(player, engine.tick) },
    }),
    alliedPlayerIds: [...engine.players.values()]
      .filter(other => other.playerId !== playerId && !other.defeated && isMutualAlly(player, other))
      .map(other => other.playerId)
      .sort((a, b) => a - b),
    alliedFlares: alliedFlares(engine, state, player),
    visibleEnemies,
    visibleResources: playerId === GAIA_PLAYER_ID ? dynamicResources : mergeById(statics.forPlayer(engine, playerId, fogGrid), dynamicResources),
    visibleObjectives,
    victoryCountdown: state.victoryCountdown && { ...state.victoryCountdown },
    exploredRatio: engine.fog.getPlayerExploredRatio(playerId),
    ...state.seasons?.snapshot(),
    ...(state.replayRules.treatyMinutes ? { treatyRemainingTicks: state.treatyRemainingTicks } : {}),
    ...(state.replayRules.startingAge ? { startingAge: state.replayRules.startingAge } : {}),
    ...(state.replayRules.startingResourcesMode ? { startingResourcesMode: state.replayRules.startingResourcesMode } : {}),
  };
}
