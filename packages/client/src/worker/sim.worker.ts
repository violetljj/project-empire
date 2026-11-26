import {
  SIM_TICK_MS,
  type AIDifficulty,
  type MapDocument,
  type RenderSnapshot,
  type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, generateStarterMap } from '@empire/sim';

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
  | { type: 'command'; command: SimCommand }
  | { type: 'set_speed'; speed: number };

export type WorkerToClientMsg =
  | { type: 'ready'; map: MapDocument; snapshot: RenderSnapshot }
  | { type: 'snapshot'; snapshot: RenderSnapshot };

let engine: SimEngine | null = null;
let pendingCommands: SimCommand[] = [];
let speedMultiplier = 1;
let timerId: number | null = null;

function startLoop() {
  if (timerId !== null) clearInterval(timerId);
  timerId = self.setInterval(() => {
    if (!engine || speedMultiplier <= 0) return;
    const steps = Math.max(1, Math.min(4, Math.round(speedMultiplier)));
    for (let s = 0; s < steps; s++) {
      const batch = s === 0 ? pendingCommands.splice(0, pendingCommands.length) : [];
      engine.step(batch);
    }
    const snap = engine.getRenderSnapshot(0);
    const msg: WorkerToClientMsg = { type: 'snapshot', snapshot: snap };
    self.postMessage(msg, [snap.fogGrid.buffer]);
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
    const snap = engine.getRenderSnapshot(0);
    const out: WorkerToClientMsg = { type: 'ready', map, snapshot: snap };
    self.postMessage(out, [snap.fogGrid.buffer]);
    startLoop();
  } else if (msg.type === 'command') {
    pendingCommands.push(msg.command);
  } else if (msg.type === 'set_speed') {
    speedMultiplier = msg.speed;
  }
};
