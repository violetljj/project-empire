import { availableParallelism } from 'node:os';
import { defineConfig } from 'vitest/config';
import { TEST_FILES } from './vitest.config.ts';

/**
 * Long simulations, map sweeps, rendering benchmarks and worker integration suites.
 * `test:slow` uses this same list as its include pattern. Full discovery is independent.
 */
export const SLOW_TEST_FILES = [
  'packages/sim/tests/ai.test.ts',
  'packages/sim/tests/ai-grandmaster-macro.test.ts',
  'packages/sim/tests/ai-m11w3-roster.test.ts',
  'packages/sim/tests/ai-m13-adaptation.test.ts',
  'packages/sim/tests/ai-naval-and-wildlife.test.ts',
  'packages/sim/tests/epic-8p-maps.test.ts',
  'packages/sim/tests/m11-cultural-maps.test.ts',
  'packages/sim/tests/m11-extreme-maps.test.ts',
  'packages/sim/tests/m13-tactics-seasons-rules.test.ts',
  'packages/sim/tests/m20-booming-ai-balance.test.ts',
  'packages/sim/tests/m22-ai-m21-adoption.test.ts',
  'packages/sim/tests/m22-all-maps-bridges.test.ts',
  'packages/sim/tests/m22-large-battle-perf.test.ts',
  'packages/sim/tests/m23-compute-explosion.test.ts',
  'packages/sim/tests/m24-maps-balance.test.ts',
  'packages/sim/tests/m147-rms-ecology.test.ts',
  'packages/sim/tests/nav-anti-stuck.test.ts',
  'packages/sim/tests/navigation.test.ts',
  'packages/sim/tests/new-maps.test.ts',
  'packages/sim/tests/rms.test.ts',
  'packages/sim/tests/sandbox.test.ts',
  'packages/client/tests/asset-manager-perf.test.ts',
  'packages/client/tests/legacy-replay.test.ts',
  'packages/client/tests/lockstep-runtime.test.ts',
  'packages/client/tests/match-archive.test.ts',
  'packages/client/tests/replay-runtime.test.ts',
  'packages/client/tests/roster-builder.test.ts',
  'tools/balance-lab/tests/batch.test.ts',
  'tools/balance-lab/tests/batch-rts-official.test.ts',
  'tools/balance-lab/tests/economy-workers.test.ts',
  'tools/balance-lab/tests/fleet-transport.test.ts',
  'tools/balance-lab/tests/tools.test.ts',
  'tools/sim-arena/tests/fast-match.test.ts',
  'tools/sim-arena/tests/pool.test.ts',
];

const exclude = ['**/node_modules/**', '**/dist/**', ...SLOW_TEST_FILES];
const reusableFiles = [
  'packages/{sim,math,data}/tests/**/*.test.ts',
  'tools/{balance-lab,replay-doctor,data-lint,sim-arena,squad-status,verify-hub,desktop-launcher}/tests/**/*.test.ts',
  // Pure geometry/data tests use fresh instances and can share the native Three module.
  'packages/client/tests/{low-ground,meadow-draw-list,scenery-grounding,skin-index-layout,terrain-fog,wall-batches}.test.ts',
];
// These package imports already resolve to built ESM. Relative source imports stay with Vite.
const server = { deps: { external: [/[/\\]packages[/\\](contracts|data|math|sim)[/\\]dist[/\\]/] } };
const workers = availableParallelism();
const reusable = Math.min(8, Math.ceil(workers / 2));
const isolated = Math.min(8, Math.max(1, workers - reusable));
export default defineConfig({
  test: {
    projects: [
      {
        test: {
          name: 'reusable', include: reusableFiles, exclude, server, pool: 'threads',
          isolate: false, restoreMocks: true, unstubGlobals: true, unstubEnvs: true,
        },
      },
      {
        // Browser globals, module mocks and server timers get a fresh context per file.
        test: { name: 'isolated', include: TEST_FILES, exclude: [...exclude, ...reusableFiles], server, pool: 'vmThreads' },
      },
    ],
    poolOptions: {
      threads: { minThreads: reusable, maxThreads: reusable, isolate: false, useAtomics: true },
      vmThreads: { minThreads: isolated, maxThreads: isolated, useAtomics: true },
    },
  },
});
