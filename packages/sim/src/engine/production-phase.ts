import type { EntityDef, ProductionQueueItemView, Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep } from '../nav/clearance.js';
import { applyAgeBranch, edictEffects } from '../systems/abilities-edicts.js';
import { EntityAreaIndex } from '../systems/area-index.js';
import { onCivUnitSpawn } from '../systems/civ-hooks.js';
import { isHostile, isMutualAlly } from '../systems/diplomacy.js';
import { canGatherResource } from '../systems/economy.js';
import { prosperityTierDef } from '../systems/m10a-depth.js';
import { stepProductionSystem } from '../systems/production.js';
import { isEntityVisible } from '../systems/tactics-m10b.js';
import { isInsideGarrison } from '../systems/wall-battlements.js';
import type { SimEntity } from '../types.js';
import { executeCommand } from './command-dispatcher.js';
import type { EngineState } from './engine-state.js';
import { rebuildResolvedDefs, recomputePopulations } from './entity-lifecycle.js';
import { assignGuard } from './unit-orders.js';

/** Launch from the nearest free water tile bordering the actual footprint. */
function launchTile(engine: SimEngine, dock: SimEntity, ship: EntityDef, occupied: EntityAreaIndex, maxRadius: number): Vec2i | undefined {
  const footprint = engine.getDefForEntity(dock).footprint;
  const x0 = dock.tileX!, y0 = dock.tileY!;
  const x1 = x0 + (footprint.tilesX ?? 1), y1 = y0 + (footprint.tilesY ?? 1);
  const profile = { mask: ship.footprint.passabilityMask, team: engine.players.get(dock.ownerId)?.team,
    radius: ship.footprint.radiusMilli ?? 300 };
  let best: Vec2i | undefined, bestSq = Infinity;
  for (let y = y0 - 1; y <= y1; y++) {
    for (let x = x0 - 1; x <= x1; x++) {
      if (x >= x0 && x < x1 && y >= y0 && y < y1) continue;
      const p = { x: tileToMilliCenter(x), y: tileToMilliCenter(y) };
      const sq = (p.x - dock.x) ** 2 + (p.y - dock.y) ** 2;
      if (sq >= bestSq || !clearSweep(engine.nav, p, p, profile)) continue;
      let blocked = false;
      for (const other of occupied.around(p, profile.radius + maxRadius)) {
        if (other.action === 'dead' || other.garrisonedInId !== undefined) continue;
        const combined = profile.radius + (engine.getDefForEntity(other).footprint.radiusMilli ?? 300);
        if ((p.x - other.x) ** 2 + (p.y - other.y) ** 2 < combined ** 2) { blocked = true; break; }
      }
      if (blocked) continue;
      best = { x, y };
      bestSq = sq;
    }
  }
  return best;
}

// Recheck defaults when buildings or their resolved definitions change.
const rallyTopology = new WeakMap<SimEngine, number>();
interface ProductionFrame {
  ageOrders: { building: SimEntity; head: ProductionQueueItemView }[];
  shipOrders: Map<SimEntity, ProductionQueueItemView>;
  producing: SimEntity[];
  launchArea?: EntityAreaIndex;
}
const frames = new WeakMap<SimEngine, ProductionFrame>();

function setDefaultRally(engine: SimEngine, building: SimEntity): void {
  const owner = engine.players.get(building.ownerId);
  if (!owner) return;
  const def = engine.getDefForEntity(building);
  const first = def.production?.trainableIds[0];
  if (def.kind !== 'building' || (!first && !def.tags.includes('castle'))) return;
  const mask = first ? engine.registry.getEntity(first).footprint.passabilityMask : def.footprint.passabilityMask;
  const width = def.footprint.tilesX ?? 1, height = def.footprint.tilesY ?? 1;
  const tile = engine.nav.findNearestWalkableTile((building.tileX ?? milliToTile(building.x)) + Math.floor(width / 2),
    (building.tileY ?? milliToTile(building.y)) + height + 1, mask, Math.max(width, height) + 2, owner.team);
  if (tile) building.rallyPoint = { x: tileToMilliCenter(tile.x), y: tileToMilliCenter(tile.y) };
}

