import test from 'node:test';
import assert from 'node:assert/strict';
import { createExpedition } from '../../crates/empire-hud/src/webview/web/lesson-road.js';
import { blockedOrder, openingPlan, placementPlan } from '../../crates/empire-hud/src/webview/web/lesson-plan.js';
import { fieldPlan } from '../../crates/empire-hud/src/webview/web/guidance.js';
import { cityAdvice } from '../../crates/empire-hud/src/webview/web/city-advice.js';
import { household, laborRisk, postStatus, recoveryTracker, reopeningTracker } from '../../crates/empire-hud/src/webview/web/city-facts.js';
import { district, movement, homeBenefits, marketPlan, siteImpact } from '../../crates/empire-hud/src/webview/web/city-streets.js';
import { firstGain } from '../../crates/empire-hud/src/webview/web/realm-start.js';
import { clock, wardReadout } from '../../crates/empire-hud/src/webview/web/realm-parts.js';
import { realmAdvice } from '../../crates/empire-hud/src/webview/web/realm-advice.js';
import './city-realms.mjs';
import './city-income.mjs';

const crew = { hauling: 0, walking: 0, blocked: 0, sheltered: 0, drafted: 0, away: 0 };
const farm = { id: 1, at: [4000, 5000], name: '农田', resource: 'food', assigned: 2, slots: 2, priority: 'normal', output: 'normal', crew };
const mill = { ...farm, id: 2, at: [6000, 4000], name: '伐木场', resource: 'wood' };
const center = [33, 4000, 4000], house = [42, 6000, 6000], old = [43, 15000, 6000];
const market = [44, 12000, 6000], cart = [45, 15000, 9000];
const board = {
  tps: 20, center, homes: [house, old], markets: [market], defenses: [center],
  jobs: [farm, mill], protectionRadius: 6000, marketRadius: 5000,
  tags: { home: 'house', market: 'market', defenses: ['tower', 'town_center'] },
};
const initial = {
  tick: 500, playerId: 0, resources: { food: 100, gold: 300, wood: 125, stone: 0 },
  population: 7, populationCap: 9, workforceTarget: 6, selection: [], actions: [],
  residentCounts: { working: 3, idle: 0, hauling: 1, sheltered: 0, drafted: 0 },
  settlement: board,
};
const lesson = { soldier: { id: 3, x: 6500, y: 8000 }, frontier: [7, 9], sites: {} };
const r = { id: 'crossing', name: '岔口', captureTile: { x: 20, y: 12 }, capture: { progressPermille: 0 } };

test('scout only to a visible edge; never direct an attack on an ally or stale garrison', () => {
  const road = createExpedition();
  const state = { ...initial, regions: [{ ...r, controllerPlayerId: 1 }], diplomacy: { rivals: [{ playerId: 1, relation: 'ally' }] } };
  road.choose('flag', state);
  road.sample(state, lesson);
  assert.deepEqual(road.plan(state, lesson).point, [7.5, 9.5]);
  state.regions = [{ ...r, capture: undefined }];
  road.sample(state, lesson);
  assert.match(road.plan(state, lesson).text, /视野/);
  state.regions = [r];
  road.sample(state, lesson);
  assert.match(road.plan(state, { ...lesson, treaty: 20 }).note, /保护期/);
  assert.match(road.plan(state, lesson).note, /停步/);
  road.choose('skip', state);
  assert.equal(road.plan(state, lesson), undefined);
  assert.deepEqual(road.objective(state, lesson).point, [20.5, 12.5]);
});

test('hold the captured flag with stopped troops, not the home flag, a timer jump or an old sighting', () => {
  const road = createExpedition();
  const own = { ...r, controllerPlayerId: 0 };
  const home = { ...own, id: 'home' };
  const state = { ...initial, regions: [home], flagGuards: { home: 1, crossing: 1 } };
  road.sample(state, lesson);
  road.choose('flag', state);
  const observe = (tick, area = own) => {
    Object.assign(state, { tick, regions: [home, area] });
    road.sample(state, lesson);
    return road.plan(state, lesson);
  };
  assert.equal(observe(520, r).part, 2);
  assert.equal(observe(540).part, 3);
  assert.equal(observe(660).done, undefined);
  assert.match(observe(680, { ...own, capture: { contested: true } }).text, /暂停/);
  assert.equal(observe(700, { ...own, capture: undefined }).part, 1);
  state.flagGuards.crossing = 0;
  assert.match(observe(720).note, /驻军/);
  state.flagGuards.crossing = 1;
  for (let n = 740; n < 860; n += 20) assert.ok(!observe(n).done);
  assert.equal(observe(860).done, true);
  road.reset();
  assert.ok(!road.active);
});

