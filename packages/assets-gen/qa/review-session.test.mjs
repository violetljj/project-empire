import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { guardedReview, sourceId, watchSources } from './review-session.mjs';

const input = name => fileURLToPath(new URL('../blender/v2/authoring/' + name, import.meta.url));

test('review source paths link VAT channels to the correct model, not arbitrary copies', () => {
  for (const dir of ['building-atlases', 'terrain-props', 'desktop']) {
    assert.equal(sourceId(input(dir + '/v2_model.glb')), 'v2_model');
  }
  for (const part of ['positions.png', 'normals.png', 'vat.json']) {
    assert.equal(sourceId(input('desktop/vat/v2_model/' + part)), 'v2_model');
  }
  assert.equal(sourceId(input('desktop/vat/v2_model/preview.png')), undefined);
  assert.equal(sourceId(input('desktop/../../other/v2_model.glb')), undefined);
  assert.equal(sourceId(input('desktop/v2_model.glb.tmp')), undefined);
});

test('every request is revalidated, and equal-length roster drift invalidates even in-flight results', async () => {
  let revision = 'abc';
  let checks = 0, fresh = 0;
  const review = await guardedReview(() => {
    if (++checks === 2) revision = 'xyz';
    return 0;
  }, () => { fresh++; return 1; }, () => [Buffer.from(revision)]);
  assert.equal(await review(['a']), 0);
  assert.equal(await review(['a']), 1);
  revision = 'abc';
  assert.equal(await review(['a']), 1);
  assert.deepEqual([checks, fresh], [2, 2]);
});

test('a save burst is coalesced; closing drains pending paths and releases handlers', async () => {
  const watcher = new EventEmitter();
  watcher.close = () => watcher.emit('close');
  const before = process.listenerCount('SIGINT');
  const batches = [];
  const stopped = watchSources(files => batches.push(files.map(sourceId)), watcher);
  for (const file of ['desktop/v2_horse.glb', 'desktop/v2_horse.glb', 'desktop/v2_horse.glb.tmp', 'terrain-props/v2_rock.glb']) {
    watcher.emit('change', 'rename', file);
  }
  watcher.close();
  await stopped;
  assert.deepEqual(batches, [['v2_horse', 'v2_rock']]);
  assert.equal(process.listenerCount('SIGINT'), before);
});
