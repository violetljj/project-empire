import { existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Step } from './planner.js';
import { allSuites, matching, shareFixture } from './node-tests.mjs';

export const root = fileURLToPath(new URL('../../../', import.meta.url));
export const exists = (file: string) => existsSync(resolve(root, file));

export function nodeTests(files: Iterable<string>): Step {
  return { id: 'test:node', command: 'node', args: ['--test', '--test-concurrency=4', ...[...files].sort()] };
}
export const qaTests = (): Step => ({ id: 'test:qa-desktop', command: 'python', args: ['-B', 'tools/qa-desktop/test_qa.py'] });
export const playTests = (): Step => ({ id: 'test:playtest', command: 'python', args: ['-B', 'tools/desktop-playtest/test_playtest.py'] });
export const packageCheck = (): Step => ({
  id: 'desktop:package', command: 'node', args: ['tools/desktop-package/cli.mjs', '--check'],
});

export function toolTests(): Step[] {
  return [nodeTests(allSuites()), qaTests(), playTests()];
}

export const isScript = (file: string) => /\.(?:py|ps1|[mc]?js)$/.test(file);

// Collect sibling suites once per directory, including consumers of a renamed helper.
// A CLI with no unit tests still gets a syntax check, never a blind invocation.
export function scriptChecks(paths: string[]): Step[] {
  const handlers = new Map<string, Step>();
  const add = (step: Step) => handlers.set(step.id, step);
  const files = new Set<string>();
  const dirs = new Set<string>();
  const scripts = [];
  for (const path of paths) {
    const dir = dirname(path);
    if (dir === 'tools/dev-dashboard') files.add('./tools/dev-dashboard/dashboard.test.mjs');
    if (dir === 'tools/release-check') files.add('./tools/release-check/release.test.mjs');
    if (dir === 'tools/sim-arena-rs/lab') files.add('./tools/sim-arena-rs/lab/lab.test.mjs');
    if (path === shareFixture || path === 'tools/desktop-assets/src/share.ts'
        || /^tools\/clean-workspace\/share-policy(?:\.tests)?\.ps1$/.test(path)) {
      add({ id: 'test:asset-sharing', command: 'pwsh', args: ['-NoProfile', '-File', 'tools/clean-workspace/share-policy.tests.ps1'] });
      continue;
    }
    if (/^tools\/desktop-probe\/retire(?:\.tests)?\.(ps1|py)$/.test(path)) {
      add({ id: 'test:probe-retire', command: 'pwsh', args: ['-NoProfile', '-File', 'tools/desktop-probe/retire.tests.ps1'] });
    }
    if (/^tools\/(qa-desktop|desktop-probe)\//.test(path)) add(qaTests());
    if (path.startsWith('tools/desktop-playtest/')) add(playTests());
    if (path.startsWith('tools/desktop-package/')) add(packageCheck());
    if (path.endsWith('.test.mjs') && exists(path)) {
      files.add('./' + path);
      continue;
    }
    if (isScript(path) && exists(path)) scripts.push(path);
    if (path.endsWith('.mjs')) dirs.add(dir);
  }
  for (const dir of dirs) for (const file of matching(dir)) files.add(file);
  if (files.size) add(nodeTests(files));
  if (scripts.length) add({ id: 'scripts:syntax', command: 'node', args: ['tools/verify-hub/src/script-check.mjs', ...scripts] });
  return [...handlers.values()];
}
