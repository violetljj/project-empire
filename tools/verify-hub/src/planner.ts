import { availableParallelism } from 'node:os';
import { exists, isScript, packageCheck, scriptChecks, toolTests } from './scripts.js';
import { SLOW_TEST_FILES } from './slow-tests.js';

export type Mode = 'fast' | 'smart' | 'gate' | 'accept' | 'full';

export interface Step {
  id: string;
  command: 'tsc' | 'vitest' | 'tsx' | 'vite' | 'node' | 'cargo' | 'python' | 'pwsh' | 'pnpm';
  args: string[];
  cwd?: string;
  after?: string[];
}

export interface PlanOptions {
  visual?: boolean;
  extraScenarios?: string[];
  scoped?: boolean;
  checkTests?: boolean;
  retry?: boolean;
  labOut?: string;
  withBuild?: boolean;
}

const fastConfig = 'vitest.fast.config.ts';
const smokeConfig = 'tools/qa-visual/fast-vitest.config.mjs';
const rootProject = 'tsconfig.json';
const project = (dir: string) => dir + '/tsconfig.json';

function typecheck(projects: string[]): Step {
  return { id: 'typecheck', command: 'tsc', args: ['-b', ...projects] };
}

function hubCheck(): Step {
  const dir = 'tools/verify-hub';
  return { id: 'typecheck:hub', command: 'tsc', args: [
    '--noEmit', '--strict', '--noUncheckedIndexedAccess', '--skipLibCheck', '--target', 'ES2023',
    '--module', 'ESNext', '--moduleResolution', 'Bundler', dir + '/src/cli.ts', dir + '/src/watch.ts', dir + '/src/hud-check.ts',
    dir + '/tests/planner.test.ts', dir + '/tests/watch.test.ts',
  ] };
}

function vitest(id: string, config?: string, filters: string[] = []): Step {
  return { id, command: 'vitest', args: ['run', ...(config ? ['--config', config] : []), ...filters] };
}

function gateTests(): Step {
  // Leave two thirds for Cargo, Vite and the asset checks. On the 18-thread host, 3+3 was near 4+4 at lower CPU cost.
  const perPool = Math.max(1, Math.min(8, Math.floor(availableParallelism() / 6)));
  const step = vitest('test:fast', fastConfig);
  for (const pool of ['threads', 'vmThreads']) {
    step.args.push(`--poolOptions.${pool}.minThreads=${perPool}`, `--poolOptions.${pool}.maxThreads=${perPool}`);
  }
  return step;
}

// These CLIs can run beside the compiler. Resolve their workspace imports to the
// working tree instead of reading partially emitted JS or an older dist build.
function tool(id: string, name: string, ...args: string[]): Step {
  return { id, command: 'tsx', args: [
    '--tsconfig', 'tools/balance-lab/tsconfig.json', 'tools/' + name + '/src/cli.ts', ...args,
  ] };
}

const lint = () => tool('data:lint', 'data-lint', '--strict');
const desktopLint = () => tool('data:lint:desktop', 'data-lint', '--desktop', '--strict');
const assets = (): Step => ({ id: 'assets:validate', command: 'tsx', args: [
  '--tsconfig', 'tools/balance-lab/tsconfig.json', 'packages/assets-gen/qa/validate-assets.mjs', '--quiet',
] });
const audio = (): Step => ({ id: 'assets:audio', command: 'node', args: ['tools/verify-hub/src/audio-check.mjs'] });
const indexCheck = (): Step => ({
  id: 'assets:input-index', command: 'tsx', args: ['tools/desktop-assets/src/convert.ts', '--check-index'],
});
const lab = (options: PlanOptions, repeat: boolean): Step => ({
  id: 'sim:lab', command: 'node', args: ['tools/sim-arena-rs/lab/run.mjs', '--verify', ...(repeat ? ['--repeat'] : []),
    '--no-html', '--out', options.labOut ?? 'tmp/verify-hub/<run>/lab'],
});
const status = () => tool('squad:status', 'squad-status');
const arena = () => tool('sim:arena', 'sim-arena', '--matches', '2', '--ticks', '600', '--workers', '1');
const fixedRules = (reuse = false): Step => ({
  id: 'sim:fixed-rules', command: 'node', args: ['tools/sim-parity/fixed-rules.mjs', ...(reuse ? ['--reuse-passed'] : [])],
});
// WebView serves these at runtime. hud.html and stress.html one directory up
// are include_str! inputs and still go through Cargo.
export const isHudWeb = (path: string) => path.startsWith('crates/empire-hud/src/webview/web/');
const hudWeb = (): Step => ({ id: 'hud:web', command: 'tsx', args: ['tools/verify-hub/src/hud-check.ts'] });
const contracts = () => tool('contracts:check', 'contract-gen', '--check');
const smoke = () => vitest('test:smoke', smokeConfig);
const cargo = (action: 'check' | 'clippy' | 'test', ...args: string[]): Step => ({
  id: 'cargo:' + action, command: 'cargo', args: [action, '--workspace', '--jobs', '8', ...args],
});
const corePackages = ['empire-contracts', 'empire-sim', 'empire-net', 'empire-host'];
const rustPackages = [
  ...corePackages,
  'empire-client-core', 'empire-render', 'empire-input', 'empire-hud', 'empire-audio', 'empire-client',
  'offset-allocator',
];
const rustTools = ['map-preview', 'sim-arena-rs'];
const isAllocator = (path: string) => path.startsWith('third_party/offset-allocator/');

