import { dirname, resolve } from 'node:path';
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

// verify-hub builds stale workspace references before it launches this suite.
// Standalone Vitest calls continue to resolve relative source imports with Vite.
const compiled = process.env.EMPIRE_SMOKE_COMPILED_INPUTS === '1';
const workspaceTest = /[/\\]packages[/\\](?:math|data|sim)[/\\]tests[/\\][^/\\]+\.test\.ts$/;
const builtImports = {
  name: 'smoke-workspace-output',
  enforce: 'pre',
  resolveId(id, importer) {
    if (importer && workspaceTest.test(importer) && id.startsWith('../src/') && id.endsWith('.js')) {
      return resolve(dirname(importer), '../dist', id.slice('../src/'.length)).replaceAll('\\', '/');
    }
  },
};

export default defineConfig({
  ...base,
  plugins: compiled ? [builtImports] : [],
  test: {
    ...base.test,
    include: files,
    pool: 'threads',
    poolOptions: { threads: compiled
      ? { minThreads: 2, maxThreads: 2, useAtomics: true }
      : { minThreads: 2, maxThreads: 4 } },
    ...(compiled && {
      isolate: false, restoreMocks: true, unstubGlobals: true, unstubEnvs: true,
      server: { deps: { external: [/[/\\]packages[/\\](contracts|data|math|sim)[/\\]dist[/\\]/] } },
    }),
    testNamePattern: new RegExp(`^(?!\\s*(?:${sampledSuites.join('|')}))|${samples.join('|')}`),
  },
});