function rallyTrainedUnit(engine: SimEngine, state: EngineState, building: SimEntity, unit: SimEntity, def: EntityDef): void {
  if (!building.rallyPoint) return;
  const actors = { playerId: unit.ownerId, entityIds: [unit.id] };
  let point = building.rallyPoint;
  let march: 'move' | 'attack_move' = 'move';
  const target = building.rallyTargetEntityId === undefined ? undefined : engine.entities.get(building.rallyTargetEntityId);
  if (target) {
    const owner = engine.players.get(unit.ownerId)!;
    const other = engine.players.get(target.ownerId);
    const friend = other && isMutualAlly(owner, other);
    const targetDef = engine.getDefForEntity(target);
    const enemy = other && isHostile(owner, other) && (targetDef.kind === 'unit' || targetDef.kind === 'building');
    const live = target.action !== 'dead' && !isInsideGarrison(target);
    const visible = friend || ((state.flags.revealMode === 'visible' ||
      engine.fog.isTileVisibleForPlayer(unit.ownerId, milliToTile(target.x), milliToTile(target.y))) &&
      isEntityVisible(engine, owner, target));
    if (enemy) {
      // A hidden or fallen enemy leaves only the position the player actually picked.
      if (def.combat) march = 'attack_move';
      if (live && visible) {
        executeCommand(engine, state, { ...actors, type: 'attack_target', targetEntityId: target.id });
        if (unit.targetEntityId === target.id || unit.convertTargetId === target.id) return;
      }
    } else if (live) {
      const villager = def.tags.includes('villager');
      if (villager && target.ownerId === unit.ownerId && !target.isComplete && targetDef.kind === 'building') {
        executeCommand(engine, state, { ...actors, type: 'gather', resourceEntityId: target.id });
        return;
      }
      if ((target.resourceRemaining ?? 0) > 0 && canGatherResource(def, targetDef) &&
          (!targetDef.resourceNode?.isFarm || target.ownerId === unit.ownerId) &&
          (visible || !targetDef.locomotion || target.resourceFelled)) {
        executeCommand(engine, state, { ...actors, type: 'gather', resourceEntityId: target.id });
        if (unit.gatherTargetId !== undefined) return;
      }
      if (villager && friend && target.isComplete && target.hp < target.maxHp &&
          (targetDef.kind === 'building' || targetDef.tags.includes('siege'))) {
        executeCommand(engine, state, { ...actors, type: 'repair', targetEntityId: target.id });
        return;
      }
      if (def.tags.includes('trade') && targetDef.kind === 'building') {
        executeCommand(engine, state, { ...actors, type: 'trade', targetMarketId: target.id });
        if (unit.tradeRemoteMarketId === target.id) return;
      }
      if (target.ownerId === unit.ownerId && targetDef.garrison) {
        executeCommand(engine, state, { ...actors, type: 'garrison', buildingId: target.id });
        if (state.garrisonOrders.has(unit.id)) return;
      }
      if (target.ownerId === unit.ownerId && targetDef.kind === 'unit' && assignGuard(engine, state, unit, target)) return;
      if (friend && targetDef.kind === 'unit') point = { x: target.x, y: target.y };
    }
  }
  executeCommand(engine, state, { ...actors, type: march, target: point });
}

