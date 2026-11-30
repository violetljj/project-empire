import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { digest, pinnedReplay, persist, repo, replayFile, revision } from './blackwood-source.mjs';
import { resumeWorker } from './oracle-worker.mjs';

const recordingBytes = await readFile(replayFile);
const recording = JSON.parse(recordingBytes);
const directory = process.argv[2] ?? join(repo, 'empire-native/local/live-audit');
const continuation = 160;
const { openReplay } = await pinnedReplay();
const playback = await openReplay(recording, false);
const engine = playback.engine;
const samples = [];
const record = (tick, stateHash) => {
  if (!Number.isInteger(stateHash) || tick !== samples.length) throw Error('Invalid hash or tick ' + tick);
  samples.push({tick, stateHash});
};
record(engine.tick, engine.computeStateHash());
while (engine.tick < recording.finalTick) {
  playback.step();
  record(engine.tick, engine.computeStateHash());
  if (engine.tick % 1000 === 0) console.log('Recorded old boundary', engine.tick);
}
playback.verifyChecksums();
const anchors = engine.exportReplay().checksums;
const atResume = samples.at(-1).stateHash;
console.log('Restored command-log playback through tick', engine.tick, 'hash', atResume, 'anchors', anchors.length);

await persist(join(directory, 'archive.ndjson'), samples.map(row => JSON.stringify(row)).join('\n') + '\n');
const resumed = await resumeWorker(recording, record, continuation);
if (resumed.initialHash !== atResume) throw Error('Playback and resume paths diverge at the recording boundary');
const rows = samples.map(row => JSON.stringify(row)).join('\n') + '\n';
const output = join(directory, 'reference.ndjson');
await persist(output, rows);
const meta = {
  revision, recordingSha256:digest(recordingBytes), seriesSha256:digest(rows),
  map:recording.mapTemplateId, seed:recording.seed,
  archiveRange:[0,recording.finalTick], liveRange:[recording.finalTick+1,recording.finalTick+continuation],
  method:'Tick boundary before next dispatch. Archive uses the historical ReplayRuntime replaying logged commands. Continuation runs the production Worker with init_replay({resume:true}) and one step_ticks per sample.',
  anchorTiming:'Original replay checksum is captured after systems and before incrementing engine.tick; compare against generated replay checkpoints, separately from boundary hashes.',
  checkpoints:anchors, anchorCount:anchors.length, hashAtZero:samples[0].stateHash,
  hashAtResume:atResume, finalStateHash:samples.at(-1).stateHash, ...resumed,
};
await persist(join(directory,'reference.json'), JSON.stringify(meta,null,2)+'\n');
console.log(JSON.stringify({output,samples:samples.length,head:meta.hashAtZero,atResume,tail:meta.finalStateHash,
  seriesSha256:meta.seriesSha256,ordinaryAiCommandBundles:resumed.resumedOrders.length}));
