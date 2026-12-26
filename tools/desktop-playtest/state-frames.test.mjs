import test from 'node:test';
import assert from 'node:assert/strict';
import { stateFrames } from '../../crates/empire-hud/src/webview/web/state-frames.js';

test('the current field card replaces prices, clears missing offers and restores the reference', () => {
  const sent = [];
  const channel = stateFrames(value => sent.push(value));
  channel.listen();
  const original = {
    type: 'state', tick: 19, playerId: 2, places: { 33: [12, 5] },
    actions: [{ id: 'train', enabled: true, cost: 18 }], note: '可行',
  };
  channel.read(original);
  const replacement = channel.read({
    type: 'state_patch', diff: [19, { tick: 20, places: null, actions: [{ id: 'train', enabled: false }] }, ['note']],
  });
  assert.deepEqual(replacement, {
    type: 'state', tick: 20, playerId: 2, places: null, actions: [{ id: 'train', enabled: false }],
  });
  // Skip a packet. An omitted field returns to the reference, not to the last patch.
  assert.deepEqual(channel.read({ type: 'state_patch', diff: [19, { tick: 27 }, []] }),
    { ...original, tick: 27 });
  assert.deepEqual(sent, [{ type: 'state_stream' }]);
});

test('a new page asks for a whole snapshot once; it never renders an orphan patch', () => {
  const sent = [];
  const channel = stateFrames(message => sent.push(message));
  const old = { type: 'state_patch', diff: [3, { tick: 7 }, []] };
  assert.equal(channel.read(old), null);
  assert.equal(channel.read(old), null);
  assert.equal(sent.length, 1);
  channel.read({ type: 'state', tick: 17, playerId: 2 });
  assert.equal(channel.read(old), null);
  assert.equal(sent.length, 2);
  const next = { type: 'state', tick: 21, playerId: 3 };
  channel.read(next);
  assert.deepEqual(channel.read({ type: 'state_patch', diff: [21, { tick: 24 }, []] }), { ...next, tick: 24 });
});
