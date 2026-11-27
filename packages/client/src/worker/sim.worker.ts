import {
  FogState,
  MILLI_TILE,
  SIM_TICK_MS,
  type AIDifficulty,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
  type ReplayDocument,
  type SimCommand,
  type VictoryMode,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SeededRng } from '@empire/math';
import {
  SimEngine,
  createSandboxScenario,
  generateStarterMap,
  type MatchPlayerConfig,
  type SandboxScenarioId,
} from '@empire/sim';

export type MatchFormat = '1v1' | '2v2' | '3v3' | '4v4' | 'ffa4' | 'ffa6' | 'ffa8';

export type ClientToWorkerMsg =
  | {
      type: 'init';
      seed: number;
      playerCivId: string;
      enemyCivId: string;
      aiDifficulty: AIDifficulty;
      templateId: string;
      mapSize: number;
      matchFormat?: MatchFormat;
      victoryMode?: VictoryMode;
      diplomacyLocked?: boolean;
      players?: MatchPlayerConfig[];
    }
  | {
      type: 'init_scenario';
      scenarioId: SandboxScenarioId;
      seed: number;
      showcase?: boolean;
    }
  | { type: 'command'; command: SimCommand }
  | { type: 'set_speed'; speed: number }
  | { type: 'step_ticks'; ticks: number }
  | { type: 'set_debug_overlays'; enabled: boolean }
  | { type: 'export_replay' };

interface MuzzleFlash {
  sourceId: number; tick: number; x: number; y: number; z: number; yaw: number;
  kind: 'matchlock' | 'cannon' | 'ship'; rounds: number;
}
interface ArtilleryImpact { kind: 'fire_stream' | 'cannonball'; x: number; y: number; z: number }
// Presentation data stays in the client worker protocol. The sim uses cannonballs for both firearms and artillery.
export interface ClientBattleSnapshot extends RenderSnapshot {
  loadedTradeCartIds?: Set<number>;
  garrisonCapacities?: Map<number, number>;
  matchlockProjectileIds?: Set<number>;
  muzzleFlashes?: MuzzleFlash[];
  artilleryImpacts?: ArtilleryImpact[];
  detonatedIds?: Set<number>;
}

export type WorkerToClientMsg =
  | { type: 'ready'; map: MapDocument; snapshot: ClientBattleSnapshot; scenarioId?: SandboxScenarioId }
  | { type: 'snapshot'; snapshot: ClientBattleSnapshot }
  | { type: 'replay'; replay: ReplayDocument };

let engine: SimEngine | null = null;
let pendingCommands: SimCommand[] = [];
let speedMultiplier = 1;
let includeDebugOverlays = false;
let timerId: number | null = null;
const matchlockRounds = new WeakSet<SimEngine['projectiles'][number]>();
const muzzleFlashes = new Map<number, MuzzleFlash>();
const artilleryImpacts: ArtilleryImpact[] = [];

function createRoster(registry: ContentRegistry, config: Extract<ClientToWorkerMsg, { type: 'init' }>): MatchPlayerConfig[] {
  const format = config.matchFormat ?? '1v1';
  const seats = { '1v1': 2, '2v2': 4, '3v3': 6, '4v4': 8, ffa4: 4, ffa6: 6, ffa8: 8 }[format];
  const rng = new SeededRng(config.seed);
  const chosen = [config.playerCivId, config.enemyCivId].map(id => registry.civilizations.has(id) ? id : undefined);
  if (chosen[0] === chosen[1]) chosen[1] = undefined;
  // Reserve both explicit picks before drawing: a random human must never take the chosen rival.
  const pool = [...registry.civilizations.keys()].filter(id => !chosen.includes(id)).sort();
  return Array.from({ length: seats }, (_, playerId) => {
    const civId = chosen[playerId] ?? pool.splice(rng.nextInt(0, pool.length - 1), 1)[0]!;
    const team = format.startsWith('ffa') ? playerId : playerId % 2;
    const isAI = playerId !== 0;
    const civName = registry.getCivilization(civId).displayName;
    return { playerId, team, civId, colorIndex: playerId, isAI,
      name: isAI ? `${civName}（${team === 0 ? '盟友' : 'AI'}）` : '帝国统帅',
      aiDifficulty: isAI ? config.aiDifficulty : undefined };
  });
}

