import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { cpus } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { build } from 'esbuild';
import type * as benchmark from './benchmark.js';
import { profileHooks } from './hooks.js';

type Scenario = Parameters<typeof benchmark.profileScenarios>[0];
type Result = ReturnType<typeof benchmark.profileScenarios>[number];

const allScenes = ['blackwood', 'six-kingdoms', 'large-battle'] as const satisfies readonly Scenario[];
const root = fileURLToPath(new URL('../../../', import.meta.url));

async function loadBenchmark(instrument: boolean): Promise<typeof benchmark> {
  const result = await build({
    entryPoints: [join(root, 'tools/sim-profile/src/benchmark.ts')],
    tsconfig: join(root, 'tools/sim-profile/tsconfig.json'),
    platform: 'node', format: 'esm', target: 'node22', bundle: true, write: false,
    plugins: instrument ? [profileHooks(root)] : [],
  });
  const output = result.outputFiles[0];
  if (!output) throw new Error('Simulation profiling bundle is empty');
  return import(`data:text/javascript;base64,${Buffer.from(output.contents).toString('base64')}`) as Promise<typeof benchmark>;
}

const ms = (n: number) => n.toFixed(3);

function printResult(result: Result, run: number): void {
  const { id, firstTick, lastTickExclusive, units, total, budget, snapshots, archiveCheck } = result;
  console.log(`[${id} #${run}] ticks [${firstTick}, ${lastTickExclusive}) | ${units.min}..${units.max} living units` +
    ` | mean ${ms(total.meanMs)} ms, P50 ${ms(total.p50Ms)}, P99 ${ms(total.p99Ms)}, max ${ms(total.maxMs)}` +
    ` | ${budget.overBudgetTicks}/${result.ticks} above 12.5 ms | ${budget.measuredTicksPerSecond.toFixed(1)} ticks/s` +
    ` | ${snapshots} snapshots | hash ${result.lastHash}`);
  if (archiveCheck) {
    console.log(`Blackwood archive checkpoints ${archiveCheck.matched}/${archiveCheck.count}` + (archiveCheck.firstMismatch
      ? `; first mismatch at ${archiveCheck.firstMismatch.tick} (${archiveCheck.firstMismatch.stateHash} expected, ${archiveCheck.firstMismatch.actualHash} current)` : ''));
  }
  if (run === 1) {
    console.table(Object.entries(result.stages ?? {}).sort(([, a], [, b]) => b.meanMs - a.meanMs).map(([stage, s]) => ({
      stage, meanMs: ms(s.meanMs), p50Ms: ms(s.p50Ms), p99Ms: ms(s.p99Ms), maxMs: ms(s.maxMs),
    })));
    console.table(result.unitCurve.map(({ fromUnits, toUnits, ticks, meanMs, p99Ms }) => ({
      units: `${fromUnits}..${toUnits}`, ticks, meanMs: ms(meanMs), p99Ms: ms(p99Ms),
    })));
  }
}

function deviations(runs: Result[]) {
  if (runs.length < 2) return undefined;
  const deviation = (metric: 'meanMs' | 'p50Ms' | 'p99Ms') => {
    const values = runs.map(run => run.total[metric]);
    return 100 * (Math.max(...values) / Math.min(...values) - 1);
  };
  const anchor = runs[0]!;
  const matches = runs.every(run => run.lastHash === anchor.lastHash && run.officialEndTick === anchor.officialEndTick &&
    run.units.min === anchor.units.min && run.units.max === anchor.units.max && run.units.mean === anchor.units.mean);
  if (!matches) throw new Error(`${anchor.id} changed state or unit counts between runs`);
  return { scene: anchor.id, meanPct: deviation('meanMs'), p50Pct: deviation('p50Ms'), p99Pct: deviation('p99Ms') };
}

async function main(): Promise<void> {
  const { values } = parseArgs({ options: {
    scene: { type: 'string', multiple: true },
    repeat: { type: 'string', default: '1' },
    out: { type: 'string' },
    quick: { type: 'boolean' },
    control: { type: 'boolean' },
    help: { type: 'boolean' },
  } });
  if (values.help) {
    console.log('pnpm exec tsx tools/sim-profile/src/cli.ts [--repeat 2] [--out report.json] ' +
      '[--scene blackwood|six-kingdoms|large-battle] [--quick] [--control]');
    return;
  }
  const repeat = Number(values.repeat);
  if (!Number.isSafeInteger(repeat) || repeat < 1) throw new Error('Expected a positive --repeat count');
  const scenes = (values.scene ?? [...allScenes]).map(id => {
    const scene = allScenes.find(name => name === id);
    if (!scene) throw new Error(`Unknown --scene: ${id}`);
    return scene;
  });
  const fixture: unknown = JSON.parse(await readFile(join(root, 'empire-native/bench/fixtures/forest-t7180.replay.json'), 'utf8'));
  const instrumented = await loadBenchmark(true);
  const quick = values.quick === true;
  const host = { cpu: cpus()[0]?.model, logicalCores: cpus().length, platform: process.platform, node: process.version };
  const results: Result[] = [];
  for (const scene of scenes) {
    console.error(`[sim-profile] ${scene}, ${repeat} run(s)`);
    const runs = instrumented.profileScenarios(scene, fixture, quick, repeat);
    runs.forEach((result, index) => printResult(result, index + 1));
    results.push(...runs);
  }
  const repeatability = [...new Set(scenes)].flatMap(scene => deviations(results.filter(row => row.id === scene)) ?? []);
  for (const { scene, meanPct, p50Pct, p99Pct } of repeatability) {
    console.log(`[repeatability] ${scene} mean ${meanPct.toFixed(1)}%, P50 ${p50Pct.toFixed(1)}%, P99 ${p99Pct.toFixed(1)}%`);
  }
  const controls: Result[] = [];
  if (values.control) {
    const uninstrumented = await loadBenchmark(false);
    for (const scene of scenes) {
      const reference = results.find(result => result.id === scene)!;
      const control = uninstrumented.profileScenarios(scene, fixture, quick, 1, false)[0]!;
      if (reference.lastHash !== control.lastHash || reference.units.mean !== control.units.mean) {
        throw new Error(`Instrumentation changed ${scene} output`);
      }
      controls.push(control);
      console.log(`[control] ${scene} mean ${ms(control.total.meanMs)} ms; P99 ${ms(control.total.p99Ms)} ms; state matches`);
    }
  }
  if (values.out) {
    const out = resolve(values.out);
    await mkdir(dirname(out), { recursive: true });
    await writeFile(out, JSON.stringify({ host, quick, snapshotEveryTicks: instrumented.SNAPSHOT_CADENCE,
      repeatBlockTicks: repeat > 1 ? instrumented.SAMPLE_BLOCK_TICKS : undefined,
      results, repeatability, controls }, null, 2) + '\n');
    console.log(`Report ${out}`);
  }
}

main().catch((error: unknown) => {
  console.error('[sim-profile]', error);
  process.exitCode = 1;
});
