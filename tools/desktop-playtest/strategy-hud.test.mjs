import test from 'node:test';
import assert from 'node:assert/strict';
import { controlReport, counterFlag, guardPosts, rallyRange, tradeAdvice, tradeBreak, timeAt } from '../../crates/empire-hud/src/webview/web/race-reading.js';
import { direction, flagGlance, liveReport, retainedIndex, saveGlance } from '../../crates/empire-hud/src/webview/web/field-news.js';
import { highlights } from '../../crates/empire-hud/src/webview/web/journal.js';
import { fieldWords } from '../../crates/empire-hud/src/webview/web/lexicon.js';
import { chapterRecap } from '../../crates/empire-hud/src/webview/web/chapter-recap.js';
import { ticksPerSecond, raceCounter, dialAction, clockGroups, tradeLead, trader, lastWatch } from '../../crates/empire-hud/src/webview/web/race-reading.js';
import { visibleFronts } from '../../crates/empire-hud/src/webview/web/fronts.js';
import { treatyTime, peaceRisk } from '../../crates/empire-hud/src/webview/web/treaty.js';
import { emptyResignation, outcomeText } from '../../crates/empire-hud/src/webview/web/chronicle.js';
import { transportTitle } from '../../crates/empire-hud/src/webview/web/archive-review.js';

test('live flag cues retire on a guard gap, a contest or a change of hands at that post', () => {
  const captureTile = { x: 18, y: 34 }, tile = { x: 18.5, y: 34.5 };
  const region = { captureTile, name: '西驿', controllerPlayerId: 0, capture: { tradeGuarded: true } };
  const state = { playerId: 0, regions: [region] };
  const glance = (kind = 'gained') => flagGlance(state, kind, tile);
  assert.equal(glance(), '夺得西驿');
  assert.equal(glance('defended'), '守住西驿');
  state.trial = { stations: [{ x: 19, y: 34, stationed: false }] };
  assert.equal(glance(), '夺得西驿');
  state.trial.stations.push({ ...captureTile, stationed: false });
  assert.equal(glance(), '');
  state.trial.stations[1].stationed = true;
  assert.equal(glance(), '夺得西驿');
  region.capture.tradeGuarded = false;
  assert.equal(glance('defended'), '');
  region.capture = { contested: true };
  assert.equal(glance(), '');
  region.capture = {};
  region.controllerPlayerId = 1;
  assert.equal(glance(), '');
  assert.equal(glance('lost'), null);
  state.regions = [];
  assert.equal(glance(), '');
});

test('a review ending does not invent an outcome or cover a failed integrity check', () => {
  const film = { review: true, recent: { endTick: 1500 } };
  const won = { tick: 1500, outcome: { result: 'victory' } };
  assert.equal(transportTitle(film, { tick: 1499 }), '只读回看');
  assert.equal(transportTitle(film, { tick: 1500 }), '回看结束');
  assert.equal(transportTitle(film, won), '回看结束 · 胜利');
  assert.equal(transportTitle(film, { outcome: { result: 'defeat' } }), '回看结束 · 败北');
  assert.equal(transportTitle({ ...film, invalidFilm: true }, won), '校验失败');
  assert.equal(transportTitle({ practice: true }, won), '复盘练习');
});

test('hide only a complete all-zero surrender ledger, not zero losses in a real battle', () => {
  const summary = { resourcesCollected: { wood: 0, stone: 0, gold: 0, food: 0 }, unitsLost: 0,
    unitsTrained: 0, buildingsBuilt: 0, buildingsLost: 0 };
  const ended = { outcome: { reason: 'surrender' }, summary };
  assert.ok(emptyResignation(ended));
  assert.ok(!emptyResignation({ ...ended, trial: { id: 'ford' } }));
  assert.ok(!emptyResignation({ ...ended, outcome: { reason: 'conquest' } }));
  assert.ok(!emptyResignation({ ...ended, summary: { ...summary, unitsLost: undefined } }));
  assert.ok(!emptyResignation({ ...ended, summary: { ...summary, buildingsBuilt: 1 } }));
  assert.ok(!emptyResignation({ ...ended, summary: { ...summary, resourcesCollected: { ...summary.resourcesCollected, food: 1 } } }));
});

