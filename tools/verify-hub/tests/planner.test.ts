import { execFile } from 'node:child_process';
import { existsSync, readdirSync } from 'node:fs';
import { availableParallelism } from 'node:os';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { describe, expect, it } from 'vitest';
import { coverage, plan, type Step } from '../src/planner.js';
import { outcome } from '../src/report.js';
import { cargoChain, chainJob, splitChain } from '../src/cargo-chain.js';

describe('one admission for dependent Cargo checks', () => {
  const gate = cargoChain(plan('gate', []));
  it('only groups a linear chain without external dependencies', () => {
    expect(gate).toHaveLength(6);
    expect(chainJob(gate).args).toContain('compile');
    expect(cargoChain([gate[0]!])).toEqual([]);
    expect(cargoChain([gate[0]!, { ...gate[1]!, after: ['typecheck'] }])).toEqual([]);
    expect(cargoChain([gate[0]!, { ...gate[1]!, after: [] }])).toEqual([]);
  });
  it('charges one wait and preserves all six results', () => {
    const rows = splitChain(gate, { status: 'PASS', ms: 180, waitMs: 100,
      tail: 'EMPIRE_CARGO_CHAIN 10,10,10,10,10,10\n' });
    expect(rows.every(r => r.status === 'PASS')).toBe(true);
    expect(rows.map(r => r.waitMs)).toEqual([100, 0, 0, 0, 0, 0]);
    expect(rows.map(r => r.ms)).toEqual([130, 10, 10, 10, 10, 10]);
  });
  it('stops on the first failure and rejects truncated success', () => {
    const result = { ms: 120, waitMs: 100, tail: 'error: E123\nEMPIRE_CARGO_CHAIN 10,10\r\n' };
    const rows = splitChain(gate, { ...result, status: 'FAIL' });
    expect(rows.map(row => row.status)).toEqual(['PASS', 'FAIL', 'SKIP', 'SKIP', 'SKIP', 'SKIP']);
    expect(rows[1]?.tail).toContain('E123');
    expect(splitChain(gate, { ...result, status: 'PASS' })[0]?.status).toBe('FAIL');
    expect(splitChain(gate, { ...result, tail: '', status: 'PASS' })[0]?.status).toBe('FAIL');
  });
});

function ids(steps: Step[]): string[] {
  return steps.map(step => step.id).sort();
}

function step(steps: Step[], id: string): Step {
  const match = steps.find(item => item.id === id);
  expect(match, id).toBeDefined();
  return match!;
}

