import test from 'node:test';
import assert from 'node:assert/strict';
import { quarterFocus, quarterRows, siteStatus } from '../../crates/empire-hud/src/webview/web/city-quarters.js';
import { siteImpact } from '../../crates/empire-hud/src/webview/web/city-streets.js';

const at = [10000, 12000];
const farm = { id: 5, at, kind: 'craft', ready: 17, active: false, reason: 'forming', homes: [1, 2] };
const market = { id: 6, at: [28000, 16000], kind: 'trade', ready: 30, active: true,
  reason: 'active', since: 1230, homes: [3, 4] };
const barracks = { id: 8, at: [15000, 17000], kind: 'muster', ready: 29, active: false, reason: 'idle', homes: [] };
const scars = [{ at, tick: 700, remaining: 0, losses: 1, recovered: 2100 },
  { at: [34000, 20000], tick: 5300, remaining: 15, losses: 2, recovered: null }];
const history = [{ at, tick: 700, kind: 'ruin' }, { at, tick: 2100, kind: 'renew' }];
const board = {
  tps: 10, center: [9, 12000, 15000], markets: [[6, ...market.at]], marketRadius: 9000,
  defenses: [], protectionRadius: 11000, tags: { home: 'house', market: 'market', defenses: ['tower'] },
  homes: [[1, 8000, 10000], [2, 9000, 11000], [3, 24000, 16000], [4, 28000, 21000], [10, 40000, 40000]],
  jobs: [{ id: 5, name: '农田' }], quarters: { sites: [farm, market, barracks], history, scars },
};
const state = { playerId: 1, selection: [], settlement: board };
const pick = (entityId, ownerId = 1) => ({ ...state, selection: [{ entityId, ownerId }] });

test('only a selected local home follows a link assigned in the snapshot', () => {
  const from = pick(3);
  const focus = quarterFocus(from);
  assert.equal(focus.site, market);
  assert.match(focus.headline, /本宅支持商街/);
  assert.match(focus.tip, /02:03 成坊/);
  const rows = quarterRows(from, 'sites', focus);
  assert.deepEqual(rows.slice(0, 3).map(r => r.at), [market.at, [24000, 16000], [28000, 21000]]);
  assert.match(rows[1].note, /本宅/);
  assert.equal(rows[0].note, '跨区回款 +25%');
  assert.equal(quarterFocus(pick(3, 2)), undefined);
  assert.equal(quarterFocus({ ...from, settlement: {} }), undefined);
  assert.equal(quarterFocus({ ...from, selection: [...from.selection, ...pick(1).selection] }), undefined);
  assert.equal(quarterFocus(pick(10)).site, undefined);
  assert.equal(quarterFocus(pick(5)).site, farm);
});

test('a recently idle site is not active, even at full progress; a dual-use dormitory shows its own queue', () => {
  assert.equal(siteStatus({ ...barracks, ready: 30 }), '未训兵');
  assert.equal(siteStatus({ ...market, active: false, reason: 'war' }), '战损停用');
  assert.match(siteStatus(farm), /13 秒/);
  const dorm = { ...barracks, id: 1 };
  const settlement = { ...board, quarters: { ...board.quarters, sites: [farm, dorm] } };
  assert.equal(quarterFocus({ ...pick(1), settlement }).site, dorm);
  assert.match(siteStatus({ ...farm, reason: 'homes', homes: [1] }), /差 1 户/);
});

test('war work uses points rather than wall time; old places survive demolition and a later return', () => {
  const aftermath = quarterRows(state, 'scars');
  assert.equal(aftermath[0].note, '还差 15 点');
  assert.match(aftermath[1].note, /03:30 复兴/);
  const rebuilt = { ...state, settlement: { ...board, quarters: { sites: [], history, scars: [] } } };
  const events = quarterRows(rebuilt, 'history');
  assert.deepEqual(events.map(r => r.kind), ['renew', 'ruin']);
  assert.deepEqual(events.map(r => r.at), [at, at]);
  assert.equal(history[0].kind, 'ruin');
});

test('home placement hints distinguish proximity from a promise of new support', () => {
  const house = point => ({ tags: ['house'], point });
  assert.match(siteImpact(state, house([15, 10])), /近 1 处未满产业/);
  assert.doesNotMatch(siteImpact(state, house([15, 9.9])), /产业/);
  assert.match(siteImpact(state, house([42, 20])), /近战损旧址/);
  assert.doesNotMatch(siteImpact(state, house([42.1, 20])), /旧址/);
  assert.doesNotMatch(siteImpact(state, house([10, 12])), /旧址/);
  assert.equal(siteImpact(state, { ...house([33, 22]), issue: 'occupied' }), '');
});

test('a training post uses centre distance, not its footprint or its nearest corner', () => {
  const post = x => ({ tags: ['building', 'military'], size: [4, 3], point: [x, 10] });
  assert.match(siteImpact(state, post(15)), /7 格内 2 座住宅/);
  assert.match(siteImpact(state, post(15.5)), /7 格内 1 座住宅/);
  assert.match(siteImpact(state, post(16)), /7 格内 0 座住宅/);
});
