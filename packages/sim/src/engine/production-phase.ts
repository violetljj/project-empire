import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { stepProductionSystem } from '../systems/production.js';
import { executeCommand } from './command-dispatcher.js';
import type { EngineState } from './engine-state.js';
import { rebuildResolvedDefs, recomputePopulations, setAge } from './entity-lifecycle.js';

export function stepProduction(engine: SimEngine, state: EngineState): void {
  if (state.flags.instantBuild) {
    // Advance only the active item. Production still handles population caps,
    // rally points and completion hooks; waiting items keep their original duration.
    for (const e of engine.entities.values()) {
      const head = e.productionQueue[0];
      if (head && e.action !== 'dead' && e.isComplete) head.progressTicks = head.totalTicks - 1;
    }
  }
  stepProductionSystem({
    tick: engine.tick,
    entities: engine.entities,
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
      player.score += 500;
      setAge(engine, state, player, newAge);
    },
    onTechCompleted: (player, techId) => {
      player.researchedTechIds.add(techId);
      player.score += 150;
      rebuildResolvedDefs(engine, player);
      // Apply maxHp increases to existing units/buildings cleanly
      for (const e of engine.entities.values()) {
        if (e.ownerId !== player.playerId || e.action === 'dead') continue;
        const def = engine.getDefForEntity(e);
        if (def.health && def.health.maxHp > e.maxHp) {
          const delta = def.health.maxHp - e.maxHp;
          e.maxHp = def.health.maxHp;
          e.hp += delta;
        }
      }
      recomputePopulations(engine, state);
    },
  });
}
