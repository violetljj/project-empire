import {
  SIM_TICK_MS,
  type AIDifficulty,
  type MapDocument,
  type RenderSnapshot,
  type ReplayDocument,
  type SimCommand,
  type VictoryMode,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import {
  SimEngine,
  createSandboxScenario,
  generateStarterMap,
  type MatchPlayerConfig,
  type SandboxScenarioId,
} from '@empire/sim';

export type MatchFormat = '1v1' | '2v2' | 'ffa4';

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
    const civIds = [...registry.civilizations.keys()].sort();
    const format: MatchFormat = msg.matchFormat ?? '1v1';
    const playerCount = msg.players?.length ?? (format === '1v1' ? 2 : 4);
    const size = Math.max(48, Math.min(128, msg.mapSize || (playerCount > 2 ? 80 : 64)));
    const map = generateStarterMap({
      templateId: msg.templateId,
      seed: msg.seed,
      width: size,
      height: size,
      playerCount,
    });
    const pickCiv = (slot: number, avoid?: string) => {
      const id = civIds[(Math.abs(msg.seed) + slot * 3) % civIds.length] ?? msg.enemyCivId;
      if (id === avoid && civIds.length > 1) {
        return civIds[(civIds.indexOf(id) + 1) % civIds.length]!;
      }
      return id;
    };
    const players: MatchPlayerConfig[] = msg.players ?? (() => {
      const enemyCiv = registry.civilizations.get(msg.enemyCivId);
      const base: MatchPlayerConfig[] = [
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
      ];
      if (format === '2v2') {
        const allyCivId = pickCiv(2, msg.playerCivId);
        const foe2CivId = pickCiv(3, msg.enemyCivId);
        base.push(
          {
            playerId: 2,
            name: `${registry.civilizations.get(allyCivId)?.displayName ?? '盟军'} (AI 盟友)`,
            civId: allyCivId,
            team: 0,
            colorIndex: 2,
            isAI: true,
            aiDifficulty: msg.aiDifficulty,
          },
          {
            playerId: 3,
            name: `${registry.civilizations.get(foe2CivId)?.displayName ?? '敌盟'} (AI)`,
            civId: foe2CivId,
            team: 1,
            colorIndex: 3,
            isAI: true,
            aiDifficulty: msg.aiDifficulty,
          },
        );
      } else if (format === 'ffa4') {
        const c2 = pickCiv(2, msg.playerCivId);
        const c3 = pickCiv(3, msg.enemyCivId);
        base.push(
          {
            playerId: 2,
            name: `${registry.civilizations.get(c2)?.displayName ?? '诸侯丙'} (AI)`,
            civId: c2,
            team: 2,
            colorIndex: 2,
            isAI: true,
            aiDifficulty: msg.aiDifficulty,
          },
          {
            playerId: 3,
            name: `${registry.civilizations.get(c3)?.displayName ?? '诸侯丁'} (AI)`,
            civId: c3,
            team: 3,
            colorIndex: 3,
            isAI: true,
            aiDifficulty: msg.aiDifficulty,
          },
        );
      }
      return base;
    })();
    engine = new SimEngine(registry, {
      seed: msg.seed,
      map,
      players,
      victoryMode: msg.victoryMode ?? 'standard',
      diplomacyLocked: msg.diplomacyLocked ?? false,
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
