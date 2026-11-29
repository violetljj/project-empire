import {
  FogState,
  MILLI_TILE,
  REPLAY_SIMULATION_VERSION,
  SIM_TICK_MS,
  type AIDifficulty,
  type ContentPack,
  type EntityId,
  type FormationType,
  type LockstepTurnBundle,
  type MapDocument,
  type MatchAnalytics,
  type NetRoomState,
  type NetSeatState,
  type RenderSnapshot,
  type ReplayDocument,
  type SimCommand,
  type SimEvent,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import {
  SimEngine,
  createSandboxScenario,
  generateStarterMap,
  type MatchPlayerConfig,
  type SandboxScenarioId,
} from '@empire/sim';
import {
  assignPlayerStarts, createRoster, openingAutopilot,
  type LobbySeatConfig, type MatchFormat, type PopulationCap, type SpawnLayout,
} from './roster-builder.js';
import { openReplay, replayRules, type ReplayRuntime, type ReplayRules } from './replay-runtime.js';
import { resumedPlayerId, resumedSeatCommands } from './replay-seat.js';
import { RollingAutosave } from '../app/rolling-autosave.js';
import { saveAutomaticMatch, type ArchiveMeta } from '../storage/match-archive.js';
import { replayFile } from '../storage/replay-codec.js';
import { LockstepRuntime } from './lockstep-runtime.js';
import { SnapshotDeltaEncoder } from './snapshot-delta.js';

export type { MatchFormat } from './roster-builder.js';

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
      seats?: LobbySeatConfig[];
      spawnLayout?: SpawnLayout;
      maxPopulationCap?: PopulationCap;
      diplomacyLocked?: boolean;
      fastForwardTicks?: number;
      observerStart?: boolean;
      autoShelterStart?: boolean;
      players?: MatchPlayerConfig[];
    } & ReplayRules
  | {
      type: 'init_scenario';
      scenarioId: SandboxScenarioId;
      seed: number;
      showcase?: boolean;
    }
  | { type: 'command'; command: SimCommand }
  | { type: 'init_lockstep'; room: NetRoomState; localPlayerId: number; initialSeats?: NetSeatState[];
      catchUpBundles?: LockstepTurnBundle[]; paused?: boolean; speed?: number }
  | { type: 'turn_bundle'; bundle: LockstepTurnBundle }
  | { type: 'match_control'; paused: boolean; speed: number }
  | { type: 'player_disconnected'; seatIndex: number; replacedByAI: boolean }
  | { type: 'set_speed'; speed: number }
  | { type: 'enable_frame_sync' }
  | { type: 'snapshot_consumed'; sequence: number }
  | { type: 'step_ticks'; ticks: number }
  | { type: 'set_debug_overlays'; enabled: boolean }
  | { type: 'init_replay'; replay: ReplayDocument; resume?: boolean }
  | { type: 'autosave_context'; requestId: number; meta: ArchiveMeta }
  | { type: 'seek_replay'; tick: number; requestId?: number }
  | { type: 'set_viewer'; playerId: number }
  | { type: 'takeover_seat'; playerId: number }
  | { type: 'release_to_observer' }
  | { type: 'continue_sandbox' }
  | { type: 'get_analytics' }
  | { type: 'export_replay'; requestId?: number; asFile?: boolean };

interface MuzzleFlash {
  sourceId: number; tick: number; x: number; y: number; z: number; yaw: number;
  kind: 'matchlock' | 'cannon' | 'ship'; rounds: number;
}
interface ArtilleryImpact { kind: 'fire_stream' | 'cannonball'; x: number; y: number; z: number }
// Presentation data stays in the client worker protocol. The sim uses cannonballs for both firearms and artillery.
export interface ClientBattleSnapshot extends RenderSnapshot {
  activeFormations?: Map<number, FormationType>;
  loadedTradeCartIds?: Set<number>;
  garrisonCapacities?: Map<number, number>;
  matchlockProjectileIds?: Set<number>;
  muzzleFlashes?: MuzzleFlash[];
  artilleryImpacts?: ArtilleryImpact[];
  detonatedIds?: Set<number>;
}

export type SnapshotEffects = Pick<ClientBattleSnapshot, 'events' | 'muzzleFlashes' | 'artilleryImpacts' | 'detonatedIds'>;
export interface SnapshotPacket {
  type: 'snapshot'; snapshot: ClientBattleSnapshot; analytics?: MatchAnalytics; discontinuity?: boolean;
  sequence?: number;
  seekRequestId?: number;
  takenOverSeat?: number;
  releasedToObserver?: true;
  sandboxContinued?: true;
  /** A seek/view change was followed by more live ticks before the next delivery. */
  resetView?: boolean;
  /** Present on native deltas; snapshot.entities contains only upserts. */
  nativeRemoved?: readonly EntityId[];
  /** Zero for a changed entity, otherwise one plus its index in the preceding delivered snapshot. */
  entitySlots?: Int32Array;
  /** Triples of changed-entity index, preceding full index and reused route/queue flags. */
  entityListRefs?: Uint32Array;
  /** Current player index maps to a flag byte for preceding tech and idle-villager lists. */
  playerListMask?: Uint8Array;
  priorEffects?: SnapshotEffects[];
}

