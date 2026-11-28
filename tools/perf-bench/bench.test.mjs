import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import { instrument } from './instrument.mjs';
import { coldWorkFailure, distribution, markdown, summarize } from './report.mjs';
import { checkHashes, schedule } from './scenario.mjs';
import { createFrameTelemetry } from './telemetry.mjs';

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
    n: 5, mean: (4 + 20 + 30 + 33.3 + 34) / 5, p50: 30, p95: 34, p99: 34, over20: 3 / 5, over33_3: 1 / 5,
  });
});

test('intercepts the complete rAF closure and preserves renderFrame receiver', () => {
  const entries = [
    'const a=t=>{w.renderFrame(t,3);requestAnimationFrame(a)};',
    'const render=t=>w.renderFrame(t,3);const a=t=>{try{render(t)}finally{requestAnimationFrame(a)}};',
  ];
  for (const entry of entries) {
    const vmContext = { done: [] };
    vmContext.requestAnimationFrame = fn => { vmContext.next = fn; };
    vmContext.__empirePerf = {
      observeWorld: world => vmContext.done.push(world.tag),
      wrapFrame: callback => time => { vmContext.done.push('start'); callback(time); vmContext.done.push('end'); },
    };
    vm.runInNewContext(instrument(
      `const w={tag:7,renderFrame(e,t){done.push(this.tag+e+t)}};${entry}requestAnimationFrame(a);`, 'main',
    ), vmContext);
    vmContext.next(10);
    assert.deepEqual(vmContext.done, ['start', 7, 20, 'end']);
  }
});

test('captures timing deltas with or without HUD totals and tolerates a renderer without timings', () => {
  const probe = createFrameTelemetry();
  const world = {
    renderFrame(dt, timings) {
      timings.entityMs += dt;
      timings.matrixMs += 3;
      timings.batchMs += 2;
      timings.webGlMs += 5;
      return this;
    },
  };
  const supplied = { entityMs: 10, matrixMs: 20, batchMs: 30, webGlMs: 40 };
  for (const timings of [supplied, undefined, undefined]) {
    const row = {};
    assert.equal(probe.renderFrame(world.renderFrame, world, 7, timings, row, []), world);
    assert.deepEqual(row, {
      entityMs: 7, matrixMs: 3, batchMs: 2, webGlMs: 5,
      updateMatrixWorldMs: 3, matrixSource: 'WorldFrameTimings.matrixMs',
    });
  }
  assert.deepEqual(supplied, { entityMs: 17, matrixMs: 23, batchMs: 32, webGlMs: 45 });
  const oldRow = { updateMatrixWorldMs: 4, matrixSource: 'scene.updateMatrixWorld' };
  probe.renderFrame(() => {}, world, 0, undefined, oldRow, []);
  assert.equal(oldRow.matrixMs, 4);
  assert.equal(oldRow.batchMs, undefined);
});

test('reports shader deltas by default and rejects new models in either policy', () => {
  const cold = { compiledDelta: 2, linkedDelta: 1, programDelta: -1, modelsDelta: 0 };
  assert.equal(coldWorkFailure(cold, false), null);
  assert.match(coldWorkFailure(cold, true), /Strict shader check failed/);
  assert.equal(coldWorkFailure({ ...cold, compiledDelta: 0, linkedDelta: 0 }, true), null);
  for (const strict of [false, true]) {
    assert.match(coldWorkFailure({ ...cold, modelsDelta: 1 }, strict), /New model work/);
  }
});

test('ranks distinct beauty offenders by draws and triangles and reports snapshot applies', () => {
  const probe = createFrameTelemetry();
  const brush = { name: 'Brush' }, leaves = { type: 'Leaves' };
  probe.beautyDraw(0, 'vegetation', brush, leaves, 2, 10, 20);
  probe.beautyDraw(0, 'vegetation', { name: 'Brush' }, leaves, 1, 5, 20);
  probe.beautyDraw(1, 'vegetation', brush, leaves, 1, 5, 20);
  probe.beautyDraw(1, 'other', {}, { name: 'Brick', type: 'Stone' }, 1, 800, 1);
  for (let i = 0; i < 21; i++) probe.beautyDraw(1, 'other', { name: `Object ${i}` }, undefined, 1, 1, 1);
  const coldWork = { compiledDelta: 2, linkedDelta: 1, programDelta: 1, modelsDelta: 0 };
  const summary = summarize({ frames: [], ticks: [], coldWork, gpuQueries: { disjoint: 0, missing: 0 },
    snapshotApplies: [{ tick: 13001, snapshotApplyMs: 1 }, { tick: 13002, snapshotApplyMs: 2 }],
    beautyOffenders: probe.beautyOffenders(),
  });
  assert.deepEqual(summary.topBeautyDraws[0], {
    key: 'vegetation | Brush | Leaves', draws: 4, triangles: 20, instances: 80, frames: 2,
  });
  assert.equal(summary.topBeautyDraws.length, 20);
  assert.equal(summary.topBeautyTriangles[0].key, 'other | (unnamed) | Brick');
  assert.equal(summary.topBeautyTriangles.length, 20);
  assert.equal(summary.metrics.snapshotApplyMs.p99, 2);
  const report = markdown([{ id: 'A-01', label: 'A', accepted: true, checkpoint: { stateHash: 1 }, summary }],
    { seconds: 10, speed: 4 });
  assert.match(report, /10s per run at 4×/);
  assert.ok(report.includes('| A-01 | Accepted | +2 | +1 | +1 | 0 |'));
  assert.ok(report.includes('vegetation \\| Brush \\| Leaves'));
  assert.match(report, /Top 20 beauty offenders by Triangles/);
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
