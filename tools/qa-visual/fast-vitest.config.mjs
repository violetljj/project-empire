import { defineConfig } from 'vitest/config';
import base from '../../vitest.config.ts';

// Collect only these files. The M8B and M9 files run in full, including top-level tests.
const files = [
  'packages/math/tests/math.test.ts',
  'packages/data/tests/registry.test.ts',
  ...['ai', 'navigation', 'rms', 'sim', 'siege-monk', 'm8b-civ-buildings-and-units', 'm9-lively-ai']
    .map(name => `packages/sim/tests/${name}.test.ts`),
];

// Sample the heavyweight suites; all other suites in the selected files run unfiltered.
const sampledSuites = ['@empire/sim deterministic core', 'hierarchical AI', 'asymmetric civilization tech trees',
  'deterministic navigation', 'random map scripts'];
const samples = [
  'computes armor-class counter damage',
  'gathers diagonally adjacent',
  'produces identical decisions when only unobserved enemy locations differ',
  'separates gate permissions',
  'cuts a traversable three-tile corridor',
];

export default defineConfig({
  ...base,
  test: {
    ...base.test,
    include: files,
    pool: 'threads',
    poolOptions: { threads: { singleThread: true } },
    isolate: false,
    testNamePattern: new RegExp(`^(?!\\s*(?:${sampledSuites.join('|')}))|${samples.join('|')}`),
  },
});
