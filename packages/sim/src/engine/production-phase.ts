import type { EntityDef, ProductionQueueItemView, Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep } from '../nav/clearance.js';
import { applyAgeBranch, edictEffects } from '../systems/abilities-edicts.js';
import { onCivUnitSpawn } from '../systems/civ-hooks.js';
import { canGatherResource } from '../systems/economy.js';
import { prosperityTierDef } from '../systems/m10a-depth.js';
import { stepProductionSystem } from '../systems/production.js';
import type { SimEntity } from '../types.js';
import { executeCommand } from './command-dispatcher.js';
import type { EngineState } from './engine-state.js';
import { rebuildResolvedDefs, recomputePopulations } from './entity-lifecycle.js';

/** Launch from the nearest free water tile bordering the actual footprint. */
function launchTile(engine: SimEngine, dock: SimEntity, ship: EntityDef): Vec2i | undefined {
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
      if (engine.entities.roster.mobile.some(other => other.action !== 'dead' && other.garrisonedInId === undefined &&
        (p.x - other.x) ** 2 + (p.y - other.y) ** 2 <
          (profile.radius + (engine.getDefForEntity(other).footprint.radiusMilli ?? 300)) ** 2)) continue;
      best = { x, y };
      bestSq = sq;
    }
  }
  return best;
}

export function stepProduction(engine: SimEngine, state: EngineState, bonuses: ReadonlyMap<number, number>): void {
  const ageOrders: { building: SimEntity; head: ProductionQueueItemView }[] = [];
  const shipOrders = new Map<SimEntity, ProductionQueueItemView>();
  const producing: SimEntity[] = [];
  for (const building of engine.entities.roster.productionHosts) {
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
      const free = shipOrder ? launchTile(engine, building, uDef) : engine.nav.findNearestWalkableTile(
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

      // Execute building rally point automatically
      if (building.rallyTargetEntityId !== undefined) {
        const rTarget = engine.entities.get(building.rallyTargetEntityId);
        if (rTarget && (rTarget.resourceRemaining ?? 0) > 0 && canGatherResource(uDef, engine.getDefForEntity(rTarget))) {
          executeCommand(engine, state, {
            type: 'gather',
            playerId: building.ownerId,
            entityIds: [unit.id],
            resourceEntityId: rTarget.id,
          });
          return;
        }
      }
      if (building.rallyPoint) {
        executeCommand(engine, state, {
          type: 'move',
          playerId: building.ownerId,
          entityIds: [unit.id],
          target: building.rallyPoint,
        });
      }
    },
    onAgeAdvanced: (player, newAge) => {
      // The production core has just removed this item. Keep its branch tied to that exact order.
      const order = ageOrders.find(({ building, head }) => building.ownerId === player.playerId &&
        head.id === newAge && building.productionQueue[0] !== head);
      applyAgeBranch(engine, state, player, newAge, order?.head.branchId);
    },
    onTechCompleted: (player, techId) => {
      player.researchedTechIds.add(techId);
      player.score += 150;
      rebuildResolvedDefs(engine, player);
      recomputePopulations(engine, state);
    },
  });
}