describe('smart working tree coverage', () => {
  it('checks the local Bevy allocator without rebuilding the entire client', () => {
    for (const file of ['Cargo.toml', 'src/lib.rs', 'src/tests.rs', 'README.md']) {
      const steps = plan('smart', ['third_party/offset-allocator/' + file]).filter(s => s.id !== 'squad:status');
      expect(ids(steps)).toEqual(['cargo:clippy:offset-allocator', 'cargo:test:offset-allocator']);
      expect(steps[0]?.args).toContain('offset-allocator');
    }
  });

  const dailyCodegen = ['contracts', 'sim', 'net', 'host']
    .flatMap(name => ['--config', `profile.test.package.empire-${name}.opt-level=0`]);

  it('only changes test codegen for core-only daily work, not checks, mixed desktop runs or gates', () => {
    const paths = ['crates/empire-host/src/input.rs'];
    const args = (steps: Step[]) => steps.filter(s => s.command === 'cargo').flatMap(s => s.args);
    expect(args(plan('fast', paths, { scoped: true }))).toEqual(['test', '-p', 'empire-host', '--jobs', '8', ...dailyCodegen]);
    for (const mode of ['smart', 'accept', 'full'] as const) {
      expect(args(plan(mode, paths))).not.toContain('--config');
    }
    expect(args(plan('fast', [...paths, 'crates/empire-client/src/main.rs']))).not.toContain('--config');
    expect(args(plan('fast', paths, { checkTests: true }))).not.toContain('--config');
  });

  it('checks runtime HUD pages without compiling Bevy, but keeps embedded and mixed Rust inputs', () => {
    const web = 'crates/empire-hud/src/webview/';
    const pages = [web + 'web/hud.css', web + 'web/hud.js', web + 'web/index.html'];
    for (const mode of ['fast', 'smart'] as const) {
      expect(ids(plan(mode, pages))).toEqual(['hud:web']);
      expect(ids(plan(mode, [...pages, web + 'native.rs']))).toContain('cargo:test:empire-hud');
      expect(ids(plan(mode, [web + 'stress.html']))).toContain('cargo:test:empire-hud');
    }
    const host = 'crates/empire-host/src/hud.rs';
    const quick = plan('fast', [...pages, host], { scoped: true, checkTests: true });
    expect(ids(quick)).toEqual(['cargo:check:empire-host', 'hud:web']);
    expect(quick[1]?.args).toEqual(['check', '-p', 'empire-host', '--jobs', '8', '--tests']);
    expect(ids(plan('fast', [host], { scoped: true }))).toEqual(['cargo:test:empire-host']);
    expect(ids(plan('fast', [host, 'packages/sim/src/nav.ts'], { scoped: true }))).toContain('test:smoke');
  });

  it('scopes the CLI to named inputs and refuses an empty or weakened gate', async () => {
    const cwd = fileURLToPath(new URL('../../../', import.meta.url));
    const preview = (...args: string[]) => promisify(execFile)(process.execPath,
      ['--import', 'tsx', 'tools/verify-hub/src/cli.ts', '--plan', ...args], { cwd });
    const web = ['--only', 'crates/empire-hud/src/webview/web'];
    const { stdout } = await preview('--mode', 'fast', '--explain', ...web);
    expect(stdout).toContain('hud:web');
    expect(stdout).toContain('→ hud:web');
    expect(stdout).not.toMatch(/cargo|test:smoke/);
    const runtime = await preview('--mode', 'smart', '--only', 'crates/empire-client/assets/audio');
    expect(runtime.stdout).toContain('assets:audio');
    expect(runtime.stdout).not.toMatch(/assets:validate|cargo/);
    await expect(preview('--mode', 'gate', ...web)).rejects.toMatchObject({ code: 1 });
    await expect(preview('--mode', 'gate', '--with-build')).rejects.toMatchObject({ code: 1 });
    await expect(preview('--mode', 'fast', '--only', 'does-not-exist.rs')).rejects.toMatchObject({ code: 1 });
    await expect(preview('--mode', 'smart', ...web, '--only', 'does-not-exist.rs')).rejects.toMatchObject({ code: 1 });
  }, 15_000);

  it('previews commands without executing them and rejects unknown revisions', async () => {
    const cwd = fileURLToPath(new URL('../../../', import.meta.url));
    const preview = (ref: string) => promisify(execFile)(process.execPath,
      ['--import', 'tsx', 'tools/verify-hub/src/cli.ts', '--mode', 'fast', '--since=' + ref, '--plan'], { cwd });
    const { stdout } = await preview('HEAD');
    expect(stdout).toContain('计划预览，未执行验收');
    expect(stdout).not.toMatch(/▶|PASS/);
    await expect(preview('--help')).rejects.toMatchObject({ code: 1 });
  }, 15_000);

  it('runs hygiene for documentation and the quick health check for a clean tree', () => {
    expect(ids(plan('smart', ['docs/DEV_TOOLKIT.md', 'docs/tasks/TASK.md']))).toEqual(['squad:status']);
    expect(plan('smart', [])).toEqual(plan('fast', []));
    expect(step(plan('fast', []), 'test:smoke').args).toContain('tools/qa-visual/fast-vitest.config.mjs');
    expect(step(plan('fast', []), 'test:smoke').after).toEqual(['typecheck']);
  });

  it('targets the client project and skips slow client suites', () => {
    const result = plan('smart', ['packages/client/index.html', 'packages/client/src/ui/menu.css']);
    expect(ids(result)).toEqual(['test:smart', 'typecheck']);
    expect(step(result, 'typecheck').args).toEqual(['-b', 'packages/client/tsconfig.json']);
    expect(step(result, 'test:smart').args).toEqual(['run', '--config', 'vitest.fast.config.ts', 'packages/client/tests']);
  });

  it('runs only the owning Rust crate and runs no Cargo for assets or documents', () => {
    const sim = plan('smart', ['crates/empire-sim/src/engine/mod.rs']);
    expect(ids(sim)).toEqual(['cargo:clippy:empire-sim', 'cargo:test:empire-sim', 'data:lint:desktop', 'sim:fixed-rules', 'sim:lab']);
    expect(step(sim, 'sim:fixed-rules').after).toEqual(['cargo:test:empire-sim']);
    expect(step(sim, 'sim:fixed-rules').args.slice(1)).toEqual(['--reuse-passed', '--suite', 'short']);
    expect(step(sim, 'sim:lab').args).not.toContain('--repeat');
    const ai = plan('smart', ['crates/empire-sim/src/ai/commander.rs'], { labOut: 'tmp/ai/lab' });
    expect(step(ai, 'sim:lab').args).toEqual(['tools/sim-arena-rs/lab/run.mjs', '--verify', '--repeat', '--no-html', '--out', 'tmp/ai/lab']);
    expect(step(plan('accept', ['crates/empire-sim/src/lib.rs']), 'sim:fixed-rules').args).toHaveLength(1);
    const host = plan('fast', ['crates/empire-host/src/input.rs']);
    expect(step(host, 'cargo:test:empire-host').args).toEqual(['test', '-p', 'empire-host', '--jobs', '8', ...dailyCodegen]);
    const client = plan('smart', ['crates/empire-client/src/host/mod.rs', 'Cargo.lock']);
    expect(ids(client)).toEqual(['cargo:clippy:empire-client', 'cargo:test:empire-client']);
    expect(step(client, 'cargo:test:empire-client').args).toContain('--locked');
    expect(step(plan('smart', ['Cargo.toml']), 'cargo:check:workspace-config').args)
      .toEqual(['check', '-p', 'empire-contracts', '--locked', '--jobs', '8']);
    for (const name of ['empire-client-core', 'empire-render', 'empire-input', 'empire-hud', 'empire-audio']) {
      const changed = [`crates/${name}/src/lib.rs`];
      expect(plan('fast', changed).filter(s => s.command === 'cargo').map(s => s.id)).toEqual([`cargo:test:${name}`]);
      expect(ids(plan('smart', changed))).toEqual([`cargo:clippy:${name}`, `cargo:test:${name}`]);
    }
    const art = ['crates/empire-client/assets/models/farm.glb', 'docs/DEV_TOOLKIT.md'];
    for (const mode of ['fast', 'smart', 'accept'] as const) {
      expect(plan(mode, art).some(item => item.command === 'cargo')).toBe(false);
    }
    expect(plan('fast', []).some(item => item.command === 'cargo')).toBe(false);
  });

  it('covers binary fixtures, fonts, runtime assets and docs without treating them all as TS', () => {
    const sim = ['crates/empire-sim/tests/fixtures/math-vectors.bin', 'crates/empire-sim/tests/fixtures/task265-golden-basin.json'];
    expect(ids(plan('smart', sim))).toEqual(['cargo:clippy:empire-sim', 'cargo:test:empire-sim']);
    const replay = 'tools/sim-parity/fixtures/fixed-rules/endgame-216001.json.gz';
    expect(ids(plan('fast', [replay]))).toEqual(['sim:fixtures']);
    expect(step(plan('smart', [replay]), 'sim:fixed-rules').args.slice(-2)).toEqual(['--case', 'endgame-216001']);
    expect(ids(plan('smart', ['crates/empire-render/fonts/survey.alpha']))).toEqual(['cargo:clippy:empire-render', 'cargo:test:empire-render']);
    expect(step(plan('smart', ['crates/empire-host/README.md']), 'squad:status').args).toContain('--docs');
    const audio = 'crates/empire-client/assets/audio/music/cues.json';
    const model = 'crates/empire-client/assets/models/ward.glb';
    for (const mode of ['fast', 'smart'] as const) {
      expect(ids(plan(mode, [audio]))).toEqual(['assets:audio', 'data:lint:desktop']);
      const combined = plan(mode, [audio, model]);
      expect(ids(combined)).toEqual(['assets:validate', 'data:lint:desktop', 'desktop:package']);
      expect(step(combined, 'assets:validate').args).toContain('packages/assets-gen/qa/validate-assets.mjs');
    }
    const data = ['packages/data/src/packs/desktop/content.json'];
    expect(ids(plan('smart', data))).toEqual(['data:lint:desktop', 'sim:lab', 'test:smart', 'typecheck']);
    expect(ids(plan('fast', data))).not.toContain('sim:lab');
  });

  it('never certifies an empty plan, interrupted run, or partial selection', () => {
    const missing = ['crates/empire-sim/custom/text.bin', '.cargo/other.toml', 'crates/unmapped/src/lib.rs'];
    expect(plan('smart', missing)).toEqual([]);
    expect(outcome([], [], [], false).passed).toBe(false);
    for (const mode of ['smart', 'fast', 'accept'] as const) {
      const paths = [...missing, 'docs/DEV_TOOLKIT.md'];
      const steps = plan(mode, paths);
      const { uncovered } = coverage(mode, paths, steps);
      expect(uncovered).toEqual(missing);
      const pass = steps.map(() => ({ status: 'PASS' as const, ms: 42, waitMs: 7, tail: '' }));
      expect(outcome(steps, pass, uncovered, false).passed).toBe(false);
      expect(outcome(steps, pass, [], true).passed).toBe(false);
      expect(outcome(steps, pass, [], false)).toMatchObject({
        passed: true, steps: expect.arrayContaining([expect.objectContaining({ status: 'PASS', ms: 42, waitMs: 7, runMs: 35 })]),
      });
    }
  });

  it('runs explicitly edited slow suites in full, even in a mixed fast or smart selection', () => {
    const file = 'packages/sim/tests/navigation.test.ts';
    for (const mode of ['fast', 'smart'] as const) {
      expect(ids(plan(mode, [file]))).toEqual(['test:focused']);
      const mixed = plan(mode, [file, file, 'packages/sim/src/engine.ts', 'tools/squad-status/src/status.ts']);
      expect(step(mixed, 'test:focused').args).toEqual(['run', '--minWorkers=1', '--maxWorkers=4', file]);
    }
    const ordinary = 'tools/verify-hub/tests/planner.test.ts';
    expect(ids(plan('smart', [ordinary, 'tools/verify-hub/src/cli.ts']))).toEqual(['test:smart', 'typecheck:hub']);
  });

  it('checks scripts with their own harness without compiling a client or unrelated TS projects', () => {
    const files = ['tools/qa-desktop/case.py', 'tools/desktop-probe/runtime.py', 'tools/desktop-playtest/test_playtest.py',
      'tools/sim-parity/receipts.mjs', 'tools/sim-parity/receipts.test.mjs', 'tools/dev-dashboard/style.css',
      'tools/release-check/cli.mjs', 'tools/desktop-package/package.py', 'tools/desktop-assets/share.test.mjs'];
    for (const mode of ['fast', 'smart'] as const) {
      const checks = plan(mode, files);
      expect(ids(checks)).toEqual(['desktop:package', 'scripts:syntax', 'test:asset-sharing', 'test:node', 'test:playtest', 'test:qa-desktop']);
      expect(step(checks, 'test:node').args.slice(2)).toEqual([
        './tools/dev-dashboard/dashboard.test.mjs', './tools/release-check/release.test.mjs', './tools/sim-parity/receipts.test.mjs',
      ]);
      expect(step(checks, 'scripts:syntax').args).toContain('tools/qa-desktop/case.py');
    }
  });

  it('batches workspace crates once per action and serializes independent Rust workspaces', () => {
    const changes = ['crates/empire-net/src/lib.rs', 'crates/empire-sim/src/lib.rs',
      'tools/sim-arena-rs/tests/serial.rs', 'tools/map-preview/Cargo.lock', 'tools/sim-arena-rs/Cargo.toml'];
    for (const mode of ['fast', 'smart'] as const) {
      const result = plan(mode, changes);
      const rust = result.filter(s => s.command === 'cargo');
      const tests = rust.filter(s => s.args[0] === 'test');
      expect(tests.map(s => s.args)).toEqual([
        ['test', '-p', 'empire-sim', '-p', 'empire-net', '--jobs', '8', ...(mode === 'fast' ? dailyCodegen : [])],
        ['test', '--manifest-path', 'tools/map-preview/Cargo.toml', '--locked', '--jobs', '8'],
        ['test', '--manifest-path', 'tools/sim-arena-rs/Cargo.toml', '--locked', '--jobs', '8'],
      ]);
      expect(rust.filter(s => s.args[0] === 'clippy')).toHaveLength(mode === 'fast' ? 0 : 3);
      for (const [i, step] of rust.entries()) {
        if (i) expect(step.after).toEqual([rust[i - 1]!.id]);
        if (step.args[0] === 'clippy') expect(step.args.slice(-3)).toEqual(['--', '-D', 'warnings']);
      }
      if (mode === 'smart') {
        expect(step(result, 'sim:fixed-rules').after).toEqual([rust.at(-1)!.id]);
        expect(result.some(s => s.command === 'vitest')).toBe(false);
      }
    }
    expect(plan('smart', ['tools/map-preview/cli.mjs']).some(s => s.command === 'cargo')).toBe(false);
    expect(ids(plan('smart', ['tools/sim-profile/src/native.rs']))).toEqual(['cargo:clippy:empire-host', 'cargo:test:empire-host']);
  });

  it('keeps new crate and standalone tool manifests from slipping through fast checks', () => {
    for (const parent of ['crates', 'tools']) {
      const root = new URL(`../../../${parent}/`, import.meta.url);
      for (const name of readdirSync(root)) {
        if (!existsSync(new URL(name + '/Cargo.toml', root))) continue;
        const manifest = `${parent}/${name}/Cargo.toml`;
        const tests = plan('fast', [manifest]).filter(s => s.command === 'cargo');
        expect(tests, manifest).toHaveLength(1);
        expect(tests[0]!.args, manifest).toContain(parent === 'tools' ? manifest : name);
      }
    }
  });

  it('checks sim replay and adds math tests for foundational math changes', () => {
    const result = plan('smart', ['packages/math/src/spatial.ts']);
    expect(ids(result)).toEqual(['sim:arena', 'test:smart', 'typecheck']);
    expect(step(result, 'typecheck').args).toContain('packages/sim/tsconfig.json');
    expect(step(result, 'test:smart').args).toEqual(expect.arrayContaining(['packages/math/tests', 'packages/sim/tests']));
    expect(step(result, 'sim:arena').args).toEqual(expect.arrayContaining(['--matches', '2', '--ticks', '600']));
    expect(step(plan('smart', ['packages/sim/src/engine.ts']), 'test:smart').args).not.toContain('packages/math/tests');
  });

  it('checks data definitions and validates strict references', () => {
    const result = plan('smart', ['packages/data/src/packs/base/units.ts']);
    expect(ids(result)).toEqual(['data:lint', 'test:smart', 'typecheck']);
    expect(step(result, 'data:lint').args).toContain('--strict');
    expect(step(result, 'typecheck').args).toContain('packages/data/tsconfig.json');
    expect(step(result, 'test:smart').args).toContain('packages/data/tests');
  });

  it('distinguishes art and public assets from the client that hosts them', () => {
    const result = plan('smart', [
      'packages/client/public/assets/models/farm.glb', 'packages/assets-gen/blender/gen_farm.py',
      'packages/assets-gen/concepts/farm.png', 'public/assets/manifest.json',
    ]);
    expect(ids(result)).toEqual(['assets:validate', 'data:lint']);
    const generator = plan('smart', ['packages/assets-gen/src/asset-catalogue.ts']);
    expect(step(generator, 'test:smart').args).toContain('packages/assets-gen/tests');
  });

  it('merges mixed zones with one references build and one filtered test pool', () => {
    const changed = ['packages/client/index.html', 'packages/data/src/index.ts', 'packages/sim/src/engine.ts'];
    const result = plan('smart', changed);
    expect(ids(result)).toEqual(['data:lint', 'sim:arena', 'test:smart', 'typecheck']);
    expect(step(result, 'typecheck').args).toEqual(['-b', 'packages/client/tsconfig.json']);
    expect(step(result, 'test:smart').args.slice(3)).toEqual(['packages/client/tests', 'packages/data/tests', 'packages/sim/tests']);
    expect(plan('smart', changed.reverse().map(path => '.\\' + path.replaceAll('/', '\\')).concat(changed))).toEqual(result);
  });

  it('covers consumers when contracts or shared workspace configuration changes', () => {
    const contracts = plan('smart', ['packages/contracts/src/index.ts']);
    expect(ids(contracts)).toEqual(['assets:validate', 'contracts:check', 'data:lint', 'data:lint:desktop', 'sim:arena', 'test:fast', 'typecheck']);
    expect(step(contracts, 'typecheck').args).toEqual(['-b', 'tsconfig.json']);
    const root = plan('smart', ['pnpm-lock.yaml', 'tools/mp-server/src/cli.ts']);
    expect(step(root, 'typecheck').args).toContain('tools/mp-server/tsconfig.json');
    expect(ids(root)).toContain('test:fast');
  });

  it('exercises the changed tool with its own runner', () => {
    const result = plan('smart', ['tools/qa-visual/probes.mjs', 'tools/verify-hub/src/planner.ts', 'tools/sim-arena/src/cli.ts']);
    expect(step(result, 'test:qa-tools')).toMatchObject({ command: 'node', args: ['--test'], cwd: 'tools/qa-visual' });
    expect(step(result, 'test:smart').args).toEqual(expect.arrayContaining(['tools/verify-hub/tests', 'tools/sim-arena/tests']));
    expect(step(result, 'typecheck:hub').args).toContain('--noEmit');
    expect(step(result, 'sim:arena').args).toContain('tools/sim-arena/src/cli.ts');
  });
});

