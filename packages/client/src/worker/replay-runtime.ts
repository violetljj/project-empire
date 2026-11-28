import { type PlayerView, type ReplayDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import {
  SANDBOX_SCENARIOS, SimEngine, createSandboxScenario, generateStarterMap, type SandboxScenarioId,
} from '@empire/sim';
import { assignPlayerStarts } from './roster-builder.js';

export type ReplayRules = Pick<ReplayDocument, 'victoryMode' | 'maxPopulationCap' | 'diplomacyLocked' |
  'startingAge' | 'startingResourcesMode' | 'revealMode' | 'treatyMinutes' | 'seasonsEnabled' | 'spawnLayout'>;
type ReplayProgress = (done: number, total: number) => void;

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
  private readonly registry = new ContentRegistry([BASE_CONTENT_PACK]);
  private readonly commands = new Map<number, SimCommand[]>();

  constructor(private readonly replay: ReplayDocument, private readonly resume = false) {
    if (replay.packIds.length !== this.registry.packIds.length ||
        replay.packIds.some((packId, index) => packId !== this.registry.packIds[index])) {
      throw new Error('这份录像使用了当前版本未加载的内容包。');
    }
    this.finalTick = replayDuration(replay);
    this.scenarioId = SANDBOX_SCENARIOS.find(scenario => scenario.id === replay.mapTemplateId)?.id;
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

  private createEngine(): SimEngine {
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
    if (this.replay.checksums.length) {
      const generated = new Map(sim.exportReplay().checksums.map(({ tick, stateHash }) => [tick, stateHash]));
      const mismatch = this.replay.checksums.find(({ tick, stateHash }) => generated.get(tick) !== stateHash);
      if (mismatch) throw new Error(`无法继续存档：第 ${mismatch.tick} tick 的校验值与当前模拟版本不一致。`);
    }
    return sim;
  }
}