test('the caravan ending uses real post-choice payment, never a prior trip or spot market receipt', () => {
  const road = createExpedition();
  const state = { ...initial, settlement: { ...board, carts: [cart] }, harvest: { sales: [{}], lastTrip: { tick: 490 } } };
  road.choose('trade', state);
  road.sample(state, lesson);
  assert.match(road.plan(state, lesson).title, /找一处商驿/);
  assert.equal(road.plan(state, lesson).point, undefined);
  const edge = road.plan(state, { ...lesson, outskirts: [3, 6] });
  assert.equal(edge.part, 2);
  assert.deepEqual(edge.point, [3.5, 6.5]);
  assert.match(edge.note, /位置待查/);
  assert.match(edge.text, /路旁.*视野.*车道/);
  state.settlement.destination = [19, 50000, 55000];
  assert.deepEqual(road.plan(state, lesson).point, [15, 9]);
  state.selection = [{ ownerId: 0, entityId: 45 }, { ownerId: 0, entityId: 3 }];
  assert.match(road.plan(state, lesson).text, /单独选中/);
  assert.deepEqual(road.plan(state, lesson).point, [15, 9]);
  state.selection = [{ ownerId: 0, entityId: 45 }];
  assert.deepEqual(road.plan(state, lesson).point, [50, 55]);
  const delivery = { ...lesson, trading: [45], escorts: [45] };
  road.sample(state, delivery);
  assert.match(road.plan(state, delivery).title, /护送商车/);
  state.tick = 650;
  state.harvest.lastTrip = { tick: 648, cart: 45, amount: 37, resource: 'gold', bonusFood: 4, crossed: true };
  road.sample(state, lesson);
  const done = road.plan(state, lesson);
  assert.match(done.title, /护送归来/);
  assert.match(done.text, /37金、4粮/);
  assert.equal(done.done, true);
  // Turning back to commerce while paused must not reuse that same receipt.
  state.harvest.lastTrip = { ...state.harvest.lastTrip, tick: state.tick };
  road.choose('trade', state);
  road.sample(state, delivery);
  assert.equal(road.plan(state, delivery).done, undefined);
});

test('commerce routes an eligible city to the actual age choice, not to more prosperity grinding', () => {
  const road = createExpedition();
  const state = { ...initial, age: 'dark', mechanics: { ageProgress: { current: 200, threshold: 300 } } };
  road.choose('trade', state);
  assert.match(road.plan(state, lesson).text, /积累繁荣/);
  state.mechanics.ageProgress.current = 490;
  assert.equal(road.plan(state, lesson).open, 'home');
  state.actions = [{ kind: 'advance_age', id: 'advance/2/feudal', enabled: false }];
  assert.equal(road.plan(state, lesson).open, 'ledger');
  state.actions[0].enabled = true;
  assert.equal(road.plan(state, lesson).open, 'chooser');
  assert.equal(road.plan(state, lesson).action, undefined);
  assert.match(road.plan(state, lesson).text, /就地晋升/);
  assert.equal(road.plan(state, { ...lesson, aging: true }).title, '晋升中');
  state.productionQueue = [{ item: { kind: 'age' } }];
  assert.equal(road.plan(state, lesson).title, '晋升中');
  state.age = 'feudal';
  state.actions = [{ id: 'build/market', kind: 'build', enabled: false, cost: { wood: 175 } }];
  assert.equal(road.plan(state, lesson).title, '还差 50 木材');
  const marketReady = { ...lesson, sites: { market: { id: 44, x: 12000, y: 6000, built: 100 } } };
  state.actions = [{ id: 'train/44/trade_cart', kind: 'train', enabled: false, cost: { gold: 50, wood: 100 } }];
  state.resources = { ...initial.resources, wood: 89 };
  assert.equal(road.plan(state, marketReady).title, '还差 11 木材');
  state.population = state.populationCap;
  assert.match(road.plan(state, marketReady).text, /人口已满/);
});

