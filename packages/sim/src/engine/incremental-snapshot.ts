import { FogState, GAIA_PLAYER_ID, type EntityDef, type EntityId, type EntityRenderState, type PlayerId,
  type RenderSnapshot, type Vec2i } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import type { EngineState } from './engine-state.js';
import { collectEntityHud, finishRenderFrame, fogAt, projectRenderEntity, renderFrame, renderFriendly,
  renderInteractTarget, renderStateHash, renderVisible, type ClientRenderDecorations, type RenderFrame } from './snapshot-builder.js';

export interface IncrementalRenderSnapshot extends ClientRenderDecorations {
  /** A full baseline after attachment or a change of viewer. Otherwise entities are upserts. */
  full: boolean;
  snapshot: RenderSnapshot;
  removed: EntityId[];
}

function samePoints(a: readonly Vec2i[] | undefined, b: readonly Vec2i[] | undefined): boolean {
  const length = a?.length ?? 0;
  if (length !== (b?.length ?? 0)) return false;
  for (let i = 0; i < length; i++) if (a![i]!.x !== b![i]!.x || a![i]!.y !== b![i]!.y) return false;
  return true;
}

function sameProduction(queue: SimEntity['productionQueue'], previous: EntityRenderState['productionQueue']): boolean {
  if (queue.length !== (previous?.length ?? 0)) return false;
  for (let i = 0; i < queue.length; i++) {
    const a = queue[i]!, b = previous![i]!;
    if (a.kind !== b.kind || a.id !== b.id || a.branchId !== b.branchId ||
        ('branchId' in a) !== ('branchId' in b) ||
        a.progressTicks !== b.progressTicks || a.totalTicks !== b.totalTicks) return false;
  }
  return true;
}

