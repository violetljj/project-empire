import test from 'node:test';
import assert from 'node:assert/strict';
import './observer/notes.js';
import './observer/letters.js';

const { schema, readLink, invitation, merge, clean, group, elapsed } = globalThis.FieldLetters;
const version = {
  revision: '1'.repeat(40), dirty: false, executableSha256: '2'.repeat(64),
  payloadSha256: '3'.repeat(64), sourceSha256: '4'.repeat(64),
};
const one = {
  code: 'T-01', build: version, cohort: 'city', path: 'regular', when: 'now',
  help: 'alone', nation: 'frostwolf', map: 'twin', topic: 'trade', assigned: true, memory: 'written', recall: '原话样例',
  response: 'absent', detail: '',
};
const two = { ...one, when: 'later', topic: 'place', memory: 'lost', recall: '' };
const bundle = (...letters) => ({ schema, letters });

test('a prepared player page receives only a prompt number and optional version, never the previous response', () => {
  const href = invitation('recovery', { ...version, code: 'omit', quote: 'omit' });
  assert.doesNotMatch(href, /omit|recovery/);
  assert.deepEqual(readLink(href.slice(href.indexOf('#'))), { topic: 'recovery', build: version });
  assert.deepEqual(readLink(''), { topic: '', build: null });
  assert.throws(() => readLink('#bad'), /地址/);
  assert.throws(() => readLink('#[-1,null]'), /地址/);
  assert.throws(() => readLink('#[0,{}]'), /version/);
});

test('letters never become scored observations, hide extra fields and preserve nonresponse', () => {
  assert.throws(() => FieldNotes.merge([], bundle(one)), /只接受/);
  assert.throws(() => merge([], { schema: FieldNotes.schema, observations: [one] }), /回信/);
  const saved = clean({ ...one, code: 't-01', alias: 'omit', replay: 'omit', counter: 'omit', train: 'alone' });
  assert.deepEqual(saved, one);
  assert.throws(() => clean({ ...two, recall: '猜测' }), /回答/);
  assert.throws(() => clean({ ...one, recall: ' ' }), /印象/);
  assert.throws(() => clean({ ...one, memory: 'absent' }), /首段/);
  assert.throws(() => clean({ ...one, topic: '__proto__' }), /追问/);
  assert.throws(() => clean({ ...one, code: 'x@y.z' }), /代号/);
  assert.throws(() => clean({ ...two, assigned: false }), /隔局/);
  const skipped = { ...one, assigned: false, topic: '', response: 'pass', detail: '' };
  assert.deepEqual(clean(skipped), skipped);
  assert.throws(() => clean({ ...skipped, response: 'written', detail: '不应写入' }), /追问/);
});

test('separate now and after another game; no false memory links across versions, entrances or assistance', () => {
  const records = merge([], bundle(two, one)).letters;
  const [later, first] = group(records);
  assert.deepEqual(later[0].prior, one);
  assert.equal(first[0].prior, null);
  for (const other of [{ path: 'trial' }, { cohort: 'new' }, { help: 'person' }, { nation: 'steppe' }, { map: 'ford' },
    { build: { ...version, dirty: true } }, { build: null }]) {
    assert.equal(group([{ ...two, ...other }, one])[0][0].prior, null);
  }
  assert.equal(group([{ ...two, build: null }, { ...one, build: null }])[0][0].prior, null);
  assert.equal(group([one, { ...one, assigned: false, code: 'T-02' }]).length, 2);
  assert.equal(merge(records, bundle(two, one)).repeats, 2);
  assert.throws(() => merge(records, bundle({ ...one, code: 'T-02' }, { ...two, help: 'person' })), /不覆盖/);
  assert.equal(records.length, 2);
});

test('the observer clock floors elapsed real seconds and never wraps to an earlier valid time', () => {
  assert.equal(elapsed(0), '00:00');
  assert.equal(elapsed(59999.99), '00:59');
  assert.equal(elapsed(190001), '03:10');
  assert.equal(elapsed(59999999), '999:59');
  for (const bad of [-1, NaN, Infinity, 60000000]) assert.equal(elapsed(bad), null);
});