test('the selected trading cart never gets a second dispatch hint on either leg', () => {
  const road = createExpedition();
  const selected = { ownerId: 0, entityId: 45 };
  const route = { ...board, carts: [[46, 5000, 5000], cart], destination: [19, 50000, 55000] };
  const state = { ...initial, settlement: route, selection: [selected] };
  assert.match(marketPlan(state).text, /右键点商驿/);
  road.choose('trade', state);
  route.caravan = { id: 45, loaded: false };
  assert.match(marketPlan(state).title, /在途/);
  const delivery = { ...lesson, trading: [46, 45] };
  assert.deepEqual(road.plan(state, delivery).point, [15, 9]);
  assert.equal(road.plan(state, lesson).part, 3);
  assert.equal(road.plan(state, delivery, 6).delayed, true);
  route.caravan.loaded = true;
  assert.match(road.plan(state, delivery).title, /载货返程/);
  assert.match(marketPlan(state, 6).text, /撤车后重派，旧货不入账/);
  assert.match(marketPlan(state).text, /遇袭可先撤车，重派时旧货不入账/);
  assert.equal(marketPlan({ ...state, selection: [selected, selected] }), undefined);
  assert.equal(marketPlan({ ...state, selection: [{ ...selected, ownerId: 1 }] }), undefined);
});

test('the six-second observation follows the authoritative match rate, not a stale city rate', () => {
  const road = createExpedition();
  const state = { ...initial, regions: [r], tps: 30, flagGuards: { crossing: 1 } };
  road.choose('flag', state);
  road.sample(state, lesson);
  state.regions = [{ ...r, controllerPlayerId: state.playerId }];
  for (let i = 0; i <= 6; i++) {
    state.tick = 530 + i * state.tps;
    road.sample(state, lesson);
    assert.equal(!!road.plan(state, lesson).done, i === 6);
  }
});

test('a selected foundation follows the inspector, reserving 100% for completion', () => {
  for (const [buildPermille, shown] of [[0, 0], [1, 1], [434, 43], [435, 44], [999, 99]]) {
    const site = { ownerId: 0, entityId: 1, defId: 'farm', buildPermille };
    assert.equal(fieldPlan({ ...initial, selection: [site] }, {}).note, '施工 ' + shown + '%');
  }
});

test('only a valid guided placement that spends the initial mill reserve gets a warning', () => {
  const site = { id: 'build/house', label: '建造房屋', enabled: true, cost: { wood: 30 } };
  const yard = { id: 'build/lumber_camp', label: '建造伐木场', enabled: true, cost: { wood: 96 } };
  const tool = { building: 'house', point: [5, 7], tags: ['house'] };
  const state = { ...initial, settlement: { ...board, jobs: [], markets: [] }, actions: [site, yard] };
  const result = placementPlan(state, tool, lesson);
  assert.match(result.text, /剩 95 木.*还差 1.*Esc/);
  assert.equal(result.note, placementPlan(state, tool).note);
  assert.equal(result.action, undefined);
  for (const plan of [
    placementPlan(state, tool),
    placementPlan(state, tool, { sites: { lumber_camp: { built: 0 } } }),
    placementPlan(state, { ...tool, issue: 'blocked' }, lesson),
    placementPlan(state, { ...tool, point: null }, lesson),
    placementPlan(state, { ...tool, building: 'lumber_camp' }, lesson),
    placementPlan({ ...state, resources: { wood: 126 } }, tool, lesson),
    placementPlan({ ...state, actions: [site] }, tool, lesson),
    placementPlan({ ...state, actions: [site, { ...yard, enabled: false }] }, tool, lesson),
  ]) assert.doesNotMatch(plan.text, /留料/);
});