function unchanged(frame: RenderFrame, e: SimEntity, def: EntityDef, owner: SimPlayerState | undefined,
  friendly: boolean, visibility: number, old: EntityRenderState, activeGatherers: number | undefined): boolean {
  if (old.x !== e.x || old.y !== e.y || old.hp !== e.hp || old.action !== e.action ||
      old.facingMilliDeg !== e.facingMilliDeg || old.ownerId !== e.ownerId || old.defId !== e.defId ||
      old.resourceRemaining !== e.resourceRemaining || old.activeGatherers !== activeGatherers ||
      old.maxHp !== e.maxHp || old.z !== e.z || old.age !== (owner?.age ?? 'dark') ||
      old.archStyle !== (owner?.archStyle ?? 'generic')) return false;
  if (old.stance !== e.stance || old.formation !== e.formation || old.carryType !== e.carryType ||
      old.carryAmount !== e.carryAmount || old.garrisonCount !== e.garrisonedIds.length ||
      old.gateLocked !== e.gateLocked || old.gateOpen !== e.gateOpen || old.townBellActive !== e.townBellActive ||
      old.veteranRank !== e.veteranRank || old.chargeReady !== e.chargeReady || old.bracing !== e.bracing ||
      old.convertingTargetId !== e.convertTargetId || old.abilityCooldownTicks !== (e.abilityCooldownTicks ?? 0) ||
      old.rallyX !== e.rallyPoint?.x || old.rallyY !== e.rallyPoint?.y ||
      old.mountedOnWallId !== e.mountedOnWallId || old.attackCooldownTicks !== (e.attackCooldownTicks > 0 ? e.attackCooldownTicks : undefined) ||
      old.resourceFelled !== (e.resourceFelled || undefined) ||
      old.stakeSlowed !== ((e.stakeSlowTicks ?? 0) > 0 || undefined) ||
      old.frozenLocked !== (e.frozenLocked || undefined) ||
      old.interactTargetId !== renderInteractTarget(frame, e)) return false;

  const construction = def.kind === 'building' ? e.isComplete ? 1 : e.constructionWorkDone / Math.max(1, e.constructionWorkTotal) : undefined;
  const ability = old.activeAbility;
  const waystation = def.isTradeWaystation && visibility === FogState.VISIBLE;
  const showOrders = def.kind === 'unit' && (frame.observer || (frame.viewer && friendly));
  return old.constructionProgress === construction && old.influenceBonusPct === frame.influence.get(e.id) &&
    old.resourceInitial === def.resourceNode?.initialAmount && old.maxGatherers === def.resourceNode?.maxGatherers &&
    old.footprintTilesX === def.footprint.tilesX && old.footprintTilesY === def.footprint.tilesY &&
    old.radiusMilli === def.footprint.radiusMilli && old.kind === def.kind &&
    old.villagerRole === (def.tags.includes('villager') ? e.villagerRole ?? 'idle' : undefined) &&
    old.tradeCargoResource === (def.tags.includes('trade') ? e.tradeCargoResource ?? 'gold' : undefined) &&
    old.guardTargetId === (showOrders ? e.guardTargetId : undefined) &&
    old.tradeGoldCarried === (showOrders ? e.tradeGoldCarried : undefined) &&
    old.tradeHomeMarketId === (showOrders ? e.tradeHomeMarketId : undefined) &&
    old.tradeRemoteMarketId === (showOrders ? e.tradeRemoteMarketId : undefined) &&
    old.wildlifeEnraged === (def.wildlifeBehavior ? e.wildlifeEnraged === true : undefined) &&
    old.rallyTargetEntityId === (frame.observer || e.ownerId === frame.viewerPlayerId ? e.rallyTargetEntityId : undefined) &&
    old.landmarkAgeTarget === (friendly || visibility === FogState.VISIBLE ? e.landmarkAgeTarget : undefined) &&
    (!old.landmarkAgeTarget || old.landmarkBranchId === e.landmarkBranchId) &&
    old.waystationOwnerId === (waystation ? e.waystationOwnerId : undefined) &&
    old.waystationCaptureProgress === (waystation ? (e.waystationCaptureProgress ?? 0) / 100 : undefined) &&
    (!def.tags.includes('sacred_site') || (old.sacredOwnerId === e.sacredOwnerId &&
      old.sacredCaptureProgress === (e.sacredCaptureProgress ?? 0) / 100)) &&
    ability?.id === (e.activeAbilityId || undefined) && (!ability || ability.remainingTicks === e.activeAbilityTicks) &&
    old.turretUpgrade === (e.turretUpgrade || undefined) && old.pendingTurretUpgrade === (e.pendingTurretUpgrade || undefined) &&
    old.turretUpgradeProgress === (e.pendingTurretUpgrade ? (e.turretUpgradeTicks ?? 0) / Math.max(1, e.turretUpgradeTotalTicks ?? 1) : undefined) &&
    old.stealthed === (e.stealthed || undefined) && sameProduction(e.productionQueue, old.productionQueue);
}

function queuedPath(frame: RenderFrame, e: SimEntity, def: EntityDef, prior?: Vec2i[]): Vec2i[] | undefined {
  if (def.kind !== 'unit' || (!frame.observer && e.ownerId !== frame.viewerPlayerId) || !e.commandQueue.length) return;
  let count = 0, changed: Vec2i[] | undefined;
  for (let i = 0; i < Math.min(e.commandQueue.length, 12); i++) {
    const order = e.commandQueue[i]!;
    let point: Vec2i | undefined;
    if ('targetId' in order) {
      const target = frame.engine.entities.get(order.targetId);
      if (!target) continue;
      const targetDef = frame.engine.getDefForEntity(target);
      const owner = frame.engine.players.get(target.ownerId), fog = fogAt(frame, target);
      if (renderVisible(frame, target, targetDef, renderFriendly(frame, owner), fog)) point = target;
    } else point = order.facingMilliDeg !== undefined && order.slot ? order.slot : order;
    if (!point) continue;
    const old = prior?.[count];
    if (!changed && (old?.x !== point.x || old.y !== point.y)) changed = prior?.slice(0, count) ?? [];
    changed?.push({ x: point.x, y: point.y });
    count++;
  }
  return count ? changed ?? (prior!.length === count ? prior : prior!.slice(0, count)) : undefined;
}

