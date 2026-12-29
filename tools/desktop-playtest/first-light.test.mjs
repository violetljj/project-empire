import test from 'node:test';
import assert from 'node:assert/strict';
import { lessonScene, miniature, siteProgress } from '../../crates/empire-hud/src/webview/web/first-light.js';
import { openingPlan, placementPlan } from '../../crates/empire-hud/src/webview/web/lesson-plan.js';
import { createExpedition } from '../../crates/empire-hud/src/webview/web/lesson-road.js';

const base = {
  playerId: 1, tick: 100, selection: [], resources: { food: 100, wood: 100, gold: 50, stone: 0 },
  actions: [{ id: 'build/farm', kind: 'build', enabled: true, cost: { wood: 60 }, label: '建造农田' }],
};
const built = { built: 100 };
const village = { farm: built, lumber_camp: built, house: built, barracks: { ...built, id: 5, x: 700, y: 800 } };
const soldier = { id: 42, x: 9000, y: 3000, name: '民兵' };

test('the next hint can advance before the previous foundation actually finishes', () => {
  const lesson = { sites: { farm: { built: 27 }, house: built } };
  assert.equal(openingPlan(base, lesson).step, 2);
  assert.deepEqual(siteProgress(lesson), [27, -1, 100, -1]);
  assert.deepEqual(siteProgress({ sites: {} }), [-1,-1,-1,-1]);
  const first = openingPlan(base, { sites: {} });
  assert.equal(lessonScene(first), 'farm');
  assert.equal(first.price, base.actions[0].cost);
  assert.equal(lessonScene(placementPlan(base, { building: 'farm' })), 'place');
  for (const issue of ['blocked', 'outside', 'cliff']) {
    const scene = lessonScene(placementPlan(base, { building: 'farm', issue }));
    assert.equal(scene, issue);
    assert.doesNotMatch(miniature(scene), /dawn-mouse/);
  }
  assert.equal(lessonScene(placementPlan(base, { building: 'farm', issue: 'funds' })), '');
});

test('teach the right mouse button only when our recruit is in the selection', () => {
  const lesson = { sites: village, soldier };
  const shot = selection => lessonScene(openingPlan({ ...base, selection }, lesson));
  assert.equal(shot([]), 'box');
  assert.equal(shot([{ ownerId: 0, entityId: 42 }]), 'box');
  assert.equal(shot([{ ownerId: 1, entityId: 43 }]), 'box');
  assert.equal(shot([{ ownerId: 1, entityId: 42 }]), 'move');
  assert.equal(lessonScene(openingPlan(base, lesson, true)), 'fork');
});

test('never show a destination or payment on the strength of a stale sighting', () => {
  const road = createExpedition();
  const lesson = { sites: village, soldier };
  const state = { ...base, regions: [{ id: 'ford', name: '渡口', captureTile: { x: 4, y: 8 } }],
    settlement: { carts: [[16, 400, 800]] }, harvest: { lastTrip: { tick: 75, cart: 16, resource: 'gold', amount: 36 } } };
  const scene = () => { road.sample(state, lesson); return lessonScene(road.plan(state, lesson)); };
  road.choose('flag', state);
  assert.equal(scene(), 'scout');
  road.choose('trade', state);
  assert.equal(scene(), 'scout');
  state.settlement.destination = [20, 6000, 4000];
  assert.equal(scene(), 'choose-cart');
  state.selection = [{ entityId: 16, ownerId: 1 }];
  assert.equal(scene(), 'dispatch');
  state.tick = state.harvest.lastTrip.tick = 110;
  assert.equal(scene(), 'paid');
  const payment = () => miniature('paid', 'aegis_kingdom', 'dark', '', road.plan(state,lesson).trip);
  assert.match(payment(), />\+36<\/text>/);
  state.harvest.lastTrip.amount = 80;
  state.tick = 112;
  road.sample(state,lesson);
  assert.match(payment(), />\+36<\/text>/);
  assert.doesNotMatch(miniature('return'), /guide-earned|<text/);
  const food = miniature('paid', 'aegis_kingdom', 'dark','',{resource:'food',amount:36,bonusFood:4});
  assert.match(food, />\+40<\/text>/);
  assert.equal(food.match(/<text/g).length,1);
  road.choose('skip', state);
  assert.equal(road.plan(state, lesson), undefined);
});

test('the flag picture distinguishes capturing, real continuous guard time and success', () => {
  const road = createExpedition();
  const lesson = { sites: village, soldier };
  const ford = { id: 'ford', name: '渡口', captureTile: { x: 4, y: 8 },
    capture: { playerId: 1, progressPermille: 480 } };
  const state = { ...base, tps: 20, regions: [ford], flagGuards: { ford: 1 } };
  road.choose('flag', state);
  function read(tick) {
    state.tick = tick;
    road.sample(state, lesson);
    const plan = road.plan(state, lesson);
    return [lessonScene(plan), plan.meter];
  }
  assert.deepEqual(read(100), ['capture', 48]);
  ford.controllerPlayerId = 1;
  assert.deepEqual(read(120), ['hold', 0]);
  assert.deepEqual(read(160), ['hold', 33]);
  state.flagGuards.ford = 0;
  assert.deepEqual(read(180), ['hold', 0]);
  state.flagGuards.ford = 1;
  for (let tick = 200; tick < 320; tick += 40) assert.equal(read(tick)[0], 'hold');
  assert.equal(read(320)[0], 'secured');
});

test('draw only known sites, reusing the current civilisation’s silhouette', () => {
  const draw = (scene, id, civ = 'aegis_kingdom') => miniature(scene, civ, 'dark', id);
  assert.notEqual(draw('house', 'house'), draw('house', 'house', 'xuanyao_dynasty'));
  assert.match(draw('work', 'barracks'), /dawn-built/);
  assert.equal(draw('work', 'unknown'), '');
  for (const scene of ['farm', 'lumber_camp', 'train', 'box', 'move', 'fork', 'scout', 'capture',
    'contested', 'hold', 'secured', 'upgrade', 'market', 'choose-cart', 'dispatch', 'escort', 'convoy', 'jam', 'return', 'paid']) {
    const image = draw(scene);
    assert.match(image, /^<svg /);
    assert.doesNotMatch(image, /undefined|NaN|<text|<foreignObject|<image|radialGradient/);
  }
});
