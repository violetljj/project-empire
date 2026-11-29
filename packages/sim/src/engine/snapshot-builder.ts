import {
  AGE_ORDER,
  FogState,
  REPLAY_SIMULATION_VERSION,
  SIM_TPS,
  type EntityDef,
  type EntityId,
  type FormationType,
  type EntityRenderState,
  type PlayerHudState,
  type PlayerId,
  type RenderSnapshot,
  type ReplayDocument,
  type ResourceBundle,
  type ResourceType,
  type Vec2i,
} from '@empire/contracts';
import { StateHasher, milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { paidBuildCost } from '../systems/civ-hooks.js';
import { hashCombatMotion, isSiegeProjectile, projectileChargeBonus } from '../systems/combat.js';
import { getStance, isMutualAlly, takeSnapshotEvents } from '../systems/diplomacy.js';
import { canGatherResource } from '../systems/economy.js';
import { currentInfluenceBonuses } from '../systems/influence.js';
import { hashProductionPayment } from '../systems/production.js';
import { effectiveMarketPrices, hashAutoShelter } from '../systems/trade-civic.js';
import { createStealthQuery, hashTacticsEntity, tacticsObservation } from '../systems/tactics-m10b.js';
import { bindStrategicIntent, type SimEntity, type SimPlayerState } from '../types.js';
import { isInsideGarrison } from '../systems/wall-battlements.js';
import type { EngineState } from './engine-state.js';
import { resolveQueuedWaypoint } from './order-queue.js';
import { addEntityPower, computePowerRatings, initialPowerRatings } from './power-rating.js';
import { getPlayerView as observePlayer } from './player-view.js';

export function getPlayerView(engine: SimEngine, state: EngineState, playerId: PlayerId) {
  const view = observePlayer(engine, state, playerId);
  const controller = engine.aiControllers.get(playerId);
  if (controller) {
    const tick = engine.tick;
    bindStrategicIntent(view, intent => {
      if (engine.tick === tick && engine.aiControllers.get(playerId) === controller) {
        engine.players.get(playerId)!.strategicIntent = { ...intent };
      }
    });
  }
  return view;
}

export function computeStateHash(engine: SimEngine, state: EngineState, visit?: (entity: SimEntity) => void,
  fast?: RenderStateHasher): number {
  const h = fast ?? new StateHasher();
  h.writeInt(engine.tick);
  h.writeInt(state.nextEntityId);
  h.writeInt(state.nextProjectileSeq);
  h.writeString(state.victoryMode);
  h.writeInt(state.diplomacyLocked ? 1 : 0);
  h.writeInt(state.gameOver ? 1 : 0);
  h.writeInt(state.marketPrices.food);
  h.writeInt(state.marketPrices.wood);
  h.writeInt(state.marketPrices.stone);
  h.writeInt(state.lastAttackAlertTick.size);
  if (state.recentFlares.length) {
    h.writeString('flares');
    h.writeInt(state.recentFlares.length);
    for (const { flare, recipients } of state.recentFlares) {
      h.writeInt(flare.tick);
      h.writeInt(flare.playerId);
      h.writeInt(flare.x);
      h.writeInt(flare.y);
      h.writeString(flare.intent);
      h.writeInt(flare.note === undefined ? -1 : flare.note.length);
      if (flare.note !== undefined) h.writeString(flare.note);
      h.writeInt(recipients.length);
      for (const playerId of recipients) h.writeInt(playerId);
    }
  }
  state.seasons?.hash(h);
  if (state.treatyRemainingTicks > 0) {
    h.writeString('treaty');
    h.writeInt(state.treatyRemainingTicks);
  }
  if (state.replayRules.revealMode && state.replayRules.revealMode !== 'normal') h.writeString(state.replayRules.revealMode);
  for (const region of [...state.lastAttackAlertTick.keys()].sort()) {
    h.writeString(region);
    h.writeInt(state.lastAttackAlertTick.get(region)!);
  }
  const countdown = state.victoryCountdown;
  h.writeString(countdown?.kind ?? '');
  if (countdown) {
    h.writeInt(countdown.ownerPlayerId);
    h.writeInt(countdown.ownerTeam);
    h.writeInt(countdown.remainingTicks);
    h.writeInt(countdown.totalTicks);
  }
  if (state.flags.instantBuild || state.flags.revealMode !== 'normal') {
    h.writeString('debug_set_flags');
    h.writeInt(state.flags.instantBuild ? 1 : 0);
    h.writeString(state.flags.revealMode);
  }
  const playerIds = Array.from(engine.players.keys()).sort((a, b) => a - b);
  for (const pid of playerIds) {
    const p = engine.players.get(pid)!;
    h.writeInt(p.playerId);
    h.writeInt(p.resources.food);
    h.writeInt(p.resources.wood);
    h.writeInt(p.resources.gold);
    h.writeInt(p.resources.stone);
    h.writeInt(p.population);
    h.writeString(p.age);
    h.writeInt(p.defeated ? 1 : 0);
    h.writeInt(p.autoReseedFarms ? 1 : 0);
    if (p.autoShelterVillagers) {
      h.writeString('auto_shelter');
      hashAutoShelter(h, p);
    }
    h.writeInt(p.autopilotEnabled ? 1 : 0);
    h.writeString(p.autopilotDifficulty ?? '');
    h.writeString(p.autopilotMode ?? 'full');
    const directive = p.campaignDirective;
    if (directive) {
      h.writeString('campaign_directive');
      h.writeString(directive.kind);
      h.writeInt(directive.x);
      h.writeInt(directive.y);
      h.writeInt(directive.radiusTiles);
      h.writeInt(directive.retreatLossPct);
      h.writeInt(directive.avoidCastles ? 1 : 0);
      h.writeInt(directive.issuedTick);
      h.writeInt(directive.initialArmyCount);
    }
    h.writeInt(p.civKillCounter ?? 0);
    if (p.civKillProgress?.size) {
      for (const id of [...p.civKillProgress.keys()].sort()) {
        h.writeString('kill_rule'); h.writeString(id); h.writeInt(p.civKillProgress.get(id)!);
      }
    }
    h.writeInt(p.civAttackBuffTicks ?? 0);
    h.writeInt(p.civAttackBuffPct ?? 0);
    h.writeInt(p.marketFeePercent ?? -1);
    h.writeInt(p.prestige ?? 0);
    h.writeString(p.activeEdictId ?? '');
    h.writeInt(p.activeEdictTicks ?? 0);
    h.writeInt(p.edictCooldownTicks ?? 0);
    h.writeString(p.economicPolicyId ?? '');
    h.writeInt(p.policyCooldownTicks ?? 0);
    h.writeString(p.doctrineId ?? '');
    h.writeInt(p.prosperityScore ?? 0);
    h.writeInt(p.prosperityTier ?? 0);
    for (const age of AGE_ORDER) h.writeString(p.chosenAgeBranches?.[age] ?? '');
    for (const otherId of playerIds) h.writeString(getStance(p, otherId));
    h.writeInt(p.researchedTechIds.size);
    for (const techId of [...p.researchedTechIds].sort()) h.writeString(techId);
  }
  const { liveEntities, liveStaticResources } = engine.entities.roster;
  let nextStatic = 0;
  for (const e of liveEntities) {
    const staticResource = liveStaticResources[nextStatic] === e;
    if (staticResource) nextStatic++;
    if (e.action === 'dead') continue;
    visit?.(e);
    h.writeInt(e.id);
    if (fast && staticResource) fast.writeResourceId(e.defId);
    else h.writeString(e.defId);
    h.writeInt(e.ownerId);
    h.writeInt(e.x);
    h.writeInt(e.y);
    h.writeInt(e.hp);
    h.writeInt(e.maxHp);
    if ((e.footprintTilesX ?? 1) > 1 || (e.footprintTilesY ?? 1) > 1) {
      h.writeString('span');
      h.writeInt(e.footprintTilesX ?? 1);
      h.writeInt(e.footprintTilesY ?? 1);
    }
    h.writeInt(e.carryAmount);
    h.writeInt(e.gatherAccumMilli);
    h.writeInt(e.resourceRemaining ?? -1);
    h.writeInt(e.resourceFelled ? 1 : 0);
    if (fast && staticResource && writeStaticEntityTail(fast, engine, state, e)) continue;
    writeEntityBeforeCombat(h, e, staticResource);
    hashCombatMotion(h, e);
    writeEntityAfterCombat(h, engine, state, e);
    state.motion.hashEntity(h, e, state.march.orders.get(e.id));
  }
  // In-flight shots may already differ before they cause any HP change.
  h.writeInt(engine.projectiles.length);
  for (const shot of engine.projectiles) {
    if (isSiegeProjectile(shot)) h.writeString('siege-shot');
    if (shot.ambush || shot.flankBonus) {
      h.writeString('tactical-shot');
      h.writeInt(shot.ambush ? 1 : 0);
      h.writeInt(shot.flankBonus ? 1 : 0);
    }
    h.writeInt(shot.id);
    h.writeString(shot.kind);
    h.writeInt(shot.ownerId);
    h.writeInt(shot.sourceEntityId);
    h.writeInt(shot.targetEntityId ?? -1);
    h.writeInt(shot.startX);
    h.writeInt(shot.startY);
    h.writeInt(projectileChargeBonus(shot));
    h.writeInt(shot.targetX);
    h.writeInt(shot.targetY);
    h.writeInt(shot.elapsedTicks);
    h.writeInt(shot.totalTicks);
    h.writeInt(shot.splashRadiusMilli);
    h.writeInt(shot.sourceElevation);
    h.writeInt(shot.friendlyFire ? 1 : 0);
    const classes = Object.keys(shot.damageByClass).sort();
    h.writeInt(classes.length);
    for (const cls of classes) {
      h.writeString(cls);
      h.writeInt(shot.damageByClass[cls]!);
    }
  }
  return h.digest();
}

function writeEntityBeforeCombat(h: StateHasher, e: SimEntity, staticResource: boolean): void {
  if (e.wildlifeHome) {
    h.writeInt(e.wildlifeHome.x);
    h.writeInt(e.wildlifeHome.y);
    h.writeInt(e.wildlifeEnraged ? 1 : 0);
    h.writeInt(e.wildlifeReturning ? 1 : 0);
  }
  if (e.transportLanding) {
    h.writeInt(e.transportLanding.x);
    h.writeInt(e.transportLanding.y);
  }
  h.writeString(e.action);
  if (e.frozenLocked) h.writeString('frozenLocked');
  if (!staticResource) hashTacticsEntity(h, e);
  h.writeInt(e.targetEntityId ?? -1);
  h.writeInt(e.explicitAttackTargetId ?? -1);
  if (e.guardTargetId !== undefined) {
    h.writeString('guard');
    h.writeInt(e.guardTargetId);
  }
  h.writeInt(e.commandQueue.length);
  for (const order of e.commandQueue) {
    h.writeString(order.kind);
    if ('targetId' in order) {
      h.writeInt(order.targetId);
    } else {
      h.writeInt(order.x);
      h.writeInt(order.y);
      h.writeString(order.formation ?? '');
      h.writeInt(order.slot?.x ?? -1);
      h.writeInt(order.slot?.y ?? -1);
      if (order.facingMilliDeg !== undefined) {
        h.writeString('lineFacing');
        h.writeInt(order.facingMilliDeg);
      }
    }
  }
  h.writeInt(e.gatherTargetId ?? -1);
  h.writeInt(e.dropOffTargetId ?? -1);
  h.writeInt(e.attackCooldownTicks);
  h.writeInt(e.killCount ?? 0);
  h.writeInt(e.veteranRank ?? 0);
  h.writeInt(e.chargeDistMilli ?? 0);
  h.writeInt(e.chargeReady ? 1 : 0);
  h.writeInt(e.bracing ? 1 : 0);
  h.writeString(e.activeAbilityId ?? '');
  h.writeInt(e.activeAbilityTicks ?? 0);
  h.writeInt(e.abilityCooldownTicks ?? 0);
  h.writeInt(e.convertTargetId ?? -1);
  h.writeInt(e.convertProgressTicks ?? 0);
  h.writeInt(e.convertCooldownTicks ?? 0);
  h.writeInt(e.attackGroundTarget?.x ?? -1);
  h.writeInt(e.attackGroundTarget?.y ?? -1);
}

function writeEntityAfterCombat(h: StateHasher, engine: SimEngine, state: EngineState, e: SimEntity): void {
  h.writeInt(e.carryingRelicId ?? -1);
  h.writeInt(e.relicCount ?? 0);
  h.writeInt(e.sacredOwnerId ?? -1);
  h.writeInt(e.sacredCapturingPlayerId ?? -1);
  h.writeInt(e.sacredCaptureProgress ?? 0);
  const paid = paidBuildCost(e);
  if (paid) {
    h.writeInt(paid.food);
    h.writeInt(paid.wood);
    h.writeInt(paid.gold);
    h.writeInt(paid.stone);
  }
  h.writeInt(e.garrisonedInId ?? -1);
  if (e.mountedOnWallId !== undefined) {
    h.writeString('wallTop');
    h.writeInt(e.mountedOnWallId);
  }
  h.writeInt(e.gateLocked ? 1 : 0);
  h.writeInt(e.gateOpen ? 1 : 0);
  h.writeInt(e.townBellActive ? 1 : 0);
  h.writeString(e.savedJob?.action ?? '');
  h.writeInt(e.savedJob?.targetId ?? -1);
  h.writeInt(e.tradeHomeMarketId ?? -1);
  h.writeInt(e.tradeRemoteMarketId ?? -1);
  h.writeString(e.tradeLeg ?? '');
  h.writeInt(e.tradeGoldCarried ?? 0);
  h.writeString(e.tradeCargoResource ?? 'gold');
  h.writeInt(e.waystationOwnerId ?? -1);
  h.writeInt(e.waystationCapturingPlayerId ?? -1);
  h.writeInt(e.waystationCaptureProgress ?? 0);
  h.writeString(e.landmarkAgeTarget ?? '');
  h.writeString(e.landmarkBranchId ?? '');
  if (e.landmarkAgeTarget !== undefined) {
    h.writeInt(e.isComplete ? 1 : 0);
    h.writeInt(e.constructionWorkDone);
    h.writeInt(e.constructionWorkTotal);
  }
  const garrisonOrder = state.garrisonOrders.get(e.id);
  h.writeInt(garrisonOrder?.buildingId ?? -1);
  h.writeInt(garrisonOrder?.revision ?? -1);
  h.writeInt(e.garrisonedIds.length);
  for (const occupant of e.garrisonedIds) h.writeInt(occupant);
  h.writeInt(e.productionQueue.length);
  for (const item of e.productionQueue) {
    h.writeString(item.kind);
    h.writeString(item.id);
    if (item.kind === 'age') h.writeString(item.branchId ?? '');
    h.writeInt(item.progressTicks);
    h.writeInt(item.totalTicks);
    hashProductionPayment(engine, e, item, h);
  }
}

const FNV_PRIME = 0x01000193;
const FNV_PRIME2 = Math.imul(FNV_PRIME, FNV_PRIME);
const FNV_PRIME4 = Math.imul(FNV_PRIME2, FNV_PRIME2);

interface HashRun { multiplier: number; lows: Int32Array }

/** FNV inputs that differ only above the low byte remain congruent mod 256
 * through each XOR. Replace a fixed byte run by one multiply and lookup. */
function hashRun(bytes: readonly number[]): HashRun {
  let multiplier = 1;
  for (let i = 0; i < bytes.length; i++) multiplier = Math.imul(multiplier, FNV_PRIME);
  const lows = Int32Array.from({ length: 256 }, (_, initial) => {
    let h = initial;
    for (const byte of bytes) h = Math.imul(h ^ byte, FNV_PRIME);
    return h;
  });
  return { multiplier, lows };
}

const missingIdRun = hashRun([255, 255, 255, 255]);
const resourceIdRuns = new Map<string, HashRun>();

class RenderStateHasher extends StateHasher {
  private value = 0x811c9dc5;
  writeResourceId(id: string): void {
    let run = resourceIdRuns.get(id);
    if (!run) {
      const input = new HashBytes();
      input.writeString(id);
      resourceIdRuns.set(id, run = hashRun(input.bytes));
    }
    this.append(run);
  }
  append(run: HashRun): void {
    this.value = (Math.imul(this.value & ~255, run.multiplier) + run.lows[this.value & 255]!) | 0;
  }
  override writeInt(value: number): void {
    const v = value | 0;
    if ((v >>> 8) === 0) this.value = Math.imul(this.value ^ v, FNV_PRIME4);
    else if (v === -1) this.append(missingIdRun);
    else {
      let h = Math.imul(this.value ^ (v & 255), FNV_PRIME);
      h = Math.imul(h ^ ((v >>> 8) & 255), FNV_PRIME);
      h = Math.imul(h ^ ((v >>> 16) & 255), FNV_PRIME);
      this.value = Math.imul(h ^ (v >>> 24), FNV_PRIME);
    }
  }
  override writeByte(value: number): void { this.value = Math.imul(this.value ^ (value & 255), FNV_PRIME); }
  override writeString(value: string): void {
    this.writeInt(value.length);
    for (let i = 0; i < value.length; i++) {
      const c = value.charCodeAt(i);
      if (c <= 255) this.value = Math.imul(this.value ^ c, FNV_PRIME2);
      else { this.writeByte(c); this.writeByte(c >>> 8); }
    }
  }
  override digest(): number { return this.value >>> 0; }
}

class HashBytes extends StateHasher {
  readonly bytes: number[] = [];
  firstString = -1;
  override writeInt(value: number): void {
    this.bytes.push(value & 255, (value >>> 8) & 255, (value >>> 16) & 255, value >>> 24);
  }
  override writeByte(value: number): void { this.bytes.push(value & 255); }
  override writeString(value: string): void {
    if (this.firstString === -1) this.firstString = this.bytes.length;
    this.writeInt(value.length);
    for (let i = 0; i < value.length; i++) {
      const c = value.charCodeAt(i);
      this.writeByte(c);
      this.writeByte(c >>> 8);
    }
  }
}

let staticRuns: { beforeCombat: HashRun; beforeFacing: HashRun; afterFormation: HashRun } | undefined;

/** Only the ordinary resource's default suffix is shared. The changing prefix,
 * combat stamps, facing and formation are still written on each publication. */
function writeStaticEntityTail(h: RenderStateHasher, engine: SimEngine, state: EngineState, e: SimEntity): boolean {
  if (e.action !== 'idle' || e.wildlifeHome || e.transportLanding || e.frozenLocked ||
      e.targetEntityId !== undefined || e.explicitAttackTargetId !== undefined || e.guardTargetId !== undefined ||
      e.commandQueue.length || e.gatherTargetId !== undefined || e.dropOffTargetId !== undefined ||
      e.attackCooldownTicks || e.killCount || e.veteranRank || e.chargeDistMilli || e.chargeReady || e.bracing ||
      e.activeAbilityId || e.activeAbilityTicks || e.abilityCooldownTicks ||
      e.convertTargetId !== undefined || e.convertProgressTicks || e.convertCooldownTicks || e.attackGroundTarget ||
      e.carryingRelicId !== undefined || e.relicCount || e.sacredOwnerId !== undefined ||
      e.sacredCapturingPlayerId !== undefined || e.sacredCaptureProgress || paidBuildCost(e) ||
      e.garrisonedInId !== undefined || e.mountedOnWallId !== undefined ||
      e.gateLocked || e.gateOpen || e.townBellActive || e.savedJob ||
      e.tradeHomeMarketId !== undefined || e.tradeRemoteMarketId !== undefined || e.tradeLeg || e.tradeGoldCarried ||
      e.tradeCargoResource !== undefined && e.tradeCargoResource !== 'gold' ||
      e.waystationOwnerId !== undefined || e.waystationCapturingPlayerId !== undefined || e.waystationCaptureProgress ||
      e.landmarkAgeTarget !== undefined || e.landmarkBranchId || state.garrisonOrders.has(e.id) ||
      e.garrisonedIds.length || e.productionQueue.length || e.waypoints.length ||
      state.march.orders.has(e.id) || state.motion.previousVelocity(e.id)) return false;
  if (!staticRuns) {
    const before = new HashBytes(), after = new HashBytes(), motion = new HashBytes();
    writeEntityBeforeCombat(before, e, true);
    writeEntityAfterCombat(after, engine, state, e);
    state.motion.hashEntity(motion, e);
    // Without a march order, the first string is formation, just after facing.
    const formation = motion.firstString;
    staticRuns = { beforeCombat: hashRun(before.bytes),
      beforeFacing: hashRun(after.bytes.concat(motion.bytes.slice(0, formation - 4))),
      afterFormation: hashRun(motion.bytes.slice(formation + 4 + e.formation.length * 2)) };
  }
  h.append(staticRuns.beforeCombat);
  hashCombatMotion(h, e);
  h.append(staticRuns.beforeFacing);
  h.writeInt(e.facingMilliDeg);
  h.writeString(e.formation);
  h.append(staticRuns.afterFormation);
  return true;
}

export function renderStateHash(engine: SimEngine, state: EngineState): number {
  return state.hashFarmCargo(computeStateHash(engine, state, undefined, new RenderStateHasher()));
}

function currentGatherResource(engine: SimEngine, worker: SimEntity, def: EntityDef): ResourceType | undefined {
  if (!def.gatherer) return;
  if (worker.action === 'returning') return worker.carryType;
  if ((worker.action !== 'moving' && worker.action !== 'gathering') || worker.gatherTargetId === undefined) return;
  const target = engine.entities.get(worker.gatherTargetId);
  if (!target || !target.isComplete || target.action === 'dead' || target.garrisonedInId !== undefined ||
      (target.resourceRemaining ?? 0) <= 0) return;
  const node = engine.getDefForEntity(target);
  return canGatherResource(def, node) ? node.resourceNode?.resourceType : undefined;
}

export function renderFog(
  engine: SimEngine,
  state: EngineState,
  viewerPlayerId: PlayerId,
): Uint8Array {
  // Each caller owns its transferable buffer. An omniscient view can be filled directly.
  if (viewerPlayerId === -1 || state.flags.revealMode === 'visible')
    return new Uint8Array(engine.map.width * engine.map.height).fill(FogState.VISIBLE);
  const fogGrid = (engine.players.has(viewerPlayerId) ? engine.fog.getPlayerGrid(viewerPlayerId) : engine.fog.getTeamGrid(0)).slice();
  if (state.flags.revealMode === 'explored') {
    for (let i = 0; i < fogGrid.length; i++) if (fogGrid[i] === FogState.UNEXPLORED) fogGrid[i] = FogState.EXPLORED;
  }
  return fogGrid;
}

export function renderFrame(engine: SimEngine, state: EngineState, viewerPlayerId: PlayerId,
  includeDebugOverlays: boolean, client = false) {
  const idleByPlayer = new Map<PlayerId, EntityId[]>();
  const workersByResource = new Map<PlayerId, ResourceBundle>();
  for (const playerId of engine.players.keys()) {
    workersByResource.set(playerId, { food: 0, wood: 0, gold: 0, stone: 0 });
  }
  return {
    engine, state, viewerPlayerId, client,
    observer: viewerPlayerId === -1, viewer: engine.players.get(viewerPlayerId),
    fogGrid: renderFog(engine, state, viewerPlayerId),
    showRoutes: includeDebugOverlays || state.flags.revealMode !== 'normal',
    idleByPlayer, workersByResource, ratings: initialPowerRatings(engine),
    gatherers: engine.entities.roster.gatherAssignments, influence: currentInfluenceBonuses(engine),
    visible: createStealthQuery(engine),
    visibleDossierIds: state.analytics ? new Set<EntityId>() : undefined,
  };
}

export type RenderFrame = ReturnType<typeof renderFrame>;

export function fogAt(frame: RenderFrame, e: Vec2i): number {
  return frame.fogGrid[milliToTile(e.y) * frame.engine.map.width + milliToTile(e.x)] ?? FogState.UNEXPLORED;
}

export function renderFriendly(frame: RenderFrame, owner?: SimPlayerState): boolean {
  return !!owner && (frame.viewer ? isMutualAlly(frame.viewer, owner) : owner.team === 0);
}

export function renderVisible(frame: RenderFrame, e: SimEntity, def: EntityDef, friendly: boolean, fogVal: number): boolean {
  if (e.action === 'dead') return false;
  if (!frame.observer && (isInsideGarrison(e) ||
    (!friendly && frame.viewer && e.stealthed && !frame.visible(frame.viewer, e)))) return false;
  if (frame.observer || friendly || fogVal === FogState.VISIBLE) {
    // Deltas call this even for unchanged units and buildings. A remembered
    // building silhouette in explored fog grants no access to its new deeds.
    if (def.kind === 'unit' || def.kind === 'building') frame.visibleDossierIds?.add(e.id);
    return true;
  }
  return fogVal >= (def.kind === 'unit' || def.wildlifeBehavior && !e.resourceFelled ? FogState.VISIBLE : FogState.EXPLORED);
}

export function collectEntityHud(frame: RenderFrame, e: SimEntity, def: EntityDef, owner?: SimPlayerState): void {
  const { engine, ratings, observer, idleByPlayer, workersByResource } = frame;
  addEntityPower(engine, ratings, e, owner ? def : undefined);
  if (!owner || (!observer && isInsideGarrison(e))) return;
  if (def.gatherer) {
    const resource = currentGatherResource(engine, e, def);
    if (resource) workersByResource.get(e.ownerId)![resource]++;
  }
  if (e.action === 'idle' && def.tags.includes('villager')) {
    let arr = idleByPlayer.get(e.ownerId);
    if (!arr) {
      arr = [];
      idleByPlayer.set(e.ownerId, arr);
    }
    arr.push(e.id);
  }

}

export function renderInteractTarget(frame: RenderFrame, e: SimEntity): EntityId | undefined {
  if (frame.client && e.ownerId === frame.viewerPlayerId && e.action === 'moving') return e.gatherTargetId;
  return e.action === 'gathering' ? e.gatherTargetId
    : e.action === 'returning' ? e.dropOffTargetId
    : e.action === 'building' || e.action === 'attacking' ? e.targetEntityId
    : undefined;
}

export function projectRenderEntity(frame: RenderFrame, e: SimEntity, def: EntityDef, owner: SimPlayerState | undefined,
  isFriendly: boolean, fogVal: number, queuedWaypoints?: Vec2i[], route?: readonly Vec2i[]): EntityRenderState {
  const { engine, gatherers, influence, observer, viewerPlayerId, showRoutes } = frame;
  const interactTargetId = renderInteractTarget(frame, e);
  const rendered: EntityRenderState = {
    id: e.id,
    defId: e.defId,
    kind: def.kind,
    ownerId: e.ownerId,
    archStyle: owner?.archStyle ?? 'generic',
    age: owner?.age ?? 'dark',
    x: e.x,
    y: e.y,
    z: e.z,
    facingMilliDeg: e.facingMilliDeg,
    hp: e.hp,
    maxHp: e.maxHp,
    action: e.action,
    stance: e.stance,
    formation: e.formation,
    constructionProgress:
      def.kind === 'building'
        ? e.isComplete
          ? 1
          : e.constructionWorkDone / Math.max(1, e.constructionWorkTotal)
        : undefined,
    resourceRemaining: e.resourceRemaining,
    influenceBonusPct: influence.get(e.id),
    carryType: e.carryType,
    carryAmount: e.carryAmount,
    garrisonCount: e.garrisonedIds.length,
    gateLocked: e.gateLocked,
    gateOpen: e.gateOpen,
    townBellActive: e.townBellActive,
    veteranRank: e.veteranRank,
    chargeReady: e.chargeReady,
    bracing: e.bracing,
    convertingTargetId: e.convertTargetId,
    activeAbility: e.activeAbilityId ? { id: e.activeAbilityId,
      label: engine.registry.abilities.get(e.activeAbilityId)!.displayName, remainingTicks: e.activeAbilityTicks! } : undefined,
    abilityCooldownTicks: e.abilityCooldownTicks ?? 0,
    rallyX: e.rallyPoint?.x,
    rallyY: e.rallyPoint?.y,
    productionQueue: e.productionQueue.length > 0 ? e.productionQueue.map((q) => ({ ...q })) : undefined,
    footprintTilesX: def.footprint.tilesX,
    footprintTilesY: def.footprint.tilesY,
    radiusMilli: def.footprint.radiusMilli,
  };
  // Build the common object once; avoid temporary spread objects for every visible tree and unit.
  if (def.resourceNode) {
    rendered.resourceInitial = def.resourceNode.initialAmount;
    rendered.activeGatherers = gatherers.countAt(e.id);
    rendered.maxGatherers = def.resourceNode.maxGatherers;
  }
  if (e.turretUpgrade || e.pendingTurretUpgrade || e.stealthed) Object.assign(rendered, tacticsObservation(e));
  if (def.tags.includes('sacred_site')) {
    rendered.sacredOwnerId = e.sacredOwnerId;
    rendered.sacredCaptureProgress = (e.sacredCaptureProgress ?? 0) / 100;
  }
  if (def.isTradeWaystation && fogVal === FogState.VISIBLE) {
    rendered.waystationOwnerId = e.waystationOwnerId;
    rendered.waystationCaptureProgress = (e.waystationCaptureProgress ?? 0) / 100;
  }
  if (e.landmarkAgeTarget && (isFriendly || fogVal === FogState.VISIBLE)) {
    rendered.landmarkAgeTarget = e.landmarkAgeTarget;
    rendered.landmarkBranchId = e.landmarkBranchId;
  }
  if (def.tags.includes('trade')) rendered.tradeCargoResource = e.tradeCargoResource ?? 'gold';
  if (def.kind === 'unit' && (observer || (frame.viewer && isFriendly))) {
    if (e.guardTargetId !== undefined) rendered.guardTargetId = e.guardTargetId;
    if (e.tradeGoldCarried !== undefined) rendered.tradeGoldCarried = e.tradeGoldCarried;
    if (e.tradeHomeMarketId !== undefined) rendered.tradeHomeMarketId = e.tradeHomeMarketId;
    if (e.tradeRemoteMarketId !== undefined) rendered.tradeRemoteMarketId = e.tradeRemoteMarketId;
  }
  if (e.resourceFelled) rendered.resourceFelled = true;
  if (def.wildlifeBehavior) rendered.wildlifeEnraged = e.wildlifeEnraged === true;
  if (def.tags.includes('villager')) rendered.villagerRole = e.villagerRole ?? 'idle';
  if (interactTargetId !== undefined) rendered.interactTargetId = interactTargetId;
  if (e.mountedOnWallId !== undefined) rendered.mountedOnWallId = e.mountedOnWallId;
  if (e.attackCooldownTicks > 0) rendered.attackCooldownTicks = e.attackCooldownTicks;
  if ((observer || e.ownerId === viewerPlayerId) && e.rallyTargetEntityId !== undefined) rendered.rallyTargetEntityId = e.rallyTargetEntityId;
  if ((e.stakeSlowTicks ?? 0) > 0) rendered.stakeSlowed = true;
  if (e.frozenLocked) rendered.frozenLocked = true;
  route ??= showRoutes && e.waypoints.length ? e.waypoints : undefined;
  if (route?.length) rendered.waypoints = route.map(p => ({ x: p.x, y: p.y }));
  if (queuedWaypoints?.length) rendered.queuedWaypoints = queuedWaypoints;
  return rendered;
}

export function getRenderSnapshot(
  engine: SimEngine, state: EngineState, viewerPlayerId: PlayerId, includeDebugOverlays = false,
): RenderSnapshot {
  const frame = renderFrame(engine, state, viewerPlayerId, includeDebugOverlays);
  const { observer } = frame;
  const entities: EntityRenderState[] = [];
  const collect = (e: SimEntity): void => {
    if (e.action === 'dead') return;
    const owner = engine.players.get(e.ownerId), def = engine.getDefForEntity(e);
    collectEntityHud(frame, e, def, owner);
    const fogVal = fogAt(frame, e), friendly = renderFriendly(frame, owner);
    if ((!observer && !owner && fogVal === FogState.UNEXPLORED) || !renderVisible(frame, e, def, friendly, fogVal)) return;
    entities.push(projectRenderEntity(frame, e, def, owner, friendly, fogVal));
  };
  // Ordinary spawns follow ascending IDs. Hash, score and render that roster in one pass.
  // A sparsely imported Map keeps its original public render order and canonical hash order.
  let stateHash: number;
  if (engine.entities.idsInInsertionOrder) {
    stateHash = state.hashFarmCargo(computeStateHash(engine, state, collect));
  } else {
    for (const entity of engine.entities.values()) collect(entity);
    stateHash = engine.computeStateHash();
  }
  // Resolve against the filtered snapshot: a queued attack must not reveal a target that left sight.
  let visibleTargets: Map<EntityId, EntityRenderState> | undefined;
  for (const unit of entities) {
    if ((!observer && unit.ownerId !== viewerPlayerId) || unit.kind !== 'unit') continue;
    const queue = engine.entities.get(unit.id)!.commandQueue;
    if (!queue.length) continue;
    if (!visibleTargets) {
      visibleTargets = new Map();
      for (const e of entities) visibleTargets.set(e.id, e);
    }
    const points = [];
    for (let i = 0; i < Math.min(queue.length, 12); i++) {
      const order = queue[i]!;
      const point = resolveQueuedWaypoint(order, visibleTargets);
      if (point) points.push(point);
    }
    if (points.length) unit.queuedWaypoints = points;
  }

  return finishRenderFrame(frame, entities, stateHash);
}

export interface ClientRenderDecorations {
  activeFormations?: Map<EntityId, FormationType>;
  loadedTradeCartIds?: Set<EntityId>;
  garrisonCapacities?: Map<EntityId, number>;
}

export function drainRenderEvents(engine: SimEngine, state: EngineState, viewerPlayerId: PlayerId,
  fogGrid?: Uint8Array): RenderSnapshot['events'] {
  if (!state.pendingEvents.length) return [];
  if (viewerPlayerId === -1) return state.pendingEvents.splice(0);
  return takeSnapshotEvents(engine, state, viewerPlayerId).filter(event => {
    if (event.type === 'tactical_callout') {
      const tile = milliToTile(event.y) * engine.map.width + milliToTile(event.x);
      if (state.flags.revealMode === 'visible') return tile >= 0 && tile < engine.map.width * engine.map.height;
      fogGrid ??= engine.players.has(viewerPlayerId) ? engine.fog.getPlayerGrid(viewerPlayerId) : engine.fog.getTeamGrid(0);
      return fogGrid[tile] === FogState.VISIBLE;
    }
    if (event.type !== 'under_attack' || event.playerId === viewerPlayerId) return true;
    if (engine.tick - event.tick <= 5 * SIM_TPS) state.pendingEvents.push(event);
    return false;
  });
}

export function finishRenderFrame(frame: RenderFrame, entities: EntityRenderState[], stateHash: number,
  consumeObserver = false): RenderSnapshot {
  const { engine, state, viewerPlayerId, viewer, observer, fogGrid, idleByPlayer, workersByResource, ratings } = frame;
  const powerRatings = computePowerRatings(engine, ratings);
  const players: PlayerHudState[] = Array.from(engine.players.values(), p => ({
    playerId: p.playerId,
    name: p.name,
    civId: p.civId,
    archStyle: p.archStyle,
    team: p.team,
    colorIndex: p.colorIndex,
    age: p.age,
    resources: { ...p.resources },
    gatherersByResource: workersByResource.get(p.playerId)!,
    population: p.population,
    populationCap: p.populationCap,
    idleVillagerIds: idleByPlayer.get(p.playerId) ?? [],
    researchedTechIds: Array.from(p.researchedTechIds),
    score: p.score,
    powerRating: powerRatings.get(p.playerId)!,
    defeated: p.defeated,
    diplomacy: Object.fromEntries(p.diplomacy ?? []),
    autoReseedFarms: p.autoReseedFarms ?? false,
    ...((observer || p.playerId === viewerPlayerId) && { autoShelterVillagers: p.autoShelterVillagers ?? false }),
    autopilotEnabled: p.autopilotEnabled ?? false,
    autopilotDifficulty: p.autopilotDifficulty,
    autopilotMode: p.autopilotMode ?? 'full',
    autopilotStatus: p.autopilotStatus,
    ...((observer || p.playerId === viewerPlayerId) && p.campaignDirective && {
      campaignDirective: { ...p.campaignDirective },
    }),
    ...(p.strategicIntent && (p.isAI || p.autopilotEnabled || engine.aiControllers.has(p.playerId)) &&
      (observer || p.playerId === viewerPlayerId || viewer && isMutualAlly(viewer, p)) && {
      strategicIntent: { ...p.strategicIntent },
    }),
    activeCivBuff: p.civAttackBuffTicks && p.civBuffLabel ?
      { label: p.civBuffLabel, remainingTicks: p.civAttackBuffTicks } : undefined,
    prestige: p.prestige ?? 0,
    chosenAgeBranches: { ...p.chosenAgeBranches },
    activeEdict: p.activeEdictId ? { id: p.activeEdictId,
      label: engine.registry.edicts.get(p.activeEdictId)!.displayName, remainingTicks: p.activeEdictTicks! } : undefined,
    edictCooldownTicks: p.edictCooldownTicks ?? 0,
    economicPolicyId: p.economicPolicyId,
    policyCooldownTicks: p.policyCooldownTicks ?? 0,
    doctrineId: p.doctrineId,
    prosperityScore: p.prosperityScore ?? 0,
    prosperityTier: p.prosperityTier ?? 0,
  }));

  const events = observer && !consumeObserver ? structuredClone([...state.pendingEvents])
    : drainRenderEvents(engine, state, viewerPlayerId, fogGrid);
  const dossiers = frame.visibleDossierIds && state.analytics?.getVisibleDossiers(viewerPlayerId, frame.visibleDossierIds);

  return {
    tick: engine.tick,
    stateHash,
    mapWidth: engine.map.width,
    mapHeight: engine.map.height,
    viewerPlayerId,
    players,
    entities,
    projectiles: engine.projectiles.map((p) => ({
      id: p.id,
      ownerId: p.ownerId,
      kind: p.kind,
      x: p.x,
      y: p.y,
      z: p.z,
      vx: 0,
      vy: 0,
      vz: 0,
    })),
    fogGrid,
    debugFlags: { ...state.flags },
    marketPrices: { ...effectiveMarketPrices(engine, state, viewer) },
    victoryCountdown: state.victoryCountdown && { ...state.victoryCountdown },
    ...(state.analytics && { historicalLandmarks: [...state.analytics.landmarks] }),
    ...(dossiers?.length && { heroicDossiers: dossiers }),
    ...state.seasons?.snapshot(),
    ...(state.replayRules.treatyMinutes ? { treatyRemainingTicks: state.treatyRemainingTicks } : {}),
    events,
  };
}

export function exportReplay(engine: SimEngine, state: EngineState): ReplayDocument {
  return {
    formatVersion: 1,
    simulationVersion: REPLAY_SIMULATION_VERSION,
    ...state.replayRules,
    finalTick: engine.tick,
    seed: state.initSeed,
    packIds: [...engine.registry.packIds],
    mapTemplateId: engine.map.templateId,
    mapSizeTiles: engine.map.width,
    players: Array.from(engine.players.values()).map((p) => ({
      playerId: p.playerId,
      name: p.name,
      civId: p.civId,
      team: p.team,
      colorIndex: p.colorIndex,
      isAI: p.isAI,
      aiDifficulty: p.aiDifficulty,
    })),
    commandLog: structuredClone(state.commandLog),
    checksums: [...state.checksums],
  };
}
