import test from 'node:test';
import assert from 'node:assert/strict';
import { cartWatch, marketPlan } from '../../crates/empire-hud/src/webview/web/city-streets.js';
import { routeRows, settlementText } from '../../crates/empire-hud/src/webview/web/stock.js';

const board = { tps: 20 };
const initial = { tick: 500, playerId: 0, actions: [] };
const cart = [45, 15000, 9000];
const r = { id: 'crossing' };

test('only actual recent receipts split by endpoints, not victory qualification or cargo', () => {
  assert.deepEqual(routeRows(), []);
  assert.deepEqual(routeRows({ route: 32 }), [['商车回款', 32]]);
  const endpoints = { sameCount: 1, crossCount: 1, crossAmount: 75 };
  assert.deepEqual(routeRows({ route: 107, endpoints }),
    [['商车回款', 107], ['两端同区 1 笔', 32], ['两端异区 1 笔', 75]]);
  assert.deepEqual(routeRows({ route: 75, endpoints: { ...endpoints, sameCount: 0 } }),
    [['商车回款 · 两端异区 1 笔', 75]]);
  const paid = { tick: 486, cart: 45, amount: 32, resource: 'gold', bonusFood: 28, crossed: false };
  const state = {
    ...initial, selection: [{ ownerId: 0, entityId: 45 }], regions: [r], harvest: { lastTrip: paid },
    settlement: { ...board, carts: [cart], caravan: { id: 45, loaded: false } },
  };
  assert.match(marketPlan(state).note, /32金、28粮.*两端同区/);
  assert.match(marketPlan(state).text, /多区.*守旗/);
  assert.doesNotMatch(marketPlan({ ...state, regions: [] }).note, /上笔/);
  paid.resource = 'food';
  paid.crossed = true;
  assert.match(marketPlan(state).note, /60粮.*两端异区/);
  assert.match(marketPlan(state).text, /库存/);
  assert.doesNotMatch(marketPlan(state, 6).note, /上笔/);
  assert.doesNotMatch(marketPlan({ ...state, tick: 1687 }).note, /上笔/);
  paid.cart = 46;
  assert.doesNotMatch(marketPlan(state).note, /上笔/);
});

test('linger counts bounded movement only over continuous selected game ticks, not pauses or a save jump', () => {
  const watch = cartWatch();
  const selection = [{ ownerId: 0, entityId: 45 }];
  const state = {
    ...initial, selection, tps: 30,
    settlement: { ...board, carts: [[...cart]], caravan: { id: 45, loaded: false } },
  };
  const sample = (tick, reset = false) => watch({ ...state, tick }, reset);
  assert.equal(sample(0), 0);
  assert.equal(sample(60), 2);
  assert.equal(sample(60), 2);
  state.settlement.carts[0][1] += 1500;
  assert.equal(sample(120), 4);
  assert.equal(marketPlan(state, sample(179)).delayed, undefined);
  assert.match(marketPlan(state, sample(180)).note, /停留 6 秒/);
  state.settlement.carts[0][1] += 600;
  assert.equal(sample(181), 0);
  assert.equal(sample(241), 2);
  state.settlement.caravan.loaded = true;
  assert.equal(sample(242), 0);
  assert.equal(sample(304), 0);
  assert.equal(sample(334), 1);
  assert.equal(sample(335, true), 0);
  assert.equal(sample(300), 0);
  state.selection = [];
  assert.equal(sample(330), 0);
  state.selection = selection;
  assert.equal(sample(360), 0);
  assert.equal(sample(390), 1);
  state.playerId = 1;
  state.selection[0].ownerId = 1;
  assert.equal(sample(400), 0);
});

test('actual price, cap spread, tax, partial fill and refusal stay distinct', () => {
  const record = { action: 'sell', resource: 'wood', units: -100, gold: 61, tax: 8, spread: 1 };
  assert.equal(settlementText(record, { wood: '木材' }), '卖木材 100 · +61 金 · 税 8 · 限价差 1');
  assert.match(settlementText({ ...record, reason: 'stock' }, {}), /余单货物不足/);
  assert.match(settlementText({ ...record, units: 0, reason: 'market' }, {}), /未成交 · 市场已不可用/);
});
