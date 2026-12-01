import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, existsSync, unlinkSync, rmdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createInterface } from 'node:readline';
import { performance } from 'node:perf_hooks';

const root = fileURLToPath(new URL('../../', import.meta.url));
const options = new Map();
for (let i = 2; i < process.argv.length; i += 2) {
  const name = process.argv[i], value = process.argv[i+1];
  if (!['--template','--seed','--width','--height','--players','--repeat'].includes(name) || value === undefined)
    throw new Error(`Unknown or incomplete option ${name}`);
  options.set(name, value);
}
function run(command, args) {
  const result = spawnSync(command, args, { cwd:root, encoding:'utf8', stdio:['ignore','pipe','inherit'] });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${command} exited ${result.status}`);
  return result.stdout;
}
function firstDifference(a,b,path='$') {
  if (a === b) return undefined;
  if (a === null || b === null || typeof a !== 'object' || typeof b !== 'object' ||
      Array.isArray(a) !== Array.isArray(b)) return {path,ts:a,rust:b};
  if (Array.isArray(a)) {
    for (let i=0; i<Math.min(a.length,b.length);i++) {
      const delta = firstDifference(a[i], b[i], path+'['+i+']'); if (delta) return delta;
    }
    if (a.length !== b.length) return {path:path+'.length',ts:a.length,rust:b.length};
    return undefined;
  }
  for (const k of [...new Set([...Object.keys(a), ...Object.keys(b)])]) {
    if (!Object.hasOwn(a,k) || !Object.hasOwn(b,k)) return {path:path+'.'+k,ts:a[k],rust:b[k]};
    const delta = firstDifference(a[k],b[k],path+'.'+k); if (delta) return delta;
  }
}
const tsc = resolve(root,'node_modules/typescript/bin/tsc');
run(process.execPath,[tsc,'-b','packages/sim']);
const { compiledRegistry } = await import('./content.mjs');
const { generateStarterMap } = await import('../../packages/sim/dist/index.js');
const registry = compiledRegistry();
const templates = registry.mapTemplates.filter(t=>!options.has('--template') || t.id===options.get('--template'));
if (!templates.length) throw new Error('Requested template is absent from compiled registry');
const seeds = options.has('--seed') ? [Number(options.get('--seed'))] : [0, 1, 42, -17, 4294967295];
const rosters = [2,3,4,6,8], configs = [];
for (const t of templates) {
  for (const [i,seed] of seeds.entries()) {
    const args = {templateId:t.id,seed,width:Number(options.get('--width') ?? t.defaultSizeTiles),
      height:Number(options.get('--height') ?? t.defaultSizeTiles),playerCount:Number(options.get('--players') ?? rosters[i])};
    const repeat = Number(options.get('--repeat') ?? 1);
    if (!Number.isInteger(repeat) || repeat < 1) throw new Error('repeat must be a positive integer');
    for (let k=0;k<repeat;k++) configs.push(args);
  }
}
const build = run(process.execPath,['tools/build-cache/cargo.mjs','build','--release','-p','empire-sim','--example','map-parity',
  '--jobs','6','--message-format=json']);
const bin = build.trim().split('\n').map(line=>JSON.parse(line)).find(m=>m.target?.name==='map-parity' && m.executable)?.executable;
if (!bin) throw new Error('Cargo did not report the map-parity executable');
const temp = mkdtempSync(join(tmpdir(),'empire-map-parity-'));
const input = join(temp,'registry.json');
let child;
try {
  writeFileSync(input, JSON.stringify(registry));
  child = spawn(bin,[input],{cwd:root,stdio:['pipe','pipe','inherit'],windowsHide:true});
  const finished = new Promise((ok,fail)=>{child.on('error',fail);child.on('exit',(code,signal)=>ok(code??signal));});
  const lines = createInterface({input:child.stdout,crlfDelay:Infinity})[Symbol.asyncIterator]();
  let checked=0;
  // Each request waits for both runs. Neither implementation competes for a CPU
  // with the other while timing its map, or reads its counterpart's map as input.
  const rows = [];
  for (const c of configs) {
    const tsStart = performance.now(); const ts = generateStarterMap(c); const tsMs = performance.now()-tsStart;
    child.stdin.write(JSON.stringify(c)+'\n');
    const line = await lines.next();
    if (line.done) throw new Error(`Rust exited before generating ${JSON.stringify(c)}`);
    const {micros,map} = JSON.parse(line.value);
    const delta = firstDifference(ts,map);
    if (delta) throw new Error(`${JSON.stringify(c)} ${delta.path}: TS=${JSON.stringify(delta.ts)}, Rust=${JSON.stringify(delta.rust)}`);
    rows.push({template:c.templateId,seed:c.seed,width:c.width,height:c.height,players:c.playerCount,tsMs,rustMs:micros/1000});
    console.log(`${++checked}/${configs.length} ${c.templateId} seed=${c.seed} ${c.width}x${c.height} p=${c.playerCount} TS=${tsMs.toFixed(2)}ms Rust=${(micros/1000).toFixed(2)}ms`);
  }
  child.stdin.end();const status=await finished;if(status!==0) throw new Error(`Rust exited ${status}`);
  const median = (vs) => {const xs=[...vs].sort((a,b)=>a-b),m=xs.length>>1;return xs.length%2?xs[m]:(xs[m-1]+xs[m])/2;};
  console.log(JSON.stringify({maps:checked,tsMedianMs:median(rows.map(r=>r.tsMs)),rustMedianMs:median(rows.map(r=>r.rustMs))}));
} finally {
  child?.stdin.destroy();
  if (child && child.exitCode === null && child.signalCode === null) child.kill();
  if (existsSync(input)) unlinkSync(input);
  rmdirSync(temp);
}
