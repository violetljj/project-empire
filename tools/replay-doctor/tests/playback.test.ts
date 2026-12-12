import { expect, it } from 'vitest';
import { compare, firstChangedOrder, inspectRecording, prepare, verify } from '../src/playback.js';
import { fixture } from '../src/self-test.js';

it('captures the first failed checkpoint in place and still checks later and duplicate checkpoints', async () => {
  const base = fixture('none'), other = fixture('temporary');
  const bad = { ...base.doc, checksums: [
    base.checks[0], { ...base.checks[1], stateHash: 7 }, base.checks[1], { ...base.checks[3], stateHash: 9 },
  ] };
  const contexts: number[][] = [];
  const result = await inspectRecording(bad, (engine, _rec, tick, previous) => {
    contexts.push([engine.tick, tick, previous!]);
  });
  expect(contexts).toEqual([[101, 100, 0]]);
  expect(result.verified).toMatchObject({ checked: 4, mismatches: 2, first: { tick: 100, previous: 0 } });
  expect(result.verified).toEqual(verify(prepare(bad)));
  const compared = compare(result.rec, other);
  expect(firstChangedOrder(result.rec, other)).toMatchObject({ tick: 137, slot: 0, right: { type: 'debug_set_flags' } });
  expect(firstChangedOrder(result.rec, result.rec)).toBeUndefined();
  expect(compared.verifiedA).toEqual(result.verified);
  expect(compared.split).toMatchObject({ tick: 137, reproduced: true });
});