export type WorkerToClientMsg =
  | { type: 'hash_report'; tick: number; stateHash: number }
  | { type: 'lockstep_catchup'; done: number; total: number }
  | { type: 'capture_autosave'; requestId: number }
  | { type: 'autosave_fallback'; replay: ReplayDocument; meta: ArchiveMeta }
  | { type: 'restore_progress'; done: number; total: number }
  | { type: 'fast_forward_progress'; done: number; total: number }
  | { type: 'ready'; map: MapDocument; snapshot: ClientBattleSnapshot; scenarioId?: SandboxScenarioId;
      analytics?: MatchAnalytics; legacyContentPack?: ContentPack; garrisonedUnitIds?: number[]; compatibilityNote?: string }
  | SnapshotPacket
  | { type: 'replay'; replay: ReplayDocument; requestId?: number }
  | { type: 'replay_file'; file: Blob; name: string; requestId?: number }
  | { type: 'analytics'; analytics: MatchAnalytics }
  | { type: 'error'; message: string };

let engine: SimEngine | null = null;
let pendingCommands: SimCommand[] = [];
let hasPendingDebugCommand = false;
let speedMultiplier = 1;
let includeDebugOverlays = false;
let timerId: number | null = null;
let playback: ReplayRuntime | undefined;
let lockstep: LockstepRuntime | undefined;
let lockstepSpeed = 1;
let lockstepPaused = false;
let lockstepTimer: number | undefined;
let lastBeatAt: number | undefined;
let nextBeatAt: number | undefined;
let replaySource: ReplayDocument | undefined;
let replayLoad = 0;
let simulationVersion: string = REPLAY_SIMULATION_VERSION;
let openingRules: ReplayRules = {};
let scenarioId: SandboxScenarioId | undefined;
let viewerId = 0;
let localSeat = 0;
let pureObserver = false;
let sandboxContinued = false;
let recordedSeat: number | undefined;
let seekRequestId: number | undefined;
let playbackSteps = 0;
let observerTick: number | undefined;
let lastObserverDrain = 0;
let lastSnapshotTick = 0;
const matchlockRounds = new WeakSet<SimEngine['projectiles'][number]>();
let muzzleFlashes: MuzzleFlash[] = [];
const volleyBySource = new Map<number, MuzzleFlash>();
let artilleryImpacts: ArtilleryImpact[] = [];
let battleEvents: SimEvent[] = [];
let detonatedIds: Set<EntityId> | undefined;
let autosaveRequestId = 0;
let supplyAutosaveContext: ((meta: ArchiveMeta | null) => void) | undefined;
function requestAutosaveContext(): Promise<ArchiveMeta | null> {
  return new Promise((resolve, reject) => {
    const finish = (meta: ArchiveMeta | null) => {
      clearTimeout(timeout);
      supplyAutosaveContext = undefined;
      resolve(meta);
    };
    const timeout = setTimeout(() => finish(null), 5000);
    supplyAutosaveContext = finish;
    try {
      self.postMessage({ type: 'capture_autosave', requestId: ++autosaveRequestId } satisfies WorkerToClientMsg);
    } catch (error) {
      clearTimeout(timeout);
      supplyAutosaveContext = undefined;
      reject(error);
    }
  });
}
const autosave = new RollingAutosave(async replay => {
  const session = engine;
  const meta = await requestAutosaveContext();
  if (!meta || engine !== session) return false;
  try {
    if (await saveAutomaticMatch(replay, meta)) return true;
  } catch { /* A blocked or full IDB can still be rescued by the window's storage. */ }
  if (engine === session) self.postMessage({ type: 'autosave_fallback', replay, meta } satisfies WorkerToClientMsg);
  return false;
});

function takePendingCommands(): SimCommand[] {
  const batch = pendingCommands;
  pendingCommands = [];
  hasPendingDebugCommand = false;
  return batch;
}

function seesTile(sim: SimEngine, tile: number): boolean {
  return viewerId === -1 || sim.debugFlags.revealMode === 'visible' || sim.fog.getPlayerGrid(viewerId)[tile] === FogState.VISIBLE;
}

function captureDetonation(sim: SimEngine, event: SimEvent): void {
  if (event.type !== 'entity_died' || (event.defId !== 'demolition_raft' && event.defId !== 'petard')) return;
  // A self-destruct weapon starts its reload immediately before killing its owner.
  const tile = Math.floor(event.y / MILLI_TILE) * sim.map.width + Math.floor(event.x / MILLI_TILE);
  if (seesTile(sim, tile) && (sim.entities.get(event.entityId)?.attackCooldownTicks ?? 0) > 0) {
    (detonatedIds ??= new Set()).add(event.entityId);
  }
}

