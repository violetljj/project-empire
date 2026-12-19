import { availableParallelism } from 'node:os';
import { defineConfig } from 'vitest/config';
import { builtImports, compiled, server } from './tools/qa-visual/compiled-inputs.ts';
import { TEST_FILES } from './vitest.config.ts';

import { SLOW_TEST_FILES } from './tools/verify-hub/src/slow-tests.ts';
export { SLOW_TEST_FILES };

const exclude = ['**/node_modules/**', '**/dist/**', ...SLOW_TEST_FILES];
const reusableFiles = [
  'packages/{sim,math,data}/tests/**/*.test.ts',
  'tools/{balance-lab,replay-doctor,data-lint,sim-arena,squad-status,verify-hub,desktop-launcher}/tests/**/*.test.ts',
  // Pure helpers and fresh-instance fixtures without module or global mocks.
  'packages/client/tests/{combat-health-overlay,endgame-terms,m32a-hud-restraint,postmatch-charts,power-scoreboard,system-unlocks,tactical-chips,tradeoff-text,web-public-assets}.test.ts',
  'packages/client/tests/{m145-audio-vfx,m146-spatial-audio-wiring,m21-perf-stability,m23-gpu-lod-snapshot,m31-living-economy-visuals}.test.ts',
  'packages/client/tests/{forest-batching,round2-stump-and-felled-trees,round2-villager-and-evo-batch,round3-logs-and-evolution-batch,stage25-triangle-lod,tree-flicker-and-batch,unit-batch-and-gpu-perf}.test.ts',
  'packages/client/tests/{a2-render-compaction,m21-building-cache,m22-battlefield-atmosphere,stage2-building-grounding,stage3-neighborhood-props}.test.ts',
  'packages/client/tests/{low-ground,meadow-draw-list,scenery-grounding,skin-index-layout,terrain-fog,wall-batches}.test.ts',
];
// The 4,800-tick worker simulation benefits from native ESM. A separate project
// keeps its stubbed worker global and module state out of the reusable pool.
const workerFiles = ['packages/client/tests/m26-sandbox-director-takeover.test.ts'];
const workers = availableParallelism();
const reusable = Math.min(4, Math.ceil(workers / 2));
const isolated = Math.min(4, Math.max(1, workers - reusable));
export default defineConfig({
  test: {
    projects: [
      {
        plugins: compiled ? [builtImports] : [],
        test: {
          name: 'reusable', include: reusableFiles, exclude, server, pool: 'threads',
          isolate: false, restoreMocks: true, unstubGlobals: true, unstubEnvs: true,
        },
      },
      {
        test: { name: 'sandbox', include: workerFiles, exclude, server, pool: 'threads', isolate: true },
      },
      {
        // Browser globals, module mocks and server timers get a fresh context per file.
        test: { name: 'isolated', include: TEST_FILES, exclude: [...exclude, ...reusableFiles, ...workerFiles], server, pool: 'vmThreads' },
      },
    ],
    poolOptions: {
      threads: { minThreads: reusable, maxThreads: reusable, isolate: false, useAtomics: true },
      vmThreads: { minThreads: isolated, maxThreads: isolated, useAtomics: true },
    },
  },
});