test('a managed resident never gets a rejected gather order, even before the first mill', () => {
  const dry = { ...initial, settlement: { jobs: [], markets: [] }, resources: { wood: 10, food: 10, gold: 0, stone: 0 } };
  const buy = key => ({ id: 'train/13/unit', cost: { [key]: 90 }, enabled: false });
  const noMill = blockedOrder(dry, buy('wood'));
  assert.match(noMill.text, /伐木场.*退/);
  assert.equal(noMill.action, undefined);
  const site = { id: 1, x: 4000, y: 5000, built: 34 };
  const field = blockedOrder(dry, buy('food'), { farm: site });
  assert.match(field.text, /农田施工 34%/);
  assert.deepEqual(field.point, [4, 5]);
  const work = { ...dry, settlement: { ...board, jobs: [{ ...farm, slots: 0 }, { ...farm, id: 5, at: [13000, 8000] }] } };
  work.settlement.jobs[0].output = 'stopped';
  assert.deepEqual(blockedOrder(work, buy('food')).point, [13, 8]);
  for (const [key, id] of [['wood', 'lumber_camp'], ['food', 'farm'], ['gold', 'mining_camp']]) {
    const build = { id: 'build/' + id, kind: 'build', enabled: true };
    const plan = blockedOrder({ ...dry, actions: [build] }, buy(key));
    assert.equal(plan.action, build);
    assert.equal(plan.building, id);
    build.enabled = false;
    assert.equal(blockedOrder({ ...dry, actions: [build] }, buy(key)).action, undefined);
  }
  const resident = { ownerId: 0, residentState: 'idle' };
  const selected = fieldPlan({ ...dry, selection: [resident] }, {});
  assert.match(selected.text, /工位.*优先/);
  for (const key of ['food', 'wood', 'gold', 'stone']) {
    const quote = blockedOrder({ ...dry, settlement: { jobs: [], markets: [market] } }, buy(key));
    assert.deepEqual(quote.point, [12, 6]);
    assert.match(quote.text, key === 'gold' ? /卖出/ : /买入/);
    assert.doesNotMatch(blockedOrder(dry, buy(key)).text + quote.text + selected.text, /右键|树木|矿脉|浆果/);
  }
});

test('only a verified delivery or walk earns the wait/accelerate signpost', () => {
  const site = { id: 2, built: 100, x: 6000, y: 4000, workers: { assigned: 2, slots: 2 } };
  const sites = { farm: site, house: site, lumber_camp: site };
  const actions = [{ id: 'build/barracks', cost: { wood: 175 }, enabled: false }];
  for (const key of ['away', 'blocked', 'sheltered', 'drafted', 'walking', 'hauling']) {
    const post = { ...mill, crew: { ...crew, [key]: 1 } };
    const state = { ...initial, actions, settlement: { ...board, jobs: [post] } };
    const plan = openingPlan(state, { sites });
    assert.match(plan.title, /50 木材/);
    assert.equal(plan.note.includes('加速'), ['walking', 'hauling'].includes(key), key);
  }
  assert.equal(postStatus({ ...mill, slots: 0 }).key, 'closed');
  const vacant = { ...mill, slots: 3 };
  assert.equal(postStatus(vacant).key, 'vacant');
  assert.match(laborRisk(initial, vacant), /农田/);
  assert.equal(laborRisk({ ...initial, residentCounts: { idle: 2 } }, vacant), '');
});

test('a priority hint needs someone who can be drawn from a lower-priority workplace', () => {
  const high = { id: 'workers/1/priority/high', kind: 'workplace', enabled: true };
  const vacant = { ...farm, assigned: 0, output: 'stopped', stopReason: 'no_workers' };
  const read = (other, patch) => {
    const state = { ...initial, needGaps: [], names: { farm: '农田' }, actions: [high],
      residentCounts: { ...initial.residentCounts, idle: 0, ...patch },
      settlement: { ...board, jobs: other ? [vacant, other] : [vacant] },
      selection: [{ entityId: 1, ownerId: 0, defId: 'farm', workers: vacant, stopReason: 'no_workers' }] };
    const advice = cityAdvice(state)[0];
    return [advice, fieldPlan(state, advice), laborRisk(state, vacant)];
  };
  const normal = read(mill);
  assert.equal(normal[0].action, high);
  assert.match(normal[2], /伐木场/);
  for (const [source, census, title] of [
    [{ ...mill, priority: 'high' }, {}, /同为「优先」不调人/],
    [{ ...mill, crew: { ...crew, away: 2 } }, {}, /2 人暂时离岗/],
    [{ ...mill, crew: { ...crew, drafted: 2 } }, { drafted: 2 }, /2 名居民应征/],
    [mill, { idle: 2 }, /2 名居民待命/],
    [null, { working: 0, hauling: 0 }, /暂无居民/],
  ]) {
    const [advice, guide, risk] = read(source, census);
    assert.match(advice.text, title);
    assert.match(guide.text, title);
    assert.equal(advice.action, undefined);
    assert.equal(risk, '');
  }
});

