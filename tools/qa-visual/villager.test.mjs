import assert from 'node:assert/strict';
import test from 'node:test';
import { readGatherResult } from './villager.mjs';

const plan = { viewer: 0, idle: [{ id: 4, carried: 1 }], target: 21, defId: 'berry_bush', sequence: 0 };
function feedback({ order = {}, worker = {}, tick = 14, status = '采集中', load = '2 食物' } = {}) {
  const battlefield = {
    lastGather: { sequence: 1, tick: 10, playerId: 0, entityIds: [4], resourceEntityId: 21, ...order },
    snapshot: { tick, entities: [{ id: 4, carryAmount: 2, carryType: 'food', action: 'gathering', interactTargetId: 21, ...worker }] },
  };
  const panel = { querySelector: selector => ({ textContent: selector.includes('sel-status-line') ? status : load }) };
  return readGatherResult(plan, battlefield, panel);
}

test('gathering requires a new command and a later sim tick from the same villager on the clicked resource', () => {
  assert.equal(feedback().actual.worker, 4);
  assert.equal(feedback({ order: { sequence: 0 } }).actual, undefined);
  assert.equal(feedback({ order: { entityIds: [6] } }).actual, undefined);
  assert.equal(feedback({ order: { playerId: 1 } }).actual, undefined);
  assert.equal(feedback({ order: { resourceEntityId: 18 } }).actual, undefined);
  assert.equal(feedback({ tick: 10 }).actual, undefined);
  assert.equal(feedback({ worker: { interactTargetId: 18 } }).actual, undefined);
});

test('acknowledging a click or showing a stale HUD cannot substitute for harvesting', () => {
  assert.equal(feedback({ worker: { action: 'moving' } }).actual, undefined);
  assert.equal(feedback({ worker: { carryAmount: 1 } }).actual, undefined);
  assert.equal(feedback({ worker: { carryType: undefined } }).actual, undefined);
  assert.equal(feedback({ status: '移动中' }).actual, undefined);
  assert.equal(feedback({ load: '' }).actual, undefined);
  assert.equal(feedback({ load: '1 食物' }).actual, undefined);
  assert.equal(feedback({ load: '2 木材' }).actual, undefined);
});
