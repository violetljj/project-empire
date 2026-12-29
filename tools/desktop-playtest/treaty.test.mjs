import test from 'node:test';
import assert from 'node:assert/strict';
import { seatTitle } from '../../crates/empire-hud/src/webview/web/court.js';
import { allianceChange, allianceReading, decisionText, draftPeace, exchange, fealtyDecision, peaceRisk, treatyRows, treatyTime } from '../../crates/empire-hud/src/webview/web/treaty.js';

test('alliance reports require a real public transition, never a load, defeat or vassalage', () => {
  const enemy = { relation: 'war' };
  const invite = { ...enemy, theirAlly: true };
  const pact = { ...invite, ourAlly: true, relation: 'ally' };
  assert.equal(allianceChange(null, invite), '');
  assert.equal(allianceChange(invite, invite), '');
  assert.equal(allianceChange(enemy, { ...pact, overlordId: 0 }), '');
  assert.equal(allianceChange(pact, { ...enemy, defeated: true }), '');
  assert.match(allianceChange(enemy, invite), /愿意结盟/);
  assert.match(allianceChange(invite, enemy), /撤回示好/);
  assert.match(allianceChange(invite, pact), /已与我方结盟/);
  assert.match(allianceChange(pact, { ...invite, relation: 'peace' }), /同盟已解除/);
});

test('an overture never claims to protect us or end a war; two consents unlock breakup', () => {
  const war = { relation: 'war', playerId: 5 };
  const ours = allianceReading({ ...war, ourAlly: true });
  const theirs = allianceReading({ ...war, theirAlly: true });
  assert.equal(allianceReading(war).label, '提议结盟');
  assert.match(allianceReading(war).hint, /仍能进攻/);
  assert.equal(ours.verb, 'neutral');
  assert.match(ours.notice, /仍能进攻.+宣战/);
  assert.equal(ours.commit, '确认撤回');
  assert.equal(theirs.verb, 'ally');
  assert.equal(theirs.label, '接受结盟');
  const pact = allianceReading({ relation: 'ally', ourAlly: true, theirAlly: true });
  assert.equal(pact.verb, 'neutral');
  assert.equal(pact.commit, '确认解盟');
  assert.match(pact.hint, /另行宣战/);
});

const west = { id: 'w', name: '西岸', ownerPlayerId: 0, controllerPlayerId: 1, capture: {} };
const east = { id: 'e', name: '东岸', ownerPlayerId: 1, controllerPlayerId: 0, capture: {} };
const home = { id: 'h', name: '旧城', ownerPlayerId: 0, controllerPlayerId: 0, capture: {} };
const state = { playerId: 0, regions: [west, east, home],
  diplomacy: { tps: 25, truceTicks: 9000, offerTicks: 400, tributeGold: 12, tributeTicks: 375 } };

test('warnings only apply to the current counterpart and direction of a decisive bond', () => {
  const request = { kind: 'vassalage', from: 1, theyYield: false };
  const offer = { ...request, theyYield: true };
  const d = { uniteIfAccepted: [2], concedeIfAccepted: [1] };
  assert.match(fealtyDecision(d, request), /结束本局.+宗主/);
  assert.equal(fealtyDecision(d, offer), '');
  assert.equal(fealtyDecision({ ...d, concedeIfAccepted: [] }, request), '');
  assert.match(fealtyDecision(d, { ...offer, from: 2 }), /即可统一/);
  assert.equal(fealtyDecision(d, { ...request, kind: 'peace' }), '');
  assert.equal(fealtyDecision(undefined, request), '');
});

test('each bank changes title in its own direction regardless of who pays the tribute', () => {
  for (const playerId of [0, 1]) for (const theyYield of [true, false]) {
    const o = { kind: 'peace', from: 1 - playerId, theyYield, cede: ['w', 'e'],
      tribute: [{ regionId: 'h', gold: 12, ticks: 375 }] };
    const lands = exchange({ ...state, playerId }, o);
    assert.deepEqual(lands.gain, [playerId ? '西岸' : '东岸']);
    assert.deepEqual(lands.loss, [playerId ? '东岸' : '西岸']);
    assert.deepEqual(lands.unknown, []);
    const html = treatyRows(o, lands, String);
    const [obtain, give] = html.split('data-stake="loss"');
    assert.ok(obtain.includes('我方获得') && obtain.includes(lands.gain[0]));
    assert.ok(give.includes('我方让出') && give.includes(lands.loss[0]));
    assert.ok(html.includes(theyYield ? '对方纳贡' : '我方纳贡'));
    assert.ok(html.includes('旧城 每 15 秒 12 金'));
  }
});

test('a remembered, no longer occupied or third-party holding never masquerades as a known gain', () => {
  const o = { kind: 'peace', from: 1, cede: ['w', 'e', 'z'] };
  for (const change of [{ capture: null }, { controllerPlayerId: 1 }, { ownerPlayerId: 2 }]) {
    const lands = exchange({ ...state, regions: [west, { ...east, ...change }] }, o);
    assert.deepEqual(lands.loss, ['西岸']);
    assert.deepEqual(lands.gain, []);
    assert.deepEqual(lands.unknown, ['东岸', '未确认地区']);
    const letter = treatyRows(o, lands, String);
    assert.ok(letter.includes('归属待核') && !letter.includes('我方获得'));
  }
  assert.deepEqual(exchange(state, { ...o, kind: 'surrender', cede: ['h'] }).loss, ['旧城']);
  assert.deepEqual(exchange(state, { ...o, kind: 'vassalage', cede: ['e'] }).unknown, ['东岸']);
});

