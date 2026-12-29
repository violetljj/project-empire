import test from 'node:test';
import assert from 'node:assert/strict';
import { orderKey, reading, stanceSize, stances } from '../../crates/empire-hud/src/webview/web/field-reading.js';
import { intentions, battleBeat } from '../../crates/empire-hud/src/webview/web/field-input.js';
import { reasonText, unableToCompare, unrankedPair } from '../../crates/empire-hud/src/webview/web/forecast.js';
import { capturePercent, visibleFronts } from '../../crates/empire-hud/src/webview/web/fronts.js';

// Only the canvas glyph constants use Path2D at module evaluation. The
// projection here has no DOM and must not depend on measuring a glyph.
const paths = globalThis.Path2D;
globalThis.Path2D ??= class {};
const { ownerShape, scoutBearing, places } = await import('../../crates/empire-hud/src/webview/web/map-routes.js')
  .finally(() => { if (!paths) delete globalThis.Path2D; });

test.afterEach(() => { reading.field = {}; reading.shortcuts = {}; });

test('an unranked engagement names the visible units without assigning a verdict', () => {
  const contact = { company: 7, foe: -1, ourName: '长枪兵', enemyName: '冲车' };
  assert.deepEqual(unrankedPair(contact), { meeting: '长枪兵 对 冲车', why: '独立单位' });
  assert.deepEqual(unrankedPair({ ...contact, mixed: true, ourName: null }),
    { meeting: '混编 对 冲车', why: '请选一队' });
  assert.equal(unrankedPair({ ...contact, foe: 4, company: null }).why, '独立单位');
  assert.equal(unrankedPair({ ...contact, foe: 4 }).why, '资料不足');
  assert.equal(unrankedPair({ ...contact, foe: null }), undefined);
  assert.equal(unrankedPair({ ...contact, enemyName: '' }), undefined);
});

test('scouting chooses a visible bank without reading terrain under the fog', () => {
  const fog = '222222000';
  const terrain = new Proxy([...'000002777'], {
    get: (tiles, i) => {
      assert.equal(fog[i], '2', 'unrevealed tile ' + i);
      return tiles[i];
    },
  });
  const map = { w: 9, h: 1, terrain };
  const next = scoutBearing(map, fog, [0, 0]);
  assert.deepEqual([next.x, next.y, next.dx, next.dy], [5.5, .5, 1, 0]);
  assert.equal(next.name, '道路探口');
  assert.equal(scoutBearing(map, '222221000', [0, 0]), undefined);
  assert.equal(scoutBearing({ ...map, terrain: '007002000' }, fog, [0, 0]), undefined);
  assert.equal(scoutBearing(map, '222222222', [0, 0]), undefined);
  assert.equal(scoutBearing(map, fog, [7, 0]), undefined);
});

test('known flags and bridges never expose stale controllers, foreign guards or hidden names', () => {
  const map = { w: 8, h: 2 };
  const fog = '22210200' + '22222222';
  const region = (x, name, ownerPlayerId, controllerPlayerId) => ({
    name, ownerPlayerId, controllerPlayerId, captureTile: { x, y: 0 },
    capture: { tradeGuarded: false },
  });
  reading.field.bridges = [{x: 1, y: 1}, {x: 6, y: 1}, {x: 7, y: 0}];
  const areas = [
    region(0, '城南', 0, 2), region(1, '西岭', 1, 0), region(3, '旧城', 3, 3),
    region(4, '密林', 2, 2), region(8, '越界', 2, 2),
    { ...region(5, '商河', 0, 0), values: [{kind: 'rich_mine', tile: { x: 7, y: 0 }}] },
  ];
  const rows = places(map, fog, areas, 0);
  const named = name => rows.find(row => row.name === name);
  assert.match(named('城南').hint, /我方属地 · 第 3 席实控/);
  assert.doesNotMatch(named('城南').hint, /缺守/);
  assert.match(named('西岭').hint, /缺守.*我方实控/);
  assert.equal(named('旧城').hint, '旧报 · 旗况待核');
  assert.doesNotMatch(rows.map(r => r.name).join('/'), /密林|越界|富矿/);
  assert.deepEqual(rows.filter(r => r.name.includes('石桥')).map(r => r.name), ['石桥 · 左', '石桥 · 右']);
});

test('a rich mine needs its own live tile, not just a visible flag, for current advice', () => {
  const map = { w: 2, h: 1 };
  const region = {
    name: '东岸', captureTile: { x: 0, y: 0 }, controllerPlayerId: 0,
    capture: { tradeGuarded: true },
    values: [{ kind: 'rich_mine', tile: { x: 1, y: 0 } }],
  };
  const mine = fog => places(map, fog, [region], 0).find(row => row.name.includes('富矿'));
  assert.equal(mine('20'), undefined);
  assert.equal(mine('21').hint, '旧报 · 先复探');
  assert.match(mine('22').hint, /采矿营地.*共边.*市场/);
  assert.equal(mine('21').hint, '旧报 · 先复探');
});

