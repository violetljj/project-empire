import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import { instrument } from './instrument.mjs';
import { distribution } from './report.mjs';
import { checkHashes, schedule } from './scenario.mjs';

test('alternates five pairs and checks repeated same-tick hashes', () => {
  const runs = schedule([{ label: 'A' }, { label: 'B' }], 5, true);
  assert.equal(runs.map(run => run.label + run.run).join(' '), 'A1 B1 A2 B2 A3 B3 A4 B4 A5 B5');
  const reference = new Map([[13000, 1], [13052, 2]]);
  assert.equal(checkHashes(reference, [[13000, 1], [13050, 8], [13052, 2]]), 2);
  assert.throws(() => checkHashes(reference, [[13000, 1], [13052, 4]]), /diverged at tick 13052/);
  assert.throws(() => checkHashes(reference, [[13000, 1], [13053, 4]]), /no shared simulation tick/);
});

test('counts spikes by metric and leaves unavailable GPU samples out of the distribution', () => {
  assert.deepEqual(distribution([null, 4, 20, 30, 33.3, 34], true), {
    n: 5, p50: 30, p95: 34, p99: 34, over20: 3 / 5, over33_3: 1 / 5,
  });
});

test('intercepts the complete rAF closure and preserves renderFrame receiver', () => {
  const vmContext = { done: [] };
  vmContext.requestAnimationFrame = fn => { vmContext.next = fn; };
  vmContext.__empirePerf = {
    observeWorld: world => vmContext.done.push(world.tag),
    wrapFrame: callback => time => { vmContext.done.push('start'); callback(time); vmContext.done.push('end'); },
  };
  vm.runInNewContext(instrument(
    "const w={tag:7,renderFrame(e){done.push(this.tag+e)}};const a=t=>{w.renderFrame(t),requestAnimationFrame(a)};requestAnimationFrame(a);",
    'main',
  ), vmContext);
  vmContext.next(10);
  assert.deepEqual(vmContext.done, ['start', 7, 17, 'end']);
});

test('instruments Worker sim.step and emits the final partial batch', () => {
  let clock = 0, flush;
  const results = [];
  const context = {
    performance: { now: () => ++clock },
    self: { addEventListener: (_event, cb) => { flush = cb; }, postMessage: msg => results.push(msg) },
  };
  vm.runInNewContext(instrument(
    'function x(s,c){if(s.projectiles.length)throw 1;s.step(c)};const e={tick:13000,projectiles:[],step(){this.tick++}};x(e,[]);',
    'worker',
  ), context);
  flush({ data: { type: '__empirePerfFlush' }, stopImmediatePropagation() {} });
  assert.equal(JSON.stringify(results[0].samples), '[[13001,1]]');
  assert.equal(results[1].type, '__empirePerfFlushed');
});

test('requires exactly one matching Three traversal site', () => {
  assert.match(instrument('function x(){p(s,c,0,r.sortObjects);}', 'three'), /projectStart/);
  assert.throws(() => instrument('p(s,c,1,r.sortObjects);', 'three'), /found 0/);
});
