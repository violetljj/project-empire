import { AGE_ORDER, type EntityDef, type EntityId, type ResourceBundle, type SimCommand } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import { StarterAIController } from '../ai/starter-ai.js';
import type { SimEngine } from '../engine.js';
import { buildingAttackPath } from '../nav/building-approach.js';
import { lineFacing } from '../nav/line-deploy.js';
import { applyAgeBranch, enactEdict, useAbility } from '../systems/abilities-edicts.js';
import { constructionPower, paidBuildCost, rememberBuildPayment, researchCost } from '../systems/civ-hooks.js';
import { executeDiplomacyCommand, getStance, hasTermsTruce } from '../systems/diplomacy.js';
import { executeTermsCommand } from '../systems/terms.js';
import { assignGatherTarget, canDeliverResource, canGatherResource, isWithinInteractReach } from '../systems/economy.js';
import { executeDepthCommand, hasExclusiveResearchConflict, hasPendingAge, landmarkForSite } from '../systems/m10a-depth.js';
import { assignMonkOrder } from '../systems/relic-monk.js';
import { cancelProduction, enqueueProduction } from '../systems/production.js';
import { assignTurretUpgrade, isEntityVisible } from '../systems/tactics-m10b.js';
import { endAutoShelter, executeTradeCivicCommand } from '../systems/trade-civic.js';
import { moveHerdables } from '../systems/wildlife.js';
import { assignBattlements, hasBattlements, isInsideGarrison } from '../systems/wall-battlements.js';
import { findReplaceableWallOverlap, replaceOverlappingWalls, wallReplacementCost } from '../systems/wall-topology.js';
import { isValidEntityFootprint, withEntityFootprint, type SimEntity, type SimPlayerState } from '../types.js';
import { executeDebugCommand } from './debug-commands.js';
import type { EngineState } from './engine-state.js';
import { buildingCompleted, killEntity, rebuildResolvedDefs, recomputePopulations } from './entity-lifecycle.js';
import { isTreatyBuildBlocked, isTreatyProtected } from './match-setup.js';
import { boundedOrderPoint, deferOrder, issueQueuedSelection } from './order-queue.js';
import { campaignArmyCount } from './player-view.js';
import { assignGuard, cancelMarch, marchingUnits, orderUngarrison, releaseGarrison } from './unit-orders.js';

function hasResources(player: SimPlayerState, cost: ResourceBundle): boolean {
  return (
    player.resources.food >= cost.food &&
    player.resources.wood >= cost.wood &&
    player.resources.gold >= cost.gold &&
    player.resources.stone >= cost.stone
  );
}

function spendResources(player: SimPlayerState, cost: ResourceBundle): void {
  player.resources.food -= cost.food;
  player.resources.wood -= cost.wood;
  player.resources.gold -= cost.gold;
  player.resources.stone -= cost.stone;
}

function rejectTreatySite(engine: SimEngine, state: EngineState, player: SimPlayerState, x: number, y: number, def: EntityDef): boolean {
  if (!isTreatyBuildBlocked(engine, state, player, x, y, def.footprint)) return false;
  state.pendingEvents.push({ type: 'command_rejected', tick: engine.tick, playerId: player.playerId, reason: 'treaty_zone' });
  return true;
}

function buildersFor(engine: SimEngine, player: SimPlayerState, ids: readonly EntityId[], site: EntityDef): SimEntity[] {
  const civ = engine.registry.getCivilization(player.civId);
  const result: SimEntity[] = [];
  for (const id of [...new Set(ids)].sort((a, b) => a - b)) {
    const builder = engine.entities.get(id);
    if (builder?.ownerId === player.playerId && builder.isComplete && builder.action !== 'dead' &&
        builder.garrisonedInId === undefined && constructionPower(civ, engine.getDefForEntity(builder), site) > 0) {
      result.push(builder);
    }
  }
  return result;
}