test('a pending claim is not control; the first and last in-flight fractions stay visible', () => {
  const region = { name: '林间小道', captureTile: { x: 0, y: 0 }, values: [],
    capture: { playerId: 0, progressPermille: 8 } };
  const hint = (r, fog = '2') => places({ w: 1, h: 1 }, fog, [r], 0)[0]?.hint;
  const status = () => visibleFronts({ playerId: 0, regions: [region] })[0]?.status;
  assert.deepEqual([0, 8, 576, 999, 1000].map(capturePercent), [0, 1, 58, 99, 100]);
  assert.equal(hint(region), '无主 · 我方进驻 1%');
  assert.equal(status(), '1%');
  region.ownerPlayerId = 0; region.controllerPlayerId = 1;
  region.capture.progressPermille = 999;
  assert.equal(hint(region), '我方属地 · 第 2 席实控\n我方收回 99%');
  assert.equal(status(), '99%');
  region.capture.contested = true;
  assert.match(hint(region), /^争夺中 · 我方属地/);
  assert.doesNotMatch(hint(region), /99%/);
  const memory = { ...region, get capture() { throw Error('fogged capture read'); } };
  assert.equal(hint(memory, '1'), '旧报 · 旗况待核');
  assert.equal(hint(memory, '0'), undefined);
});

test('six seats keep distinct non-colour marks, including after seat wrap', () => {
  function mark(id) {
    const shape = [];
    const ctx = new Proxy({}, { get: (_, verb) => (...params) => shape.push([verb, ...params]) });
    ownerShape(ctx, id, 4);
    return JSON.stringify(shape);
  }
  assert.equal(new Set([0, 1, 2, 3, 4, 5].map(mark)).size, 6);
  assert.equal(mark(7), mark(1));
});

test('mixed stance, queued endpoints and order hints follow the actual keyboard table', () => {
  reading.shortcuts = { stop: 'KeyL', patrol: 'Semicolon' };
  assert.equal(orderKey({id: 'order/stop'}), 'L');
  assert.equal(orderKey({id: 'target/patrol'}), ';');
  assert.equal(orderKey({id: 'formation/line', hotkey: 'X'}), 'X');
  assert.deepEqual(stances([2,0,1,4]), ['坚守 2', '防御 1', '停火 4']);
  // The host sends hold first; the fan starts with pursue. A tired hint
  // must not stay on top of a mixed switch or displace a guard warning.
  const counts = [1,2,3,4];
  assert.deepEqual(['aggressive','defensive','stand_ground','no_attack']
    .map(id => stanceSize('stance/' + id, counts)), [2,3,1,4]);
  assert.equal(stanceSize('stance/defensive', [0,3]), 0);
  assert.deepEqual(intentions({counts}, null, true), ['', '坚守 1 · 追击 2 · 防御 3 · 停火 4']);
  assert.equal(intentions({counts}, null, false), undefined);
  assert.equal(intentions({counts,guard:'西口'}, null, false)[2], true);
  const queue = { units: 7, longest: 3, mixed: true };
  assert.deepEqual(intentions({queue}, null, true), ['7 个单位 · 最长待行 3 步','终点不同 · L 停止']);
  assert.equal(intentions({queue}, null, false), undefined);
  assert.match(intentions({guard:'西口',queue}, null, true)[1], /可能断商/);
  assert.equal(intentions({guard:'西市',guardAlso:['中立商埠']}, null, true)[0], '西市、中立商埠 · 守商');
  assert.equal(intentions({guard:'西市',guardAlso:['中立商埠','东岸']}, null, true)[0], '西市等3处 · 守商');
  assert.equal(intentions({guardAlso:['旧地点']}, null, true), undefined);
  assert.deepEqual(intentions({wildGuard:true}), ['野兽守旗','先驱离或击倒，回旗会清空夺旗进度',true]);
  assert.equal(intentions({wildGuard:false}), undefined);
  assert.equal(intentions({wildGuard:true,target:'deploy_end'})[0], '两点布阵');
  assert.match(intentions({target:'deploy_end'})[1], /点终点/);
  assert.deepEqual(intentions({crossesBarrier:true}), ['阵线横跨可见障碍','可缩短阵线或分队布阵',true]);
  assert.match(intentions({target:'deploy_end',crossesBarrier:true})[1], /调整终点 · Esc 取消/);
  assert.deepEqual(intentions({blockedSlots:[6,12]}), ['6/12 个阵位受阻','阵形可能收窄 · 可分队布阵',true]);
  assert.equal(intentions({blockedSlots:[1,4],crossesBarrier:true,target:'deploy_end'})[1], '调整终点 · Esc 取消');
});

