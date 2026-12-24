import test from 'node:test';
import assert from 'node:assert/strict';
import { firstGain, branchCost, encounterHint, raidAdvice, redemptionTip, firstReturnTracker } from '../../crates/empire-hud/src/webview/web/realm-start.js';
import { openingBrief } from '../../crates/empire-hud/src/webview/web/realm-note.js';
import { nextResearch } from '../../crates/empire-hud/src/webview/web/city-tech.js';
import { cityAdvice } from '../../crates/empire-hud/src/webview/web/city-advice.js';
import { fieldPlan } from '../../crates/empire-hud/src/webview/web/guidance.js';

const board = {};
const initial = {
  tick: 500, playerId: 0, resources: { food: 100, gold: 300, wood: 125, stone: 0 },
  selection: [], actions: [], needGaps: [], residentCounts: {}, population: 7, populationCap: 12,
  settlement: board,
};

test('first hunt survives the 90s briefing, highlights a legal hunter and reports the actual return once', () => {
  const state = { ...initial, tick: 7200, age: 'dark', names: { scout: '猎鹰' },
    civMechanics: { capture: { captorDefIds: ['scout'], hpThresholdBps: 1800 },
      stagedBuilding: { stages: [{ captives: 1 }] } },
    mechanics: { temples: [{ entityId: 50, level: 0 }] },
    selection: [{ kind: 'building', ownerId: 0, entityId: 25 }],
    actions: [{ kind: 'train', id: 'train/25/militia' }, { kind: 'train', id: 'train/25/scout', enabled: true }],
    settlement: { hunter: [71, 5000, 8000] } };
  assert.match(openingBrief(state).title, /猎鹰.*俘敌/);
  const plan = fieldPlan(state, cityAdvice(state)[0]);
  assert.match(plan.text, /猎鹰.*18%.*献贡/);
  assert.equal(plan.highlight, state.actions[1]);
  assert.equal(plan.action, undefined, 'no auto-purchase');
  state.actions.pop();
  assert.equal(fieldPlan(state, cityAdvice(state)[0]).title, '从这里征募');
  const update = firstReturnTracker();
  assert.equal(update(state, true), undefined);
  state.mechanics.captives = [{ status: 'escorting', targetEntityId: 71 }];
  assert.match(update(state), /护住归路/);
  assert.equal(update(state), undefined);
  assert.equal(openingBrief(state).escort, true);
  state.mechanics.captives = [{ status: 'held', buildingId: 50 }];
  assert.equal(openingBrief(state).tribute, true);
  assert.match(update(state), /已押回/);
  assert.equal(update(state), undefined);
  assert.equal(update(state, true), undefined, 'loading an existing prisoner is not a delivery');
  state.mechanics.captives = [];
  state.age = 'feudal';
  assert.equal(openingBrief(state), undefined);
});

test('capture instruction follows the visible victim, the escort and the correct temple layer', () => {
  const rule = { capture: { captorDefIds: ['hunter'], hpThresholdBps: 2000 }, stagedBuilding: {
    stages: [{ resources: { food: 80 }, captives: 1 }, { resources: { food: 160 }, captives: 1 }] } };
  const state = { ...initial, age: 'dark', civMechanics: rule, mechanics: { temples: [{ entityId: 50, level: 0 }] },
    settlement: { ...board, hunter: [71, 6000, 8000] }, places: { 71: [10, 9], 50: [9, 8] } };
  assert.deepEqual(firstGain(state).point, [6, 8]);
  assert.match(firstGain(state).text, /不足 20%/);
  const locate = cityAdvice(state)[0];
  assert.equal(locate.firstGain, true);
  assert.equal(locate.label, '定位猎手');
  assert.deepEqual(locate.point, [6, 8]);
  state.settlement.quarry = [81, 33000, 28000];
  assert.deepEqual(firstGain(state).point, [33, 28]);
  state.mechanics.captives = [{ status: 'escorting', targetEntityId: 71 }];
  assert.match(firstGain(state).text, /归路/);
  assert.deepEqual(cityAdvice(state)[0].point, [10, 9]);
  const unavailable = cityAdvice({ ...state, places: {} })[0];
  assert.equal(unavailable.point, undefined);
  assert.equal(unavailable.open, 'realm');
  assert.equal(unavailable.label, '查看神殿');
  state.mechanics.captives = [{ status: 'held', buildingId: 50 }];
  assert.match(firstGain(state).text, /80粮/);
  state.age = 'feudal';
  state.mechanics.temples[0].level++;
  assert.match(firstGain(state).text, /160粮/);
});

