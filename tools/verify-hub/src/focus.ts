import { existsSync } from 'node:fs';
import { dirname, isAbsolute, relative, resolve } from 'node:path';
import { plan, quickTestConfig, rustPlan, type Step } from './planner.js';
import { nodeTests, root } from './scripts.js';
import { matching, shareFixture } from './node-tests.mjs';

export { root };
const outputs = /(?:^|\/)(?:node_modules|target|dist|dist-types|out|__pycache__|\.cache|\.git|\.vite|\.pnpm-store)(?:\/|$)/;

export function checkoutPath(input: string): string {
  const path = relative(root, resolve(root, input)).replaceAll('\\', '/');
  if (isAbsolute(path) || path === '..' || path.startsWith('../') || /[\r\n\0]/.test(input)) {
    throw new Error('监听路径必须位于当前工作树内');
  }
  return path;
}

export function sourcePath(path: string): boolean {
  return !outputs.test(path) && !/(?:^|\/)(?:emit-smoke-|cli-check-|\.task[^/]*-benchmark\/)/.test(path)
    && (/(?:\.(?:ts|tsx|mts|js|mjs|rs|css|html|wgsl|wesl|py|ps1)|(?:^|\/)(?:package\.json|tsconfig[^/]*\.json|pnpm-lock\.yaml|Cargo\.(?:toml|lock)|\.cargo\/config\.toml))$/.test(path)
      || path === 'packages/data/src/packs/desktop/content.json'
      || path === 'third_party/offset-allocator/README.md'
      || /^crates\/[^/]+\/(?:tests\/fixtures\/|fonts\/|src\/host\/registry\.generated\.json$|assets\/audio\/)/.test(path));
}

// Cargo also builds examples and unrelated integration binaries on "test -p".
// Only narrow *test-only* saves with unambiguous auto-discovered entry points.
// A support module, deleted suite, mixed edit or manifest still uses the crate plan.
function integrationTests(paths: string[]): Step[] | undefined {
  const suites = new Map<string, string[]>();
  for (const path of paths) {
    const match = /^crates\/(empire-[a-z0-9-]+)\/tests\/([a-zA-Z0-9_-]+)\.rs$/.exec(path);
    if (!match || !existsSync(resolve(root, path))) return;
    const [, name, target] = match;
    if (!name || !target || !rustPlan([path], false).length) return;
    const args = suites.get(name) ?? [];
    args.push('--test', target);
    suites.set(name, args);
  }
  const checks: Step[] = [];
  for (const [name, args] of suites) {
    const previous = checks.at(-1);
    checks.push({ id: 'cargo:integration:' + name, command: 'cargo',
      args: ['test', '-p', name, '--jobs', '8', ...quickTestConfig([name]), ...args],
      ...(previous ? { after: [previous.id] } : {}) });
  }
  return checks;
}

// Only the opt-in edit loop uses this selection. Smart, acceptance and release plans keep their gates.
export function focusPlan(changed: string[]): Step[] {
  const paths = [...new Set(changed.map(checkoutPath))].sort();
  if (!paths.length || !paths.every(sourcePath)) throw new Error('需要工作树中的源码文件');
  // A pure test edit must run that test, even if the normal fast suite excludes the slow file.
  if (paths.every(path => /^(?:packages|tools)\/[^/]+\/tests\/.+\.test\.ts$/.test(path))) {
    return [{ id: 'test:focused', command: 'vitest', args: ['run', '--minWorkers=1', '--maxWorkers=4', ...paths] }];
  }
  const integration = integrationTests(paths);
  if (integration) return integration;
  const rust = rustPlan(paths, false);
  const tests = new Set<string>();
  const others: string[] = [];
  for (const path of paths) {
    if (path === shareFixture) { others.push(path); continue; }
    if (path.endsWith('.test.mjs') && existsSync(resolve(root, path))) {
      tests.add('./' + path);
      continue;
    }
    if (path.startsWith('tools/') && path.endsWith('.mjs')) {
      // Collect the tool's sibling suites, including consumers of a renamed helper.
      const dir = dirname(path);
      const siblings = matching(dir);
      if (siblings.length) {
        for (const name of siblings) tests.add(name);
        continue;
      }
    }
    if (path.startsWith('crates/empire-sim/src/') || /^tools\/(?:sim-profile|sim-parity)\/.*\.rs$/.test(path)) continue;
    others.push(path);
  }
  const selected = others.length ? plan('smart', others).filter(s => s.command !== 'cargo'
    && s.id !== 'sim:fixed-rules' && s.id !== 'sim:lab') : [];
  for (const step of selected) {
    if (step.command !== 'vitest' || !step.args.includes('vitest.fast.config.ts')) continue;
    for (const pool of ['threads', 'vmThreads']) {
      step.args.push(`--poolOptions.${pool}.minThreads=2`, `--poolOptions.${pool}.maxThreads=2`);
    }
  }
  if (tests.size) {
    const existing = selected.findIndex(s => s.id === 'test:node');
    if (existing !== -1) for (const file of selected.splice(existing, 1)[0]!.args.slice(2)) tests.add(file);
    selected.push(nodeTests(tests));
  }
  const steps = [...selected, ...rust];
  if (!steps.length) throw new Error('没有匹配的检查，未运行验收');
  return steps;
}

export class Edits {
  private readonly pending = new Set<string>();
  private retry: string[] = [];
  private saves = 0;

  get dirty() { return this.pending.size > 0; }
  add(path: string) {
    this.pending.add(path);
    this.saves++;
  }

  // Called at *launch*, not when joining the build queue. Include intervening edits.
  take() {
    const paths = [...new Set([...this.retry, ...this.pending])].sort();
    const saves = this.saves;
    this.pending.clear();
    this.saves = 0;
    return { paths, saves };
  }

  complete(paths: string[], ok: boolean) {
    // A green result that raced another save is not evidence about the new revision.
    this.retry = ok && !this.dirty ? [] : paths;
  }
}