function stepBattle(sim: SimEngine, commands: SimCommand[]): void {
  const tick = sim.tick;
  const initial = artilleryImpacts.length;
  for (const p of sim.projectiles) {
    if ((p.kind !== 'fire_stream' && p.kind !== 'cannonball') || matchlockRounds.has(p) || p.elapsedTicks + 1 !== p.totalTicks) continue;
    const tile = Math.floor(p.targetY / MILLI_TILE)*sim.map.width + Math.floor(p.targetX / MILLI_TILE);
    if (seesTile(sim, tile))
      artilleryImpacts.push({ kind: p.kind, x: p.targetX, y: p.targetY, z: p.targetZ });
  }
  sim.step(commands);
  if (sim.tick === tick) { artilleryImpacts.length = initial; return; }
  if (typeof sim.drainRenderEvents === 'function') {
    for (const event of sim.drainRenderEvents(viewerId)) {
      captureDetonation(sim, event);
      battleEvents.push(event);
    }
  }
  volleyBySource.clear();
  for (const shot of sim.projectiles) {
    if (shot.elapsedTicks !== 0 || shot.kind !== 'cannonball') continue;
    const source = sim.entities.get(shot.sourceEntityId);
    if (!source) continue;
    const def = sim.getDefForEntity(source);
    const kind = def.tags.includes('ship') ? 'ship'
      : def.kind === 'unit' && def.tags.includes('gunpowder') && !def.tags.includes('siege') ? 'matchlock' : 'cannon';
    if (kind === 'matchlock') matchlockRounds.add(shot);
    const tile = Math.floor(shot.startY / MILLI_TILE) * sim.map.width + Math.floor(shot.startX / MILLI_TILE);
    if (!seesTile(sim, tile)) continue;
    const volley = volleyBySource.get(source.id);
    if (volley) volley.rounds++;
    else {
      const flash = { sourceId: source.id, tick: sim.tick, x: shot.startX, y: shot.startY, z: shot.startZ,
        yaw: Math.atan2(shot.targetX - shot.startX, shot.targetY - shot.startY), kind, rounds: 1 } satisfies MuzzleFlash;
      volleyBySource.set(source.id, flash);
      muzzleFlashes.push(flash);
    }
  }
}