// Pay LLVM's optimization cost for the game and acceptance runs, not on
// every edit. Scope overrides to first-party test code: dependencies keep
// their existing cache keys. Do not create a second Bevy or tools graph.
export function quickTestConfig(packages: string[]): string[] {
  return packages.length && packages.every(name => corePackages.includes(name))
    ? corePackages.flatMap(name => ['--config', `profile.test.package.${name}.opt-level=0`]) : [];
}

const ownsRustTool = (path: string, name: string) => rustTools.includes(name)
  && (path.endsWith('.rs') || path === `tools/${name}/Cargo.toml` || path === `tools/${name}/Cargo.lock`);
const standaloneClientScript = (path: string) => path === 'crates/empire-client/src/host/launch.mjs'
  || path === 'crates/empire-hud/src/webview/measure.ps1';

export function rustPlan(paths: string[], strict: boolean, checkTests = false): Step[] {
  const crates = new Set<string>();
  const tools = new Set<string>();
  for (const path of paths) {
    if (isHudWeb(path) || standaloneClientScript(path)) continue;
    const [area, name, folder] = path.split('/');
    if (isAllocator(path)) {
      // Covered by --workspace, not by the crates/* path match. Its
      // README is also part of the Rust source (include_str!).
      crates.add('offset-allocator');
    } else if (area === 'crates' && name && rustPackages.includes(name)
      && (path.endsWith('.rs') || ['Cargo.toml', 'src', 'fonts', 'tests', 'examples'].includes(folder ?? ''))) {
      crates.add(name);
    } else if (area === 'tools' && name && ownsRustTool(path, name)) {
      tools.add(name);
    } else if (area === 'tools' && path.endsWith('.rs')) {
      if (name === 'sim-parity') crates.add('empire-sim');
      if (name === 'sim-profile') crates.add('empire-host');
      if (name === 'contract-gen') crates.add('empire-contracts');
    }
  }

  const steps: Step[] = [];
  function check(name: string, selection: string[], packages: string[] = []) {
    for (const action of strict ? ['clippy', 'test'] : [checkTests ? 'check' : 'test']) {
      const previous = steps.at(-1);
      const args = [action, ...selection, '--jobs', '8'];
      if (action === 'test' && !strict) args.push(...quickTestConfig(packages));
      if (action === 'check') args.push('--tests');
      if (action === 'clippy') args.push('--', '-D', 'warnings');
      steps.push({ id: `cargo:${action}:${name}`, command: 'cargo', args,
        ...(previous ? { after: [previous.id] } : {}) });
    }
  }
  // Resolve the dependency graph and invoke the build/sweep wrapper once per workspace.
  const selected = rustPackages.filter(crate => crates.has(crate));
  const configChanged = paths.some(p => p === 'Cargo.toml' || p === 'Cargo.lock' || p === '.cargo/config.toml');
  if (selected.length) {
    const args = selected.flatMap(crate => ['-p', crate]);
    if (configChanged) args.push('--locked');
    check(selected.join('+'), args, selected);
  } else if (configChanged) {
    // Fail on an invalid workspace graph/lock without pulling Bevy into a config-only quick check.
    steps.push({ id: 'cargo:check:workspace-config', command: 'cargo',
      args: ['check', '-p', 'empire-contracts', '--locked', '--jobs', '8'] });
  }
  for (const name of rustTools) {
    if (tools.has(name)) check(name, ['--manifest-path', `tools/${name}/Cargo.toml`, '--locked']);
  }

  return steps;
}