test('empty beds distinguish the three hard stops from census progress', () => {
  const unit = { residents: 0, capacity: 2 };
  assert.equal(household({ ...initial, resources: { food: 0 } }, unit).key, 'food');
  assert.equal(household({ ...initial, population: 9 }, unit).key, 'full');
  assert.equal(household({ ...initial, workforceTarget: 4 }, unit).key, 'target');
  const waiting = household({ ...initial, resources: { food: 1 }, settlement: { recovery: 65, tps: 20 } }, unit);
  assert.equal(waiting.key, 'waiting');
  assert.match(waiting.short, /3 秒/);
  const census = issue => household({ ...initial, settlement: { ...board, recovery: 60, census: [240, issue] } }, unit);
  assert.match(census(null).short, /25%/);
  assert.equal(census('reserved').key, 'reserved');
  assert.equal(census('arrival').key, 'arrival');
});

test('only an authoritative timber loss offers one relief quote; a surviving market takes precedence', () => {
  const update = recoveryTracker();
  const state = { ...initial, resources: { ...initial.resources, wood: 7, gold: 89 } };
  update(state, true);
  state.settlement = { ...board, jobs: [farm], lost: [mill.id], markets: [], reliefWoodGold: 103 };
  const [relief, other] = update(state, false);
  assert.equal(other, undefined); // no second row encouraging an unaffordable rebuild
  assert.equal(relief.action, undefined);
  assert.deepEqual(relief.point, [4, 4]);
  assert.match(relief.text, /103 金，还差 14 金/);
  assert.match(blockedOrder(state, { cost: { wood: 100 } }).text, /还差 14 金/);
  state.resources.gold = 103;
  state.selection = [{ entityId: center[0], ownerId: 0, kind: 'building' }];
  state.actions = [{ id: 'relief/wood', enabled: true }];
  const desk = fieldPlan(state, {});
  assert.match(desk.text, /应急购木.*103 金换 100 木.*仅此一次/);
  assert.equal(desk.highlight, state.actions[0]);
  assert.equal(desk.action, undefined); // camera or highlight only; never trade on a guide click
  state.settlement = { ...board, jobs: [farm], marketWoodGold: 96 };
  state.selection = [{ entityId: market[0], ownerId: 0, kind: 'building' }];
  state.actions = [{ id: 'exchange/44/buy/wood', enabled: true }];
  const [ordinary] = update(state, true); // read after a save/load, without a local loss notice
  assert.deepEqual(ordinary.point, [12, 6]);
  assert.equal(ordinary.highlight, state.actions[0]);
  assert.match(marketPlan(state).text, /96 金换 100 木/);
  assert.doesNotMatch(ordinary.text, /应急|仅此一次/);
  state.settlement = { ...board, jobs: [farm] };
  assert.deepEqual(update(state, false), []); // paid or rebuilding
  assert.doesNotMatch(marketPlan(state).title, /重建/);
});

test('a paid relief lot reserves rebuilding advice until the actual foundation, never on an old or failed receipt', () => {
  const update = recoveryTracker();
  const site = { id: 'build/lumber_camp', enabled: true, cost: { wood: 96 } };
  const clear = { ...board, markets: [], jobs: [farm] };
  const waiting = { ...initial, settlement: { ...clear, reliefWoodGold: 103 } };
  const fill = { tick: 500, id: 7, action: 'buy', resource: 'wood', units: 100 };
  const after = { ...initial, tick: 505, actions: [site], settlement: clear, harvest: { sales: [fill] } };
  for (const sale of [{ ...fill, tick: 499 }, { ...fill, units: 0 }, { ...fill, resource: 'stone' }]) {
    update(waiting, true);
    assert.deepEqual(update({ ...after, harvest: { sales: [sale] } }, false), []);
  }
  update(waiting, true);
  const [row] = update(after, false);
  assert.equal(row.highlight, site);
  assert.equal(row.action, undefined);
  assert.match(row.text, /留 96 木.*留路送木/);
  assert.equal(update(after, false).length, 1);
  assert.deepEqual(update({ ...after, harvest: { woodFoundation: 47 } }, false), []);
  assert.deepEqual(update(after, true), []);
});

