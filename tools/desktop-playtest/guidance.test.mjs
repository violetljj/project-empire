import assert from 'node:assert/strict';
import test from 'node:test';
import { cityAdvice } from '../../crates/empire-hud/src/webview/web/city-advice.js';
import { fieldPlan } from '../../crates/empire-hud/src/webview/web/guidance.js';
import { marchTracker, openingPlan, placementPlan } from '../../crates/empire-hud/src/webview/web/lesson-plan.js';

const base = {
  playerId: 0, selection: [], actions: [], resources: { food: 100, wood: 141, gold: 50, stone: 0 },
  residentCounts: { working: 3, idle: 1, hauling: 0, sheltered: 0, drafted: 0 },
  needGaps: [], names: { farm: '农田' }, population: 5, populationCap: 10,
};
const village = {
  farm: { built: 100 }, house: { built: 100 },
  lumber_camp: { built: 100, x: 3700, y: 2000, workers: { assigned: 2, slots: 2 } },
};
const camp = { built: 100, id: 52, x: 6000, y: 8000 };

test('sites can be placed out of order; a missing building or a real shortfall changes the next task', () => {
  const barracks = { id: 'build/barracks', kind: 'build', label: '建造兵营', cost: { wood: 175 }, enabled: false };
  const state = { ...base, actions: [barracks] };
  const plan = sites => openingPlan(state, { sites });
  assert.equal(plan({ house: village.house }).step, 1);
  assert.equal(plan({ farm: { built: 0 }, house: village.house }).step, 2);
  const shortage = plan(village);
  assert.equal(shortage.step, 4);
  assert.match(shortage.title, /34 木材/);
  assert.deepEqual(shortage.point, [3.7, 2]);
  assert.equal(shortage.action, undefined);
  state.resources = { ...base.resources, wood: 180 };
  assert.equal(plan(village).action, undefined); // money alone does not unlock a button
  barracks.enabled = true;
  assert.equal(plan(village).action, barracks);
  assert.equal(plan({ ...village, barracks: { ...camp, built: 99 } }).progress, 99);
  assert.equal(plan({ ...village, barracks: camp }).step, 5);
  assert.equal(plan({ ...village, barracks: camp, house: undefined }).step, 3);
});

test('training is tied to this barracks; switching selection must not suggest paying twice', () => {
  const train = { id: 'train/52/militia', label: '民兵', kind: 'train', enabled: true };
  const plan = (actions, training) => openingPlan({ ...base, actions },
    { sites: { ...village, barracks: { ...camp, training } } });
  assert.equal(plan([{ ...train, id: 'train/99/militia' }]).action, undefined);
  assert.equal(plan([train]).action, train);
  assert.equal(plan([train], 0).action, undefined);
  assert.equal(plan([], 0).progress, 0);
  assert.equal(plan([], 73).progress, 73);
});

test('require both an addressed move and travel by the same soldier; rewind clears the receipt', () => {
  const march = marchTracker();
  const recruit = { id: 41, x: 0, y: 0, move: null };
  assert.equal(march(recruit), false);
  assert.equal(march({ ...recruit, x: 900 }), false);
  const order = { ...recruit, x: 900, move: 9 };
  assert.equal(march(order), false);
  const other = { ...order, id: 42, x: 0 };
  assert.equal(march(other), false);
  assert.equal(march({ ...other, x: 300 }), true);
  assert.equal(march(undefined), true);
  assert.equal(march(other, true), false);
});

test('placement explains the actual issue and clears it when the site becomes legal', () => {
  const plan = issue => placementPlan(base, { building: 'farm', issue });
  assert.match(plan('blocked').text, /受阻/);
  assert.match(plan('outside').text, /界内/);
  assert.match(plan('cliff').text, /太陡/);
  assert.match(plan('funds').text, /库存/);
  assert.match(plan(null).note, /左键放置/);
});

test('regular guide uses the live workplace command, including when priority is already high', () => {
  const high = { id: 'workers/40/priority/high', kind: 'workplace', enabled: true };
  const plan = priority => {
    const state = { ...base, actions: [high], selection: [{ entityId: 40, ownerId: 0, defId: 'farm',
      workers: { assigned: 2, slots: 4, priority }, output: 'slowed', stopReason: 'no_workers' }] };
    return fieldPlan(state, cityAdvice(state)[0]);
  };
  assert.equal(plan('normal').action, high);
  assert.ok(!plan('high').action);
  assert.match(plan('high').text, /2 个空位/);
});