describe('release and visual modes', () => {
  it('runs Rust checks in one lane alongside the TS gate checks', () => {
    const result = plan('gate', ['docs/tasks/example.md']);
    const perPool = Math.max(1, Math.min(8, Math.floor(availableParallelism() / 6)));
    expect(step(result, 'test:fast').args).toEqual(['run', '--config', 'vitest.fast.config.ts',
      `--poolOptions.threads.minThreads=${perPool}`, `--poolOptions.threads.maxThreads=${perPool}`,
      `--poolOptions.vmThreads.minThreads=${perPool}`, `--poolOptions.vmThreads.maxThreads=${perPool}`]);
    expect(result.filter(row => !row.after?.length).map(row => row.id).sort()).toEqual([
      'assets:input-index', 'assets:validate', 'cargo:clippy', 'contracts:check', 'data:lint', 'data:lint:desktop', 'desktop:package',
      'git:guard', 'hud:web', 'sim:arena', 'squad:status', 'test:fast', 'test:node', 'test:playtest', 'test:qa-desktop', 'typecheck', 'typecheck:hub',
    ]);
    expect(step(result, 'cargo:clippy')).toMatchObject({ command: 'cargo', args: ['clippy', '--workspace', '--jobs', '8', '--', '-D', 'warnings'] });
    expect(step(result, 'sim:fixed-rules')).toEqual({
      id: 'sim:fixed-rules', command: 'node', args: ['tools/sim-parity/fixed-rules.mjs'],
      after: result.filter(s => s.id !== 'sim:fixed-rules').map(s => s.id),
    });
    expect(step(result, 'cargo:test')).toEqual({
      id: 'cargo:test', command: 'cargo', args: ['test', '--workspace', '--jobs', '8'], after: ['cargo:clippy'],
    });
    expect(step(result, 'build:vite')).toEqual({
      id: 'build:vite', command: 'vite', args: ['build'], cwd: 'packages/client', after: ['typecheck'],
    });
    expect(step(result, 'test:node').args).not.toContain('./tools/desktop-assets/share.test.mjs');
    expect(step(result, 'test:node').args).toContain('./tools/job-lock/queue.test.mjs');
    expect(step(result, 'cargo:clippy:map-preview').after).toEqual(['cargo:test']);
    expect(step(result, 'cargo:clippy:sim-arena-rs').after).toEqual(['cargo:test:map-preview']);
    expect(step(result, 'sim:lab').args).toEqual(expect.arrayContaining(['--verify', '--repeat', '--out']));
  });

  it('replaces fast tests with unrestricted Vitest in full mode', () => {
    const full = plan('full', []);
    expect(step(full, 'test').args).toEqual(['run']);
    expect(step(full, 'sim:fixed-rules').after).toContain('test');
    const rest = (steps: Step[]) => steps.filter(s => s.command !== 'vitest' && s.id !== 'sim:fixed-rules');
    expect(rest(full)).toEqual(rest(plan('gate', [])));
    const release = plan('full', [], { withBuild: true });
    expect(step(release, 'build:workspace')).toMatchObject({ command: 'pnpm', args: ['build'], after: ['typecheck'] });
    expect(ids(release)).not.toContain('build:vite');
    for (const mode of ['gate', 'full'] as const) {
      const replay = step(plan(mode, [], { retry: true }), 'sim:fixed-rules');
      expect(replay.args.includes('--reuse-passed')).toBe(mode === 'gate');
      expect(replay.after).toContain('cargo:test');
    }
  });

  it('merges accept audits once and follows up front-end changes with full visual QA', () => {
    const result = plan('accept', ['packages/client/public/assets/ui/map.webp', 'packages/data/src/index.ts']);
    expect(ids(result)).toEqual(['assets:validate', 'data:lint', 'data:lint:desktop', 'qa:visual', 'squad:status', 'test:smart', 'typecheck']);
    expect(step(result, 'qa:visual').args).toEqual(['tools/qa-visual/cli.mjs', '--no-overview', '--serial']);
    expect(step(result, 'qa:visual').after?.slice().sort()).toEqual(ids(result.filter(row => row.id !== 'qa:visual')));
    expect(ids(plan('accept', ['packages/math/src/index.ts']))).not.toContain('qa:visual');
  });

  it('opts into targeted visuals in smart mode and forwards extra scenarios', () => {
    const result = plan('smart', ['packages/client/index.html'], { visual: true, extraScenarios: ['siege_battle', 'siege_battle'] });
    expect(step(result, 'qa:visual').args).toEqual([
      'tools/qa-visual/cli.mjs', '--only', 'home,main,villager', '--fast', '--extra-scenarios', 'siege_battle',
    ]);
    expect(ids(plan('accept', ['docs/README.md'], { visual: true }))).toContain('qa:visual');
    expect(ids(plan('accept', ['docs/README.md'], { extraScenarios: ['slope_march'] }))).toContain('qa:visual');
  });
});
