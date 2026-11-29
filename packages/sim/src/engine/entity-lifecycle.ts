import { AGE_ORDER, MILLI_TILE, type AgeId, type PlayerId } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { isBridgeProp } from '../nav/nav-grid.js';
import type { applyAgeBranch } from '../systems/abilities-edicts.js';
import { onCivAgeUp, onCivBuildingComplete } from '../systems/civ-hooks.js';
import { veteranHitPoints } from '../systems/combat.js';
import { BuildingTiles } from '../systems/building-tiles.js';
import { recomputeProsperity } from '../systems/m10a-depth.js';
import { dropHeldRelics } from '../systems/relic-monk.js';
import { hasBattlements } from '../systems/wall-battlements.js';
import { completeTacticsEntity, registerTacticsEntity, removeTacticsEntity } from '../systems/tactics-m10b.js';
import { isGateDef, isWallDef, syncWallAndGateOrientations } from '../systems/wall-topology.js';
import { isValidEntityFootprint, withEntityFootprint, type SimEntity, type SimPlayerState } from '../types.js';
import { getElevationAtTile, type EngineState } from './engine-state.js';
import { cancelMarch, releaseGarrison } from './unit-orders.js';

export function spawnEntityAtTile(
  engine: SimEngine,
  state: EngineState,
  defId: string,
  ownerId: PlayerId,
  tileX: number,
  tileY: number,
  isComplete: boolean,
  facingMilliDeg = 0,
  footprintTilesX?: number,
  footprintTilesY?: number,
): SimEntity {
  const owner = engine.players.get(ownerId);
  const baseDef = owner?.resolvedDefs.get(defId) ?? engine.registry.getEntity(defId);
  const explicitSize = footprintTilesX !== undefined || footprintTilesY !== undefined;
  const size = { footprintTilesX, footprintTilesY };
  if (explicitSize && !isValidEntityFootprint(size, baseDef)) {
    throw new RangeError(`Invalid footprint ${footprintTilesX}×${footprintTilesY} for ${defId}`);
  }
  const def = explicitSize ? withEntityFootprint(size, baseDef) : baseDef;
  const w = def.footprint.tilesX ?? 1, h = def.footprint.tilesY ?? 1;
  if (explicitSize && (tileX < 0 || tileY < 0 || tileX + w > engine.nav.width || tileY + h > engine.nav.height)) {
    throw new RangeError(`Footprint of ${defId} at (${tileX}, ${tileY}) extends outside the map`);
  }
  const id = state.nextEntityId++;

  let x: number;
  let y: number;
  if (def.footprint.shape === 'grid') {
    x = tileX * MILLI_TILE + Math.trunc((w * MILLI_TILE) / 2);
    y = tileY * MILLI_TILE + Math.trunc((h * MILLI_TILE) / 2);
    if (def.footprint.blocksMovement) {
      engine.nav.stampObstacle(tileX, tileY, w, h, 1, def.footprint.isGate ? owner?.team : undefined);
    }
  } else {
    x = tileToMilliCenter(tileX);
    y = tileToMilliCenter(tileY);
  }

  const elev = getElevationAtTile(engine.map, milliToTile(x), milliToTile(y));
  const maxHp = def.health?.maxHp ?? 100;
  const workTotal = Math.max(1, def.buildTicks);

  const entity: SimEntity = {
    id,
    defId,
    ownerId,
    x,
    y,
    z: elev * 750,
    facingMilliDeg: def.footprint.variableSpan && w !== h ? (h > w ? 90_000 : 0) : facingMilliDeg,
    ...(explicitSize && baseDef.footprint.variableSpan ? { footprintTilesX: w, footprintTilesY: h } : {}),
    hp: isComplete ? maxHp : Math.max(1, Math.floor(maxHp * 0.1)),
    maxHp,
    action: 'idle',
    stance: def.kind === 'unit' ? 'aggressive' : 'stand_ground',
    formation: 'box',
    waypoints: [],
    commandQueue: [],
    carryAmount: 0,
    gatherAccumMilli: 0,
    resourceRemaining: def.resourceNode?.initialAmount,
    constructionWorkDone: isComplete ? workTotal : 0,
    constructionWorkTotal: workTotal,
    isComplete,
    productionQueue: [],
    garrisonedIds: [],
    attackCooldownTicks: 0,
  };

  const anchorX = def.footprint.shape === 'grid' ? tileX : undefined;
  const anchorY = def.footprint.shape === 'grid' ? tileY : undefined;
  if (def.kind === 'building') BuildingTiles.initialize(entity, anchorX, anchorY);
  else {
    entity.tileX = anchorX;
    entity.tileY = anchorY;
  }
  engine.entities.set(id, entity);
  if (isBridgeProp(defId)) engine.nav.stampBridge(tileX, tileY, def.footprint.tilesX, def.footprint.tilesY);
  registerTacticsEntity(engine, entity);
  if (isWallDef(def) || isGateDef(def)) {
    syncWallAndGateOrientations(engine, tileX, tileY, w, h, ownerId);
  }
  if (owner && isComplete && (def.prosperityPoints || def.tags.includes('town_center'))) {
    recomputeProsperity(engine, owner);
  }
  state.pendingEvents.push({
    type: 'entity_spawned',
    tick: engine.tick,
    entityId: id,
    defId,
    ownerId,
    x,
    y,
  });
  return entity;
}