test('sheltering is one city-wide headcount, not the first workshop or all idle residents', () => {
  const counts = { working: 0, idle: 1, hauling: 0, sheltered: 4, drafted: 1 };
  const job = { ...mill, crew: { ...crew, sheltered: 2 } };
  const [warning, duplicate] = cityAdvice({
    ...initial, residentCounts: counts, settlement: { ...board, jobs: [job] },
  });
  assert.equal(duplicate, undefined);
  assert.equal(warning.key, 'shelter');
  assert.equal(warning.title, '4 人避难');
  assert.match(warning.text, /复工/);
  assert.equal(postStatus(job).key, warning.key);
});

test('post-raid receipts require a witnessed shelter and actual output at that workplace', () => {
  const track = reopeningTracker();
  const step = (tick, jobs, sheltered = 0, reset = false) => track({
    ...initial, tick, residentCounts: { ...initial.residentCounts, sheltered }, settlement: { ...board, jobs },
  }, reset).map(job => job.id);
  const closed = { ...mill, output: 'stopped', crew: { ...crew, sheltered: 2 } };
  assert.deepEqual(step(0, [farm, closed], 2), []);
  assert.deepEqual(step(5, [farm, { ...mill, crew: { ...crew, walking: 2 } }]), []);
  assert.deepEqual(step(8, [farm, { ...mill, output: 'stopped', stopReason: 'blocked' }]), []);
  assert.deepEqual(step(15, [farm, mill]), [mill.id]);
  assert.deepEqual(step(30, [farm, closed], 2), []);
  assert.deepEqual(step(40, [farm, mill]), [mill.id]);
  assert.deepEqual(step(400, [farm, mill]), []);
  step(405, [farm, closed], 2);
  assert.deepEqual(step(406, [farm]), []);
  assert.deepEqual(step(410, [farm, mill]), []);
  step(415, [farm, closed], 2);
  assert.deepEqual(step(0, [farm, mill], 0, true), []);
});

test('shelter, blocked road, witnessed loss and actual rebuild update one recovery queue', () => {
  const update = recoveryTracker();
  const step = (tick, jobs, lost) => update({ ...initial, tick, settlement: { ...board, jobs, lost } });
  assert.equal(step(0, [farm, mill]).length, 0);
  const blocked = { ...farm, crew: { ...crew, blocked: 1 } };
  const sheltered = { ...mill, crew: { ...crew, sheltered: 1 } };
  assert.deepEqual(step(20, [blocked, sheltered]).map(row => row.id), [2, 1]);
  assert.deepEqual(step(40, [blocked], [2]).map(row => row.rank), [2, 3]);
  assert.match(step(60, [farm])[0].title, /伐木/);
  assert.equal(step(80, [farm, { ...mill, id: 55 }]).length, 0);
  assert.equal(step(100, []).length, 0);
  assert.equal(update(initial, true).length, 0);
});

test('movement is a verified change of residence, not a teleport or a guaranteed shorter path', () => {
  const moveIn = { origin: old, home: house, job: [2, ...mill.at] };
  const move = movement({ ...board, moveIn });
  assert.equal(move.links.length, 3);
  assert.match(move.text, /直线距离.*人仍在原处/);
  assert.equal(movement({ ...board, moveIn, homes: [house] }), undefined);
  assert.equal(movement({ ...board, moveIn, jobs: [farm] }), undefined);
  assert.equal(district(board, old), '东市口');
});