test('a delivered tribute opens only the selected temple quote and yields to an ongoing project', () => {
  const rule = { capture: { captorDefIds: ['hunter'], hpThresholdBps: 2000 },
    stagedBuilding: { stages: [{ resources: { food: 80, stone: 40 }, captives: 1 }] } };
  const state = { ...initial, age: 'dark', civMechanics: rule, places: { 1: [13, 13], 2: [44, 24] },
    mechanics: { temples: [{ entityId: 1, level: 0 }, { entityId: 2, level: 0 }],
      captives: [{ status: 'held', buildingId: 2 }] },
    actions: [{ kind: 'train', id: 'train/1/hunter' }] };
  const plan = () => fieldPlan(state, cityAdvice(state)[0]);
  assert.deepEqual(plan().point, state.places[2]);
  state.selection = [{ entityId: 1, ownerId: 0, kind: 'building' }];
  assert.notEqual(plan().open, 'chooser');
  state.selection[0].entityId = 2;
  state.actions.push({ id: 'advance/2/Feudal/temple', kind: 'advance_age', enabled: false });
  assert.equal(plan().open, 'chooser');
  assert.equal(plan().action, undefined);
  assert.match(plan().text, /1 名俘虏、80粮、40石/);
  assert.match(plan().text, /换物资就不够/);
  state.mechanics.captives.push({ status: 'held', buildingId: 1 });
  assert.equal(plan().open, 'chooser', 'do not jump to another ready temple');
  state.mechanics.captives.pop();
  state.mechanics.temples[1].targetAge = 'feudal';
  state.mechanics.captives = [];
  assert.equal(plan().title, '神殿正在加层');
  assert.notEqual(plan().open, 'chooser');
  state.mechanics.temples[1].targetAge = null;
  assert.notEqual(plan().open, 'chooser', 'no tribute after redemption');
});

test('revealing an alternate civilisation describes the actual gate and branch trade-off', () => {
  const r = civMechanics => firstGain({ ...initial, mechanics: {}, civMechanics }).text;
  assert.match(r({ fame: {} }), /累计名望/);
  assert.match(r({ patent: { pointsPerTech: 4, bonusPerPriorTech: 2 }, chain: {} }), /4 专利/);
  assert.match(r({ ward: {} }), /成一坊|同一坊/);
  const state = { ...initial, names: { longbow: '皇家重长弓' }, civMechanics: { ageBranch: {
    transitions: [{ targetAge: 'castle', choices: [
      { id: 'knightly_order', unlockEntityDefIds: ['knight'] },
      { id: 'monastic_order', unlockEntityDefIds: ['longbow'] }] }] } } };
  assert.match(branchCost(state, 'castle', 'knightly_order'), /放弃皇家重长弓/);
  assert.match(encounterHint(['anti_cavalry', 'melee']), /别正面冲/);
});

