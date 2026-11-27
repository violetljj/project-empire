import type { ProductionQueueItemView } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { applyAgeBranch, edictEffects } from '../systems/abilities-edicts.js';
import { onCivUnitSpawn } from '../systems/civ-hooks.js';
import { prosperityTierDef } from '../systems/m10a-depth.js';
import { stepProductionSystem } from '../systems/production.js';
import type { SimEntity } from '../types.js';
import { executeCommand } from './command-dispatcher.js';
import type { EngineState } from './engine-state.js';
import { rebuildResolvedDefs, recomputePopulations } from './entity-lifecycle.js';

export function stepProduction(engine: SimEngine, state: EngineState, bonuses: ReadonlyMap<number, number>): void {
  const ageOrders: { building: SimEntity; head: ProductionQueueItemView }[] = [];
  const producing: SimEntity[] = [];
  for (const e of engine.entities.values()) if (e.productionQueue.length) producing.push(e);
  producing.sort((a, b) => a.id - b.id);
  for (const building of producing) {
    const head = building.productionQueue[0];
    if (!head || building.action === 'dead' || !building.isComplete) continue;
    if (state.flags.instantBuild) {
      head.progressTicks = head.totalTicks - 1;
    } else if (head.kind === 'unit') {
      const host = engine.getDefForEntity(building);
      const owner = engine.players.get(building.ownerId);
      let pct = host.tags.includes('military') ? (bonuses.get(building.id) ?? 0) +
        (edictEffects(engine.registry, owner)?.trainSpeedPct ?? 0) : 0;
      if (host.tags.includes('town_center') && owner?.resolvedDefs.get(head.id)?.tags.includes('villager')) {
        pct += prosperityTierDef(engine, owner)?.villagerTrainPct ?? 0;
      }
      // A 45% edict adds 45 training ticks per 100 frames without fractional queue progress.
      const phase = engine.tick % 100;
      const extra = Math.floor((phase + 1) * pct / 100) - Math.floor(phase * pct / 100);
      head.progressTicks = Math.min(head.totalTicks, head.progressTicks + extra);
    }
    if (head.kind === 'age' && head.progressTicks + 1 >= head.totalTicks) ageOrders.push({ building, head });
  }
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
      const free = engine.nav.findNearestWalkableTile(
        spawnTileX, spawnTileY, uDef.footprint.passabilityMask, 5, engine.players.get(building.ownerId)?.team,
      );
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
        if (rTarget && (rTarget.resourceRemaining ?? 0) > 0 && uDef.gatherer) {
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
