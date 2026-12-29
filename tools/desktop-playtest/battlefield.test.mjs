import test from 'node:test';
import assert from 'node:assert/strict';
import { hegemonyClocks } from '../../crates/empire-hud/src/webview/web/hegemony.js';
import { battleStanding, counterFlag, raceCounter } from '../../crates/empire-hud/src/webview/web/race-reading.js';
import { peaceReading } from '../../crates/empire-hud/src/webview/web/treaty.js';
import { outcomeText } from '../../crates/empire-hud/src/webview/web/chronicle.js';
import { spoils, standards } from '../../crates/empire-hud/src/webview/web/victory-marks.js';

const rule = { unit: 1, flag: 10, building: 5, target: 40, regionPermille: 250, holdTicks: 3000 };
const battle = { troops: 25, buildings: 1, flags: 1, points: 40, leading: true };

test('the illustrated ledger keeps partial control, distinct thresholds and local score captions', () => {
  const flags = standards({ held: 4500, total: 13, needRegions: 5564, t: { regionPermille: 428 } }, '还差 1.064 区');
  assert.equal((flags.match(/--share:100%/g) ?? []).length, 4);
  assert.equal((flags.match(/--share:50%/g) ?? []).length, 1);
  assert.match(flags, /--quota:42.8%/);
  assert.match(flags, /旗权 4.5\/13 区 · 42.8% · 还差 1.064 区/);
  assert.equal(standards({ total: 0 }, ''), '');
  const medals = spoils(rule, battle, 4500, 13);
  assert.match(medals, /aria-label="破营 1 × 5 = 5 战功"/);
  assert.match(medals, /战功 40\/40 · 旗权 4.5\/3.25/);
  assert.match(medals, /--fill:1"/);
  assert.match(spoils(rule, undefined, 1000, 13), /--fill:0"/);
});

test('a full score still needs a breakthrough, enough flag weight and an actual lead', () => {
  const next = (patch, held = 3500) => battleStanding(rule, { ...battle, ...patch }, held, 13).next;
  assert.equal(next({ troops: 0 }), '击溃敌方军队');
  assert.equal(next({ buildings: 0, flags: 0 }), '夺敌旗或攻毁军事建筑');
  assert.equal(next({ points: 39 }), '还差 1 战功');
  assert.equal(next({}, 3000), '再夺 0.25 区旗权');
  assert.equal(next({ leading: false }), '超过最强对手');
  assert.equal(next({}), '守住领先');
  assert.match(battleStanding(rule, battle, 3500, 13).record, /歼敌 25 × 1.*破营 1 × 5.*夺旗 1 × 10/);
});

test('a simultaneous battlefield finish is the leading threat, not a caravan sighting', () => {
  const state = { playerId: 0, hegemony: { targets: { battle: rule, routes: 1 }, clocks: [
    { playerId: 1, economy: 100, relation: 'enemy' },
    { playerId: 2, diplomacy: 300, economy: 150, battle: 100, relation: 'enemy' },
  ] } };
  const rows = hegemonyClocks(state);
  assert.deepEqual(rows.map(c => c.route), ['battle', 'economy', 'economy', 'diplomacy']);
  assert.equal(raceCounter(state, rows[0]).verb, '侦察旗位');
  const flag = { name: '渡口', ownerPlayerId: 0, controllerPlayerId: 2 };
  state.regions = [flag];
  assert.equal(counterFlag(state, rows[0]), flag);
  assert.equal(raceCounter(state, rows[0]).verb, '复探');
  flag.capture = {};
  assert.equal(raceCounter(state, rows[0]).verb, '收复');
  const offer = peaceReading(state, 2, { gain: [], loss: [], unknown: 0, adjustment: 0 });
  assert.match(offer.races[0], /战场征服 0:05/);
});

test('the winner receives their own breakdown, not a teammate’s or the opponent’s', () => {
  const state = { playerId: 0, outcome: { result: 'victory', reason: 'battlefield_conquest' },
    raceReading: { battle }, hegemony: { clocks: [{ playerId: 0, battle: 0 }] } };
  assert.match(outcomeText(state), /歼敌 25，破营 1，夺旗 1.*40 战功/);
  state.playerId = 1;
  assert.doesNotMatch(outcomeText(state), /40 战功/);
  state.outcome.result = 'defeat';
  assert.match(outcomeText(state), /战场征服 · 对手/);
  assert.deepEqual(hegemonyClocks(state), []);
});
