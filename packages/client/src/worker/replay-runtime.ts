import { REPLAY_SIMULATION_VERSION, type PlayerView, type ReplayDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import {
  SANDBOX_SCENARIOS, SimEngine, createSandboxScenario, generateStarterMap, type SandboxScenarioId,
} from '@empire/sim';
import { assignPlayerStarts } from './roster-builder.js';

export type ReplayRules = Pick<ReplayDocument, 'victoryMode' | 'maxPopulationCap' | 'diplomacyLocked' |
  'startingAge' | 'startingResourcesMode' | 'revealMode' | 'treatyMinutes' | 'seasonsEnabled' | 'spawnLayout'>;
type ReplayProgress = (done: number, total: number) => void;
const current = { BASE_CONTENT_PACK, ContentRegistry, SANDBOX_SCENARIOS, SimEngine, createSandboxScenario,
  generateStarterMap, assignPlayerStarts };
const historical = new Map<string, () => Promise<typeof current>>([
  ['m20', () => import('./legacy/m20.mjs')],
  ['m19', () => import('./legacy/m19.mjs')],
]);

export function openReplay(replay: ReplayDocument, resume: boolean, onProgress?: ReplayProgress) {
  if (replay.simulationVersion === REPLAY_SIMULATION_VERSION) {
    const runtime = new ReplayRuntime(replay, resume);
    if (resume) runtime.restore(onProgress);
    return runtime;
  }
  return openHistoricalReplay(replay, resume, onProgress);
}

async function openHistoricalReplay(replay: ReplayDocument, resume: boolean, onProgress?: ReplayProgress): Promise<ReplayRuntime> {
  const version = replay.simulationVersion;
  if (!version && !replay.checksums.length && replayDuration(replay) > 0) {
    throw new Error('此档案缺少模拟版本和状态校验点，无法确定原局规则。');
  }
  const candidates = version ? [version] : replay.checksums.length ? [...historical.keys(), REPLAY_SIMULATION_VERSION] : ['m20'];
  for (const candidate of candidates) {
    const load = historical.get(candidate);
    if (!load && candidate !== REPLAY_SIMULATION_VERSION) throw new Error(`当前游戏未包含模拟版本 ${candidate}。`);
    const rules = load ? await load() : current;
    try {
      const runtime = new ReplayRuntime(replay, resume, rules, candidate);
      if (resume) runtime.restore(onProgress);
      else {
        runtime.seek(runtime.finalTick, onProgress);
        runtime.verifyChecksums();
        runtime.seek(0);
      }
      return runtime;
    } catch (error) {
      if (version || candidate === candidates.at(-1)) throw error;
    }
  }
  throw new Error('找不到可还原此档案的模拟版本。');
}

export function replayRules(config: ReplayRules): ReplayRules {
  const { victoryMode, maxPopulationCap, diplomacyLocked, startingAge, startingResourcesMode,
    revealMode, treatyMinutes, seasonsEnabled, spawnLayout } = config;
  return { victoryMode, maxPopulationCap, diplomacyLocked, startingAge, startingResourcesMode,
    revealMode, treatyMinutes, seasonsEnabled, spawnLayout };
}

export function replayDuration(replay: ReplayDocument): number {
  if (replay.finalTick !== undefined) return replay.finalTick;
  let end = 0;
  for (const bundle of replay.commandLog) end = Math.max(end, bundle.tick + 1);
  for (const checkpoint of replay.checksums) end = Math.max(end, checkpoint.tick + 1);
  return end;
}

export class ReplayRuntime {
  readonly finalTick: number;
  readonly scenarioId?: SandboxScenarioId;
  engine: SimEngine;
  private readonly registry: ContentRegistry;
  private readonly commands = new Map<number, SimCommand[]>();

  constructor(private readonly replay: ReplayDocument, private readonly resume = false,
              private readonly rules = current, readonly simulationVersion: string = REPLAY_SIMULATION_VERSION) {
    this.registry = new rules.ContentRegistry([rules.BASE_CONTENT_PACK]);
    if (replay.packIds.length !== this.registry.packIds.length ||
        replay.packIds.some((packId, index) => packId !== this.registry.packIds[index])) {
      throw new Error('这份录像使用了当前版本未加载的内容包。');
    }
    this.finalTick = replayDuration(replay);
    this.scenarioId = rules.SANDBOX_SCENARIOS.find(scenario => scenario.id === replay.mapTemplateId)?.id;
    if (!this.scenarioId && !this.registry.mapTemplates.has(replay.mapTemplateId)) {
      throw new Error('当前版本没有这份录像所用的地图。');
    }
    for (const bundle of replay.commandLog) {
      const existing = this.commands.get(bundle.tick);
      if (existing) existing.push(...bundle.commands);
      else this.commands.set(bundle.tick, [...bundle.commands]);
    }
    this.engine = this.createEngine();
  }

  get legacyContentPack() { return this.rules === current ? undefined : this.rules.BASE_CONTENT_PACK; }

  private createEngine(): SimEngine {
    const { SimEngine, createSandboxScenario, generateStarterMap, assignPlayerStarts } = this.rules;
    const { seed, mapTemplateId, mapSizeTiles, players, spawnLayout } = this.replay;
    const scenario = this.scenarioId && createSandboxScenario(this.scenarioId, this.registry, seed);
    const generated = scenario ? scenario.map : generateStarterMap({
      templateId: mapTemplateId, seed, width: mapSizeTiles, height: mapSizeTiles, playerCount: players.length,
    });
    // Legacy v1 recordings indexed the original generator slots directly.
    const map = !scenario && spawnLayout ? assignPlayerStarts(generated, players, spawnLayout) : generated;
    const sim = new SimEngine(this.registry, { ...replayRules(this.replay), seed, map, players });
    if (this.resume && scenario) scenario.setup(sim);
    if (!this.resume) sim.aiControllers.clear();
    return sim;
  }

  seek(target: number, onProgress?: ReplayProgress): void {
    const tick = Math.max(0, Math.min(this.finalTick, Math.floor(target)));
    if (tick < this.engine.tick) this.engine = this.createEngine();
    let lastTick = this.engine.tick;
    let lastReport = onProgress ? performance.now() : 0;
    onProgress?.(lastTick, tick);
    while (this.engine.tick < tick) {
      this.step();
      if (onProgress) {
        const now = performance.now();
        const done = this.engine.tick;
        if (done === tick || done - lastTick >= 300 || now - lastReport >= 100) {
          onProgress(done, tick);
          lastTick = done;
          lastReport = now;
        }
      }
    }
  }

  step(advance: (sim: SimEngine, commands: SimCommand[]) => void = (sim, commands) => sim.step(commands)): void {
    if (this.engine.tick < this.finalTick) advance(this.engine, this.commands.get(this.engine.tick) ?? []);
  }

  restore(onProgress?: ReplayProgress): SimEngine {
    const sim = this.engine;
    const enableDecisions: Array<() => void> = [];
    for (const playerId of sim.aiControllers.sortedIds) {
      const controller = sim.aiControllers.get(playerId)!;
      // Advance ordinary AI memory on the original pre-command view. The
      // command stream already contains its orders; executing both duplicates them.
      const proxy = {
        id: controller.id,
        difficulty: controller.difficulty,
        shouldDecide: controller.shouldDecide?.bind(controller),
        decide(view: PlayerView) { controller.decide(view); return []; },
      };
      sim.setAIController(playerId, proxy);
      enableDecisions.push(() => {
        // A recorded handoff can already have replaced or removed this proxy.
        if (sim.aiControllers.get(playerId) === proxy) sim.setAIController(playerId, controller);
      });
    }
    try {
      this.seek(this.finalTick, onProgress);
    } finally {
      for (const enable of enableDecisions) enable();
    }
    this.verifyChecksums();
    return sim;
  }

  verifyChecksums(): void {
    if (this.replay.checksums.length) {
      const generated = new Map(this.engine.exportReplay().checksums.map(({ tick, stateHash }) => [tick, stateHash]));
      const mismatch = this.replay.checksums.find(({ tick, stateHash }) => generated.get(tick) !== stateHash);
      if (mismatch) throw new Error(`无法还原档案：第 ${mismatch.tick} tick 的状态校验与所用模拟版本不一致。`);
    }
  }
}