test('only a surviving subject reports fealty; local defeat does not end a teammate’s match', () => {
  const line = (result, reason, matchEnded = true) => outcomeText({ outcome: { result, reason }, matchEnded });
  assert.match(line('victory', 'vassalage'), /称臣/);
  assert.match(line('defeat', 'vassalage'), /藩属.+胜利归宗主/);
  assert.doesNotMatch(line('victory', 'conquest'), /称臣|投降|灭国/);
  assert.match(line('defeat', 'conquest', false), /其他势力仍在/);
  assert.match(line('defeat', 'surrender'), /我方投降/);
});

const base = { held: 2000, needRegions: 5 * 428, t: { leadDecay: 2 }, bank: 1020 };
test('only routine save acknowledgements can share the folded history heading', () => {
  assert.equal(saveGlance('save_done', '已存档 · 快速存档'), '已快速存档');
  assert.equal(saveGlance('save_done', '已自动存档 · 第三场'), '已自动存档');
  assert.equal(saveGlance('save_done', '已转为练习 · 原对局保留'), '原局已保留');
  assert.equal(saveGlance('save_done', '练习分支 · 不改写原记录'), '原局已保留');
  assert.equal(saveGlance('save_done', '已存档 · 桥头决战'), '');
  assert.equal(saveGlance('rejected', '存档失败（空间不足）'), '');
  assert.equal(saveGlance('lost', '已存档 · 快速存档'), '');
});

test('an open escort replaces only the same uncontested vacant post, not a real threat', () => {
  const point = { x: 31, y: 15 };
  const region = { name: '西驿', controllerPlayerId: 0, ownerPlayerId: 0, captureTile: point,
    capture: { tradeGuarded: false, progressPermille: 0 } };
  const view = { playerId: 0, regions: [region], trial: { needsRoute: true, stations: [{ ...point, stationed: false }] } };
  assert.equal(visibleFronts(view, true).length, 0);
  assert.equal(visibleFronts(view, false).length, 1);
  for (const change of [{ controllerPlayerId: 1 }, { captureTile: { ...point, x: 30 } },
    { capture: { ...region.capture, playerId: 1, progressPermille: 1 } },
    { capture: { ...region.capture, playerId: 1, contested: true } }]) {
    assert.equal(visibleFronts({ ...view, regions: [{ ...region, ...change }] }, true).length, 1);
  }
});

test('chapter score follows the real branch, rate and gaps; no invented history from a partial save', () => {
  const view = { tps:16, trial:{ path:'road',needsRoute:true,held:16*90,changed:16*31,alternative:[49,90],deadline:9600 },
    outcome:{tick:16*153,result:'victory'},watch:{best:16*85,stops:1,recoveries:1,idle:16*31} };
  const score = chapterRecap(view);
  assert.deepEqual(score.rows.map(([k,v])=>v), ['00:31','01:25','1 次','1 次','00:31']);
  assert.deepEqual(score.rows.slice(2, 4).map(([name]) => name), ['中断满 1 秒', '恢复护商']);
  assert.match(score.hint,/49 秒/);
  view.watch.partial = true;
  assert.deepEqual(chapterRecap(view).rows,[['进入下篇','00:31'],['累计护商','01:30'],['余时','07:27']]);
  view.trial = null;
  assert.equal(chapterRecap(view),null);
});
test('five provinces require 2.14 effective flags; ties, reversals and council acceleration do not conflate', () => {
  const read = (lead, s) => controlReport({ raceReading: { lead } }, { ...base, ...s });
  assert.deepEqual(read('below'), { quota: '需 2.14 区', status: '还差 0.14 区 · 回退 ×2' });
  assert.match(read('tied', { held: 2500 }).status, /持平 · 回退 ×1/);
  assert.match(read('behind', { held: 2500 }).status, /落后 · 回退 ×2/);
  assert.match(read('ahead', { held: 2500, convened: true }).status, /累计中 ×2/);
  assert.doesNotMatch(read('ahead', { held: 2500, convened: false }).status, /×2/);
  const seven = { needRegions: 7 * 428, held: 3000 };
  assert.deepEqual(read('behind', seven), { quota: '需 2.996 区', met: '份额达标', status: '旗权落后 · 回退 ×2' });
  assert.equal(read('below', { ...seven, held: 2995 }).met, undefined);
  assert.equal(read('ahead', { ...seven, held: 2996 }).met, '份额达标');
  assert.equal(read('tied', { ...seven, t: {} }).met, undefined);
  assert.equal(timeAt(251, { diplomacy: { tps: 25 } }, true), '00:11');
  assert.equal(timeAt(251, { diplomacy: { tps: 25 } }), '00:10');
});