function assignBuilders(engine: SimEngine, state: EngineState, builders: SimEntity[], site: SimEntity, team: number): void {
  const target = engine.getDefForEntity(site);
  for (const builder of builders) {
    const def = engine.getDefForEntity(builder);
    cancelMarch(state, builder);
    builder.action = 'building';
    if (!def.gatherer) engine.entities.roster.trackBuilder(builder);
    builder.targetEntityId = site.id;
    builder.gatherTargetId = undefined;
    const mask = def.footprint.passabilityMask;
    if (!def.gatherer && target.footprint.shape === 'grid' && target.footprint.blocksMovement) {
      builder.waypoints = isWithinInteractReach(builder, def, site, target) ? [] :
        buildingAttackPath(engine.nav, builder, site, target.footprint, { mask, team, radius: def.footprint.radiusMilli ?? 300 });
    } else {
      builder.waypoints = engine.nav.findPath(builder, site, mask, undefined, team);
    }
  }
}

export function executeCommand(engine: SimEngine, state: EngineState, cmd: SimCommand): void {
  // Validate before clearing an existing order or storing a Shift waypoint.
  if (cmd.type === 'move' || cmd.type === 'attack_move') {
    const target = boundedOrderPoint(engine, cmd.target);
    const lineEnd = cmd.lineEnd && boundedOrderPoint(engine, cmd.lineEnd);
    if (!target || (cmd.lineEnd && !lineEnd) || (cmd.facingMilliDeg !== undefined && !Number.isFinite(cmd.facingMilliDeg))) return;
    cmd = { ...cmd, target, lineEnd };
  } else if (cmd.type === 'ungarrison' && cmd.target) {
    const target = boundedOrderPoint(engine, cmd.target);
    if (!target) return;
    cmd = { ...cmd, target };
  }
  if (cmd.type === 'attack_target') {
    const target = engine.entities.get(cmd.targetEntityId);
    const issuer = engine.players.get(cmd.playerId);
    if (target && issuer && (hasTermsTruce(issuer, target.ownerId, engine.tick) ||
        isTreatyProtected(engine.players, state.treatyRemainingTicks, cmd.playerId, target.ownerId))) return;
  }
  if (cmd.queued && (cmd.type === 'move' || cmd.type === 'attack_move' || cmd.type === 'attack_target' ||
      cmd.type === 'gather' || cmd.type === 'repair')) {
    const player = engine.players.get(cmd.playerId);
    if (!player || player.defeated) return;
    issueQueuedSelection(engine, state, cmd, executeImmediateCommand);
    return;
  }
  if ('entityIds' in cmd && !cmd.type.startsWith('debug_') && !cmd.queued) {
    for (const id of cmd.entityIds) {
      const unit = engine.entities.get(id);
      if (unit?.ownerId === cmd.playerId) unit.commandQueue.length = 0;
    }
  }
  executeImmediateCommand(engine, state, cmd);
}