function currentRoute(frame: RenderFrame, e: SimEntity, queued: boolean): readonly Vec2i[] | undefined {
  if (frame.showRoutes && e.waypoints.length) return e.waypoints;
  if (!frame.client || e.ownerId !== frame.viewerPlayerId || !queued) return;
  // Match the worker's UI route head without scanning the full render roster.
  if (e.attackMoveTarget) return [e.attackMoveTarget];
  const targetId = (e.action === 'moving' ? undefined : renderInteractTarget(frame, e)) ?? e.targetEntityId ?? e.gatherTargetId;
  if (targetId === undefined) {
    const end = e.waypoints.at(-1);
    return end ? [end] : undefined;
  }
  const target = frame.engine.entities.get(targetId);
  return target && target.action !== 'dead' && target.garrisonedInId === undefined &&
    (target.ownerId === frame.viewerPlayerId || fogAt(frame, target) === FogState.VISIBLE) ? [target] : undefined;
}

function decorate(frame: RenderFrame, e: SimEntity, def: EntityDef, rendered: EntityRenderState,
  decorations: ClientRenderDecorations): void {
  if (rendered.kind === 'resource' && rendered.action === 'idle' && !rendered.tradeCargoResource && !rendered.queuedWaypoints?.length) return;
  if (def.kind === 'unit' && e.tacticalFormation) (decorations.activeFormations ??= new Map()).set(e.id, e.tacticalFormation);
  if (e.ownerId === frame.viewerPlayerId && frame.engine.registry.getEntity(e.defId).tags.includes('transport') && def.garrison?.capacity !== undefined)
    (decorations.garrisonCapacities ??= new Map()).set(e.id, def.garrison.capacity);
  if (rendered.tradeCargoResource && (e.tradeGoldCarried ?? 0) > 0) (decorations.loadedTradeCartIds ??= new Set()).add(e.id);
}

function plainResource(def: EntityDef, e: SimEntity, owner?: SimPlayerState): boolean {
  return !owner && e.ownerId === GAIA_PLAYER_ID && def.kind === 'resource' && !def.wildlifeBehavior &&
    !def.isTradeWaystation && !def.tags.includes('sacred_site') && !def.tags.includes('villager') && !def.tags.includes('trade');
}

/** Neutral terrain resources have no per-player definition or derived paths.
 * Compare their direct mutable fields and leave uncommon states to the general projector. */
function stableResource(e: SimEntity, old: EntityRenderState, frame: RenderFrame, activeGatherers: number): boolean {
  return e.ownerId === GAIA_PLAYER_ID && old.defId === e.defId &&
    e.action === 'idle' && old.action === 'idle' && !e.stealthed && !old.stealthed &&
    old.x === e.x && old.y === e.y && old.z === e.z && old.facingMilliDeg === e.facingMilliDeg &&
    old.hp === e.hp && old.maxHp === e.maxHp && old.stance === e.stance && old.formation === e.formation &&
    old.resourceRemaining === e.resourceRemaining && (old.activeGatherers === undefined || old.activeGatherers === activeGatherers) &&
    old.resourceFelled === (e.resourceFelled || undefined) && old.carryType === e.carryType && old.carryAmount === e.carryAmount &&
    old.garrisonCount === e.garrisonedIds.length && old.gateLocked === e.gateLocked && old.gateOpen === e.gateOpen &&
    old.townBellActive === e.townBellActive && old.chargeReady === e.chargeReady && old.bracing === e.bracing &&
    old.veteranRank === e.veteranRank && old.convertingTargetId === e.convertTargetId && old.mountedOnWallId === e.mountedOnWallId &&
    old.rallyX === e.rallyPoint?.x && old.rallyY === e.rallyPoint?.y &&
    old.rallyTargetEntityId === (frame.observer || e.ownerId === frame.viewerPlayerId ? e.rallyTargetEntityId : undefined) &&
    old.attackCooldownTicks === (e.attackCooldownTicks > 0 ? e.attackCooldownTicks : undefined) &&
    old.abilityCooldownTicks === (e.abilityCooldownTicks ?? 0) && old.stakeSlowed === ((e.stakeSlowTicks ?? 0) > 0 || undefined) &&
    old.frozenLocked === (e.frozenLocked || undefined) && !e.productionQueue.length && !old.productionQueue &&
    (!frame.showRoutes || !e.waypoints.length) && !old.waypoints && !e.turretUpgrade && !old.turretUpgrade &&
    !e.pendingTurretUpgrade && !old.pendingTurretUpgrade && !e.activeAbilityId && !old.activeAbility &&
    !e.landmarkAgeTarget && !old.landmarkAgeTarget && old.influenceBonusPct === frame.influence.get(e.id);
}

