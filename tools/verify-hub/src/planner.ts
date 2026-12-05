import { availableParallelism } from 'node:os';

export type Mode = 'fast' | 'smart' | 'gate' | 'accept' | 'full';

export interface Step {
  id: string;
  command: 'tsc' | 'vitest' | 'tsx' | 'vite' | 'node' | 'cargo';
  args: string[];
  cwd?: string;
  after?: string[];
}

export interface PlanOptions {
  visual?: boolean;
  extraScenarios?: string[];
}

const fastConfig = 'vitest.fast.config.ts';
const smokeConfig = 'tools/qa-visual/fast-vitest.config.mjs';
const rootProject = 'tsconfig.json';
const project = (dir: string) => dir + '/tsconfig.json';

function typecheck(projects: string[]): Step {
  return { id: 'typecheck', command: 'tsc', args: ['-b', ...projects] };
}

function vitest(id: string, config?: string, filters: string[] = []): Step {
  return { id, command: 'vitest', args: ['run', ...(config ? ['--config', config] : []), ...filters] };
}

function gateTests(): Step {
  // The two Vitest pools share a quarter of the machine while Cargo, Vite and the asset checks run.
  const perPool = Math.max(1, Math.min(8, Math.floor(availableParallelism() / 8)));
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
const assets = () => tool('assets:validate', 'asset-validator');
const status = () => tool('squad:status', 'squad-status');
const arena = () => tool('sim:arena', 'sim-arena', '--matches', '2', '--ticks', '600', '--workers', '1');
const fixedRules = (): Step => ({
  id: 'sim:fixed-rules', command: 'node', args: ['tools/sim-parity/fixed-rules.mjs'],
});
const contracts = () => tool('contracts:check', 'contract-gen', '--check');
const smoke = () => vitest('test:smoke', smokeConfig);
const cargo = (action: 'check' | 'clippy' | 'test', ...args: string[]): Step => ({
  id: 'cargo:' + action, command: 'cargo', args: [action, '--workspace', '--jobs', '8', ...args],
});
const rustPackages = [
  'empire-contracts', 'empire-sim', 'empire-net', 'empire-host',
  'empire-client-core', 'empire-render', 'empire-input', 'empire-hud', 'empire-client',
];

function rustPlan(paths: string[], strict: boolean): Step[] {
  const crates = new Set<string>();
  for (const path of paths) {
    const [area, name, folder] = path.split('/');
    if (area === 'crates' && name && rustPackages.includes(name)
      && (path.endsWith('.rs') || folder === 'Cargo.toml' || folder === 'src')) {
      crates.add(name);
    } else if (area === 'tools' && path.endsWith('.rs')) {
      if (name === 'sim-parity' || name === 'sim-profile') crates.add('empire-sim');
      if (name === 'contract-gen') crates.add('empire-contracts');
    }
  }

  const steps: Step[] = [];
  function add(crate: string, action: 'clippy' | 'test', ...args: string[]) {
    const previous = steps.at(-1);
    steps.push({ id: `cargo:${action}:${crate}`, command: 'cargo',
      args: [action, '-p', crate, '--jobs', '8', ...args], ...(previous ? { after: [previous.id] } : {}) });
  }
  for (const crate of rustPackages.filter(crate => crates.has(crate))) {
    if (strict) add(crate, 'clippy', '--', '-D', 'warnings');
    add(crate, 'test');
  }

  if (strict && paths.some(path => path.startsWith('crates/empire-sim/src/'))) {
    const previous = steps.at(-1);
    steps.push({ ...fixedRules(), ...(previous ? { after: [previous.id] } : {}) });
  }
  return steps;
}

const fastPlan = (paths: string[]) => [typecheck([rootProject]), smoke(), ...rustPlan(paths, false)];

// A single solution build owns the shared project references (no concurrent
// tsbuildinfo writers). One filtered Vitest invocation also shares one worker pool.
function smartPlan(paths: string[]): Step[] {
  if (!paths.length) return fastPlan([]);
  const steps = new Map<string, Step>();
  const add = (step: Step) => steps.set(step.id, step);
  const projects = new Set<string>();
  const tests = new Set<string>();
  let rootChecks = false;
  const pkg = (name: string) => projects.add(project('packages/' + name));
  const suites = (dir: string) => tests.add(dir + '/tests');

  for (const path of paths) {
    const [area, name] = path.split('/');
    if (area === 'docs' || !path.includes('/') && /\.md$/i.test(path)) {
      add(status());
    } else if ((area === 'public' && name === 'assets') || path.startsWith('packages/client/public/assets/')
      || path.startsWith('crates/empire-client/assets/')) {
      add(assets()); add(lint());
    } else if (area === 'crates' || area === '.cargo' || path === 'Cargo.toml' || path === 'Cargo.lock') {
      if (path.startsWith('crates/empire-contracts/src/generated/')) add(contracts());
    } else if (area === 'packages') {
      switch (name) {
        case 'client':
          pkg('client'); suites('packages/client'); break;
        case 'math':
          pkg('sim'); suites('packages/math'); suites('packages/sim'); add(arena()); break;
        case 'sim':
          pkg('sim'); suites('packages/sim'); add(arena()); break;
        case 'data':
          pkg('data'); suites('packages/data'); add(lint()); break;
        case 'assets-gen':
          add(assets()); add(lint());
          if (path.startsWith('packages/assets-gen/src/') || path.startsWith('packages/assets-gen/tests/')
              || /^packages\/assets-gen\/(?:tsconfig|package)\.json$/.test(path)) {
            pkg('assets-gen'); suites('packages/assets-gen');
          }
          break;
        case 'contracts':
          rootChecks = true; add(arena()); add(lint()); add(assets()); add(contracts()); break;
        default:
          rootChecks = true;
      }
    } else if (area === 'tools' && name) {
      const dir = 'tools/' + name;
      switch (name) {
        case 'qa-visual':
          if (path === smokeConfig) add(smoke());
          else add({ id: 'test:qa-tools', command: 'node', args: ['--test'], cwd: dir });
          break;
        case 'verify-hub':
          add({ id: 'typecheck:hub', command: 'tsc', args: [
            '--noEmit', '--strict', '--noUncheckedIndexedAccess', '--skipLibCheck', '--target', 'ES2023',
            '--module', 'ESNext', '--moduleResolution', 'Bundler', dir + '/src/cli.ts', dir + '/tests/planner.test.ts',
          ] });
          suites(dir); break;
        case 'asset-audit':
          add(tool('assets:audit', name)); break;
        case 'contract-gen':
          add(contracts()); break;
        case 'asset-validator':
          projects.add(project(dir)); suites(dir); add(assets()); break;
        case 'data-lint':
          projects.add(project(dir)); suites(dir); add(lint()); break;
        case 'squad-status':
          projects.add(project(dir)); suites(dir); add(status()); break;
        case 'sim-arena':
          projects.add(project(dir)); suites(dir); add(arena()); break;
        case 'mp-server': case 'balance-lab': case 'replay-doctor':
          projects.add(project(dir)); suites(dir); break;
        case 'pack-scaffold':
          projects.add(project(dir)); add(tool('pack:scaffold', name, '--help')); break;
        default:
          rootChecks = true;
      }
    } else {
      // Workspace manifests, lockfiles, global compiler/test config and new zones
      // can affect any consumer. Use the workspace's normal fast test discovery.
      rootChecks = true;
    }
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
  if (rootChecks) checks.push(vitest('test:fast', fastConfig));
  else if (tests.size) checks.push(vitest('test:smart', fastConfig, [...tests].sort()));
  return [...checks, ...[...steps.values()].sort((a, b) => a.id.localeCompare(b.id)), ...rustPlan(paths, true)];
}

export function plan(mode: Mode, changed: readonly string[], options: PlanOptions = {}): Step[] {
  const paths = [...new Set(changed.map(path => path.replaceAll('\\', '/').replace(/^\.\//, '')).filter(Boolean))].sort();
  if (mode === 'fast') return fastPlan(paths);
  if (mode === 'gate' || mode === 'full') {
    return [
      typecheck([rootProject]), mode === 'full' ? vitest('test') : gateTests(),
      arena(), fixedRules(), assets(), lint(), status(), contracts(), cargo('clippy', '--', '-D', 'warnings'),
      { ...cargo('test'), after: ['cargo:clippy'] },
      { id: 'build:vite', command: 'vite', args: ['build'], cwd: 'packages/client', after: ['typecheck'] },
    ];
  }
  const steps = new Map(smartPlan(paths).map(step => [step.id, step]));
  const clientChanged = paths.some(path => path.startsWith('packages/client/'));
  if (mode === 'accept') {
    for (const step of [status(), lint(), assets()]) steps.set(step.id, step);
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
