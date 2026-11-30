// Scan the shipping player's fog-filtered projection, including births/deaths,
// using the same checked runtime and replay as the Windows viewer.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { readFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { parseArgs } from 'node:util';
import { digest, persist, replayFile } from '../bench/blackwood-source.mjs';

const {values} = parseArgs({options:{
  scene:{type:'string'}, runtime:{type:'string'}, reference:{type:'string'},
  out:{type:'string'}, discover:{type:'boolean',default:false}, ledger:{type:'string'},
}});
if (!values.scene || !values.out || (!values.ledger && (!values.runtime || !values.reference))) {
  throw Error('Use --scene DIR --out FILE with --runtime DIR --reference reference.ndjson or --ledger prior-audit.json');
}
const bits=await readFile(join(values.scene,'scene.json'));
const scene=JSON.parse(bits);
const templates=new Set(scene.live.templates.map(model=>model.id));

async function observe() {
  const runtime=resolve(values.runtime);
  const reference=await readFile(values.reference);
  const states=reference.toString().trimEnd().split(/\r?\n/).map(line=>JSON.parse(line));
  const endTick=states.at(-1).tick;
  if (states[0].tick!==0 || endTick!==7340 || states.length!==endTick+1) {
    throw Error('Expected the 7341 historical tick boundaries for this fixture');
  }
  const child=spawn(join(runtime,'node.exe'),[join(runtime,'host.mjs'),'--start-tick','0'],{
    windowsHide:true,stdio:['pipe','pipe','inherit'],
  });
  const closed=once(child,'close');
  const lines=createInterface({input:child.stdout,crlfDelay:Infinity});
  const roster=new Map(), observed=new Map(), batches=[];
  let boundary=0, replaySha256, revision, lastCounts;
  try {
    for await (const line of lines) {
      const record=JSON.parse(line);
      if (record.tick!==boundary || states[boundary]?.tick!==boundary ||
          record.stateHash!==states[boundary].stateHash) throw Error('Hash or boundary mismatch at '+boundary);
      if (boundary===0) {
        replaySha256=record.replaySha256; revision=record.revision;
        if (revision!==scene.sourceRevision || record.type!=='ready') throw Error('Unexpected live runtime');
      }
      const {entities,removed}=record.snapshot;
      for (const id of removed) {
        const old=roster.get(id);
        if (!old) throw Error('Removing missing live entity '+id);
        observed.get(old).count--; roster.delete(id);
      }
      for (const e of entities) {
        const model=e.model || '<unmapped:'+e.defId+'>';
        if (roster.get(e.id)===model) continue;
        const old=roster.get(e.id);
        if (old) observed.get(old).count--;
        roster.set(e.id,model);
        if (!observed.has(model)) observed.set(model,{id:model,first:boundary,last:boundary,count:0,peak:0});
        observed.get(model).count++;
      }
      const counts=[];
      for (const m of observed.values()) {
        if (!m.count) continue;
        m.last=boundary; m.peak=Math.max(m.count,m.peak);
        counts.push([m.id,m.count]);
      }
      // Store changes in the per-model counts. The audit can be applied to a
      // rebuilt asset catalog without launching the simulator a second time.
      const compact=JSON.stringify(counts);
      if (compact!==lastCounts) {batches.push({tick:boundary,counts});lastCounts=compact;}
      if (boundary===endTick) {child.stdin.end('{"op":"quit"}\n');break;}
      if (boundary%128===0) child.stdin.write(JSON.stringify({op:'step',count:Math.min(128,endTick-boundary)})+'\n');
      boundary++;
    }
    if (boundary!==endTick) throw Error('Incomplete live model audit ending at '+boundary);
    const [code]=await closed;
    if (code!==0) throw Error('Live host failed with '+code);
    return {revision,replaySha256,referenceSha256:digest(reference),firstTick:0,lastTick:endTick,
      verifiedHashes:states.length,models:[...observed.values()].map(({count,...m})=>m),batches};
  } finally {
    lines.close();
    if (child.exitCode===null && child.signalCode===null) {child.kill();await closed.catch(()=>{});}
  }
}
const ledger=values.ledger ? JSON.parse(await readFile(values.ledger)).ledger : await observe();
if (ledger.revision!==scene.sourceRevision || ledger.replaySha256!==digest(await readFile(replayFile)) ||
    ledger.firstTick!==0 || ledger.lastTick!==7340 ||
    ledger.verifiedHashes!==7341) throw Error('Model ledger and scene disagree');
const missing=ledger.models.filter(m=>!templates.has(m.id));
let maxMissing=0,ticksWithMissing=0,firstMissing=null,lastMissing=null;
ledger.batches.forEach((batch,index)=>{
  const end=(ledger.batches[index+1]?.tick??(ledger.lastTick+1))-1;
  const count=batch.counts.reduce((sum,[id,n])=>sum+(templates.has(id)?0:n),0);
  if (count) {
    firstMissing??=batch.tick; lastMissing=end;
    maxMissing=Math.max(maxMissing,count);ticksWithMissing+=end-batch.tick+1;
  }
});
const result={sceneSha256:digest(bits),catalogSize:templates.size,modelTypes:ledger.models.length,
  maxMissing,ticksWithMissing,firstMissing,lastMissing,missing};
await persist(resolve(values.out),JSON.stringify({result,ledger})+'\n');
console.log(JSON.stringify(result));
if (missing.length && !values.discover) process.exitCode=1;
