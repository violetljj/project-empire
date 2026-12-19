import { execFile } from 'node:child_process';
import { existsSync, readdirSync } from 'node:fs';
import { availableParallelism } from 'node:os';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { describe, expect, it } from 'vitest';
import { plan, type Step } from '../src/planner.js';

function ids(steps: Step[]): string[] {
  return steps.map(step => step.id).sort();
}

function step(steps: Step[], id: string): Step {
  const match = steps.find(item => item.id === id);
  expect(match, id).toBeDefined();
  return match!;
}

describe('smart working tree coverage', () => {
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
    const { stdout } = await preview('--mode', 'fast', ...web);
    expect(stdout).toContain('hud:web');
    expect(stdout).not.toMatch(/cargo|test:smoke/);
    await expect(preview('--mode', 'gate', ...web)).rejects.toMatchObject({ code: 1 });
    await expect(preview('--mode', 'fast', '--only', 'does-not-exist.rs')).rejects.toMatchObject({ code: 1 });
  }, 15_000);

  it('previews commands without executing them and rejects unknown revisions', async () => {
    const cwd = fileURLToPath(new URL('../../../', import.meta.url));
    const preview = (ref: string) => promisify(execFile)(process.execPath,
      ['--import', 'tsx', 'tools/verify-hub/src/cli.ts', '--mode', 'fast', '--since=' + ref, '--plan'], { cwd });
    const { stdout } = await preview('HEAD');
    expect(stdout).toContain('test:smoke');
    expect(stdout).toContain('tsc -b tsconfig.json');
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
    expect(ids(sim)).toEqual(['cargo:clippy:empire-sim', 'cargo:test:empire-sim', 'sim:fixed-rules']);
    expect(step(sim, 'sim:fixed-rules').after).toEqual(['cargo:test:empire-sim']);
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
    expect(ids(contracts)).toEqual(['assets:validate', 'contracts:check', 'data:lint', 'sim:arena', 'test:fast', 'typecheck']);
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
      'assets:input-index', 'assets:validate', 'cargo:clippy', 'contracts:check', 'data:lint', 'git:guard', 'hud:web', 'sim:arena', 'squad:status', 'test:fast', 'typecheck',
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
  });

  it('replaces fast tests with unrestricted Vitest in full mode', () => {
    const full = plan('full', []);
    expect(step(full, 'test').args).toEqual(['run']);
    expect(step(full, 'sim:fixed-rules').after).toContain('test');
    const rest = (steps: Step[]) => steps.filter(s => s.command !== 'vitest' && s.id !== 'sim:fixed-rules');
    expect(rest(full)).toEqual(rest(plan('gate', [])));
    for (const mode of ['gate', 'full'] as const) {
      const replay = step(plan(mode, [], { retry: true }), 'sim:fixed-rules');
      expect(replay.args.includes('--reuse-passed')).toBe(mode === 'gate');
      expect(replay.after).toContain('cargo:test');
    }
  });

  it('merges accept audits once and follows up front-end changes with full visual QA', () => {
    const result = plan('accept', ['packages/client/public/assets/ui/map.webp', 'packages/data/src/index.ts']);
    expect(ids(result)).toEqual(['assets:validate', 'data:lint', 'qa:visual', 'squad:status', 'test:smart', 'typecheck']);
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
