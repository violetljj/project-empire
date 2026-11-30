import { REPLAY_SIMULATION_VERSION, type PlayerView, type ReplayDocument, type SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SimEngine, SandboxScenarioId } from '@empire/sim';
import { createReplayWorld, currentSimulation as current } from './replay-setup.js';
import { candidateVersions, loadSimulation, originalBlackwoodVersion } from './replay-versions.js';
export { replayRules, type ReplayRules } from './replay-setup.js';

type ReplayProgress = (done: number, total: number) => void;

class ReplayChecksumMismatch extends Error {
  constructor(tick: number) {
    super(`无法还原档案：第 ${tick} tick 的状态校验与所用模拟版本不一致。`);
  }
}

export function openReplay(replay: ReplayDocument, resume: boolean, onProgress?: ReplayProgress) {
  if (replay.simulationVersion !== REPLAY_SIMULATION_VERSION) {
    return openHistoricalReplay(replay, resume, onProgress);
  }
  const runtime = new ReplayRuntime(replay, resume);
  const sharedM24 = replay.simulationVersion === 'm24' && replay.checksums.length > 0;
  try {
    if (resume) runtime.restore(onProgress);
    else if (sharedM24) probeM24(runtime, replay.checksums);
    return runtime;
  } catch (error) {
    if (!sharedM24 || !(error instanceof ReplayChecksumMismatch)) throw error;
    return openHistoricalReplay(replay, resume, onProgress, [originalBlackwoodVersion]);
  }
}

function probeM24(runtime: ReplayRuntime, checksums: ReplayDocument['checksums']): void {
  // The two m24 builds can agree at the opening boundary. Probe the first later checksum as well.
  let boundary = Infinity;
  for (const check of checksums) if (check.tick > 0) boundary = Math.min(boundary, check.tick);
  if (boundary === Infinity) boundary = 0;
  runtime.seek(boundary + 1);
  runtime.verifyChecksums(checksums.filter(check => check.tick <= boundary));
  runtime.seek(0);
}

async function openHistoricalReplay(replay: ReplayDocument, resume: boolean, onProgress?: ReplayProgress,
  versions?: string[]): Promise<ReplayRuntime> {
  const version = replay.simulationVersion;
  if ((!version || version === 'm21') && !replay.checksums.length && replayDuration(replay) > 0) {
    throw new Error('此档案缺少模拟版本和状态校验点，无法确定原局规则。');
  }
  // All three releases stamped 'm21'. Only their recorded checksums can distinguish them.
  const ambiguous = version === 'm21';
  const candidates = versions ?? candidateVersions(version, !!replay.checksums.length);
  let compatible: ReplayRuntime | undefined;
  const first = replay.checksums.reduce<ReplayDocument['checksums'][number] | undefined>(
    (earliest, check) => !earliest || check.tick < earliest.tick ? check : earliest, undefined);
  for (const candidate of candidates) {
    const rules = await loadSimulation(candidate);
    try {
      const runtime = new ReplayRuntime(replay, resume, rules, candidate);
      if (first && candidates.length > 1) {
        // Rule or map changes often diverge at tick zero. Avoid replaying hours under the wrong kernel.
        const preview = resume ? new ReplayRuntime(replay, false, rules, candidate) : runtime;
        preview.seek(first.tick + 1);
        preview.verifyChecksums([first]);
      }
      if (resume) runtime.restore(onProgress);
      else {
        runtime.seek(runtime.finalTick, onProgress);
        runtime.verifyChecksums();
        runtime.seek(0);
      }
      if (!ambiguous) return runtime;
      if (compatible) {
        compatible.compatibilityNote = `存档所标 m21 涵盖多个发行版，现有校验点无法区分；本次使用 ${compatible.simulationVersion} 规则。`;
        break;
      }
      compatible = runtime;
    } catch (error) {
      if (candidates.length === 1 || (candidate === candidates.at(-1) && !compatible)) throw error;
    }
  }
  if (compatible) return compatible;
  throw new Error('找不到可还原此档案的模拟版本。');
}

export function replayDuration(replay: ReplayDocument): number {
  if (replay.finalTick !== undefined) return replay.finalTick;
  let end = 0;
  for (const bundle of replay.commandLog) end = Math.max(end, bundle.tick + 1);
  for (const checkpoint of replay.checksums) end = Math.max(end, checkpoint.tick + 1);
  return end;
}

export class ReplayRuntime {
  compatibilityNote?: string;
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
    return createReplayWorld(this.replay, this.registry, this.rules, this.scenarioId, this.resume, this.commands);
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

  verifyChecksums(expected = this.replay.checksums): void {
    if (expected.length) {
      const generated = new Map(this.engine.exportReplay().checksums.map(({ tick, stateHash }) => [tick, stateHash]));
      const mismatch = expected.find(({ tick, stateHash }) => generated.get(tick) !== stateHash);
      if (mismatch) throw new ReplayChecksumMismatch(mismatch.tick);
    }
  }
}
