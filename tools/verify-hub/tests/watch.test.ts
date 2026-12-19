import { cargoProgress, failureSummary, nativeLane, QueueTiming } from '../src/feedback.js';
import { describe, expect, it } from 'vitest';
import { Edits, focusPlan, sourcePath } from '../src/focus.js';

it('streams the first compiler error before the rest of the build completes', () => {
  const emit = cargoProgress();
  expect(emit('    Checking empire-host')).toBe(false);
  expect(emit('error[E0599]: no method named host_player_view')).toBe(true);
  expect(emit('  --> hud/harvest.rs:309:41')).toBe(true);
  expect(emit('')).toBe(false);
  expect(emit('error: could not compile')).toBe(false);
  expect(emit('    Finished `test` profile in 1.5s')).toBe(true);
});

it('shares an inherited compiler lease without blocking JS or losing an independent replay on failure', async () => {
  const lane = nativeLane(true);
  const order: string[] = [];
  const build = lane({ id: 'cargo:clippy', command: 'cargo' }, async () => {
    order.push('start');
    await Promise.resolve();
    order.push('fail');
    throw Error('compile');
  });
  const replay = lane({ id: 'sim:fixed-rules', command: 'node' }, async wait => {
    order.push('replay');
    return wait;
  });
  const js = lane({ id: 'contracts:check', command: 'node' }, async wait => {
    order.push('js');
    return wait;
  });
  await expect(js).resolves.toBeUndefined();
  await expect(build).rejects.toThrow('compile');
  await expect(replay).resolves.toBeGreaterThanOrEqual(0);
  expect(order.indexOf('js')).toBeLessThan(order.indexOf('fail'));
  expect(order.at(-1)).toBe('replay');
  expect(await nativeLane(false)({ id: 'cargo:test', command: 'cargo' }, async wait => wait)).toBeUndefined();
});

it('keeps the compiler cache error above a long failing Cargo command', () => {
  const result = failureSummary('sccache: error: compiler failed\n' + 'more output\n'.repeat(18) + 'error: could not compile');
  expect(result).toContain('sccache: error: compiler failed');
});

describe('save-to-check loop', () => {
  it('takes a single, deduplicated snapshot at launch and carries a failed scope into recovery', () => {
    const edits = new Edits();
    edits.add('a.ts');
    edits.add('a.ts');
    edits.add('b.ts');
    const first = edits.take();
    expect(first).toEqual({ paths: ['a.ts', 'b.ts'], saves: 3 });
    edits.complete(first.paths, false);
    expect(edits.dirty).toBe(false); // No hot error loop waiting for a fix.
    edits.add('c.ts');
    const retry = edits.take();
    expect(retry.paths).toEqual(['a.ts', 'b.ts', 'c.ts']);
    edits.add('d.ts');
    edits.complete(retry.paths, true); // A save raced this run, so its green is not final.
    const last = edits.take();
    expect(last.paths).toEqual(['a.ts', 'b.ts', 'c.ts', 'd.ts']);
    edits.complete(last.paths, true);
    edits.add('e.ts');
    expect(edits.take().paths).toEqual(['e.ts']);
  });

  it('runs Node suites for Node helpers and only the selected Rust packages', () => {
    expect(focusPlan(['crates/empire-hud/src/webview/web/hud.js']).map(s => s.id)).toEqual(['hud:web']);
    expect(focusPlan(['crates/empire-render/src/terrain.wesl']).map(s => s.id)).toEqual(['cargo:test:empire-render']);
    const result = focusPlan(['tools/qa-visual/probes.mjs', 'tools/qa-visual/probes.test.mjs',
      'tools/sim-parity/receipts.mjs', 'crates/empire-sim/src/lib.rs', 'crates/empire-net/src/lib.rs']);
    expect(result.map(s => s.id)).toEqual(['test:node', 'cargo:test:empire-sim+empire-net']);
    expect(result[0]!.args).toContain('./tools/sim-parity/receipts.test.mjs');
    expect(result[0]!.args.filter(a => a.endsWith('/probes.test.mjs'))).toHaveLength(1);
    expect(focusPlan(['tools/verify-hub/src/watch.ts']).map(s => s.id)).toEqual(['test:smart', 'typecheck:hub']);
    const file = 'packages/sim/tests/navigation.test.ts';
    expect(focusPlan([file])[0]!.args).toEqual(['run', '--minWorkers=1', '--maxWorkers=4', file]);
  });

  it('rejects paths outside the checkout, generated outputs, and empty batches', () => {
    for (const paths of [[], ['../other/src/index.ts'], ['tools/cli.ts\nfoo.ts'], ['packages/sim/dist/main.js']]) {
      expect(() => focusPlan(paths)).toThrow();
    }
    expect(sourcePath('tools/map-preview/target/debug/build/main.rs')).toBe(false);
    expect(sourcePath('packages/client/tsconfig.tsbuildinfo')).toBe(false);
    expect(sourcePath('tools/sim-arena-rs/Cargo.lock')).toBe(true);
    expect(sourcePath('.cargo/config.toml')).toBe(true);
    expect(sourcePath('crates/empire-render/fonts/survey.alpha')).toBe(true);
    expect(sourcePath('tools/qa-desktop/case.py')).toBe(true);
    expect(sourcePath('crates/empire-sim/tests/fixtures/math-vectors.bin')).toBe(true);
  });
});