function executeImmediateCommand(engine: SimEngine, state: EngineState, cmd: SimCommand, queuedFacing?: number): void {
  const player = engine.players.get(cmd.playerId);
  if (!player || (player.defeated && !cmd.type.startsWith('debug_'))) return;

  switch (cmd.type) {
    case 'set_campaign_directive': {
      const directive = cmd.directive;
      if (directive === null) {
        player.campaignDirective = undefined;
        break;
      }
      const target = boundedOrderPoint(engine, directive);
      if (!target) break;
      player.campaignDirective = {
        kind: directive.kind, ...target, radiusTiles: directive.radiusTiles ?? 10,
        retreatLossPct: directive.retreatLossPct ?? 35, avoidCastles: directive.avoidCastles ?? true,
        issuedTick: engine.tick, initialArmyCount: campaignArmyCount(engine, player.playerId),
      };
      break;
    }
    case 'set_economic_policy':
    case 'adopt_doctrine':
    case 'set_trade_cargo':
      if (executeDepthCommand(engine, player, cmd)) rebuildResolvedDefs(engine, player);
      break;
    case 'use_ability':
      useAbility(engine, state, player, cmd.entityIds, cmd.abilityId);
      break;
    case 'enact_edict':
      enactEdict(engine, state, player, cmd.edictId);
      break;
    case 'upgrade_turret':
      assignTurretUpgrade(engine, player, cmd.buildingId, cmd.turretId);
      break;
    case 'set_player_autopilot': {
      const difficulty = cmd.difficulty ?? 'grandmaster';
      const mode = cmd.mode ?? 'full';
      // A deputy taking charge of the economy renews fields at the normal wood price.
      // Do this on handoff so a repeated command cannot undo the player's subsequent toggle.
      if (cmd.enabled && mode !== 'military' && (!player.autopilotEnabled || player.autopilotMode === 'military')) {
        player.autoReseedFarms = true;
      }
      if (mode !== player.autopilotMode) player.autopilotStatus = undefined;
      player.autopilotMode = mode;
      if (cmd.enabled) {
        if (!player.autopilotEnabled || player.autopilotDifficulty !== difficulty || !engine.aiControllers.has(player.playerId)) {
          engine.setAIController(player.playerId, new StarterAIController(difficulty, engine.registry));
          player.autopilotStatus = undefined;
        }
        player.autopilotDifficulty = difficulty;
      } else {
        engine.aiControllers.delete(player.playerId);
        player.autopilotStatus = undefined;
      }
      player.autopilotEnabled = cmd.enabled;
      break;
    }

    case 'propose_terms': case 'respond_terms': case 'declare_independence':
      executeTermsCommand(engine, state, player, cmd);
      break;
    case 'set_diplomacy':
    case 'tribute':
    case 'map_flare':
      executeDiplomacyCommand(engine, state, player, cmd);
      break;

    case 'toggle_auto_shelter':
      if (player.autoShelterVillagers && !cmd.enabled) endAutoShelter(engine, state, player);
      player.autoShelterVillagers = cmd.enabled;
      break;
    case 'market_trade':
    case 'repair':
    case 'town_bell':
    case 'toggle_gate_lock':
    case 'toggle_auto_reseed':
    case 'trade':
      executeTradeCivicCommand(engine, state, player, cmd);
      break;

    case 'debug_grant_resources':
    case 'debug_set_flags':
    case 'debug_set_age':
    case 'debug_spawn_entity':
    case 'debug_kill_entities':
      executeDebugCommand(engine, state, player, cmd);
      break;

    case 'guard': {
      const target = engine.entities.get(cmd.targetEntityId);
      if (target) {
        for (const unit of marchingUnits(engine, cmd.entityIds, cmd.playerId)) assignGuard(engine, state, unit, target);
      }
      break;
    }

    case 'move':
    case 'attack_move': {
      if (cmd.type === 'move') moveHerdables(engine, player, cmd.entityIds, cmd.target);
      const units = marchingUnits(engine, cmd.entityIds, cmd.playerId);
      const facing = queuedFacing ?? lineFacing(cmd.target, cmd.lineEnd, cmd.facingMilliDeg);
      const formation = cmd.formation ?? (facing !== undefined ? 'line' : units[0]?.formation);
      if (formation) {
        for (const unit of units) {
          if (cmd.formation || unit.tacticalFormation || facing !== undefined) unit.tacticalFormation = formation;
          state.garrisonOrders.delete(unit.id);
          unit.transportLanding = undefined;
          unit.attackGroundTarget = undefined;
          unit.explicitAttackTargetId = undefined;
          unit.guardTargetId = undefined;
          unit.dropOffTargetId = undefined;
        }
        state.march.issue(units, cmd.target, formation, cmd.type === 'attack_move',
          player.team, e => engine.getDefForEntity(e), undefined,
          facing === undefined ? undefined : { facingMilliDeg: facing, lineEnd: cmd.lineEnd });
        if (engine.nav.streetTraffic && units.length > 1) state.motion.redirectMarch(units, state.march);
      }
      break;
    }

    case 'gather': {
      const res = engine.entities.get(cmd.resourceEntityId);
      if (!res || res.action === 'dead' || res.garrisonedInId !== undefined) return;
      const resDef = engine.getDefForEntity(res);
      if (!resDef.resourceNode) {
        for (const unit of marchingUnits(engine, cmd.entityIds, cmd.playerId)) {
          if (assignMonkOrder(engine, unit, res, 'gather')) cancelMarch(state, unit);
        }
      }

      // The initial build order and a right-click on an existing foundation admit the same builders.
      if (res.ownerId === cmd.playerId && resDef.kind === 'building' && !res.isComplete) {
        assignBuilders(engine, state, buildersFor(engine, player, cmd.entityIds, resDef), res, player.team);
        break;
      }

      // Allow right-clicking a friendly drop-off building to force manual resource deposit
      if (
        res.ownerId === cmd.playerId &&
        resDef.kind === 'building' &&
        res.isComplete &&
        resDef.dropOffResources &&
        resDef.dropOffResources.length > 0
      ) {
        for (const eid of cmd.entityIds) {
          const e = engine.entities.get(eid);
          if (!e || e.ownerId !== cmd.playerId || e.action === 'dead' || e.garrisonedInId !== undefined) continue;
          const def = engine.getDefForEntity(e);
          if (!def.gatherer || e.carryAmount <= 0 || !e.carryType) continue;
          if (!canDeliverResource(def, resDef, e.carryType)) continue;
          cancelMarch(state, e);
          e.action = 'returning';
          e.dropOffTargetId = res.id;
          e.waypoints = engine.nav.findPath(
            { x: e.x, y: e.y },
            { x: res.x, y: res.y },
            def.footprint.passabilityMask, undefined, player.team,
          );
        }
        break;
      }

      if ((res.resourceRemaining ?? 0) <= 0) return;
      for (const eid of [...new Set(cmd.entityIds)].sort((a, b) => a - b)) {
        const e = engine.entities.get(eid);
        if (!e || e.ownerId !== cmd.playerId || e.action === 'dead' || e.garrisonedInId !== undefined) continue;
        const def = engine.getDefForEntity(e);
        if (!def.gatherer || !canGatherResource(def, resDef)) continue;
        cancelMarch(state, e);
        assignGatherTarget(engine.entities, unit => engine.getDefForEntity(unit), e, res);
      }
      break;
    }

    case 'attack_ground': {
      if (!engine.nav.inBounds(milliToTile(cmd.target.x), milliToTile(cmd.target.y))) return;
      for (const id of cmd.entityIds) {
        const unit = engine.entities.get(id);
        if (!unit || unit.ownerId !== player.playerId || unit.action === 'dead' || unit.garrisonedInId !== undefined || !unit.isComplete) continue;
        const def = engine.getDefForEntity(unit);
        if (!def.tags.includes('siege') || !def.combat?.weapons.some(w => w.splashRadiusMilli > 0 && w.projectileSpeedMilliPerTick > 0)) continue;
        cancelMarch(state, unit);
        unit.action = 'attacking';
        unit.attackGroundTarget = { ...cmd.target };
        unit.targetEntityId = undefined;
        unit.gatherTargetId = undefined;
        unit.waypoints = [];
      }
      break;
    }

    case 'attack_target': {
      const target = engine.entities.get(cmd.targetEntityId);
      if (!target || target.action === 'dead' || isInsideGarrison(target)) return;
      if (hasTermsTruce(player, target.ownerId, engine.tick) ||
          isTreatyProtected(engine.players, state.treatyRemainingTicks, cmd.playerId, target.ownerId) ||
          (target.stealthed && !isEntityVisible(engine, player, target))) return;
      const prey = engine.getDefForEntity(target).wildlifeBehavior !== undefined;
      if (prey && (target.resourceFelled || target.hp <= 0)) return;
      for (const eid of cmd.entityIds) {
        const e = engine.entities.get(eid);
        if (!e || e.ownerId !== cmd.playerId || e.action === 'dead' || isInsideGarrison(e)) continue;
        if (assignMonkOrder(engine, e, target, 'attack_target')) {
          cancelMarch(state, e);
          continue;
        }
        const def = engine.getDefForEntity(e);
        const stance = getStance(player, target.ownerId);
        if (!def.combat || stance === 'ally') continue;
        cancelMarch(state, e);
        e.attackGroundTarget = undefined;
        e.explicitAttackTargetId = stance === 'neutral' || prey ? target.id : undefined;
        e.targetEntityId = target.id;
        e.gatherTargetId = undefined;
        e.action = 'attacking';
        if (def.locomotion && e.mountedOnWallId === undefined) {
          e.waypoints = engine.nav.findPath(
            { x: e.x, y: e.y },
            { x: target.x, y: target.y },
            def.footprint.passabilityMask, undefined, player.team,
          );
        }
      }
      break;
    }

    case 'build': {
      const civ = engine.registry.getCivilization(player.civId);
      if (civ.disabledEntityIds.includes(cmd.buildingDefId) ||
          (state.uniqueBuildings.has(cmd.buildingDefId) && civ.uniqueBuildingId !== cmd.buildingDefId &&
            !civ.extraUniqueBuildingIds?.includes(cmd.buildingDefId))) return;
      const base = player.resolvedDefs.get(cmd.buildingDefId);
      if (!base || base.kind !== 'building' || base.isTradeWaystation || base.tags.includes('age_landmark')) return;
      if (!isValidEntityFootprint(cmd, base)) {
        state.pendingEvents.push({ type: 'command_rejected', tick: engine.tick, playerId: cmd.playerId, reason: 'invalid_placement' });
        return;
      }
      const bDef = withEntityFootprint(cmd, base);
      if (!bDef.cost) return;
      if (AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(bDef.age)) return;
      const builders = buildersFor(engine, player, cmd.builderIds, bDef);
      if (!builders.length) return;
      if (rejectTreatySite(engine, state, player, cmd.tileX, cmd.tileY, bDef)) return;
      const w = bDef.footprint.tilesX ?? 2;
      const h = bDef.footprint.tilesY ?? 2;
      let replaceableWalls = null;
      const occupants = engine.entities.roster.buildingTiles.within(cmd.tileX, cmd.tileY, w, h);
      if (occupants.length || !engine.nav.canPlaceBuilding(cmd.tileX, cmd.tileY, w, h, bDef.footprint.placementRule)) {
        replaceableWalls = findReplaceableWallOverlap(engine, cmd.playerId, bDef, cmd.tileX, cmd.tileY, occupants);
        if (!replaceableWalls) {
          state.pendingEvents.push({
            type: 'command_rejected',
            tick: engine.tick,
            playerId: cmd.playerId,
            reason: 'invalid_placement',
          });
          return;
        }
      }
      const effectiveCost = replaceableWalls ? wallReplacementCost(engine, bDef.cost, replaceableWalls) : bDef.cost;
      if (!hasResources(player, effectiveCost)) {
        state.pendingEvents.push({
          type: 'command_rejected',
          tick: engine.tick,
          playerId: cmd.playerId,
          reason: 'insufficient_resources',
        });
        return;
      }
      if (replaceableWalls) replaceOverlappingWalls(engine, state, replaceableWalls);
      spendResources(player, effectiveCost);
      const site = engine.spawnEntityAtTile(cmd.buildingDefId, cmd.playerId, cmd.tileX, cmd.tileY, state.flags.instantBuild,
        h > w && bDef.footprint.variableSpan ? 90_000 : 0, cmd.footprintTilesX, cmd.footprintTilesY);
      rememberBuildPayment(site, bDef.cost);
      if (!cmd.queued) for (const builder of builders) builder.commandQueue.length = 0;
      if (site.isComplete) {
        buildingCompleted(engine, state, site, applyAgeBranch);
        if (bDef.resourceNode?.isFarm) {
          executeCommand(engine, state, { type: 'gather', playerId: player.playerId, entityIds: builders.map(b => b.id),
            resourceEntityId: site.id, queued: cmd.queued });
        }
        break;
      }
      const assigned = cmd.queued ? builders.filter(b =>
        !deferOrder(engine, state, b, { kind: 'build', targetId: site.id }, executeImmediateCommand)) : builders;
      assignBuilders(engine, state, assigned, site, player.team);
      break;
    }

    case 'train': {
      const building = engine.entities.get(cmd.buildingId);
      if (!building || building.ownerId !== cmd.playerId || !building.isComplete || building.action === 'dead') return;
      const civ = engine.registry.getCivilization(player.civId);
      if (!state.allowsUnit(civ, cmd.unitDefId)) return;
      const bDef = engine.getDefForEntity(building);
      const primary = civ.uniqueUnitId === cmd.unitDefId;
      const listed = bDef.production?.trainableIds.includes(cmd.unitDefId);
      if (!listed && !(primary && bDef.tags.includes('castle'))) return;
      const uDef = player.resolvedDefs.get(cmd.unitDefId);
      if (!uDef || uDef.kind !== 'unit' || !uDef.cost) return;
      const age = AGE_ORDER.indexOf(player.age);
      const earlyTraining = listed && bDef.tags.includes('unique_building') && age >= AGE_ORDER.indexOf('castle');
      if (!earlyTraining && age < AGE_ORDER.indexOf(uDef.age)) return;

      const previousLength = building.productionQueue.length;
      for (let i = 0; i < cmd.count; i++) {
        if (building.productionQueue.length >= 15) break;
        if (!hasResources(player, uDef.cost)) break;
        enqueueProduction(building, player, {
          kind: 'unit',
          id: uDef.id,
          progressTicks: 0,
          totalTicks: Math.max(1, uDef.trainTicks),
        }, uDef.cost);
      }
      if (building.productionQueue.length === previousLength) {
        state.pendingEvents.push({ type: 'command_rejected', tick: engine.tick, playerId: cmd.playerId,
          reason: previousLength >= 15 ? 'queue_full' : 'insufficient_resources' });
      }
      break;
    }

    case 'cancel_train': {
      const building = engine.entities.get(cmd.buildingId);
      if (!building || building.ownerId !== player.playerId || !building.isComplete || building.action === 'dead') return;
      cancelProduction(engine, building, cmd.queueIndex);
      break;
    }

    case 'research': {
      const building = engine.entities.get(cmd.buildingId);
      if (!building || building.ownerId !== cmd.playerId || !building.isComplete || building.action === 'dead') return;
      const civ = engine.registry.getCivilization(player.civId);
      if (civ.disabledTechIds.includes(cmd.techId)) return;
      if (player.researchedTechIds.has(cmd.techId)) return;
      const tech = engine.registry.techs.get(cmd.techId);
      if (!tech || !tech.requiresTechIds.every(id => player.researchedTechIds.has(id))) return;
      if (hasExclusiveResearchConflict(engine, player, tech)) return;
      const ownUnique = civ.uniqueTechIds.includes(tech.id);
      if (!ownUnique && state.uniqueTechs.has(tech.id)) return;
      const host = engine.getDefForEntity(building);
      if (!tech.researchedAtIds.includes(building.defId) && !host.production?.researchableIds.includes(tech.id) &&
          !(ownUnique && host.tags.includes('castle'))) return;
      if (AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(tech.age)) return;
      for (const other of engine.entities.values()) {
        if (other.ownerId === player.playerId && other.action !== 'dead' &&
            other.productionQueue.some(q => q.kind === 'tech' && q.id === tech.id)) return;
      }
      const cost = researchCost(engine, player, tech.cost);
      if (!hasResources(player, cost)) return;
      enqueueProduction(building, player, {
        kind: 'tech',
        id: tech.id,
        progressTicks: 0,
        totalTicks: Math.max(1, tech.researchTicks),
      }, cost);
      break;
    }

    case 'advance_age': {
      const building = engine.entities.get(cmd.buildingId);
      if (!building || building.ownerId !== cmd.playerId || !building.isComplete || building.action === 'dead') return;
      const bDef = engine.getDefForEntity(building);
      if (!bDef.production?.canAdvanceAge) return;
      const curIdx = AGE_ORDER.indexOf(player.age);
      const targetIdx = AGE_ORDER.indexOf(cmd.targetAge);
      if (targetIdx !== curIdx + 1) return;
      const ageDef = engine.registry.getAge(cmd.targetAge);
      if (hasPendingAge(engine, player) || !hasResources(player, ageDef.advanceCost)) return;

      if (cmd.landmarkTile) {
        const landmark = landmarkForSite(engine, player, ageDef, cmd.landmarkTile, cmd.branchId);
        if (!landmark) return;
        const { x, y } = cmd.landmarkTile;
        if (rejectTreatySite(engine, state, player, x, y, landmark)) return;
        if (engine.entities.roster.buildingTiles.within(x, y, landmark.footprint.tilesX ?? 1, landmark.footprint.tilesY ?? 1).length) {
          state.pendingEvents.push({ type: 'command_rejected', tick: engine.tick, playerId: player.playerId, reason: 'invalid_placement' });
          return;
        }
        spendResources(player, ageDef.advanceCost);
        const site = engine.spawnEntityAtTile(landmark.id, player.playerId, x, y, false);
        rememberBuildPayment(site, ageDef.advanceCost);
        site.landmarkAgeTarget = cmd.targetAge;
        site.landmarkBranchId = cmd.branchId;
        const builders = buildersFor(engine, player, cmd.builderIds ?? [], landmark)
          .filter(e => engine.getDefForEntity(e).tags.includes('villager'));
        assignBuilders(engine, state, builders, site, player.team);
        break;
      }

      enqueueProduction(building, player, {
        kind: 'age',
        id: cmd.targetAge,
        branchId: cmd.branchId,
        progressTicks: 0,
        totalTicks: Math.max(1, ageDef.advanceTicks),
      }, ageDef.advanceCost);
      break;
    }

    case 'set_rally': {
      if (!engine.nav.inBounds(milliToTile(cmd.target.x), milliToTile(cmd.target.y))) return;
      const target = cmd.targetEntityId === undefined ? undefined : engine.entities.get(cmd.targetEntityId);
      let targetId: EntityId | undefined;
      if (target && target.action !== 'dead' && !isInsideGarrison(target)) {
        const owner = engine.players.get(target.ownerId);
        const ally = owner && getStance(player, owner.playerId) === 'ally' && getStance(owner, player.playerId) === 'ally';
        const tx = milliToTile(target.x), ty = milliToTile(target.y);
        const visible = state.flags.revealMode === 'visible' || engine.fog.isTileVisibleForPlayer(player.playerId, tx, ty);
        const def = engine.getDefForEntity(target);
        // The map remembers stationary landmarks and resources. A moving target requires current sight.
        const stationary = def.kind !== 'unit' && (!def.wildlifeBehavior || target.resourceFelled);
        const explored = state.flags.revealMode !== 'normal' || engine.fog.getPlayerGrid(player.playerId)[engine.nav.index(tx, ty)];
        if (ally || ((visible || (stationary && explored)) && isEntityVisible(engine, player, target))) targetId = target.id;
      }
      for (const bid of cmd.buildingIds) {
        const b = engine.entities.get(bid);
        if (!b || b.ownerId !== cmd.playerId || !b.isComplete || b.action === 'dead') continue;
        const def = engine.getDefForEntity(b);
        if (def.kind !== 'building' || !(def.production?.trainableIds.length || def.tags.includes('castle'))) continue;
        b.rallyPoint = { ...cmd.target };
        b.rallyTargetEntityId = targetId;
      }
      break;
    }

    case 'set_stance': {
      for (const eid of cmd.entityIds) {
        const e = engine.entities.get(eid);
        if (!e || e.ownerId !== cmd.playerId) continue;
        e.stance = cmd.stance;
      }
      break;
    }

    case 'set_formation': {
      const units = marchingUnits(engine, cmd.entityIds, cmd.playerId);
      for (const unit of units) {
        unit.tacticalFormation = cmd.formation;
        state.garrisonOrders.delete(unit.id);
        unit.transportLanding = undefined;
      }
      state.march.reform(units, cmd.formation, player.team, e => engine.getDefForEntity(e));
      break;
    }

    case 'garrison': {
      const host = engine.entities.get(cmd.buildingId);
      if (!host || host.ownerId !== cmd.playerId || !host.isComplete || host.action === 'dead') return;
      const def = engine.getDefForEntity(host);
      if (!def.garrison || host.garrisonedInId !== undefined) return;
      const { allowedTags } = def.garrison;
      const wall = hasBattlements(def);
      if (!wall && host.garrisonedIds.length >= def.garrison.capacity) return;
      const units = marchingUnits(engine, cmd.entityIds, cmd.playerId);
      const assignments = wall ? assignBattlements(engine, state, host, units) : undefined;
      for (const unit of units) {
        const destination = assignments ? assignments.get(unit.id) : host;
        if (!destination || unit.id === host.id || unit.garrisonedIds.length ||
            (!wall && !engine.getDefForEntity(unit).tags.some(t => allowedTags.includes(t)))) continue;
        cancelMarch(state, unit);
        unit.gatherTargetId = undefined;
        unit.dropOffTargetId = undefined;
        unit.targetEntityId = undefined;
        unit.action = 'moving';
        unit.waypoints = [];
        state.garrisonOrders.set(unit.id, { buildingId: destination.id, revision: -1 });
      }
      break;
    }

    case 'ungarrison': {
      const host = engine.entities.get(cmd.buildingId);
      if (host?.ownerId === cmd.playerId && host.action !== 'dead') orderUngarrison(engine, state, host, cmd.target);
      break;
    }

    case 'stop': {
      for (const eid of cmd.entityIds) {
        const e = engine.entities.get(eid);
        if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
        cancelMarch(state, e);
        e.attackGroundTarget = undefined;
        e.waypoints = [];
        e.targetEntityId = undefined;
        e.gatherTargetId = undefined;
        e.action = 'idle';
      }
      break;
    }

    case 'delete_entity': {
      let popDirty = false;
      for (const eid of [...new Set(cmd.entityIds)].sort((a, b) => a - b)) {
        const e = engine.entities.get(eid);
        if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
        const def = engine.getDefForEntity(e);
        if (def.tags.includes('king')) continue;
        if (e.garrisonedIds.length && !hasBattlements(def)) releaseGarrison(engine, e);
        const cost = paidBuildCost(e) ?? def.cost;
        if (def.kind === 'building' && !e.isComplete && cost && e.constructionWorkTotal > 0) {
          const remaining = Math.max(0, e.constructionWorkTotal - e.constructionWorkDone);
          for (const r of ['food', 'wood', 'gold', 'stone'] as const) {
            const refund = Math.floor(cost[r] * remaining / e.constructionWorkTotal);
            if (refund > 0) player.resources[r] += refund;
          }
        }
        killEntity(engine, state, e);
        popDirty = true;
      }
      if (popDirty) recomputePopulations(engine, state);
      break;
    }

    default:
      break;
  }
}