test('a receipt belongs to an actual unloading site and only its known latest beneficiaries', () => {
  const row = { tick: 440, buildingId: 44, home: 43, benefit: 'upgrade', steps: 6, advancedTicks: 10 };
  const state = { ...initial, settlement: { ...board, receipts: [row, { ...row, tick: 400, home: 42 }] } };
  assert.deepEqual(homeBenefits(state, 99), []);
  assert.deepEqual(homeBenefits(state, 44).map(b => b.summary), ['沿街 6 格 · 扩建 +0.5 秒']);
  assert.equal(homeBenefits({ ...state, tps: 30 }, 44)[0].summary, '沿街 6 格 · 扩建 约 +0.33 秒');
  state.selection = [{ entityId: 44, ownerId: 0 }];
  state.actions = [{ id: 'exchange/44/buy/wood' }];
  assert.deepEqual(marketPlan(state).point, [15, 6]);
  state.settlement.receipts = [];
  assert.match(marketPlan(state).text, /现货不算跑商/);
});

test('placement shows only valid footprint effects; an existing market is not counted twice', () => {
  const tool = { building: 'house', tags: ['house'], point: [4, 4], size: [2, 2] };
  assert.equal(siteImpact(initial, tool), '有防护 · 市场外');
  assert.equal(siteImpact(initial, { ...tool, point: [15, 4] }), '防护外 · 有市场');
  assert.match(placementPlan(initial, { ...tool, tags: ['market'] }).note, /新覆盖 1 座/);
  assert.equal(siteImpact(initial, { ...tool, issue: 'blocked' }), '');
  const state = { ...initial, civMechanics: { ward: { gridSizeTiles: 12, combinations: [
    { id: 'artisan_quarter', requiredTags: ['house', 'market'] }] } }, mechanics: {
    wards: [{ tileX: 0, tileY: 0, combinations: [{ id: 'artisan_quarter', matchedTags: ['market'] }] }] } };
  assert.match(siteImpact(state, { ...tool, point: [12, 4] }), /凑齐匠作坊/);
  assert.match(siteImpact(state, { ...tool, point: [13, 4] }), /还需市场/);
  const ward = state.mechanics.wards[0];
  ward.buildingCount = 6;
  state.settlement = { ...state.settlement, wardLimit: 5 };
  assert.match(siteImpact(state, tool), /凑齐匠作坊/); // the cap does not suppress a combo
  ward.combinations[0] = { id: 'artisan_quarter', requiredTags: ['house', 'market'], matchedTags: ['house', 'market'] };
  assert.match(siteImpact(state, tool), /满额/);
  assert.match(wardReadout(ward, 5), /5 座计税.*1 座超额/);
  assert.doesNotMatch(wardReadout(ward), /超额/);
  assert.match(wardReadout({ buildingCount: 0 }, 5), /暂无/);
  assert.match(firstGain(state).text, /堵路.*不会取消组合/);
  assert.equal(clock(400, { tps: 10 }), '00:40');
});

test('a cold furnace needs wood; route to the actual mill, not an invented charcoal store', () => {
  const foundry = { entityId: 6, connectedArmory: true, status: 'waiting_charcoal', arms: 0 };
  const state = { ...initial, settlement: { ...board, jobs: [{ ...mill, slots: 0, assigned: 0 }] },
    mechanics: { chain: { foundries: [foundry], arms: 0 }, patents: { researched: 2 } },
    places: { 6: [12, 5] }, civMechanics: { patent: { pointsPerTech: 4, bonusPerPriorTech: 2 }, chain: { woodPerBatch: 3 } } };
  const advice = () => realmAdvice(state)[0];
  assert.match(advice().text, /3 木材.*开放岗位/);
  assert.deepEqual(advice().point, [6, 4]);
  state.settlement.jobs[0] = { ...mill, stopReason: 'blocked' };
  assert.match(advice().text, /两段路/);
  state.settlement.jobs.push({ ...mill, at: [7000, 4000], id: 17, crew: { hauling: 1 } });
  assert.match(advice().text, /送入库/);
  assert.deepEqual(advice().point, [7, 4]);
  state.settlement.jobs = [];
  assert.match(advice().text, /市场买木/);
  assert.deepEqual(advice().point, [12, 5]);
  foundry.status = 'smelting';
  assert.ok(!advice());
  assert.match(firstGain(state).text, /8 专利/);
});
