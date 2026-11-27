import { defineConfig } from 'vitest/config';
import base from './vitest.config.ts';

/**
 * Heavyweight long-match, giant-RMS, and multi-process worker suites.
 * Excluded from `pnpm test:fast` (< 3s daily loop) and run via `pnpm test:slow` or full `pnpm test`.
 */
export const SLOW_TEST_FILES = [
  'packages/sim/tests/ai.test.ts',
  'packages/sim/tests/ai-grandmaster-macro.test.ts',
  'packages/sim/tests/ai-m11w3-roster.test.ts',
  'packages/sim/tests/ai-m13-adaptation.test.ts',
  'packages/sim/tests/ai-naval-and-wildlife.test.ts',
  'packages/sim/tests/epic-8p-maps.test.ts',
  'packages/sim/tests/m11-cultural-maps.test.ts',
  'packages/sim/tests/nav-anti-stuck.test.ts',
  'packages/sim/tests/rms.test.ts',
  'packages/sim/tests/sandbox.test.ts',
  'packages/client/tests/roster-builder.test.ts',
  'packages/client/tests/replay-runtime.test.ts',
  'tools/sim-arena/tests/pool.test.ts',
  'tools/balance-lab/tests/batch.test.ts',
  'tools/balance-lab/tests/batch-rts-official.test.ts',
  'tools/balance-lab/tests/economy-workers.test.ts',
  'tools/balance-lab/tests/fleet-transport.test.ts',
];

export default defineConfig({
  ...base,
  test: {
    ...base.test,
    exclude: ['**/node_modules/**', '**/dist/**', ...SLOW_TEST_FILES],
    pool: 'threads',
    poolOptions: { threads: { minThreads: 4, maxThreads: 6 } },
  },
});
