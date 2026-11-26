import { GAIA_PLAYER_ID, type AgeId, type EntityDef, type PlayerId, type SimCommand, type Vec2i } from '@empire/contracts';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { clearSweep } from '../nav/clearance.js';
import type { SimPlayerState } from '../types.js';
import type { EngineState } from './engine-state.js';
import { killEntity, recomputePopulations, setAge } from './entity-lifecycle.js';

type DebugCommand = Extract<SimCommand, { type: `debug_${string}` }>;

/** Prefer the requested anchor. If occupied, minimize squared tile distance, then row and column. */
function debugSpawnTile(engine: SimEngine, def: EntityDef, ownerId: PlayerId, tileX: number, tileY: number): Vec2i | undefined {
  const fp = def.footprint;
  const w = fp.tilesX ?? 1, h = fp.tilesY ?? 1;
  const maxX = engine.map.width - w, maxY = engine.map.height - h;
  if (maxX < 0 || maxY < 0) return;
  const x0 = Math.max(0, Math.min(maxX, tileX)), y0 = Math.max(0, Math.min(maxY, tileY));
  const domain = fp.passabilityMask;
  const profile = { mask: domain, team: engine.players.get(ownerId)?.team, radius: fp.radiusMilli ?? 0 };
  // Movable actors and walkable placements are absent from NavGrid. Reserve their
  // occupied cells too so repeated spawns in one command bundle spread predictably.
  const occupied = new Uint8Array(engine.map.width * engine.map.height);
  for (const e of engine.entities.values()) {
    if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
    const other = engine.getDefForEntity(e).footprint;
    const left = e.tileX ?? milliToTile(e.x), top = e.tileY ?? milliToTile(e.y);
    for (let y = top; y < top + (other.tilesY ?? 1); y++) {
      for (let x = left; x < left + (other.tilesX ?? 1); x++) occupied[engine.nav.index(x, y)] = 1;
    }
  }
  const fits = (x: number, y: number) => {
    if (def.kind === 'building' && !engine.nav.canPlaceBuilding(x, y, w, h)) return false;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        if (occupied[engine.nav.index(x + dx, y + dy)] ||
            !engine.nav.isWalkable(x + dx, y + dy, domain, profile.team)) return false;
      }
    }
    if (fp.shape !== 'circle') return true;
    const center = { x: tileToMilliCenter(x), y: tileToMilliCenter(y) };
    return clearSweep(engine.nav, center, center, profile);
  };
  if (fits(x0, y0)) return { x: x0, y: y0 };
  let best: Vec2i | undefined;
  let bestDistance = Infinity;
  for (let y = 0; y <= maxY; y++) {
    for (let x = 0; x <= maxX; x++) {
      const d = (x - x0) ** 2 + (y - y0) ** 2;
      if (d < bestDistance && fits(x, y)) { best = { x, y }; bestDistance = d; }
    }
  }
  return best;
}

export function executeDebugCommand(engine: SimEngine, state: EngineState, player: SimPlayerState, cmd: DebugCommand): void {
  switch (cmd.type) {
    case 'debug_grant_resources':
      for (const key of ['food', 'wood', 'gold', 'stone'] as const) player.resources[key] += cmd.resources[key];
      break;

    case 'debug_set_flags':
      state.flags = Object.freeze({
        instantBuild: cmd.instantBuild ?? state.flags.instantBuild,
        revealMode: cmd.revealMode ?? state.flags.revealMode,
      });
      break;

    case 'debug_set_age': {
      // A queued advance from the previous age must not revert a later jump.
      if (player.age !== cmd.age) {
        for (const e of engine.entities.values()) {
          if (e.ownerId !== player.playerId || e.action === 'dead' || !e.productionQueue.some(q => q.kind === 'age')) continue;
          for (const q of e.productionQueue) {
            if (q.kind !== 'age') continue;
            const cost = engine.registry.getAge(q.id as AgeId).advanceCost;
            for (const key of ['food', 'wood', 'gold', 'stone'] as const) player.resources[key] += cost[key];
          }
          e.productionQueue = e.productionQueue.filter(q => q.kind !== 'age');
        }
      }
      setAge(engine, state, player, cmd.age);
      break;
    }

    case 'debug_spawn_entity': {
      if (cmd.ownerId !== GAIA_PLAYER_ID && !engine.players.has(cmd.ownerId)) return;
      const def = engine.players.get(cmd.ownerId)?.resolvedDefs.get(cmd.defId) ?? engine.registry.entities.get(cmd.defId);
      if (!def) return;
      const tile = debugSpawnTile(engine, def, cmd.ownerId, cmd.tileX, cmd.tileY);
      if (!tile) return;
      engine.spawnEntityAtTile(def.id, cmd.ownerId, tile.x, tile.y, cmd.complete ?? true);
      recomputePopulations(engine, state);
      break;
    }

    case 'debug_kill_entities':
      for (const id of [...new Set(cmd.entityIds)].sort((a, b) => a - b)) {
        const e = engine.entities.get(id);
        if (e && e.action !== 'dead') killEntity(engine, state, e);
      }
      recomputePopulations(engine, state);
      break;
  }
}