test('only current reports identify guard gaps; all three visible stops remain locatable', () => {
  const state = { playerId: 0, flagGuards: { a: 2 }, regions: ['a','b','c','d'].map((id,i) =>
    ({ id, name: id, ownerPlayerId: 0, controllerPlayerId: i < 2 ? 0 : 1, capture: i === 3 ? null : { tradeGuarded: i === 0 } })),
    hegemony: { march: { c: [5, 19] } } };
  const posts = guardPosts(state);
  assert.deepEqual(posts.map(g => g.index), [1,2,0]);
  assert.equal(posts[2].text, '我军 2');
  const enemy = { route: 'diplomacy', playerId: 1, relation: 'enemy' };
  const flag = counterFlag(state, enemy);
  assert.equal(flag.name, 'c');
  assert.match(rallyRange(state, flag), /5–19 秒/);
  assert.equal(counterFlag(state, { ...enemy, relation: 'ally' }), undefined);
  for (const [route, expected] of [['guard','缺守'], ['queue','缓冲期'], ['stopped','停运'], ['route','市场'], ['weight','折算']]) {
    const text = tradeBreak({ raceReading: { interruption: { route, stock: true, tick: 1260 } } });
    assert.ok(text.includes('01:03') && text.includes(expected) && text.includes('库存不足'));
  }
});

test('turning points are a chronological subset of actually witnessed pre-outcome records', () => {
  const points = ['home','attack','lost','enemyLead','lost','receded','enemyTrade','interrupted'].map((kind,tick)=>({kind,tick}));
  const chosen = highlights(points, { tick: 6, reason: 'diplomatic_hegemony' });
  assert.deepEqual(chosen.map(e=>e.tick), [3,4,5]);
  assert.deepEqual(highlights([], { tick: 100 }), []);
  assert.deepEqual(highlights(points.slice(0,1), {tick: 5}), points.slice(0,1));
});

test('the same clock drives archives, captures, truce and expiry; missing terms are not invented', () => {
  const view = { tps: 32, diplomacy: { tps: 20, truceTicks: 960, offerTicks: 256 },
    hegemony: { clocks: [{playerId: 2, relation: 'enemy', economy: 961, diplomacy: 960}] } };
  assert.deepEqual(treatyTime(view), { tps: 32, truce: 960, offer: 256, duration: '30 秒' });
  assert.equal(ticksPerSecond({settlement:{tps:24}}),24);
  assert.equal(timeAt(961,view,true), '00:31');
  const text = peaceRisk(view, 2, {gain: [], loss: []});
  assert.match(text, /经济 0:31 · 控地 0:30（停战内）/);
  delete view.diplomacy;
  assert.doesNotMatch(peaceRisk(view, 2, {gain: [], loss: []}), /停战内/);
  assert.equal(treatyTime(view).offer, null);
});

test('three flags plus an uncovered post retain all locations, no alarm from fog or old victory', () => {
  const region = (name, playerId, progressPermille, tradeGuarded, contested = false) =>
    ({name, captureTile:{x: 2, y: 3}, controllerPlayerId:0, ownerPlayerId:0,
      capture: { playerId, progressPermille, tradeGuarded, contested }});
  const state = {playerId: 0, tps: 25, raceReading:{captureTicks:500}, regions: [
    region('巴山',0,970,true), region('驿站',null,0,false), region('林口',1,200,true,true),
    region('渡头',1,750,true), {name:'迷雾里', captureTile: {x: 4, y: 8}, capture:null},
  ]};
  const rows = visibleFronts(state);
  assert.deepEqual(rows.map(r=>r.g.name), ['渡头','驿站','林口','巴山']);
  assert.equal(rows[0].status,'最快 5 秒');
  assert.equal(rows[2].status,'争夺中');
  assert.match(rows[1].text,/缺守/);
  assert.equal(rows[1].status,'派兵');
  for (const mode of [{observing:true}, {review:true}]) {
    assert.equal(visibleFronts({...state, ...mode})[1].status, '定位');
  }
  assert.equal(visibleFronts({...state,review:true})[1].status,'定位');
  state.regions[1].controllerPlayerId = 1;
  assert.match(visibleFronts(state)[1].text,/未控旗/);
  assert.deepEqual(visibleFronts({...state,outcome:{result:'defeat'}}),[]);
});

test('the optional route records a suspension AND a resumption only when actually witnessed', () => {
  const moments = ['home','chapter','escortPaused','escortResumed','gained'].map((kind,tick)=>({kind,tick}));
  assert.deepEqual(highlights(moments,{tick:5,reason:'challenge'}).map(r=>r.tick),[1,2,3]);
  assert.ok(!highlights(moments,{tick:2,reason:'challenge_timeout'}).some(r=>r.kind==='escortResumed'));
});

