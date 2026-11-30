import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { history, digest } from './blackwood-source.mjs';

// Exercise the bundled historical Worker through the same messages as the old
// client. Its clock is paused by init_replay; each step_ticks message completes
// one authoritative tick. No GPU, UI scheduling or serialization is timed here.
export async function resumeWorker(recording, onState, count) {
  const assets = join(history, 'old-game/assets');
  const html = await readFile(join(assets, '../index.html'), 'utf8');
  const entry = html.match(/src="\/assets\/([^"/]+\.js)"/)?.[1];
  if (!entry) throw Error('Build the pinned production reference with bench/build-reference.mjs');
  const page = await readFile(join(assets, entry), 'utf8');
  const worker = page.match(/sim\.worker-[\w-]+\.js/)?.[0];
  if (!worker) throw Error('Production page does not reference a simulation Worker');
  const path = join(assets, worker);
  const sourceHash = digest(await readFile(path));
  const timers = new Set();
  const previousSelf = globalThis.self;
  let frame, replay, failure;
  const observer = {
    setInterval(fn, ms) { const handle = setInterval(fn, ms); timers.add(handle); return handle; },
    setTimeout, clearTimeout,
    postMessage(message) {
      if (message.type === 'error') failure = new Error(message.message);
      if (message.type === 'ready' || message.type === 'snapshot') frame = message.snapshot;
      if (message.type === 'replay') replay = message.replay;
    },
  };
  globalThis.self = observer;
  try {
    await import(pathToFileURL(path).href);
    function send(message) {
      observer.onmessage({data: message});
      if (failure) throw failure;
    }
    send({type:'init_replay', replay:recording, resume:true});
    if (frame?.tick !== recording.finalTick) throw Error('Old worker failed to restore the recording');
    const initialHash = frame.stateHash;
    for (let index = 0; index < count; index++) {
      send({type:'step_ticks', ticks:1});
      if (frame.tick !== recording.finalTick + index + 1) throw Error('Noncontiguous old Worker tick ' + frame.tick);
      onState(frame.tick, frame.stateHash);
    }
    send({type:'export_replay', requestId:1});
    if (!replay || replay.finalTick !== frame.tick) throw Error('Historical Worker replay export failed');
    return { workerBundle:worker, workerSha256:sourceHash, initialHash,
      resumedOrders:replay.commandLog.filter(row => row.tick >= recording.finalTick) };
  } finally {
    for (const timer of timers) clearInterval(timer);
    if (previousSelf === undefined) delete globalThis.self;
    else globalThis.self = previousSelf;
  }
}