export function killEntity(engine: SimEngine, state: EngineState, entity: SimEntity, reason?: 'replacement'): void {
  if (entity.action === 'dead') return;
  state.carriedFarmIds.delete(entity.id);
  cancelMarch(state, entity);
  entity.hp = 0;
  removeTacticsEntity(engine, entity);
  engine.entities.markDead(entity);
  const def = engine.getDefForEntity(entity);
  state.analytics?.recordLoss(entity, def);
  if (isBridgeProp(entity.defId) && entity.tileX !== undefined && entity.tileY !== undefined) {
    engine.nav.stampBridge(entity.tileX, entity.tileY, def.footprint.tilesX, def.footprint.tilesY, -1);
  }
  const owner = engine.players.get(entity.ownerId);
  if (owner && entity.isComplete && (def.prosperityPoints || def.tags.includes('town_center'))) {
    recomputeProsperity(engine, owner);
  }
  if (def.footprint.blocksMovement && entity.tileX !== undefined && entity.tileY !== undefined) {
    const w = def.footprint.tilesX ?? 1;
    const h = def.footprint.tilesY ?? 1;
    engine.nav.stampObstacle(entity.tileX, entity.tileY, w, h, -1,
      def.footprint.isGate ? engine.players.get(entity.ownerId)?.team : undefined);
    if (def.footprint.isGate) {
      for (let dy = 0; dy < h; dy++) for (let dx = 0; dx < w; dx++) {
        engine.nav.clearGateAccess(engine.nav.index(entity.tileX + dx, entity.tileY + dy));
      }
    }
    if (isWallDef(def) || isGateDef(def)) {
      syncWallAndGateOrientations(engine, entity.tileX, entity.tileY, w, h, entity.ownerId);
    }
  }
  // Debug selection can include an occupant or stored relic independently of its host.
  if (entity.garrisonedInId !== undefined) {
    const host = engine.entities.get(entity.garrisonedInId);
    if (host) {
      host.garrisonedIds = host.garrisonedIds.filter(id => id !== entity.id);
      if (host.carryingRelicId === entity.id) {
        host.carryingRelicId = undefined;
        if (host.action === 'returning') {
          host.action = 'idle';
          host.dropOffTargetId = undefined;
          host.waypoints = [];
        }
      } else if (def.tags.includes('relic') && host.relicCount) host.relicCount--;
    }
    entity.garrisonedInId = undefined;
    entity.mountedOnWallId = undefined;
  }
  if (hasBattlements(def) && reason !== 'replacement') {
    state.tacticalCallout?.(engine.tick, 'wall_breach', entity.x, entity.y);
    for (const id of entity.garrisonedIds) {
      const archer = engine.entities.get(id);
      if (archer?.mountedOnWallId === entity.id) {
        archer.hp = Math.max(1, archer.hp - Math.floor(archer.maxHp / 4));
      }
    }
  }
  releaseGarrison(engine, entity);
  if (def.tags.includes('transport')) {
    // Only passengers for whom there was no safe exit remain aboard the wreck.
    for (const id of [...entity.garrisonedIds]) {
      const passenger = engine.entities.get(id);
      if (passenger) killEntity(engine, state, passenger);
    }
  }
  dropHeldRelics(engine, entity);
  state.pendingEvents.push({ type: 'entity_died', tick: engine.tick, entityId: entity.id,
    defId: entity.defId, ownerId: entity.ownerId, x: entity.x, y: entity.y });
}

export function resourceDepleted(engine: SimEngine, state: EngineState, node: SimEntity): void {
  cancelMarch(state, node);
  removeTacticsEntity(engine, node);
  engine.entities.markDead(node);
  const def = engine.getDefForEntity(node);
  if (def.resourceNode?.clearsObstacleOnDeplete && def.footprint.blocksMovement &&
      node.tileX !== undefined && node.tileY !== undefined) {
    engine.nav.stampObstacle(
      node.tileX,
      node.tileY,
      def.footprint.tilesX ?? 1,
      def.footprint.tilesY ?? 1,
      -1,
      def.footprint.isGate ? engine.players.get(node.ownerId)?.team : undefined,
    );
  }
  state.pendingEvents.push({
    type: 'resource_depleted',
    tick: engine.tick,
    entityId: node.id,
    tileX: node.tileX ?? milliToTile(node.x),
    tileY: node.tileY ?? milliToTile(node.y),
  });
}