test('civ-specific signpost only points to an enabled command on this seat', () => {
  const site = { id: 'build/sun_pyramid', kind: 'build', enabled: true };
  const state = { ...base, actions: [site], mechanics: { solarPhase: { id: 'dawn' }, temples: [] },
    civMechanics: { stagedBuilding: { buildingDefId: 'sun_pyramid' } } };
  const tip = cityAdvice(state)[0];
  assert.equal(fieldPlan(state, tip).action, site);
  assert.equal(fieldPlan(base, tip).action, undefined);
  site.enabled = false;
  assert.equal(fieldPlan(state, tip).action, undefined);
});

test('a selected home reports its own needs, without offering an unavailable market', () => {
  const house = { ownerId: 0, houseTier: 2, residents: 5, capacity: 5, unmetNeeds: ['market'] };
  const state = { ...base, selection: [house] };
  const market = { id: 'build/market', enabled: true, kind: 'build' };
  assert.equal(fieldPlan(state, {}).action, undefined);
  assert.equal(fieldPlan({ ...state, actions: [market] }, {}).action, market);
  house.unmetNeeds.push('food');
  assert.match(fieldPlan(state, {}).title, /补粮/);
  assert.equal(fieldPlan(state, {}).note, '住户 5 / 5');
});

test('only an active age job at the selected friendly building replaces routine city advice', () => {
  const center = { ownerId: 0, entityId: 49, defId: 'town_center', kind: 'building' };
  const age = { buildingId: 49, item: { kind: 'age', id: 'feudal' } };
  const state = { ...base, selection: [center], productionQueue: [age] };
  const regular = { title: '查看住户需求' };
  assert.match(fieldPlan(state, regular).title, /晋升中.*封建时代/);
  assert.match(fieldPlan(state, regular).text, /不影响晋升进度/);
  assert.equal(fieldPlan(state, { ...regular, key: 'rebuild' }).title, regular.title);
  for (const selection of [[], [center, center], [{ ...center, ownerId: 1 }], [{ ...center, entityId: 50 }]]) {
    assert.equal(fieldPlan({ ...state, selection }, regular).title, regular.title);
  }
  const unit = { buildingId: 49, item: { kind: 'unit', id: 'spearman' } };
  assert.equal(fieldPlan({ ...state, productionQueue: [unit, age] }, regular).title, '新兵训练中');
  assert.equal(fieldPlan({ ...state, productionQueue: [] }, regular).title, regular.title);
});

test('home shortcut follows the current seat settings instead of assuming H', () => {
  const state = { ...base, selection: [{ ownerId: 0, entityId: 120, residentState: 'idle' }] };
  assert.match(fieldPlan(state, {}).note, /H 回城/);
  assert.match(fieldPlan(state, {}, 0, 'F7').note, /F7 回城/);
});

test('a routing unit needs a way out, not instructions to attack', () => {
  const state = { ...base, selection: [{ ownerId: 0, regimentId: 7 }], regiments: [{ id: 7, state: 'routing' }],
    actions: [{ id: 'target/attack_move' }] };
  assert.match(fieldPlan(state, {}).text, /指定撤离方向/);
  state.selection[0].regimentId = 8;
  assert.match(fieldPlan(state, {}).text, /沿途接敌/);
});

test('ordinary military hints yield to an unfavorable engagement and enemy victory clocks', () => {
  const state = { ...base, selection: [{ ownerId: 0, entityId: 12 }], actions: [{ id: 'target/attack_move' }] };
  assert.match(fieldPlan(state, {}).text, /右键/);
  state.engagementForecast = { verdict: 'disadvantage' };
  assert.match(fieldPlan(state, {}).text, /撤回/);
  state.hegemony = { clocks: [{ relation: 'own', economy: 10 }, { relation: 'enemy', diplomacy: 20 }] };
  assert.equal(fieldPlan(state, {}).target, 'hegemony-chip');
  assert.match(fieldPlan(state, {}).text, /控地.*夺旗.*回退/);
});
