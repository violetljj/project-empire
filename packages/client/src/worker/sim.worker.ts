import {
  SIM_TICK_MS,
  type AIDifficulty,
  type MapDocument,
  type RenderSnapshot,
  type ReplayDocument,
  type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import {
  SimEngine,
  createSandboxScenario,
  generateStarterMap,
  type SandboxScenarioId,
} from '@empire/sim';

export type ClientToWorkerMsg =
  | {
      type: 'init';
      seed: number;
      playerCivId: string;
      enemyCivId: string;
      aiDifficulty: AIDifficulty;
      templateId: string;
      mapSize: number;
    }
  | {
      type: 'init_scenario';
      scenarioId: SandboxScenarioId;
      seed: number;
    }
  | { type: 'command'; command: SimCommand }
  | { type: 'set_speed'; speed: number }
  | { type: 'step_ticks'; ticks: number }
  | { type: 'set_debug_overlays'; enabled: boolean }
  | { type: 'export_replay' };

export type WorkerToClientMsg =
  | { type: 'ready'; map: MapDocument; snapshot: RenderSnapshot; scenarioId?: SandboxScenarioId }
  | { type: 'snapshot'; snapshot: RenderSnapshot }
  | { type: 'replay'; replay: ReplayDocument };

let engine: SimEngine | null = null;
let pendingCommands: SimCommand[] = [];
let speedMultiplier = 1;
let includeDebugOverlays = false;
let timerId: number | null = null;

function emitSnapshot(): void {
  if (!engine) return;
  const snap = engine.getRenderSnapshot(0, includeDebugOverlays);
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
            engine.step([cmd]);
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
      engine.step(batch);
    }
    emitSnapshot();
  }, SIM_TICK_MS);
}

self.onmessage = (ev: MessageEvent<ClientToWorkerMsg>) => {
  const msg = ev.data;
  if (msg.type === 'init') {
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const size = Math.max(48, Math.min(128, msg.mapSize || 64));
    const map = generateStarterMap({
      templateId: msg.templateId,
      seed: msg.seed,
      width: size,
      height: size,
      playerCount: 2,
    });
    const enemyCiv = registry.civilizations.get(msg.enemyCivId);
    engine = new SimEngine(registry, {
      seed: msg.seed,
      map,
      players: [
        {
          playerId: 0,
          name: '帝国统帅',
          civId: msg.playerCivId,
          team: 0,
          colorIndex: 0,
          isAI: false,
        },
        {
          playerId: 1,
          name: `${enemyCiv?.displayName ?? '边境劲敌'} (AI)`,
          civId: msg.enemyCivId,
          team: 1,
          colorIndex: 1,
          isAI: true,
          aiDifficulty: msg.aiDifficulty,
        },
      ],
    });
    pendingCommands = [];
    speedMultiplier = 1;
    const snap = engine.getRenderSnapshot(0, includeDebugOverlays);
    const out: WorkerToClientMsg = { type: 'ready', map, snapshot: snap };
    self.postMessage(out, [snap.fogGrid.buffer]);
    startLoop();
  } else if (msg.type === 'init_scenario') {
    const registry = new ContentRegistry([BASE_CONTENT_PACK]);
    const scenario = createSandboxScenario(msg.scenarioId, registry, msg.seed);
    engine = new SimEngine(registry, {
      seed: msg.seed,
      map: scenario.map,
      players: scenario.players,
    });
    scenario.setup(engine);
    pendingCommands = [];
    speedMultiplier = 1;
    const snap = engine.getRenderSnapshot(0, includeDebugOverlays);
    const out: WorkerToClientMsg = {
      type: 'ready',
      map: scenario.map,
      snapshot: snap,
      scenarioId: msg.scenarioId,
    };
    self.postMessage(out, [snap.fogGrid.buffer]);
    startLoop();
  } else if (msg.type === 'command') {
    pendingCommands.push(msg.command);
  } else if (msg.type === 'set_speed') {
    speedMultiplier = msg.speed;
  } else if (msg.type === 'step_ticks') {
    if (!engine) return;
    const count = Math.max(1, Math.min(200, Math.round(msg.ticks)));
    for (let i = 0; i < count; i++) {
      const batch = i === 0 ? pendingCommands.splice(0, pendingCommands.length) : [];
      engine.step(batch);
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