/** Historical replay bundles predate the native snapshot projection. */
function legacyBattleSnapshot(sim: SimEngine): ClientBattleSnapshot {
  const snapshot: ClientBattleSnapshot = sim.getRenderSnapshot(viewerId, includeDebugOverlays);
  if (viewerId === -1) {
    const backlog = snapshot.events.length;
    const published = observerTick;
    if (backlog && published !== undefined) snapshot.events = snapshot.events.filter(event => event.tick >= published);
    observerTick = sim.tick;
    // The authoritative God snapshot is read-only. Bound its event backlog
    // with an occasional normal drain, without publishing that extra snapshot.
    if (backlog && (published === undefined || backlog >= 64 || sim.tick - lastObserverDrain >= 120)) {
      sim.getRenderSnapshot(0);
      lastObserverDrain = sim.tick;
    }
  }
  const visible = (x: number, y: number) =>
    snapshot.fogGrid[Math.floor(y / MILLI_TILE)*snapshot.mapWidth + Math.floor(x / MILLI_TILE)] === FogState.VISIBLE;
  for (const entity of snapshot.entities) {
    if (entity.kind === 'resource' && entity.action === 'idle' && !entity.tradeCargoResource && !entity.queuedWaypoints?.length) continue;
    const formation = entity.kind === 'unit' && sim.entities.get(entity.id)?.tacticalFormation;
    if (formation) (snapshot.activeFormations ??= new Map()).set(entity.id, formation);
    if (entity.ownerId === snapshot.viewerPlayerId && entity.queuedWaypoints?.length && !entity.waypoints) {
      const actor = sim.entities.get(entity.id)!;
      const targetId = entity.interactTargetId ?? actor.targetEntityId ?? actor.gatherTargetId;
      let head = actor.attackMoveTarget;
      if (!head && targetId !== undefined) {
        const target = sim.entities.get(targetId);
        if (target && target.action !== 'dead' && target.garrisonedInId === undefined &&
            (target.ownerId === viewerId || visible(target.x, target.y))) head = target;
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

function addBattleEffects(sim: SimEngine, snapshot: ClientBattleSnapshot): void {
  const visible = (x: number, y: number) =>
    snapshot.fogGrid[Math.floor(y / MILLI_TILE) * snapshot.mapWidth + Math.floor(x / MILLI_TILE)] === FogState.VISIBLE;
  for (const event of snapshot.events) captureDetonation(sim, event);
  if (battleEvents.length) {
    for (const event of snapshot.events) battleEvents.push(event);
    snapshot.events = battleEvents;
    battleEvents = [];
  }
  if (detonatedIds) { snapshot.detonatedIds = detonatedIds; detonatedIds = undefined; }
  // These shots and impacts already passed visibility at the tick that produced
  // them; a later fog change must not erase effects from a coalesced frame.
  if (artilleryImpacts.length) { snapshot.artilleryImpacts = artilleryImpacts; artilleryImpacts = []; }
  if (muzzleFlashes.length) { snapshot.muzzleFlashes = muzzleFlashes; muzzleFlashes = []; }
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
}

function buildFrame(sim: SimEngine, full: boolean): SnapshotPacket {
  if (typeof sim.getIncrementalRenderSnapshot !== 'function') {
    const snapshot = legacyBattleSnapshot(sim);
    addBattleEffects(sim, snapshot);
    return { type: 'snapshot', snapshot };
  }
  const frame = sim.getIncrementalRenderSnapshot(viewerId, includeDebugOverlays, full, true);
  const snapshot: ClientBattleSnapshot = frame.snapshot;
  if (frame.activeFormations?.size) snapshot.activeFormations = frame.activeFormations;
  if (frame.garrisonCapacities?.size) snapshot.garrisonCapacities = frame.garrisonCapacities;
  if (frame.loadedTradeCartIds?.size) snapshot.loadedTradeCartIds = frame.loadedTradeCartIds;
  addBattleEffects(sim, snapshot);
  return frame.full ? { type: 'snapshot', snapshot } : { type: 'snapshot', snapshot, nativeRemoved: frame.removed };
}

let frameSync = false, sequence = 0, consumed = 0;
type DirectorHandoff = { takenOverSeat: number } | { releasedToObserver: true } | { sandboxContinued: true };
interface FrameRequest { tick: number; discontinuity: boolean; resetView: boolean; seekRequestId?: number; handoff?: DirectorHandoff }
let pendingFrame: FrameRequest | undefined;
const frameDelta = new SnapshotDeltaEncoder();

function resetDelivery(): void {
  pendingFrame = undefined;
  frameDelta.reset();
}

function publishFrame(request: FrameRequest): void {
  if (!engine) return;
  const sim = engine;
  const discontinuity = request.discontinuity && request.tick === sim.tick;
  const resetView = request.resetView || request.discontinuity && !discontinuity;
  try {
    const msg = buildFrame(sim, !frameSync || discontinuity || resetView);
    msg.discontinuity = discontinuity;
    msg.resetView = resetView || undefined;
    msg.seekRequestId = request.seekRequestId;
    if (request.handoff) Object.assign(msg, request.handoff);
    const snapshot = msg.snapshot;
    if (discontinuity) snapshot.events = sim.officialResult && !sandboxContinued ? [sim.officialResult] : [];
    if (snapshot.events.some(event => event.type === 'game_over')) msg.analytics = sim.getMatchAnalytics();
    const buffers: Transferable[] = [snapshot.fogGrid.buffer];
    if (frameSync) {
      msg.sequence = sequence + 1;
      if (typeof sim.getIncrementalRenderSnapshot !== 'function') frameDelta.encode(msg, buffers);
    }
    self.postMessage(msg, buffers);
    if (frameSync) sequence++;
    lastSnapshotTick = sim.tick;
  } catch (error) {
    // Building a packet may advance its delta baseline even if nothing reached the client.
    resetDelivery();
    pendingFrame = { ...request, resetView: true };
    throw error;
  }
}

function emitSnapshot(discontinuity = false, handoff?: DirectorHandoff): void {
  if (!engine) return;
  const sim = engine;
  if (!lockstep && viewerId !== localSeat && !canObserve(sim)) {
    viewerId = localSeat;
    clearPresentation();
    discontinuity = true;
  }
  if (discontinuity) {
    resetDelivery();
    if (typeof sim.drainRenderEvents === 'function') sim.drainRenderEvents(viewerId);
    else legacyBattleSnapshot(sim);
  }
  const resetView = !!(pendingFrame?.discontinuity || pendingFrame?.resetView);
  // Under backpressure keep only the intent to publish. State and effects stay
  // with the simulation until a packet can actually become the wire baseline.
  if (!frameSync || sequence - consumed < 2 || handoff) {
    pendingFrame = undefined;
    publishFrame({ tick: sim.tick, discontinuity, resetView, seekRequestId, handoff });
  } else if (!pendingFrame || resetView && pendingFrame.discontinuity) {
    pendingFrame = { tick: sim.tick, discontinuity, resetView, seekRequestId };
  }
  if (!scenarioId && !playback && !lockstep && (!sim.officialResult || sandboxContinued)) {
    void autosave.update(sim.tick, () => captureAutomaticReplay(sim))?.catch(reportError);
  }
}

function canObserve(sim: SimEngine): boolean {
  const local = sim.players.get(localSeat);
  return !!playback || pureObserver || (!!sim.officialResult && !sandboxContinued) || !!local?.defeated || !!local?.autopilotEnabled;
}

function currentReplay(sim: SimEngine): ReplayDocument & { viewerPlayerId?: number } {
  return replaySource ?? { ...sim.exportReplay(), ...openingRules, simulationVersion,
    ...(pureObserver || recordedSeat !== undefined ? { viewerPlayerId: pureObserver ? -1 : recordedSeat } : {}),
    mapTemplateId: scenarioId ?? sim.map.templateId, finalTick: sim.tick };
}

async function captureAutomaticReplay(sim: SimEngine): Promise<ReplayDocument | null> {
  // Keep replay copying off the snapshot publication stack. Capture a coherent
  // command log and final tick together when this task runs.
  await new Promise<void>(resolve => setTimeout(resolve, 0));
  return engine === sim && (!sim.officialResult || sandboxContinued) ? currentReplay(sim) : null;
}

function clearPresentation(): void {
  artilleryImpacts.length = 0;
  muzzleFlashes.length = 0;
  battleEvents.length = 0;
  detonatedIds = undefined;
  volleyBySource.clear();
  observerTick = undefined;
  lastObserverDrain = 0;
}

function resetSession(sim: SimEngine, scenario?: SandboxScenarioId): void {
  consumed = sequence;
  resetDelivery();
  stopLockstepPlayback();
  if (timerId !== null) clearInterval(timerId);
  timerId = null;
  engine = sim;
  supplyAutosaveContext?.(null);
  autosave.reset(sim.tick);
  scenarioId = scenario;
  viewerId = 0;
  localSeat = 0;
  pureObserver = scenario === 'ai_watch';
  sandboxContinued = false;
  recordedSeat = seekRequestId = undefined;
  speedMultiplier = 1;
  playbackSteps = 0;
  takePendingCommands();
  playback = undefined;
  lockstep = undefined;
  replaySource = undefined;
  simulationVersion = REPLAY_SIMULATION_VERSION;
  openingRules = {};
  clearPresentation();
}

function stopLockstepPlayback(): void {
  if (lockstepTimer !== undefined) self.clearTimeout(lockstepTimer);
  lockstepTimer = lastBeatAt = nextBeatAt = undefined;
}

function reportLockstepHash(tick: number, stateHash: number): void {
  self.postMessage({ type: 'hash_report', tick, stateHash } satisfies WorkerToClientMsg);
}

function scheduleLockstepPlayback(): void {
  const runtime = lockstep;
  if (!runtime?.queuedTicks || lockstepPaused) return;
  const depth = runtime.queuedTicks;
  const factor = depth > 12 ? 0.4 : depth > runtime.currentTurnTicks + 2 ? 0.75 : 1;
  const now = performance.now();
  lastBeatAt ??= now;
  const due = lastBeatAt + SIM_TICK_MS / lockstepSpeed * factor;
  // More packets can shorten an existing beat. They must never restart its wait.
  if (due === nextBeatAt) return;
  if (lockstepTimer !== undefined) self.clearTimeout(lockstepTimer);
  nextBeatAt = due;
  lockstepTimer = self.setTimeout(() => {
    lockstepTimer = nextBeatAt = undefined;
    lastBeatAt = performance.now();
    try {
      if (runtime.stepOneTick(stepBattle, reportLockstepHash)) emitSnapshot();
      scheduleLockstepPlayback();
    } catch (error) {
      stopLockstepPlayback();
      reportError(error);
    }
  }, Math.max(0, due - now));
}

function postReady(sim: SimEngine, restored = false, legacyContentPack?: ContentPack, includeGarrison = false, compatibilityNote?: string): void {
  const snapshot = buildFrame(sim, true).snapshot;
  lastSnapshotTick = sim.tick;
  if (frameSync && typeof sim.getIncrementalRenderSnapshot !== 'function') frameDelta.reset(snapshot.entities);
  const result = sim.officialResult;
  if (restored) snapshot.events = result ? [result] : [];
  const analytics = result ? sim.getMatchAnalytics() : undefined;
  const out: WorkerToClientMsg = { type: 'ready', map: sim.map, snapshot, scenarioId, analytics, legacyContentPack, compatibilityNote };
  if (includeGarrison) {
    for (const unit of sim.entities.values()) {
      if (unit.ownerId === localSeat && unit.hp > 0 && unit.action !== 'dead' &&
          unit.garrisonedInId !== undefined && unit.mountedOnWallId === undefined) (out.garrisonedUnitIds ??= []).push(unit.id);
    }
  }
  self.postMessage(out, [snapshot.fogGrid.buffer]);
}

function emitAtCadence(sim: SimEngine, steps: number, final = false): void {
  if (frameSync && steps >= 4 && !final && (!sim.officialResult || sandboxContinued)) {
    // Keep the simulation clock at the requested speed. Publish after two
    // beats; a slow renderer receives the latest state when it acknowledges.
    if (sim.tick - lastSnapshotTick < steps * 2) return;
  }
  emitSnapshot();
}

function startLoop() {
  if (timerId !== null) clearInterval(timerId);
  const beat = () => {
    if (!engine) return;
    if (playback) {
      if (speedMultiplier <= 0 || engine.tick >= playback.finalTick) return;
      playbackSteps += speedMultiplier;
      const count = Math.floor(playbackSteps);
      playbackSteps -= count;
      if (!count) return;
      for (let i = 0; i < count; i++) playback.step(stepBattle);
      emitAtCadence(engine, count, engine.tick >= playback.finalTick);
      return;
    }
    if (speedMultiplier <= 0) {
      // Normal orders wait for a real step; only debug work changes the paused view.
      if (hasPendingDebugCommand) {
        for (const cmd of takePendingCommands()) {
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
      const batch = s === 0 ? takePendingCommands() : [];
      stepBattle(engine, batch);
    }
    emitAtCadence(engine, steps);
  };
  timerId = self.setInterval(() => {
    try { beat(); } catch (error) { reportError(error); }
  }, SIM_TICK_MS);
}

function initReplay(msg: Extract<ClientToWorkerMsg, { type: 'init_replay' }>): void {
  const load = ++replayLoad;
  const finish = (runtime: ReplayRuntime) => {
    if (load !== replayLoad) return;
    resetSession(runtime.engine, runtime.scenarioId);
    openingRules = replayRules(msg.replay);
    simulationVersion = runtime.simulationVersion;
    // The UI starts the clock after the world and saved view have been mounted.
    speedMultiplier = 0;
    if (!msg.resume) {
      playback = runtime;
      replaySource = { ...msg.replay, simulationVersion };
      viewerId = -1;
    } else {
      viewerId = localSeat = resumedPlayerId(msg.replay);
      if ('viewerPlayerId' in msg.replay) pureObserver = msg.replay.viewerPlayerId === -1;
      if (pureObserver) viewerId = -1;
      else if ('viewerPlayerId' in msg.replay) recordedSeat = localSeat;
      pendingCommands.push(...resumedSeatCommands(msg.replay, runtime.engine));
    }
    postReady(runtime.engine, !!msg.resume, runtime.legacyContentPack, !!msg.resume, runtime.compatibilityNote);
    startLoop();
  };
  const runtime = openReplay(msg.replay, !!msg.resume, (done, total) => {
    if (load === replayLoad) self.postMessage({ type: 'restore_progress', done, total } satisfies WorkerToClientMsg);
  });
  if (runtime instanceof Promise) void runtime.then(finish).catch(error => {
    if (load === replayLoad) reportError(error);
  });
  else finish(runtime);
}

function startSkirmish(sim: SimEngine, msg: Extract<ClientToWorkerMsg, { type: 'init' }>): void {
  const total = msg.fastForwardTicks && Number.isSafeInteger(msg.fastForwardTicks) && msg.fastForwardTicks > 0
    ? msg.fastForwardTicks : 0;
  pureObserver = !!msg.observerStart;
  if (pureObserver) viewerId = -1;
  const configured = pureObserver ? undefined : openingAutopilot(msg.seats?.[0]);
  const temporaryDeputy = total > 1 && !pureObserver && !configured && !sim.aiControllers.has(localSeat);
  const deputy = configured ?? (pureObserver || temporaryDeputy ? {
    type: 'set_player_autopilot', playerId: localSeat, enabled: true, mode: 'full',
    difficulty: msg.seats?.[0]?.difficulty ?? msg.aiDifficulty,
  } satisfies SimCommand : undefined);
  const opening: SimCommand[] = deputy ? [deputy] : [];
  if (msg.autoShelterStart) opening.push({ type: 'toggle_auto_shelter', playerId: localSeat, enabled: true });
  if (!total) {
    if (opening.length) stepBattle(sim, opening);
    postReady(sim);
    startLoop();
    return;
  }

  // Only the completed opening is playable. Yield between batches so a new session can cancel it.
  engine = null;
  const load = replayLoad;
  const progress = () => self.postMessage({ type: 'fast_forward_progress', done: sim.tick, total } satisfies WorkerToClientMsg);
  const advance = () => {
    if (load !== replayLoad) return;
    try {
      const end = Math.min(total, sim.tick + 160);
      while (sim.tick < end) {
        if (sim.tick === 0 && opening.length) sim.step(opening);
        else if (temporaryDeputy && sim.tick === total - 1)
          sim.step([{ type: 'set_player_autopilot', playerId: localSeat, enabled: false }]);
        else sim.step();
      }
      // Keep command history and checksums, discard presentation effects from skipped frames.
      sim.drainRenderEvents(-1);
      progress();
      if (sim.tick < total) { setTimeout(advance, 0); return; }
      engine = sim;
      autosave.reset(sim.tick);
      postReady(sim, true);
      startLoop();
    } catch (error) { reportError(error); }
  };
  progress();
  setTimeout(advance, 0);
}

function changeDirectorSeat(next: number | 'observer'): void {
  const sim = engine;
  if (!sim || lockstep || playback || sim.officialResult) return;
  if (next === 'observer') {
    if (pureObserver) return;
  } else {
    const target = sim.players.get(next);
    if (!target || target.defeated || !sim.aiControllers.has(next)) return;
  }
  const handoff = takePendingCommands();
  const previous = sim.players.get(localSeat);
  const queuedDeputyChange = handoff.some(c => c.type === 'set_player_autopilot' && c.playerId === localSeat);
  if (previous && !previous.defeated && next !== localSeat &&
      (next === 'observer' || !sim.aiControllers.has(localSeat) || (previous.autopilotEnabled && previous.autopilotMode !== 'full') || queuedDeputyChange)) {
    handoff.push({ type: 'set_player_autopilot', playerId: localSeat, enabled: true, mode: 'full',
      difficulty: previous.autopilotDifficulty ?? previous.aiDifficulty ?? 'standard' });
  }
  if (next !== 'observer') {
    handoff.push({ type: 'set_player_autopilot', playerId: next, enabled: false });
    if (pureObserver && scenarioId === 'ai_watch')
      handoff.push({ type: 'debug_set_flags', playerId: next, revealMode: 'normal' });
  }
  // Log both changes in the same tick (even while paused), before polling either controller.
  sim.step(handoff);
  pureObserver = next === 'observer';
  if (next === 'observer') viewerId = -1;
  else viewerId = localSeat = recordedSeat = next;
  clearPresentation();
  emitSnapshot(true, next === 'observer' ? { releasedToObserver: true } : { takenOverSeat: next });
}

function receive(msg: ClientToWorkerMsg): void {
  if (msg.type === 'init' || msg.type === 'init_scenario' || msg.type === 'init_lockstep') replayLoad++;
  if (msg.type === 'enable_frame_sync') {
    frameSync = true;
  } else if (msg.type === 'snapshot_consumed') {
    if (msg.sequence <= consumed || msg.sequence > sequence) return;
    consumed = msg.sequence;
    if (pendingFrame) {
      const frame = pendingFrame;
      pendingFrame = undefined;
      publishFrame(frame);
    }
  } else if (msg.type === 'init_lockstep') {
    const runtime = new LockstepRuntime(msg.room, msg.localPlayerId, msg.initialSeats);
    const history = msg.catchUpBundles;
    if (history?.length) {
      runtime.fastForward(history, (done, total) => {
        self.postMessage({ type: 'lockstep_catchup', done, total } satisfies WorkerToClientMsg);
      });
    }
    resetSession(runtime.engine);
    lockstep = runtime;
    lockstepSpeed = msg.speed ?? msg.room.speed ?? 1;
    lockstepPaused = msg.paused ?? msg.room.paused ?? false;
    viewerId = localSeat = recordedSeat = runtime.localPlayerId;
    includeDebugOverlays = false;
    openingRules = replayRules(msg.room.config);
    postReady(runtime.engine, !!history?.length);
    // The new renderer already starts at the ready tick. This wire baseline is continuous with it.
    if (history?.length) emitSnapshot();
  } else if (msg.type === 'turn_bundle') {
    if (lockstep?.enqueue(msg.bundle)) scheduleLockstepPlayback();
  } else if (msg.type === 'match_control') {
    if (!lockstep) return;
    lockstepSpeed = msg.speed;
    lockstepPaused = msg.paused;
    if (lockstepPaused) stopLockstepPlayback();
    else scheduleLockstepPlayback();
  } else if (msg.type === 'player_disconnected') {
    if (msg.replacedByAI) lockstep?.replaceDisconnectedSeat(msg.seatIndex);
  } else if (msg.type === 'init') {
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const players = msg.players ?? createRoster(registry, msg);
    const playerCount = players.length;
    const size = Math.max(48, Math.min(224, msg.mapSize || (playerCount > 2 ? 80 : 64)));
    const generated = generateStarterMap({
      templateId: msg.templateId,
      seed: msg.seed,
      width: size,
      height: size,
      playerCount,
    });
    const map = assignPlayerStarts(generated, players, msg.spawnLayout);
    const rules = replayRules({ ...msg, spawnLayout: msg.spawnLayout ?? 'together' });
    const sim = new SimEngine(registry, { ...rules, seed: msg.seed, map, players });
    resetSession(sim);
    openingRules = rules;
    startSkirmish(sim, msg);
  } else if (msg.type === 'init_scenario') {
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const scenario = createSandboxScenario(msg.scenarioId, registry, msg.seed);
    const sim = new SimEngine(registry, {
      seed: msg.seed,
      map: scenario.map,
      players: scenario.players,
    });
    scenario.setup(sim);
    resetSession(sim, msg.scenarioId);
    postReady(sim);
    // Scenario setup has already revealed the diorama. Only the camera needs a live clock.
    if (!msg.showcase) startLoop();
  } else if (msg.type === 'init_replay') {
    initReplay(msg);
  } else if (msg.type === 'autosave_context') {
    if (msg.requestId === autosaveRequestId) supplyAutosaveContext?.(msg.meta);
  } else if (msg.type === 'seek_replay') {
    if (!playback || !Number.isFinite(msg.tick)) return;
    clearPresentation();
    playback.seek(msg.tick);
    engine = playback.engine;
    seekRequestId = msg.requestId;
    playbackSteps = 0;
    emitSnapshot(true);
  } else if (msg.type === 'set_viewer') {
    if (!engine || lockstep || !canObserve(engine) || (msg.playerId !== -1 && !engine.players.has(msg.playerId))) return;
    if (viewerId === msg.playerId) return;
    viewerId = msg.playerId;
    clearPresentation();
    emitSnapshot(true);
  } else if (msg.type === 'takeover_seat') {
    changeDirectorSeat(msg.playerId);
  } else if (msg.type === 'release_to_observer') {
    changeDirectorSeat('observer');
  } else if (msg.type === 'continue_sandbox') {
    if (!engine?.officialResult || lockstep || playback || pureObserver || sandboxContinued ||
        engine.players.get(localSeat)?.defeated !== false) return;
    sandboxContinued = true;
    viewerId = localSeat;
    speedMultiplier = 1;
    clearPresentation();
    emitSnapshot(true, { sandboxContinued: true });
    if (timerId === null) startLoop();
  } else if (msg.type === 'get_analytics') {
    if (!engine) return;
    const out: WorkerToClientMsg = { type: 'analytics', analytics: engine.getMatchAnalytics() };
    self.postMessage(out);
  } else if (msg.type === 'command') {
    if (!engine || lockstep || pureObserver) return;
    if (msg.command.playerId !== localSeat && !msg.command.type.startsWith('debug_')) return;
    const localHandoff = msg.command.type === 'set_player_autopilot' && msg.command.playerId === localSeat && engine?.players.get(localSeat)?.autopilotEnabled;
    if (!playback && (viewerId === localSeat || localHandoff)) {
      pendingCommands.push(msg.command);
      if (msg.command.type.startsWith('debug_')) hasPendingDebugCommand = true;
    }
  } else if (msg.type === 'set_speed') {
    if (!lockstep && Number.isFinite(msg.speed)) {
      speedMultiplier = Math.max(0, Math.min(16, msg.speed));
      if (speedMultiplier === 0 && engine && engine.tick !== lastSnapshotTick) emitSnapshot();
    }
  } else if (msg.type === 'step_ticks') {
    if (!engine || lockstep) return;
    const count = Math.max(1, Math.min(200, Math.round(msg.ticks)));
    for (let i = 0; i < count; i++) {
      if (playback) playback.step(stepBattle);
      else stepBattle(engine, i === 0 ? takePendingCommands() : []);
    }
    emitSnapshot();
  } else if (msg.type === 'set_debug_overlays') {
    if (lockstep) return;
    includeDebugOverlays = msg.enabled;
    emitSnapshot();
  } else if (msg.type === 'export_replay') {
    if (!engine) return;
    const replay = currentReplay(engine);
    if (msg.asFile) {
      const id = msg.requestId, diagnostic = id !== undefined && id < 0;
      void replayFile(replay, diagnostic).then(file => {
        const name = diagnostic ? `desync-tick-${-id - 1}.json`
          : `empire-replay-seed${replay.seed}-t${replay.finalTick ?? 0}.json${file.type === 'application/gzip' ? '.gz' : ''}`;
        self.postMessage({ type: 'replay_file', file, name, requestId: id } satisfies WorkerToClientMsg);
      }).catch(reportError);
      return;
    }
    const out: WorkerToClientMsg = { type: 'replay', replay, requestId: msg.requestId };
    self.postMessage(out);
  }
}

function reportError(error: unknown): void {
  const message = error instanceof Error ? error.message : String(error);
  self.postMessage({ type: 'error', message } satisfies WorkerToClientMsg);
}

self.onmessage = ({ data }: MessageEvent<ClientToWorkerMsg>) => {
  try {
    receive(data);
  } catch (error) {
    reportError(error);
  }
};