export function stepProduction(engine: SimEngine, state: EngineState, bonuses: ReadonlyMap<number, number>): void {
  let frame = frames.get(engine);
  if (!frame) frames.set(engine, frame = { ageOrders: [], shipOrders: new Map(), producing: [] });
  const { ageOrders, shipOrders, producing } = frame;
  producing.length = ageOrders.length = 0;
  shipOrders.clear();
  let occupied: EntityAreaIndex | undefined;
  let maxRadius = 0;
  const roster = engine.entities.roster;
  const refreshDefaults = rallyTopology.get(engine) !== roster.buildingTopologyVersion;
  if (refreshDefaults) rallyTopology.set(engine, roster.buildingTopologyVersion);
  for (const building of roster.productionHosts) {
    if (refreshDefaults && !building.rallyPoint && building.isComplete) setDefaultRally(engine, building);
    const head = building.productionQueue[0];
    if (!head || building.action === 'dead' || !building.isComplete) continue;
    const owner = engine.players.get(building.ownerId);
    if (!owner) continue;
    // The building can change hands after its original owner paid for a unit.
    if (head.kind === 'unit' && !state.allowsUnit(engine.registry.getCivilization(owner.civId), head.id)) {
      building.productionQueue.shift();
      continue;
    }
    if (state.flags.instantBuild) {
      head.progressTicks = head.totalTicks - 1;
    } else if (head.kind === 'unit') {
      const host = engine.getDefForEntity(building);
      let pct = host.tags.includes('military') ? (bonuses.get(building.id) ?? 0) +
        (edictEffects(engine.registry, owner)?.trainSpeedPct ?? 0) : 0;
      if (host.tags.includes('town_center') && owner.resolvedDefs.get(head.id)?.tags.includes('villager')) {
        pct += prosperityTierDef(engine, owner)?.villagerTrainPct ?? 0;
      }
      // A 45% edict adds 45 training ticks per 100 frames without fractional queue progress.
      const phase = engine.tick % 100;
      const extra = Math.floor((phase + 1) * pct / 100) - Math.floor(phase * pct / 100);
      head.progressTicks = Math.min(head.totalTicks, head.progressTicks + extra);
    }
    if (head.kind === 'unit' && head.progressTicks + 1 >= head.totalTicks &&
        engine.registry.getEntity(head.id).tags.includes('ship')) {
      shipOrders.set(building, head);
    }
    if (head.kind === 'age' && head.progressTicks + 1 >= head.totalTicks) ageOrders.push({ building, head });
    producing.push(building);
  }
  if (!producing.length) return;
  stepProductionSystem({
    tick: engine.tick,
    producing,
    players: engine.players,
    registry: engine.registry,
    events: state.pendingEvents,
    getDef: (e) => engine.getDefForEntity(e),
    spawnTrainedUnit: (building, unitDefId) => {
      const bDef = engine.getDefForEntity(building);
      const spawnTileX = (building.tileX ?? milliToTile(building.x)) + Math.floor((bDef.footprint.tilesX ?? 2) / 2);
      const spawnTileY = (building.tileY ?? milliToTile(building.y)) + (bDef.footprint.tilesY ?? 2);
      const uDef = engine.players.get(building.ownerId)?.resolvedDefs.get(unitDefId) ?? engine.registry.getEntity(unitDefId);
      const shipOrder = shipOrders.get(building);
      if (shipOrder && !occupied) {
        occupied = (frame.launchArea ??= new EntityAreaIndex()).sync(roster.mobile);
        maxRadius = 0;
        for (const other of roster.mobile) maxRadius = Math.max(maxRadius, engine.getDefForEntity(other).footprint.radiusMilli ?? 300);
      }
      const free = shipOrder ? launchTile(engine, building, uDef, occupied!, maxRadius) : engine.nav.findNearestWalkableTile(
        spawnTileX, spawnTileY, uDef.footprint.passabilityMask, 5, engine.players.get(building.ownerId)?.team);
      if (shipOrder && !free) {
        // Production removed the completed head. Keep the paid ship queued until a berth opens.
        building.productionQueue.unshift(shipOrder);
        return;
      }
      const unit = engine.spawnEntityAtTile(
        unitDefId,
        building.ownerId,
        free?.x ?? spawnTileX,
        free?.y ?? spawnTileY,
        true,
      );
      onCivUnitSpawn(engine, state.pendingEvents, engine.players.get(unit.ownerId)!, unit);
      recomputePopulations(engine, state);

      rallyTrainedUnit(engine, state, building, unit, uDef);
      if (occupied && uDef.locomotion) {
        occupied.append(unit);
        maxRadius = Math.max(maxRadius, uDef.footprint.radiusMilli ?? 300);
      }
    },
    onAgeAdvanced: (player, newAge) => {
      // The production core has just removed this item. Keep its branch tied to that exact order.
      const order = ageOrders.find(({ building, head }) => building.ownerId === player.playerId &&
        head.id === newAge && building.productionQueue[0] !== head);
      applyAgeBranch(engine, state, player, newAge, order?.head.branchId);
      occupied = undefined; // An age reward can spawn several additional units.
    },
    onTechCompleted: (player, techId) => {
      player.researchedTechIds.add(techId);
      player.score += 150;
      rebuildResolvedDefs(engine, player);
      occupied = undefined; // Research can change hull dimensions used for the remaining berths.
      recomputePopulations(engine, state);
    },
  });
}