test('the placement strip prioritises real exits and prices cargo, not treasury credit', () => {
  const camp = {building:'mining_camp',ore:{kind:'gold',base:8}};
  assert.deepEqual(intentions({}, camp), ['基础 · 每批 8 金', '营地与富金矿共边可增产']);
  const deposit = { pct:180, remaining:4050, low:14, high:15 };
  camp.ore.deposit = deposit;
  assert.deepEqual(intentions({}, camp), ['富金矿 · 180%', '每批 14–15 · 运回才入账']);
  assert.equal(intentions({}, {...camp,risk:{blocked:1}})[0], '可能封路');
  assert.equal(intentions({}, {...camp,issue:'funds'}), undefined);
  deposit.remaining = 15;
  assert.doesNotMatch(intentions({ ore:camp.ore })[1], /末批/);
  deposit.remaining = deposit.low = deposit.high = 3;
  assert.deepEqual(intentions({ ore:camp.ore }), ['富金矿 · 余 3', '本矿末批 3 · 无富矿时每批 8']);
});

test('a repulsed charge interrupts an earlier cue; a transient idle is not a ceasefire', () => {
  const beat = battleBeat();
  const step = (state,tick,extra={}) => beat({tick, names:{lance:'骑队'},
    regiments:[{id:12, defId:'lance',state}]}, {company:12,...extra});
  assert.equal(step('moving', 120), undefined);
  assert.equal(step('charging', 121)[0], '骑队 · 冲锋');
  assert.equal(step('charge_blocked', 124)[2], true);
  assert.equal(step('idle', 129), undefined);
  assert.equal(step('idle', 152), undefined);
  step('engaged',154);
  step('idle',174);
  assert.match(step('idle',198)[0], /交锋暂歇/);
  assert.equal(step('idle',275), undefined);
  assert.equal(step('moving',310,{mixed:true,pursuing:true}), undefined);
  assert.equal(step('moving',311), undefined);
  assert.match(step('moving',312,{pursuing:true})[0], /追击撤军/);
});

test('combat advice explains who was checked, rather than inventing an HP deficit', () => {
  reading.field = {company:12,foe:13};
  const state = { regiments: [{id:12,state:'charge_blocked'}, {id:13,state:'withdrawing'}] };
  const read = verdict => reasonText({verdict,reason:'condition'},state);
  assert.match(read('disadvantage'), /我方冲锋受阻/);
  assert.match(read('advantage'), /敌军后撤/);
  reading.field = {};
  assert.doesNotMatch(read('disadvantage'), /受阻|重伤|后撤|体力/);
  assert.match(reasonText({reason:'counter', theirArchetype:'spear'},state), /避开正面/);
});

test('two inactive companies do not promise an even fight before combat', () => {
  reading.field = {company: 12, foe: 13};
  const us = {id: 12, stance: 'no_attack', state: 'braced'};
  const them = {id: 13, stance: 'no_attack', state: 'idle'};
  const message = (verdict = 'even') => unableToCompare({verdict}, {regiments: [us, them]});
  assert.match(message(), /双方停火/);
  reading.field.mixed = true;
  assert.equal(message(), undefined);
  reading.field.mixed = false;
  assert.equal(message('advantage'), undefined);
  them.state = 'engaged';
  assert.equal(message(), undefined);
  them.state = 'withdrawing';
  assert.match(message(), /我方停火.*敌军撤离/);
  us.state = 'routing';
  assert.match(message(), /双方撤离/);
  reading.field = {company: 12, foe: 99};
  assert.equal(message(), undefined);
  reading.field = {};
});

test('a standing line can enter combat; short firing gaps neither repeat nor swallow the final pause', () => {
  const beat = battleBeat();
  const step = (state,tick) => beat({tick,names:{bow:'弓箭手'},
    regiments:[{id:5,defId:'bow',state}]}, {company:5});
  assert.equal(step('idle',3), undefined);
  assert.equal(step('engaged',15)[0], '弓箭手 · 接战');
  assert.equal(step('idle',20), undefined);
  assert.equal(step('engaged',24), undefined);
  assert.equal(step('idle',30), undefined);
  assert.equal(step('idle',54), undefined);
  assert.equal(step('idle',66)[0], '弓箭手 · 交锋暂歇');
  assert.equal(step('idle',136), undefined);
  step('braced',140);
  assert.equal(step('engaged',150)[0], '弓箭手 · 接战');
});