test('a public enemy clock never mislabels our missing guard as their route', () => {
  const state = {
    playerId: 0, hegemony: { targets: { routes: 1 } }, regions: [
      { name: '我方缺守', controllerPlayerId: 0, capture: { tradeGuarded: false } },
      { name: '旧商驿', ownerPlayerId: 2, values: [{kind:'neutral_city'}] },
      { name: '北关', ownerPlayerId: 0, controllerPlayerId: 2, capture: {}, values: [{kind:'trade_chokepoint'}] },
    ],
  };
  const clock = { relation: 'enemy', route:'economy', playerId: 2 };
  assert.deepEqual(raceCounter(state, clock), { verb: '复探', name: '旧商驿' });
  assert.equal(tradeLead(state, clock, new Set([state.regions[1]])).r.name, '北关');
  assert.deepEqual(raceCounter(state, {...clock, route:'diplomacy'}), {verb:'收复', name:'北关'});
  assert.equal(raceCounter(state, {...clock, relation:'ally'}), undefined);
  state.regions.length = 1;
  assert.deepEqual(raceCounter(state, clock), { verb: '侦察商路' });
  state.hegemony.targets.routes = 0;
  assert.equal(raceCounter(state, clock), undefined);
});

test('supply advice follows the current route, not the last reason for resetting', () => {
  const interruption = { tick: 625, lostTicks: 3025, route: 'queue' };
  assert.equal(tradeBreak({ tps: 25, raceReading: { interruption } }), '00:25 断商 · 停留超过缓冲期 · 已清零 02:01');
  for (const [routeState, phrase] of Object.entries({
    first: '首段', local: '本区', waiting: '路口', stopped: '路点', weighted: '折算', distinct: '只算一条',
  })) {
    const message = tradeAdvice({ routeState, interruption });
    assert.ok(message.includes(phrase));
    assert.ok(!message.includes('右键'));
    assert.match(tradeAdvice({ routeState, unconfirmedPost: true }), /侦察/);
  }
  assert.match(tradeAdvice(null), /右键/);
});

test('glossary takes this seat, chapter and durations from the native payload', () => {
  const state = { tps: 25, diplomacy: { offerTicks: 875, truceTicks: 4500 },
    hegemony: { canTrade: false, targets: { routes: 2, wealth: 2000, economyHold: 2350, leadDecay: 4 } } };
  const words = s => fieldWords(s).flat(4).join(' ');
  assert.match(words(state), /本国没有商车.*追平.*01:34.*库存不足.*35 秒.*3 分钟/);
  assert.doesNotMatch(words(state), /选商车/);
  assert.match(words({ ...state, trial: { needsRoute: true } }), /累计护商.*恢复/);
  const defense = words({ ...state, trial: { needsRoute: false } });
  assert.match(defense, /连续驻守/);
  assert.doesNotMatch(defense, /累计护商|追平|01:34/);
  assert.doesNotMatch(words({}), /追平|正式局|国书有效/);
});

test('a truce is not an order to intercept; a vanished cart is never replaced under the cursor', () => {
  const row = { playerId: 3, relation: 'enemy', route: 'economy' };
  const state = {
    playerId: 0, diplomacy: { rivals: [{ playerId: 3, relation: 'war' }] },
    hegemony: { targets: { routes: 1 }, contacts: { 3: { id: 9, x: 14330, y: 19072 } }, exposedPosts: ['w'] },
    regions: [{ id: 'w', name: '西岸', capture: { tradeGuarded: true }, controllerPlayerId: 0 }],
  };
  assert.deepEqual(raceCounter(state, row), { verb: '商车现身' });
  assert.equal(trader(state, row, 9).x, 14330);
  assert.equal(trader(state, { ...row, relation: 'ally' }, 9), undefined);
  assert.equal(trader(state, { ...row, route: 'diplomacy' }, 9), undefined);
  assert.match(lastWatch(state), /西岸.+护路/);
  state.diplomacy.rivals[0].relation = 'peace';
  assert.match(raceCounter(state, row).verb, /和平/);
  state.hegemony.contacts[3].id = 12;
  assert.equal(trader(state, row, 9), undefined);
  delete state.hegemony.contacts;
  delete state.regions[0].capture;
  assert.equal(trader(state, row, 12), undefined);
  assert.equal(lastWatch(state), '');
});

