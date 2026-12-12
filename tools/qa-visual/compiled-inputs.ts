import { dirname, resolve } from 'node:path';

// Only verify-hub opts in, after building stale workspace references. Direct
// invocations still exercise source edits, including edits not yet emitted by tsc.
export const compiled = process.env.EMPIRE_SMOKE_COMPILED_INPUTS === '1';
export const server = { deps: { external: [/[/\\]packages[/\\](contracts|data|math|sim)[/\\]dist[/\\]/] } };

const workspaceTest = /[/\\]packages[/\\](?:math|data|sim)[/\\]tests[/\\][^/\\]+\.test\.ts$/;
export const builtImports = {
  name: 'workspace-test-output',
  enforce: 'pre' as const,
  resolveId(id: string, importer?: string) {
    if (importer && workspaceTest.test(importer) && id.startsWith('../src/') && id.endsWith('.js')) {
      // These suites spy on namespace exports, which native ESM makes read-only.
      // Keep each suite's entire import graph with Vitest so the spies see engine calls.
      if (/[/\\](?:nav-perf-regression|m13-tactics-seasons-rules)\.test\.ts$/.test(importer)) return;
      return resolve(dirname(importer), '../dist', id.slice('../src/'.length)).replaceAll('\\', '/');
    }
  },
};