test('only the actual redemption route quotes a resource reward', () => {
  const state = { civMechanics: { capture: { resourceReward: { food: 70, wood: 0, gold: 45, stone: 35 } } } };
  const payout = () => redemptionTip(state, 'redeem/1/8/resources');
  assert.equal(payout(), '立即获得 70粮、45金、35石。此人不能再献贡。');
  state.civMechanics.capture.resourceReward = { wood: 51 };
  assert.match(payout(), /51木/);
  const labor = redemptionTip(state, 'redeem/1/8/labor');
  assert.doesNotMatch(labor, /51木|立即获得/);
  assert.match(labor, /运回才入库/);
  assert.equal(redemptionTip(state, 'advance/1/Feudal/temple'), undefined);
  assert.equal(redemptionTip(initial, 'redeem/1/8/resources'), undefined);
});

test('the first raid names a real economic target and does not promise fame for capturing a flag', () => {
  const fame = { raidTargetTags: ['economic', 'house'], raidPoints: 8 };
  const opening = () => firstGain({ ...initial, mechanics: {}, civMechanics: { fame } }).text;
  assert.equal(firstGain({ ...initial, mechanics: {}, civMechanics: { fame } }).title, '不造常规市场');
  assert.match(opening(), /打伤敌方工场或住宅 \+8 名望/);
  assert.doesNotMatch(opening(), /旗/);
  fame.raidTargetTags.push('barracks');
  assert.match(opening(), /工场、住宅或兵营 \+8 名望/);
  const ageProgress = { targetAge: 'feudal', current: 8, threshold: 12, sources: [{ kind: 'fame', points: 8 }] };
  const state = { ...initial, mechanics: { ageProgress, fame: { earned: 8, balance: 0 } }, civMechanics: { fame } };
  assert.match(cityAdvice(state)[0].text, /还差 4 名望.*换个目标/);
  fame.raidTargetTags = ['house'];
  fame.raidPoints = 13;
  assert.match(opening(), /敌方住宅 \+13 名望/);
  assert.doesNotMatch(opening(), /工场|兵营/);
  fame.raidPoints = 0;
  assert.doesNotMatch(opening(), /住宅|伐木场|得 0 名望/);
});

test('a disabled technology traces to an actionable precursor without treating base cost as a live quote', () => {
  const make = (id, prior = []) => ({ id, age: 'dark', cost: { wood: 999 }, requiresTechIds: prior, siteIds: ['school'] });
  const techs = [make('a'), make('b', ['a']), make('c', ['b'])];
  const data = { techs, facilities: { school: { name: '学舍', age: 'dark' } } };
  const state = { ...initial, age: 'dark' };
  const completed = new Set(), pending = new Set();
  const records = new Map(techs.map(t => [t.id, t]));
  const plan = () => nextResearch(techs[2], { state, data, records, completed, pending, ages: ['dark', 'feudal'] });
  assert.deepEqual(plan().path, ['c', 'b', 'a']);
  assert.match(plan().text, /先建学舍/);
  Object.assign(data.facilities.school, { at: [7000, 4500], complete: false });
  assert.match(plan().text, /还在施工/);
  data.facilities.school.complete = true;
  assert.deepEqual(plan().point, [7, 4.5]);
  state.actions = [{ id: 'research/7/a', enabled: false, kind: 'research', cost: { wood: 150 } }];
  assert.match(plan().text, /25木/);
  completed.add('a');
  pending.add('b');
  assert.match(plan().text, /队列/);
  pending.clear();
  techs[0].exclusiveGroup = techs[1].exclusiveGroup = 'x';
  techs[0].displayName = '先修';
  assert.match(plan().text, /先修.*互斥/);
});

function steppe() {
  const targetAge = 'imperial';
  return {
    ...initial, age: 'castle', tps: 20, resources: { food: 690 },
    names: { farm: '农田', lumber_camp: '伐木场' },
    mechanics: { plunderBalance: 135, pastures: [],
      ageProgress: { targetAge, current: 535, threshold: 540,
        sources: [{ kind: 'plunder', points: 135 }, { kind: 'food', points: 400 }] } },
    civMechanics: {
      plunder: {
        rewards: [{ trigger: 'raid_resource', amount: 15, perTargetCooldownTicks: 160, targetDefIds: ['farm', 'lumber_camp'] }],
        ageCosts: [{ targetAge, plunder: 140, resources: { food: 400 } }],
      },
      ageProgress: { transitions: [{ targetAge,
        sources: [{ kind: 'plunder', maxPoints: 140 }, { kind: 'food', maxPoints: 400 }] }] },
    },
  };
}