const desktopAssets = 'crates/empire-client/assets/';
const simSource = 'crates/empire-sim/src/';
const frozen = 'tools/sim-parity/fixtures/fixed-rules/';
const isTest = (path: string) => /^(?:packages|tools)\/[^/]+\/tests\/.+\.test\.ts$/.test(path) && exists(path);
const desktopData = (path: string) =>
  path === 'crates/empire-client/src/host/registry.generated.json' ||
  /^packages\/data\/src\/packs\/(?:desktop\/|base\/map-skeletons\.ts)/.test(path);
const isToolScript = (path: string) => standaloneClientScript(path)
  || /^(?:tools|packages\/assets-gen|crates\/empire-net\/probes|crates\/empire-client\/src\/host)\//.test(path)
  && !path.startsWith('tools/qa-visual/') && isScript(path);

// A single solution build owns the shared project references (no concurrent
// tsbuildinfo writers). One filtered Vitest invocation also shares one worker pool.
function selectedPlan(mode: 'fast' | 'smart' | 'accept', paths: string[], options: PlanOptions): Step[] {
  const fast = mode === 'fast';
  if (!paths.length) return [typecheck([rootProject]), { ...smoke(), after: ['typecheck'] }];
  const steps = new Map<string, Step>();
  const add = (step: Step) => steps.set(step.id, step);
  const changedTests = new Set(paths.filter(isTest));
  const scripts = paths.filter(path => isToolScript(path) || path === 'tools/desktop-assets/src/share.ts'
    || /^tools\/(dev-dashboard|release-check|sim-arena-rs\/lab)\/[^/]+\.(?:css|html|mts|gz)$/.test(path));
  for (const step of scriptChecks(scripts)) add(step);
  const rust = rustPlan(paths, !fast, options.checkTests);
  const simulation = paths.some(path => path.startsWith(simSource));
  const desktop = paths.some(desktopData);
  const fixtures = paths.filter(path => path.startsWith(frozen)).map(path => path.slice(frozen.length));
  if (desktop || (!fast && simulation)) add(desktopLint());
  const projects = new Set<string>();
  const tests = new Set<string>();
  let rootChecks = false;
  const pkg = (name: string) => projects.add(project('packages/' + name));
  const suites = (dir: string) => tests.add(dir + '/tests');

  for (const path of paths) {
    const [area, name] = path.split('/');
    if (changedTests.has(path) || path.endsWith('.test.mjs') && isToolScript(path)) continue;
    if (isHudWeb(path)) {
      add(hudWeb());
    } else if (area === 'docs' || /\.md$/i.test(path)) {
      if (!steps.has('squad:status')) add(tool('squad:status', 'squad-status', '--docs'));
    } else if (path.startsWith(desktopAssets + 'audio/')) {
      add(audio()); add(desktopLint());
    } else if (path.startsWith(desktopAssets)) {
      add(assets()); add(desktopLint()); add(packageCheck());
    } else if ((area === 'public' && name === 'assets') || path.startsWith('packages/client/public/assets/')) {
      add(assets()); add(lint());
    } else if (area === 'crates' || isAllocator(path) || area === '.cargo' || path === 'Cargo.toml' || path === 'Cargo.lock') {
      if (path.startsWith('crates/empire-contracts/src/generated/')) add(contracts());
      if (path.startsWith('crates/empire-net/probes/') && path.endsWith('.ts')) {
        add({ id: 'typecheck:probe', command: 'tsc', args: ['--noEmit', '--skipLibCheck', '--target', 'ES2023',
          '--module', 'ESNext', '--moduleResolution', 'Bundler', path] });
      }
    } else if (area === 'packages') {
      switch (name) {
        case 'client':
          pkg('client'); suites('packages/client'); break;
        case 'math':
          pkg('sim'); suites('packages/math'); suites('packages/sim'); add(arena()); break;
        case 'sim':
          pkg('sim'); suites('packages/sim'); add(arena()); break;
        case 'data':
          pkg('data'); suites('packages/data');
          if (!path.startsWith('packages/data/src/packs/desktop/')) add(lint());
          break;
        case 'assets-gen':
          add(assets()); add(lint());
          if (path.startsWith('packages/assets-gen/src/') || path.startsWith('packages/assets-gen/tests/')
              || /^packages\/assets-gen\/(?:tsconfig|package)\.json$/.test(path)) {
            pkg('assets-gen'); suites('packages/assets-gen');
          }
          break;
        case 'contracts':
          rootChecks = true; add(arena()); add(lint()); add(desktopLint()); add(assets()); add(contracts()); break;
        default:
          rootChecks = true;
      }
    } else if (area === 'tools' && name) {
      if (ownsRustTool(path, name) || path.endsWith('.rs')) continue;
      const dir = 'tools/' + name;
      switch (name) {
        case 'qa-visual':
          if (path === smokeConfig) add(smoke());
          else add({ id: 'test:qa-tools', command: 'node', args: ['--test'], cwd: dir });
          break;
        case 'verify-hub':
          add(hubCheck()); suites(dir); break;
        case 'asset-audit':
          suites(dir); add(tool('assets:audit', name)); break;
        case 'contract-gen':
          add({ id: 'typecheck:contracts', command: 'tsc', args: ['-p', project(dir)] });
          add(contracts()); break;
        case 'desktop-assets':
          if (path === 'tools/desktop-assets/src/share.ts') break;
          add(indexCheck()); add(assets()); add(desktopLint()); break;
        case 'desktop-launcher':
          suites(dir); break;
        case 'dev-dashboard':
          if (/\/desktop\.(?:d\.mts|mjs)$/.test(path)) projects.add(project('tools/squad-status'));
          break;
        case 'release-check':
          break;
        case 'sim-arena-rs':
          if (!scripts.includes(path)) rootChecks = true;
          break;
        case 'sim-profile':
          if (!isToolScript(path)) add({ id: 'typecheck:profile', command: 'tsc', args: ['-p', project(dir)] });
          break;
        case 'sim-parity':
          if (path.startsWith(frozen)) {
            if (fast) add({ id: 'sim:fixtures', command: 'node', args: ['tools/verify-hub/src/fixture-check.mjs', ...fixtures] });
          } else if (!isToolScript(path)) rootChecks = true;
          break;
        case 'asset-validator':
          projects.add(project(dir)); suites(dir); add(assets()); break;
        case 'data-lint':
          projects.add(project(dir)); suites(dir); add(lint()); add(desktopLint()); break;
        case 'squad-status':
          projects.add(project(dir)); suites(dir); add(status()); break;
        case 'sim-arena':
          projects.add(project(dir)); suites(dir); add(arena()); break;
        case 'mp-server': case 'balance-lab': case 'replay-doctor':
          projects.add(project(dir)); suites(dir); break;
        case 'pack-scaffold':
          projects.add(project(dir)); add(tool('pack:scaffold', name, '--help')); break;
        default:
          if (!isToolScript(path)) rootChecks = true;
      }
    } else {
      // Workspace manifests, lockfiles, global compiler/test config and new zones
      // can affect any consumer. Use the workspace's normal fast test discovery.
      rootChecks = true;
    }
  }
  if (steps.has('assets:validate')) steps.delete('assets:audio');
  const quick = fast && (rootChecks || [...projects].some(p => p.startsWith('packages/')));
  if (quick) {
    steps.delete('sim:arena');
    rootChecks = true;
  }
  if (rootChecks) {
    // The root references all packages, sim-arena and asset-validator, but not the other tools.
    for (const tsconfig of projects) {
      if (tsconfig.startsWith('packages/') || ['tools/sim-arena', 'tools/asset-validator'].some(dir => project(dir) === tsconfig)) {
        projects.delete(tsconfig);
      }
    }
    projects.add(rootProject);
  } else if (projects.has(project('packages/client')) || projects.has(project('packages/sim'))) {
    projects.delete(project('packages/data'));
    if (projects.has(project('packages/client'))) projects.delete(project('packages/sim'));
  }
  const checks: Step[] = [];
  if (projects.size) checks.push(typecheck([...projects].sort()));
  if (quick) add({ ...smoke(), after: ['typecheck'] });
  else if (rootChecks) checks.push(vitest('test:fast', fastConfig));
  else if (tests.size) checks.push(vitest('test:smart', fastConfig, [...tests].sort()));
  // A smoke sample is never proof that an edited suite ran in full. The fast
  // config deliberately excludes slow suites even when given an explicit filter.
  const focused = [...changedTests].filter(file => quick || SLOW_TEST_FILES.includes(file)
    || !rootChecks && ![...tests].some(dir => file.startsWith(dir + '/')));
  if (focused.length) add(vitest('test:focused', undefined, ['--minWorkers=1', '--maxWorkers=4', ...focused]));
  if (!fast && (simulation || fixtures.length)) {
    const fixed = fixedRules(mode === 'smart');
    if (mode === 'smart' && !fixtures.length) fixed.args.push('--suite', 'short');
    else if (mode === 'smart' && !simulation && fixtures.length === 1 && fixtures[0] !== 'registry.json.gz'
      && fixtures[0]!.endsWith('.json.gz')) fixed.args.push('--case', fixtures[0]!.slice(0, -8));
    add({ ...fixed, after: rust.slice(-1).map(s => s.id) });
  }
  if (!fast && (simulation || desktop)) {
    const repeat = paths.some(p => p.startsWith(simSource + 'ai/'));
    add({ ...lab(options, repeat), after: ['data:lint:desktop', ...rust.slice(-1).map(s => s.id)] });
  }
  return [...checks, ...[...steps.values()].sort((a, b) => a.id.localeCompare(b.id)), ...rust];
}