it('keeps both named-pool failures, locations and short diffs when the tail spans multiple suites', () => {
  const longStack = '\n    at stack'.repeat(30);
  const result = failureSummary('\x1b[31m FAIL \x1b[0m |isolated| packages/client/tests/a.test.ts > handoff\n'
    + 'AssertionError: expected false to be true\n\n- Expected\n+ Received\n\n- true\n+ false'
    + longStack + '\n ❯ packages/client/tests/a.test.ts:70:20\n' + longStack
    + '\n FAIL  |reusable| tools/example/tests/b.test.ts > packed\nError: mismatch' + longStack
    + '\n2 failed');
  expect(result).toContain('FAIL  |isolated|');
  expect(result).toContain('+ false');
  expect(result).toContain('a.test.ts:70:20');
  expect(result).toContain('b.test.ts > packed');
  expect(result.match(/Error: mismatch/g)).toHaveLength(1);
  expect(result).toContain('2 failed');
});

it('separates only matched job-lock waits from elapsed verification time', () => {
  const queue = new QueueTiming();
  queue.observe('[job-lock] started outer', 123);
  queue.observe('[job-lock] queued 固定规则回放', 350);
  queue.observe('[job-lock] started cargo:test', 800);
  expect(queue.waitMs).toBeUndefined();
  queue.observe('[job-lock] started 固定规则回放', 1000);
  queue.observe('[job-lock] started 固定规则回放', 1250);
  expect(queue.waitMs).toBe(650);
  queue.observe('[job-lock] queued 第二段', 1300);
  queue.observe('[job-lock] started 第二段', 1430);
  expect(queue.waitMs).toBe(780);
});

it('targets only explicitly edited Rust integration suites and widens on shared changes', () => {
  const test = 'crates/empire-sim/tests/math_vectors.rs';
  const [step] = focusPlan([test]);
  const [fullCrate] = focusPlan(['crates/empire-sim/src/lib.rs']);
  expect(fullCrate?.args).toContain('profile.test.package.empire-sim.opt-level=0');
  expect(step?.args).toEqual([...fullCrate!.args, '--test', 'math_vectors']);
  for (const extra of ['src/lib.rs', 'tests/support/mod.rs', 'tests/deleted.rs']) {
    expect(focusPlan([test, 'crates/empire-sim/' + extra])[0]?.args).not.toContain('--test');
  }
});
