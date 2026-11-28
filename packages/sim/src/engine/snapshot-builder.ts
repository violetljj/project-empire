import {
  AGE_ORDER,
  FogState,
  REPLAY_SIMULATION_VERSION,
  SIM_TPS,
  type EntityDef,
  type EntityId,
  type EntityRenderState,
  type PlayerHudState,
  type PlayerId,
  type RenderSnapshot,
  type ReplayDocument,
  type ResourceBundle,
  type ResourceType,
} from '@empire/contracts';
import { StateHasher, milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { paidBuildCost } from '../systems/civ-hooks.js';
import { hashCombatMotion, projectileChargeBonus } from '../systems/combat.js';
import { getStance, isMutualAlly, takeSnapshotEvents } from '../systems/diplomacy.js';
import { canGatherResource } from '../systems/economy.js';
import { currentInfluenceBonuses } from '../systems/influence.js';
import { hashProductionPayment } from '../systems/production.js';
import { effectiveMarketPrices } from '../systems/trade-civic.js';
import { createStealthQuery, hashTacticsEntity, tacticsObservation } from '../systems/tactics-m10b.js';
import type { SimEntity } from '../types.js';
import { isInsideGarrison } from '../systems/wall-battlements.js';
import type { EngineState } from './engine-state.js';
import { resolveQueuedWaypoint } from './order-queue.js';
import { addEntityPower, computePowerRatings, initialPowerRatings } from './power-rating.js';
export { getPlayerView } from './player-view.js';

export function computeStateHash(engine: SimEngine, state: EngineState, visit?: (entity: SimEntity) => void): number {
  const h = new StateHasher();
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
    h.writeInt(p.autopilotEnabled ? 1 : 0);
    h.writeString(p.autopilotDifficulty ?? '');
    h.writeString(p.autopilotMode ?? 'full');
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
    h.writeString(e.defId);
    h.writeInt(e.ownerId);
    h.writeInt(e.x);
    h.writeInt(e.y);
    h.writeInt(e.hp);
    h.writeInt(e.maxHp);
    h.writeInt(e.carryAmount);
    h.writeInt(e.gatherAccumMilli);
    h.writeInt(e.resourceRemaining ?? -1);
    h.writeInt(e.resourceFelled ? 1 : 0);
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
    hashCombatMotion(h, e);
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
    state.motion.hashEntity(h, e, state.march.orders.get(e.id));
  }
  // In-flight shots may already differ before they cause any HP change.
  h.writeInt(engine.projectiles.length);
  for (const shot of engine.projectiles) {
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

export function getRenderSnapshot(
  engine: SimEngine,
  state: EngineState,
  viewerPlayerId: PlayerId,
  includeDebugOverlays = false,
): RenderSnapshot {
  const observer = viewerPlayerId === -1;
  const viewer = engine.players.get(viewerPlayerId);
  // Each caller owns its transferable buffer. An omniscient view can be filled directly.
  const fogGrid = observer || state.flags.revealMode === 'visible'
    ? new Uint8Array(engine.map.width * engine.map.height).fill(FogState.VISIBLE)
    : (viewer ? engine.fog.getPlayerGrid(viewerPlayerId) : engine.fog.getTeamGrid(0)).slice();
  if (!observer && state.flags.revealMode === 'explored') {
    for (let i = 0; i < fogGrid.length; i++) if (fogGrid[i] === FogState.UNEXPLORED) fogGrid[i] = FogState.EXPLORED;
  }
  const showRoutes = includeDebugOverlays || state.flags.revealMode !== 'normal';

  const idleByPlayer = new Map<PlayerId, EntityId[]>();
  const workersByResource = new Map<PlayerId, ResourceBundle>();
  for (const playerId of engine.players.keys()) {
    workersByResource.set(playerId, { food: 0, wood: 0, gold: 0, stone: 0 });
  }
  const entities: EntityRenderState[] = [];
  const gatherers = engine.entities.roster.gatherAssignments;
  const influence = currentInfluenceBonuses(engine);
  const visible = createStealthQuery(engine);

  const ratings = initialPowerRatings(engine);
  const collect = (e: SimEntity): void => {
    if (e.action === 'dead') return;
    const owner = engine.players.get(e.ownerId);
    const ownedDef = owner && engine.getDefForEntity(e);
    addEntityPower(engine, ratings, e, ownedDef);
    if (!observer && isInsideGarrison(e)) return;
    const tx = milliToTile(e.x);
    const ty = milliToTile(e.y);
    const fogVal = fogGrid[ty * engine.map.width + tx] ?? FogState.UNEXPLORED;
    // Unexplored, unowned scenery contributes to neither the view nor any player's HUD.
    if (!observer && !owner && fogVal === FogState.UNEXPLORED) return;
    const def = ownedDef ?? engine.getDefForEntity(e);
    const villager = def.tags.includes('villager');
    if (owner && def.gatherer) {
      const resource = currentGatherResource(engine, e, def);
      if (resource) workersByResource.get(e.ownerId)![resource]++;
    }
    if (owner && villager && e.action === 'idle') {
      let arr = idleByPlayer.get(e.ownerId);
      if (!arr) {
        arr = [];
        idleByPlayer.set(e.ownerId, arr);
      }
      arr.push(e.id);
    }

    // Apply fog visibility filtering for enemies
    const isFriendly = owner && (viewer ? isMutualAlly(viewer, owner) : owner.team === 0);
    if (!observer && !isFriendly) {
      if (viewer && e.stealthed && !visible(viewer, e)) return;
      if ((def.kind === 'unit' || (def.wildlifeBehavior && !e.resourceFelled)) && fogVal < FogState.VISIBLE) return;
      if (def.kind !== 'unit' && fogVal < FogState.EXPLORED) return;
    }

    const interactTargetId = e.action === 'gathering' ? e.gatherTargetId
      : e.action === 'returning' ? e.dropOffTargetId
      : e.action === 'building' || e.action === 'attacking' ? e.targetEntityId
      : undefined;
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
    if (e.resourceFelled) rendered.resourceFelled = true;
    if (def.wildlifeBehavior) rendered.wildlifeEnraged = e.wildlifeEnraged === true;
    if (villager) rendered.villagerRole = e.villagerRole ?? 'idle';
    if (interactTargetId !== undefined) rendered.interactTargetId = interactTargetId;
    if (e.mountedOnWallId !== undefined) rendered.mountedOnWallId = e.mountedOnWallId;
    if (e.attackCooldownTicks > 0) rendered.attackCooldownTicks = e.attackCooldownTicks;
    if ((observer || e.ownerId === viewerPlayerId) && e.rallyTargetEntityId !== undefined) rendered.rallyTargetEntityId = e.rallyTargetEntityId;
    if ((e.stakeSlowTicks ?? 0) > 0) rendered.stakeSlowed = true;
    if (e.frozenLocked) rendered.frozenLocked = true;
    if (showRoutes && e.waypoints.length) rendered.waypoints = e.waypoints.map(p => ({ x: p.x, y: p.y }));
    entities.push(rendered);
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
  const powerRatings = computePowerRatings(engine, ratings);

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
    autopilotEnabled: p.autopilotEnabled ?? false,
    autopilotDifficulty: p.autopilotDifficulty,
    autopilotMode: p.autopilotMode ?? 'full',
    autopilotStatus: p.autopilotStatus,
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

  const events = observer ? structuredClone([...state.pendingEvents]) : takeSnapshotEvents(engine, state, viewerPlayerId).filter(event => {
    if (event.type === 'tactical_callout') {
      return fogGrid[milliToTile(event.y) * engine.map.width + milliToTile(event.x)] === FogState.VISIBLE;
    }
    if (event.type !== 'under_attack' || event.playerId === viewerPlayerId) return true;
    // Another player may request their snapshot later in the same tick.
    if (engine.tick - event.tick <= 5 * SIM_TPS) state.pendingEvents.push(event);
    return false;
  });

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