test('the peace draft includes both cessions, tribute and all public enemy clocks at non-default timings', () => {
  const o = draftPeace(state, 1);
  const lands = exchange(state, o);
  assert.deepEqual(o.cede, ['w', 'e']);
  assert.deepEqual(o.tribute, [{ regionId: 'h', ticks: 375, gold: 12 }]);
  assert.equal(treatyTime(state).duration, '6 分钟');
  assert.equal(treatyTime(state).offer, 400);
  const race = { playerId: 1, relation: 'enemy', economy: 1500, diplomacy: 9001 };
  const warning = r => peaceRisk({ ...state, hegemony: { clocks: [r] } }, 1, lands);
  assert.match(warning(race), /经济 1:00（停战内）.*控地 6:01.*互割/);
  const both = warning({ ...race, diplomacy: 9000 });
  assert.match(both, /停战期内称霸：经济 1:00 · 控地 6:00/);
  assert.doesNotMatch(both, /（停战内）/);
  assert.doesNotMatch(warning({ ...race, relation: 'ally' }), /称霸/);
  assert.match(warning({ ...race, economy: undefined }), /控地/);
  assert.doesNotMatch(warning({ ...race, diplomacy: undefined }), /控地/);
  const old = { ...state, regions: [west, { ...east, capture: undefined }] };
  assert.deepEqual(draftPeace(old, 1).cede, ['w']);
});

test('never report success for an unconfirmed, expired, declined or invalid letter', () => {
  const d = { rivals: [{ playerId: 1, civ: '曦阳' }] };
  for (const [decision, expected] of [['accepted', '已接受'], ['rejected', '已拒绝'], ['expired', '已过期'],
    ['changed', '条件已变，未成交'], [undefined, '未确认']]) {
    const text = decisionText(d, { decision, rival: 1, incoming: false, kind: 'peace' });
    assert.equal(text, `致曦阳 · 和约${expected}`);
  }
});

test('clock, envoy and receipt distinguish identical crests even with only one running clock', () => {
  const home = { playerId: 0, civ: '圣盾王国' };
  const away = { ...home, playerId: 1 };
  const third = { ...home, playerId: 2 };
  const roster = { seats: [away, home], rivals: [away] };
  const receipt = { rival: 1, decision: 'accepted', kind: 'peace', incoming: true };
  assert.equal(seatTitle(roster, 0, '', '我方'), '我方');
  assert.equal(seatTitle(roster, 1, '', '敌方'), '敌方');
  assert.equal(decisionText(roster, receipt), '对方来信 · 和约已接受');
  roster.seats.push(third);
  roster.rivals.push(third);
  assert.equal(seatTitle(roster, 2, '', '盟友'), '盟友 3 席');
  assert.equal(decisionText(roster, receipt), '第 2 席来信 · 和约已接受');
  away.civ = '苍穹汗国';
  assert.equal(seatTitle(roster, 1, '', '敌方'), away.civ);
  assert.equal(decisionText(roster, receipt), '苍穹汗国来信 · 和约已接受');
  assert.equal(seatTitle(null, 0, '本国'), '本国');
});

test('compare only named, visible occupations; a tribute-only draft has no empty territory rows', () => {
  const o = { kind: 'peace', from: 1, cede: ['w', 'e'] };
  const read = (w, e, changed = {}) => {
    const regions = [{ ...west, occupiedValuePermille: w }, { ...east, occupiedValuePermille: e, ...changed }];
    return peaceRisk(state, 1, exchange({ ...state, regions }, o));
  };
  assert.equal(read(500, 500), '互割后，双方旗权各增 0.5 区');
  assert.match(read(375, 750), /我方 \+0\.25 区.+对方 \+0\.625 区/);
  assert.match(read(1000, 1000), /旗权不变/);
  assert.doesNotMatch(read(500, undefined), /\d/);
  assert.equal(read(500, 500, { capture: null }), '');
  const tribute = { ...o, cede: [], oneOffGold: 30 };
  const html = treatyRows(tribute, exchange(state, tribute), String, true);
  assert.doesNotMatch(html, /我方获得|我方让出|未见/);
  assert.match(html, /我方纳贡.+一次付清 30 金/);
  const empty = { ...o, cede: [] };
  const none = exchange(state, empty);
  assert.match(treatyRows(empty, none, String, true), /暂未见/);
  assert.equal(treatyRows(empty, none, String), '');
});

test('a counter-capture in flight changes neither the cession nor the numerical gain', () => {
  const letter = { kind: 'peace', from: 1, theyYield: false, cede: ['w'] };
  const visible = { ...state, regions: [{ ...west, occupiedValuePermille: 500 }, east, home] };
  const lands = exchange(visible, letter);
  assert.deepEqual(lands.held, ['东岸']);
  assert.deepEqual(lands.gain, []);
  assert.deepEqual(lands.loss, ['西岸']);
  assert.equal(peaceRisk(visible, 1, lands), '对方旗权增加 0.5 区');
  const letterRows = treatyRows(letter, lands, String);
  assert.match(letterRows, /未列入和约.+东岸.+我方让出.+西岸/);
  assert.doesNotMatch(letterRows, /我方获得|swap/);
  for (const changed of [{ capture: null }, { ownerPlayerId: 2 }, { controllerPlayerId: 1 }]) {
    const next = exchange({ ...state, regions: [west, { ...east, ...changed }] }, letter);
    assert.doesNotMatch(treatyRows(letter, next, String), /未列入和约|东岸/);
  }
  const revised = { ...letter, cede: ['w', 'e'] };
  assert.equal(exchange(state, revised).held, undefined);
});
