import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { digest, persist, repo, replayFile, revision } from './blackwood-source.mjs';

const root = process.argv[2] ?? join(repo, 'empire-native/local/live-audit');
const actualPath = process.argv[3] ?? join(root, 'host.ndjson');
const outputPath = process.argv[4] ?? join(root,'parity.json');
const json = async file => JSON.parse(await readFile(file));
const recordingBytes = await readFile(replayFile), recording = JSON.parse(recordingBytes);
const expectedMeta = await json(join(root,'reference.json'));
const actualMeta = await json(actualPath + '.summary.json');
const expectedBytes = await readFile(join(root,'reference.ndjson'));
const actualBytes = await readFile(actualPath);
const lines = data => data.toString('utf8').trimEnd().split(/\r?\n/).map(line => JSON.parse(line));
const expected = lines(expectedBytes), actual = lines(actualBytes);
const end = expectedMeta.liveRange[1];
const problems = [];
function check(value, message) { if (!value) problems.push(message); }
check(expectedMeta.revision === revision && actualMeta.revision === revision, 'Wrong simulation revision');
check(expectedMeta.recordingSha256 === digest(recordingBytes) && actualMeta.replaySha256 === digest(recordingBytes), 'Wrong recording');
check(digest(expectedBytes) === expectedMeta.seriesSha256, 'Invalid reference series checksum');
check(expected.length === end + 1 && actual.length === end + 1, 'Wrong number of boundary samples');
check(isDeepStrictEqual(expectedMeta.checkpoints, recording.checksums), 'Reference replay did not reproduce its anchors');
check(isDeepStrictEqual(actualMeta.checkpoints, recording.checksums), 'Live simulation did not reproduce the original replay checkpoints');
check(actualMeta.matchingCommands && actualMeta.regeneratedCommandBundles === recording.commandLog.length, 'AI command log mismatch');
if (actualMeta.resumedOrders) check(isDeepStrictEqual(expectedMeta.resumedOrders,actualMeta.resumedOrders), 'Live continuation command log mismatch');
let firstMismatch = null;
let matched = 0;
function valid(row, i) {
  return row && row.tick === i && Number.isInteger(row.stateHash) && row.stateHash >= 0 && row.stateHash <= 0xffffffff;
}
const range = Math.max(expected.length, actual.length);
for (let i = 0; i < range; i++) {
  const a = expected[i], b = actual[i];
  if (valid(a,i) && valid(b,i) && a.stateHash === b.stateHash) { matched++; continue; }
  if (!firstMismatch) firstMismatch = {expectedTick:i, old:a??null, live:b??null};
}
check(!firstMismatch, 'At least one boundary diverged');
const output = {
  revision, replaySha256:digest(recordingBytes), passed:problems.length===0, problems, firstMismatch,
  matchedBoundaryCount:matched, expectedBoundaryCount:expected.length, actualBoundaryCount:actual.length,
  coveredTicks:[0,end], recordedTicks:[0,recording.finalTick], activeAiContinuation:[recording.finalTick+1,end],
  archiveCheckpoints:recording.checksums.length, commandBundles:recording.commandLog.length,
  continuedOrdinaryAiCommandBundles:expectedMeta.resumedOrders.length,
  continuedOrdersCompared:Array.isArray(actualMeta.resumedOrders),
  hashes:{initial:expected.at(0).stateHash, resume:expected[recording.finalTick].stateHash, last:expected.at(-1).stateHash},
  sha256:{expected:digest(expectedBytes), actual:digest(actualBytes)},
};
await persist(outputPath, JSON.stringify(output,null,2)+'\n');
console.log(JSON.stringify(output));
if (!output.passed) process.exitCode = 1;
