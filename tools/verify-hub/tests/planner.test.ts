import { availableParallelism } from 'node:os';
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
  it('runs hygiene for documentation and the quick health check for a clean tree', () => {
    expect(ids(plan('smart', ['docs/DEV_TOOLKIT.md', 'docs/tasks/TASK.md']))).toEqual(['squad:status']);
    expect(plan('smart', [])).toEqual(plan('fast', []));
    expect(step(plan('fast', []), 'test:smoke').args).toContain('tools/qa-visual/fast-vitest.config.mjs');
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
    expect(step(host, 'cargo:test:empire-host').args).toEqual(['test', '-p', 'empire-host', '--jobs', '8']);
    const client = plan('smart', ['crates/empire-client/src/host/mod.rs', 'Cargo.lock']);
    expect(ids(client)).toEqual(['cargo:clippy:empire-client', 'cargo:test:empire-client']);
    for (const name of ['empire-client-core', 'empire-render', 'empire-input', 'empire-hud']) {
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
    const perPool = Math.max(1, Math.min(8, Math.floor(availableParallelism() / 8)));
    expect(step(result, 'test:fast').args).toEqual(['run', '--config', 'vitest.fast.config.ts',
      `--poolOptions.threads.minThreads=${perPool}`, `--poolOptions.threads.maxThreads=${perPool}`,
      `--poolOptions.vmThreads.minThreads=${perPool}`, `--poolOptions.vmThreads.maxThreads=${perPool}`]);
    expect(result.filter(row => !row.after?.length).map(row => row.id).sort()).toEqual([
      'assets:validate', 'cargo:clippy', 'contracts:check', 'data:lint', 'sim:arena', 'sim:fixed-rules', 'squad:status', 'test:fast', 'typecheck',
    ]);
    expect(step(result, 'cargo:clippy')).toMatchObject({ command: 'cargo', args: ['clippy', '--workspace', '--jobs', '8', '--', '-D', 'warnings'] });
    expect(step(result, 'sim:fixed-rules')).toEqual({
      id: 'sim:fixed-rules', command: 'node', args: ['tools/sim-parity/fixed-rules.mjs'],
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
    expect(full.filter(row => row.id !== 'test')).toEqual(plan('gate', []).filter(row => row.id !== 'test:fast'));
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
