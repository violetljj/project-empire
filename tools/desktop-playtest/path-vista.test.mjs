import test from 'node:test';
import assert from 'node:assert/strict';
import { matchup } from '../../crates/empire-hud/src/webview/web/forecast.js';
import { caravanTrace, plotCaravan, plotTrack } from '../../crates/empire-hud/src/webview/web/path-vista.js';

test('the forecast pairs known silhouettes, leaves unranked encounters to the fallback', () => {
  const pair = { ourArchetype: 'spear', theirArchetype: 'heavy_cavalry', verdict: 'advantage' };
  const art = matchup(pair);
  assert.match(art, /我方.*枪兵.*优势.*敌方.*重骑/s);
  assert.equal(art.match(/<svg/g).length, 3);
  assert.match(matchup({ ourArchetype: 'archer', theirArchetype: 'light_cavalry', verdict: 'even' }),
    /我方.*弓兵.*均势.*敌方.*轻骑/s);
  assert.equal(matchup({ ...pair, theirArchetype: 'unknown' }), undefined);
  assert.equal(matchup({ ...pair, verdict: 'unknown' }), undefined);
});

const frame = (tick, x, loaded = false, lastTrip) => ({
  tick, playerId: 1, selection: [{ ownerId: 1, entityId: 42 }], harvest: { lastTrip },
  settlement: {
    tps: 10, markets: [[20, 1000, 3000]], carts: [[42, x * 1000, 3000]], caravan: { id: 42, loaded },
  },
});
const paid = { tick: 42, cart: 42, home: 20, resource: 'wood', amount: 32, bonusFood: 2 };

test('only consecutive sightings of the selected friendly cart leave a bounded trail', () => {
  let trace;
  for (let i = 0; i < 60; ++i) trace = caravanTrace(trace, frame(i, i * 2));
  assert.equal(trace.trail.length, 24);
  assert.equal(trace.trail.at(-1).x, 118);
  assert.equal(caravanTrace(trace, frame(61, 118)).trail, trace.trail);
  assert.equal(caravanTrace(trace, frame(58, 116)).trail.length, 1);
  assert.equal(caravanTrace(trace, frame(80, 114)).trail.length, 1);
  for (const delta of [
    { observing: true }, { matchEnded: true }, { review: true }, { playerId: 2 },
    { selection: [] }, { selection: [{ ownerId: 1, entityId: 6 }] }, { settlement: {} },
  ]) assert.equal(caravanTrace(trace, { ...frame(60, 120), ...delta }), undefined);
});

test('cargo, old receipts, other carts and unknown markets never show a new payment', () => {
  const start = caravanTrace(undefined, frame(40, 4, true));
  assert.equal(caravanTrace(start, frame(43, 2)).receipt, undefined);
  assert.equal(caravanTrace(undefined, frame(43, 2, false, paid)).receipt, undefined);
  const selected = caravanTrace(undefined, frame(42, 2, false, paid));
  assert.equal(caravanTrace(selected, frame(43, 2, false, paid)).receipt, undefined);
  const arriving = caravanTrace(undefined, frame(42, 2, true));
  assert.ok(caravanTrace(arriving, frame(43, 2, false, paid)).receipt);
  for (const changed of [{ cart: 21 }, { home: 4 }, { tick: 39 }, { tick: 44 }]) {
    assert.equal(caravanTrace(start, frame(43, 2, false, { ...paid, ...changed })).receipt, undefined);
  }
  let trace = caravanTrace(start, frame(43, 2, false, paid));
  assert.equal(trace.facing, -1);
  assert.deepEqual(trace.receipt, { x: 1, y: 3, tick: 42, home: 20, label: '+32木、2粮' });
  const lost = frame(44, 3);
  lost.settlement.markets = [];
  assert.equal(caravanTrace(trace, lost).receipt, undefined);
  for (let tick = 44; tick < 82; ++tick) trace = caravanTrace(trace, frame(tick, 3, false, paid));
  assert.ok(trace.receipt);
  assert.equal(caravanTrace(trace, frame(82, 3, false, paid)).receipt, undefined);
});

test('chart stamps observed cells only; never interpolate or label a hidden market', () => {
  const start = caravanTrace(undefined, frame(40, 8, true));
  const trace = caravanTrace(start, frame(43, 2, false, paid));
  const translations = [];
  const ctx = new Proxy({ measureText: () => ({ width: 26 }), translate: (x, y) => { if (y > 0) translations.push([x, y]); } },
    { get: (obj, key) => obj[key] ?? (() => {}) });
  const chart = fog => {
    for (const draw of [plotTrack, plotCaravan]) draw(ctx, () => '', trace, 2, { w: 10, h: 4 }, '0'.repeat(30) + fog);
  };
  chart('0000000000');
  assert.deepEqual(translations, []);
  chart('0020000000');
  assert.deepEqual(translations.splice(0), [[4, 6]]);
  chart('0220000010');
  assert.deepEqual(translations, [[16, 6], [4, 6], [2, 6]]);
});