interface Published { entity: EntityRenderState; generation: number; plainResource: boolean }

/** Cache render records per recipient. A delta is computed only when its packet can be published. */
export class IncrementalSnapshot {
  private readonly records = new Map<EntityId, Published>();
  private readonly gathering = new Map<EntityId, number>();
  private generation = 0;
  private viewer?: PlayerId;
  private client = false;

  read(engine: SimEngine, state: EngineState, viewer: PlayerId, debug: boolean, reset: boolean, client: boolean): IncrementalRenderSnapshot {
    const full = reset || this.viewer !== viewer || this.client !== client || !engine.entities.idsInInsertionOrder;
    this.viewer = viewer;
    this.client = client;
    if (full) this.records.clear();
    const generation = ++this.generation;
    const frame = renderFrame(engine, state, viewer, debug, client);
    const upserts: EntityRenderState[] = [], removed: EntityId[] = [];
    const decorations: ClientRenderDecorations = {};
    const roster = engine.entities.idsInInsertionOrder ? engine.entities.roster.liveEntities : engine.entities.values();
    const gathering = this.gathering;
    gathering.clear();
    for (const worker of engine.entities.roster.liveGatherers) {
      const target = worker.gatherTargetId;
      if (target !== undefined && worker.garrisonedInId === undefined && (worker.action === 'gathering' || worker.action === 'returning'))
        gathering.set(target, (gathering.get(target) ?? 0) + 1);
    }
    let visited = 0;
    for (const e of roster) {
      if (e.action === 'dead') continue;
      const cached = this.records.get(e.id), old = cached?.entity;
      if (cached?.plainResource && e.sacredOwnerId === undefined && e.waystationOwnerId === undefined &&
          stableResource(e, cached.entity, frame, gathering.get(e.id) ?? 0)) {
        if (frame.observer || ((e.garrisonedInId === undefined || e.mountedOnWallId !== undefined) && fogAt(frame, e) >= FogState.EXPLORED)) {
          cached.generation = generation;
          visited++;
        }
        continue;
      }
      const owner = engine.players.get(e.ownerId);
      const def = engine.getDefForEntity(e);
      if (owner || e.sacredOwnerId !== undefined || e.waystationOwnerId !== undefined) collectEntityHud(frame, e, def, owner);
      const fog = fogAt(frame, e), friendly = renderFriendly(frame, owner);
      if (!renderVisible(frame, e, def, friendly, fog)) continue;
      visited++;
      const queued = queuedPath(frame, e, def, old?.queuedWaypoints);
      const route = currentRoute(frame, e, !!queued);
      const gatherers = def.resourceNode ? frame.gatherers.countAt(e.id) : undefined;
      let rendered: EntityRenderState;
      if (cached && queued === old!.queuedWaypoints && samePoints(route, old!.waypoints) &&
          unchanged(frame, e, def, owner, friendly, fog, old!, gatherers)) {
        cached.generation = generation;
        rendered = cached.entity;
      } else {
        rendered = projectRenderEntity(frame, e, def, owner, friendly, fog, queued, route);
        this.records.set(e.id, { entity: rendered, generation, plainResource: plainResource(def, e, owner) });
        upserts.push(rendered);
      }
      if (client) decorate(frame, e, def, rendered, decorations);
    }
    if (visited !== this.records.size) {
      for (const [id, cached] of this.records) if (cached.generation !== generation) {
        this.records.delete(id);
        removed.push(id);
      }
    }
    return { full, removed, ...decorations, snapshot: finishRenderFrame(frame, upserts, renderStateHash(engine, state), true) };
  }
}