export function plan(mode: Mode, changed: readonly string[], options: PlanOptions = {}): Step[] {
  const paths = [...new Set(changed.map(path => path.replaceAll('\\', '/').replace(/^\.\//, '')).filter(Boolean))].sort();
  if (mode === 'gate' || mode === 'full') {
    const standalone = rustPlan(rustTools.map(name => `tools/${name}/Cargo.toml`), true);
    standalone[0]!.after = ['cargo:test'];
    const build: Step = mode === 'full' && options.withBuild
      ? { id: 'build:workspace', command: 'pnpm', args: ['build'], after: ['typecheck'] }
      : { id: 'build:vite', command: 'vite', args: ['build'], cwd: 'packages/client', after: ['typecheck'] };
    const checks: Step[] = [
      indexCheck(), packageCheck(), ...toolTests(),
      { id: 'git:guard', command: 'node', args: ['tools/clean-workspace/git-binaries.mjs', '--staged'] },
      typecheck([rootProject]), hubCheck(), mode === 'full' ? vitest('test') : gateTests(),
      arena(), assets(), lint(), desktopLint(), status(), contracts(), hudWeb(), cargo('clippy', '--', '-D', 'warnings'),
      { ...cargo('test'), after: ['cargo:clippy'] }, ...standalone, build,
      { ...lab(options, true), after: ['data:lint:desktop', standalone.at(-1)!.id] },
    ];
    // Do not queue a long replay when a cheaper check has already failed.
    return [...checks, { ...fixedRules(mode === 'gate' && options.retry), after: checks.map(s => s.id) }];
  }
  const steps = new Map(selectedPlan(mode, paths, options).map(step => [step.id, step]));
  const clientChanged = paths.some(path => path.startsWith('packages/client/'));
  if (mode === 'accept') {
    for (const step of [status(), lint(), desktopLint(), assets()]) steps.set(step.id, step);
    steps.delete('assets:audio');
  }
  if (options.visual || options.extraScenarios?.length || (mode === 'accept' && clientChanged)) {
    // Two simultaneous cold WebGL pages can time out on a shared machine.
    // The acceptance sweep keeps the same visual checks and opens each group in turn.
    const args = ['tools/qa-visual/cli.mjs', ...(mode === 'smart'
      ? ['--only', 'home,main,villager', '--fast'] : ['--no-overview', '--serial'])];
    if (options.extraScenarios?.length) args.push('--extra-scenarios', [...new Set(options.extraScenarios)].join(','));
    steps.set('qa:visual', { id: 'qa:visual', command: 'node', args, after: [...steps.keys()] });
  }
  return [...steps.values()];
}

// Evaluate per-path coverage before any acceptance defaults or visual add-ons.
// A valid neighbour must not hide an unmapped crate, fixture or deleted script.
export function coverage(mode: Mode, paths: string[], steps: Step[], explain = false, options: PlanOptions = {}) {
  const uncovered: string[] = [];
  const groups = new Map<string, string[]>();
  const selected = new Set(steps.map(s => s.id));
  if (mode !== 'gate' && mode !== 'full') for (const path of paths) {
    if (!explain && !/^(?:crates|third_party|\.cargo|tools)\//.test(path)) continue;
    const checks = selectedPlan(mode, [path], options);
    if (!checks.length) uncovered.push(path);
    if (!explain) continue;
    const labels = checks.map(s => {
      if (selected.has(s.id)) return s.id;
      if (s.id === 'assets:audio') return 'assets:validate';
      if (s.command === 'cargo') return steps.find(other => other.command === 'cargo' && other.args[0] === s.args[0])?.id
        ?? 'Cargo 合并检查';
      if (s.command === 'vitest') return steps.find(other => other.command === 'vitest')?.id ?? s.id;
      return s.id;
    });
    const key = labels.join(', ') || '没有对应的检查';
    const files = groups.get(key) ?? [];
    files.push(path);
    groups.set(key, files);
  }
  return { uncovered, groups };
}