function stepBattle(sim: SimEngine, commands: SimCommand[]): void {
  const tick = sim.tick;
  const initial = artilleryImpacts.length;
  for (const p of sim.projectiles) {
    if ((p.kind !== 'fire_stream' && p.kind !== 'cannonball') || matchlockRounds.has(p) || p.elapsedTicks + 1 !== p.totalTicks) continue;
    const tile = Math.floor(p.targetY / MILLI_TILE)*sim.map.width + Math.floor(p.targetX / MILLI_TILE);
    if (sim.debugFlags.revealMode === 'visible' || sim.fog.getPlayerGrid(0)[tile] === FogState.VISIBLE)
      artilleryImpacts.push({ kind: p.kind, x: p.targetX, y: p.targetY, z: p.targetZ });
  }
  sim.step(commands);
  if (sim.tick === tick) { artilleryImpacts.length = initial; return; }
  for (const shot of sim.projectiles) {
    if (shot.elapsedTicks !== 0 || shot.kind !== 'cannonball') continue;
    const source = sim.entities.get(shot.sourceEntityId);
    if (!source) continue;
    const def = sim.getDefForEntity(source);
    const kind = def.tags.includes('ship') ? 'ship'
      : def.kind === 'unit' && def.tags.includes('gunpowder') && !def.tags.includes('siege') ? 'matchlock' : 'cannon';
    if (kind === 'matchlock') matchlockRounds.add(shot);
    const tile = Math.floor(shot.startY / MILLI_TILE) * sim.map.width + Math.floor(shot.startX / MILLI_TILE);
    if (sim.debugFlags.revealMode !== 'visible' && sim.fog.getPlayerGrid(0)[tile] !== FogState.VISIBLE) continue;
    const volley = muzzleFlashes.get(source.id);
    if (volley?.tick === sim.tick) volley.rounds++;
    else muzzleFlashes.set(source.id, { sourceId: source.id, tick: sim.tick, x: shot.startX, y: shot.startY,
      z: shot.startZ, yaw: Math.atan2(shot.targetX - shot.startX, shot.targetY - shot.startY), kind, rounds: 1 });
  }
}

// Trade loads are stored separately from villagers' bundles. Project only carts
// already present in the viewer's fog-filtered snapshot.
function battleSnapshot(sim: SimEngine): ClientBattleSnapshot {
  const snapshot: ClientBattleSnapshot = sim.getRenderSnapshot(0, includeDebugOverlays);
  const visible = (x: number, y: number) =>
    snapshot.fogGrid[Math.floor(y / MILLI_TILE)*snapshot.mapWidth + Math.floor(x / MILLI_TILE)] === FogState.VISIBLE;
  snapshot.artilleryImpacts = artilleryImpacts.filter(p => visible(p.x,p.y));
  artilleryImpacts.length = 0;
  snapshot.muzzleFlashes = muzzleFlashes.size ? [...muzzleFlashes.values()].filter(f => visible(f.x, f.y)) : [];
  muzzleFlashes.clear();
  for (const event of snapshot.events) {
    if (event.type !== 'entity_died' || (event.defId !== 'demolition_raft' && event.defId !== 'petard') || !visible(event.x,event.y)) continue;
    // A self-destruct weapon starts its reload immediately before killing its owner.
    if ((sim.entities.get(event.entityId)?.attackCooldownTicks ?? 0) > 0) (snapshot.detonatedIds ??= new Set()).add(event.entityId);
  }
  // Both arrays use sim projectile order. Give the first visible frame a heading even for one-tick shots.
  for (let i = 0; i < sim.projectiles.length; i++) {
    const p = sim.projectiles[i]!;
    if ((p.kind !== 'fire_stream' && p.kind !== 'cannonball') || !visible(p.x, p.y)) continue;
    if (matchlockRounds.has(p)) (snapshot.matchlockProjectileIds ??= new Set()).add(p.id);
    const ticks = p.totalTicks, shot = snapshot.projectiles[i]!;
    shot.vx = Math.round((p.targetX-p.startX)/ticks);
    shot.vy = Math.round((p.targetY-p.startY)/ticks);
    shot.vz = Math.round((p.targetZ-p.startZ)/ticks + 4*p.arcHeightMilli*(ticks-2*p.elapsedTicks-1)/(ticks*ticks));
  }
  let routeTargets: Map<number, EntityRenderState> | undefined;
  for (const entity of snapshot.entities) {
    if (entity.ownerId === snapshot.viewerPlayerId && entity.queuedWaypoints?.length && !entity.waypoints) {
      const actor = sim.entities.get(entity.id)!;
      const targetId = entity.interactTargetId ?? actor.targetEntityId ?? actor.gatherTargetId;
      let head = actor.attackMoveTarget;
      if (!head && targetId !== undefined) {
        routeTargets ??= new Map(snapshot.entities.map(e => [e.id, e]));
        const target = routeTargets.get(targetId);
        if (target && (target.ownerId === snapshot.viewerPlayerId || visible(target.x, target.y))) head = target;
      } else if (!head) head = actor.waypoints.at(-1);
      if (head) entity.waypoints = [{ x: head.x, y: head.y }];
    }
    // A worker walking to its assigned node still counts in the resource ledger.
    if (entity.ownerId === snapshot.viewerPlayerId && entity.action === 'moving') {
      const target = sim.entities.get(entity.id)?.gatherTargetId;
      if (target !== undefined) entity.interactTargetId = target;
    }
    if (entity.ownerId === snapshot.viewerPlayerId && sim.registry.entities.get(entity.defId)?.tags.includes('transport')) {
      const carrier = sim.entities.get(entity.id)!;
      const capacity = sim.getDefForEntity(carrier).garrison?.capacity;
      if (capacity !== undefined) (snapshot.garrisonCapacities ??= new Map()).set(entity.id, capacity);
    }
    if (entity.tradeCargoResource && (sim.entities.get(entity.id)?.tradeGoldCarried ?? 0) > 0) {
      (snapshot.loadedTradeCartIds ??= new Set()).add(entity.id);
    }
  }
  return snapshot;
}