/** Promotions compound independently of permanent upgrades. Keep the existing wound deficit. */
export function refreshEntityHealth(engine: SimEngine, entity: SimEntity): void {
  const baseMax = engine.getDefForEntity(entity).health?.maxHp ?? 100;
  const newMax = veteranHitPoints(baseMax, entity.veteranRank ?? 0);
  entity.hp = Math.max(1, Math.min(newMax, entity.hp + newMax - entity.maxHp));
  entity.maxHp = newMax;
}

export function rebuildResolvedDefs(engine: SimEngine, player: SimPlayerState): void {
  const branches = new Set(Object.values(player.chosenAgeBranches ?? {}));
  const changedHp = new Set<string>();
  const capacityMods = [...player.researchedTechIds].map(id => engine.registry.techs.get(id)).filter(tech => tech !== undefined)
    .sort((a, b) => AGE_ORDER.indexOf(a.age) - AGE_ORDER.indexOf(b.age) || a.id.localeCompare(b.id))
    .flatMap(tech => tech.modifiers).filter(mod => mod.stat === 'garrison.capacity');
  for (const defId of engine.registry.entities.keys()) {
    const previous = player.resolvedDefs.get(defId)?.health?.maxHp;
    const def = engine.registry.resolveEntityDef(defId, player.civId, player.age, player.researchedTechIds, branches,
      player.economicPolicyId, player.doctrineId);
    if (def.garrison) {
      for (const { target, condition, op, value } of capacityMods) {
        if ((target.defIds?.length && !target.defIds.includes(defId)) ||
            target.tags?.some(tag => !def.tags.includes(tag)) || target.notTags?.some(tag => def.tags.includes(tag)) ||
            (condition?.minAge && AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(condition.minAge)) ||
            (condition?.maxAge && AGE_ORDER.indexOf(player.age) > AGE_ORDER.indexOf(condition.maxAge)) ||
            (condition?.requiresTech && !player.researchedTechIds.has(condition.requiresTech))) continue;
        const current = def.garrison.capacity;
        def.garrison.capacity = Math.max(0, Math.round(op === 'add' ? current + value : op === 'mul' ? current * value : value));
      }
    }
    player.resolvedDefs.set(defId, def);
    if (previous !== undefined && def.health && def.health.maxHp !== previous) {
      changedHp.add(defId);
    }
  }
  engine.entities.roster.resolvedDefinitionsChanged(player);
  if (!changedHp.size) return;
  for (const entity of engine.entities.roster.liveEntities) {
    if (entity.ownerId === player.playerId && entity.action !== 'dead' && changedHp.has(entity.defId)) {
      refreshEntityHealth(engine, entity);
    }
  }
}

export function recomputePopulations(engine: SimEngine, state: EngineState): void {
  for (const p of engine.players.values()) {
    p.population = 0;
    p.populationCap = 0;
  }
  for (const e of engine.entities.roster.populationSources) {
    if (e.action === 'dead') continue;
    const owner = engine.players.get(e.ownerId);
    if (!owner) continue;
    const def = engine.getDefForEntity(e);
    owner.population += def.populationCost;
    if (e.isComplete) {
      owner.populationCap += def.populationProvided;
    }
  }
  for (const p of engine.players.values()) {
    p.populationCap = Math.min(state.maxPopCap, p.populationCap);
    state.analytics?.recordPopulation(p.playerId, p.population);
  }
}

export function setAge(engine: SimEngine, state: EngineState, player: SimPlayerState, newAge: AgeId): void {
  const advancing = AGE_ORDER.indexOf(newAge) > AGE_ORDER.indexOf(player.age);
  player.age = newAge;
  state.analytics?.recordAge(player.playerId, newAge, engine.tick);
  rebuildResolvedDefs(engine, player);
  recomputePopulations(engine, state);
  state.pendingEvents.push({ type: 'age_advanced', tick: engine.tick, playerId: player.playerId, newAge });
  if (advancing) onCivAgeUp(engine, state.pendingEvents, player);
}

export function buildingCompleted(engine: SimEngine, state: EngineState, site: SimEntity, advance: typeof applyAgeBranch): void {
  completeTacticsEntity(engine, site);
  engine.entities.roster.buildingTopologyVersion++;
  recomputePopulations(engine, state);
  const owner = engine.players.get(site.ownerId);
  if (owner) {
    owner.score += 100;
    onCivBuildingComplete(engine, state.pendingEvents, owner, site);
    recomputeProsperity(engine, owner);
    if (site.landmarkAgeTarget) advance(engine, state, owner, site.landmarkAgeTarget, site.landmarkBranchId, site);
  }
  state.pendingEvents.push({ type: 'building_completed', tick: engine.tick,
    entityId: site.id, defId: site.defId, ownerId: site.ownerId });
}