test('surplus food cannot pay for five missing plunder; use the actual rule, names and match clock', () => {
  const state = steppe();
  state.names = {}; // real opening projection: no enemy building selected
  assert.equal(firstGain(state).text, '打中敌方农田得 15 劫掠。\n留兵守自家伐木场。');
  assert.doesNotMatch(firstGain(state).text, /冷却/);
  assert.match(raidAdvice(state).ledger, /还差 5 劫掠.*农田、伐木场.*15 劫掠.*8 秒/);
  assert.match(cityAdvice(state)[0].text, /还差 5 劫掠.*换一处农田/);
  state.tps = 40;
  state.civMechanics.plunder.rewards[0].amount = 17;
  state.civMechanics.plunder.ageCosts[0].plunder = 145;
  state.names.farm = '麦田';
  assert.match(firstGain(state).text, /打中敌方麦田得 17 劫掠/);
  assert.match(raidAdvice(state).ledger, /还差 10 劫掠.*麦田.*17 劫掠.*4 秒/);
  state.civMechanics.plunder.rewards[0].targetDefIds = ['lumber_camp'];
  assert.match(firstGain(state).text, /打中敌方伐木场得 17 劫掠/);
  assert.doesNotMatch(raidAdvice(state).ledger, /农田|麦田/);
  delete state.mechanics.ageProgress; // no pending requirement published while advancing
  assert.equal(raidAdvice(state), undefined);
  assert.equal(firstGain(state), undefined);
});

test('plunder is spendable, not cumulative; switch to food or the actual price as soon as it suffices', () => {
  const state = steppe();
  const m = state.mechanics;
  m.plunderBalance = 150;
  m.ageProgress.sources[0].points = 140;
  m.ageProgress.sources[1].points = state.resources.food = 110;
  m.ageProgress.current = 250;
  assert.match(raidAdvice(state).ledger, /劫掠已够，还差 290 粮.*先建牧场/);
  m.pastures.push({ livestockCount: 0 });
  assert.match(raidAdvice(state).ledger, /等牧场繁育/);
  m.pastures[0].livestockCount++;
  assert.match(raidAdvice(state).ledger, /选中牧场旁的宰杀点/);
  state.actions = [{ id: 'target/slaughter_1', enabled: true }];
  assert.match(raidAdvice(state).ledger, /宰杀一头/);
  m.ageProgress.sources[1].points = 400;
  m.ageProgress.current = 540;
  state.resources.food = 690;
  assert.match(raidAdvice(state).ledger, /晋升要花 140 劫掠、400粮/);
  assert.doesNotMatch(firstGain(state).text, /宰杀|还差/);
  assert.equal(cityAdvice(state)[0].point, undefined);
  state.settlement = { center: [49, 25000, 21500] };
  const home = cityAdvice(state)[0];
  assert.deepEqual(home.point, [25, 21.5]);
  assert.equal(home.label, '定位城镇中心');
  assert.equal(home.action, undefined);
  assert.doesNotMatch(home.text, /晋升要花|按 H/);
  state.selection = [{ entityId: 49, ownerId: 0 }];
  assert.equal(cityAdvice(state)[0].point, undefined);
  state.actions = [{ kind: 'advance_age', enabled: true }];
  const [ready] = cityAdvice(state);
  assert.equal(ready.open, 'chooser');
  assert.equal(ready.text, '晋升要花 140 劫掠、400粮。');
  assert.doesNotMatch(raidAdvice(state).ledger, /选中城镇中心/);
});