function emitSnapshot(): void {
  if (!engine) return;
  const snap = battleSnapshot(engine);
  const msg: WorkerToClientMsg = { type: 'snapshot', snapshot: snap };
  self.postMessage(msg, [snap.fogGrid.buffer]);
}

function startLoop() {
  if (timerId !== null) clearInterval(timerId);
  timerId = self.setInterval(() => {
    if (!engine) return;
    if (speedMultiplier <= 0) {
      // Flush immediate debug/UI commands even while paused (without advancing sim ticks)
      if (pendingCommands.length > 0) {
        const batch = pendingCommands.splice(0, pendingCommands.length);
        for (const cmd of batch) {
          if (cmd.type.startsWith('debug_')) {
            stepBattle(engine, [cmd]);
          } else {
            pendingCommands.push(cmd);
          }
        }
        emitSnapshot();
      }
      return;
    }
    const steps = Math.max(1, Math.min(16, Math.round(speedMultiplier)));
    for (let s = 0; s < steps; s++) {
      const batch = s === 0 ? pendingCommands.splice(0, pendingCommands.length) : [];
      stepBattle(engine, batch);
    }
    emitSnapshot();
  }, SIM_TICK_MS);
}

self.onmessage = (ev: MessageEvent<ClientToWorkerMsg>) => {
  const msg = ev.data;
  if (msg.type === 'init') {
    artilleryImpacts.length = 0;
    muzzleFlashes.clear();
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const players = msg.players ?? createRoster(registry, msg);
    const playerCount = players.length;
    const size = Math.max(48, Math.min(224, msg.mapSize || (playerCount > 2 ? 80 : 64)));
    const map = generateStarterMap({
      templateId: msg.templateId,
      seed: msg.seed,
      width: size,
      height: size,
      playerCount,
    });
    engine = new SimEngine(registry, {
      seed: msg.seed,
      map,
      players,
      victoryMode: msg.victoryMode ?? 'standard',
      diplomacyLocked: msg.diplomacyLocked ?? false,
    });
    pendingCommands = [];
    speedMultiplier = 1;
    const snap = battleSnapshot(engine);
    const out: WorkerToClientMsg = { type: 'ready', map, snapshot: snap };
    self.postMessage(out, [snap.fogGrid.buffer]);
    startLoop();
  } else if (msg.type === 'init_scenario') {
    artilleryImpacts.length = 0;
    muzzleFlashes.clear();
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const scenario = createSandboxScenario(msg.scenarioId, registry, msg.seed);
    engine = new SimEngine(registry, {
      seed: msg.seed,
      map: scenario.map,
      players: scenario.players,
    });
    scenario.setup(engine);
    pendingCommands = [];
    speedMultiplier = msg.showcase ? 0 : 1;
    const snap = battleSnapshot(engine);
    const out: WorkerToClientMsg = {
      type: 'ready',
      map: scenario.map,
      snapshot: snap,
      scenarioId: msg.scenarioId,
    };
    self.postMessage(out, [snap.fogGrid.buffer]);
    if (msg.showcase) {
      // Scenario setup has already revealed the diorama. Only the camera needs a live clock.
      if (timerId !== null) clearInterval(timerId);
      timerId = null;
    } else startLoop();
  } else if (msg.type === 'command') {
    pendingCommands.push(msg.command);
  } else if (msg.type === 'set_speed') {
    speedMultiplier = msg.speed;
  } else if (msg.type === 'step_ticks') {
    if (!engine) return;
    const count = Math.max(1, Math.min(200, Math.round(msg.ticks)));
    for (let i = 0; i < count; i++) {
      const batch = i === 0 ? pendingCommands.splice(0, pendingCommands.length) : [];
      stepBattle(engine, batch);
    }
    emitSnapshot();
  } else if (msg.type === 'set_debug_overlays') {
    includeDebugOverlays = msg.enabled;
    emitSnapshot();
  } else if (msg.type === 'export_replay') {
    if (!engine) return;
    const out: WorkerToClientMsg = { type: 'replay', replay: engine.exportReplay() };
    self.postMessage(out);
  }
};
