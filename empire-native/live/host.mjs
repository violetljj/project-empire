import { createHash } from 'node:crypto';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { once } from 'node:events';
import { parseArgs, isDeepStrictEqual } from 'node:util';
import { Projection } from './projection.mjs';
import { LiveWorld } from './world.mjs';

const { values:args } = parseArgs({options:{
  'start-tick':{type:'string',default:'7180'}, verify:{type:'string'},
  'end-tick':{type:'string',default:'7340'},
}});
const bytes = await readFile(new URL('replay.json',import.meta.url));
const recording = JSON.parse(bytes);
const replaySha256 = createHash('sha256').update(bytes).digest('hex');
const startTick = Number(args['start-tick']);
const endTick = Number(args['end-tick']);
if (!Number.isSafeInteger(startTick) || startTick < 0 || startTick > recording.finalTick) {
  throw Error('start-tick must be a boundary in the recorded match');
}

async function verify(path) {
  if (!Number.isSafeInteger(endTick) || endTick < recording.finalTick) throw Error('end-tick must include the full recording');
  const world = new LiveWorld(recording);
  const lines = [];
  let recordedHash;
  for (let tick=0; tick<=endTick; tick++) {
    const stateHash = world.engine.computeStateHash();
    lines.push(JSON.stringify({...world.status(), stateHash}));
    if (tick===recording.finalTick) recordedHash = stateHash;
    if (tick<endTick) world.step();
  }
  const generated = world.engine.exportReplay();
  // The archive serializes commands as JSON. Optional undefined values on a
  // fresh SimCommand are absent on the wire in the original recording.
  const actual = JSON.parse(JSON.stringify(generated.commandLog.filter(bundle => bundle.tick < recording.finalTick)));
  const firstBundleMismatch = actual.findIndex((b,index) => !isDeepStrictEqual(b,recording.commandLog[index]));
  const expectedChecks = new Map(recording.checksums.map(c => [c.tick,c.stateHash]));
  const checkpoints = generated.checksums.filter(c => expectedChecks.has(c.tick));
  const matchedCheckpoints = checkpoints.filter(c => expectedChecks.get(c.tick)===c.stateHash).length;
  const matchingCommands = actual.length===recording.commandLog.length && firstBundleMismatch===-1;
  const summary = {revision:__SIM_REVISION__, replaySha256, startTick:0, endTick,
    historicalFinalTick:recording.finalTick, historicalBoundaryHash:recordedHash,
    rawStateSamples:lines.length, regeneratedCommandBundles:actual.length,
    recordedCommandBundles:recording.commandLog.length, matchingCommands, firstBundleMismatch,
    mismatch:firstBundleMismatch<0?undefined:{
      expected:recording.commandLog[firstBundleMismatch], actual:actual[firstBundleMismatch]},
    checkpoints, matchedCheckpoints, originalCheckpoints:recording.checksums.length,
    resumedOrders:generated.commandLog.filter(bundle => bundle.tick>=recording.finalTick),
    humanInputs:[...world.inputs.values()].reduce((n,commands)=>n+commands.length,0),
    inputMode:'human seat commands only; all ordinary AI and delegated seats make their own decisions',
    ...world.status()};
  await mkdir(dirname(resolve(path)),{recursive:true});
  await writeFile(path,lines.join('\n')+'\n');
  await writeFile(path+'.summary.json',JSON.stringify(summary,null,2)+'\n');
  if (!matchingCommands || matchedCheckpoints!==recording.checksums.length) throw Error('Original commands or checkpoints diverged; inspect '+path+'.summary.json');
  console.log(`Verified ${lines.length} live boundaries; regenerated ${actual.length} command bundles and matched ${matchedCheckpoints} recorded checkpoints.`);
}

async function respond(value) {
  if (!process.stdout.write(JSON.stringify(value)+'\n')) await once(process.stdout,'drain');
}

async function serve() {
  const world = new LiveWorld(recording);
  for (let i=0; i<startTick; i++) world.step();
  const projection = new Projection(world);
  const frame = (type, started, simMs=0) => {
    const projected = projection.sample();
    return {type,...world.status(), ...projected, simMs, stepMs:performance.now()-started};
  };
  await respond({...frame('ready',performance.now()), revision:__SIM_REVISION__, replaySha256,
    protocol:1, startTick, seats:recording.players, handoffTick:recording.finalTick,
    tps:20, width:world.engine.map.width, height:world.engine.map.height});
  const input = createInterface({input:process.stdin,crlfDelay:Infinity});
  for await (const line of input) {
    const request = JSON.parse(line);
    if (request.op==='quit') {
      input.close();
      process.stdin.destroy();
      break;
    }
    if (request.op!=='step' || !Number.isInteger(request.count) || request.count<1 || request.count>512) {
      throw Error('Expected {"op":"step","count":1..512} or {"op":"quit"}');
    }
    for (let i=0; i<request.count; i++) {
      const start=performance.now();
      if (!world.engine.officialResult) world.step();
      await respond(frame('frame',start,performance.now()-start));
      if (world.engine.officialResult) break;
    }
  }
}

if (args.verify) await verify(args.verify);
else await serve();