test('a building boom does not bury interrupted trade or a rejected command', () => {
  const protectedKinds = ['interrupted', 'rejected', 'lost', 'treaty'];
  const history = protectedKinds.map(kind => ({ kind }));
  for (let i = 0; i < 128; i++) {
    history.push({ kind: i % 4 ? 'built' : 'research_done', id: i });
    const retire = retainedIndex(history);
    if (retire >= 0) history.splice(retire, 1);
    assert.equal(history.at(-1).id, i);
  }
  assert.equal(history.length, 56);
  assert.deepEqual(history.slice(0, protectedKinds.length).map(r => r.kind), protectedKinds);
  assert.equal(direction([20, 40], 26, 35), '东北侧');
  assert.equal(direction([20, 40], 12, 43), '西侧');
  assert.equal(direction([20, 40], 18, 39), '城内');
  assert.equal(direction(null, 18, 39), '');
});

test('the lead live flag names the place once; a withdrawal does not forecast an imminent capture', () => {
  const state = (tick, progressPermille, playerId=0) => ({
    playerId, tick, raceReading:{captureTicks:240}, regions:[
      {id:'pass', name:'东岸关口', captureTile:{x:4,y:5}, ownerPlayerId:0, controllerPlayerId:1,
        capture:{ playerId:0, progressPermille, contested:false }},
    ],
  });
  const next = state(431, 650);
  const [row] = visibleFronts(next, false, state(424, 680));
  assert.equal(row.status, '回落 65%');
  assert.equal(row.mark, 'rally');
  const prior = state(424, 750);
  prior.regions[0].capture = null;
  for (const previous of [prior, state(424, 780, 1), state(460, 875)]) {
    assert.match(visibleFronts(next, false, previous)[0].status, /^最快/);
  }
  const clock = {route:'diplomacy', relation:'enemy', playerId:1};
  assert.deepEqual(raceCounter(next, clock, row), {verb:'留兵夺旗'});
  assert.equal(raceCounter(next, clock, {g:prior.regions[0], moving:true}).name, '东岸关口');
  next.regions[0].capture.contested = true;
  const [fight] = visibleFronts(next, false, state(424, 810));
  assert.equal(fight.status, '争夺中');
  assert.equal(fight.mark, 'swords');
  assert.deepEqual(raceCounter(next, clock, fight), {verb:'增援旗位'});
  assert.equal(raceCounter({...next, observing:true}, clock, fight), undefined);
});

test('clock headings never merge mirror seats or reorder a closer deadline', () => {
  const a = { playerId: 1, route: 'economy', civ: '霜狼公国' };
  const b = { ...a, route: 'diplomacy' }, c = { ...a, playerId: 2 };
  assert.deepEqual(clockGroups([a,b,c]), [[a,b],[c]]);
  assert.deepEqual(clockGroups([b,c,a]), [[b],[c],[a]]);
  assert.deepEqual(clockGroups([]), []);
});

test('long objectives remain actionable without ellipses; viewers get clocks, not orders', () => {
  const row = { playerId: 2, relation: 'enemy', route: 'diplomacy' };
  const place = { name: '南风河湾驿站与渡船工坊', controllerPlayerId: 2,
    ownerPlayerId: 0, values: [{kind:'neutral_city'}], capture: {} };
  const s = { playerId: 0, hegemony: { targets: {routes: 1} }, regions: [place] };
  const trade = { ...row, route: 'economy' };
  assert.equal(dialAction(raceCounter(s, row), row.route), '收复本土');
  assert.equal(dialAction(raceCounter(s, trade), trade.route), '侦察商路');
  assert.equal(dialAction({verb:'复探',name:'西关'}, row.route), '复探西关');
  for (const mode of ['observing', 'review']) {
    const spectator = { ...s, [mode]: true };
    assert.equal(raceCounter(spectator, row), undefined);
    assert.equal(raceCounter(spectator, trade), undefined);
  }
});

test('the live line protects a fresh loss without displacing the dated record', () => {
  const loss = { kind: 'lost', live: true }, house = { kind: 'built', live: true };
  const treaty = { kind: 'treaty', live: true };
  const rows = [loss, house, treaty, {kind: 'under_attack', live: false}];
  assert.equal(liveReport(rows), treaty);
  treaty.live = false;
  assert.equal(liveReport(rows), loss);
  loss.live = false;
  assert.equal(liveReport(rows), house);
  house.live = false;
  assert.equal(liveReport(rows), undefined);
  assert.deepEqual(rows.map(r => r.kind), ['lost','built','treaty','under_attack']);
});
