import { access, readFile, mkdir, unlink } from 'node:fs/promises';
import { execFile } from 'node:child_process';
import { parseArgs, promisify } from 'node:util';
import { cpus, freemem, totalmem } from 'node:os';
import { join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { launchBrowser } from './benchmark-browser.mjs';
import { history, persist, repo, replayFile, revision } from './blackwood-source.mjs';
import { serveReference } from './reference-server.mjs';

const args=parseArgs({allowPositionals:true,options:{live:{type:'boolean'},out:{type:'string'},clock:{type:'string'}}});
const [label='old-game', rawRounds='3', mode='all']=args.positionals, rounds=Number(rawRounds), exec=promisify(execFile);
const live=!!args.values.live;
const liveClock=args.values.clock??(live?'worker':'camera');
if (!['worker','camera'].includes(liveClock) || (!live && liveClock==='worker')) throw Error('Use --clock camera or --live --clock worker');
if (!['all','photo','film','timing'].includes(mode) || args.positionals.length>3) throw Error('Expected all|photo|film|timing');
if (!['old-game','three-replay'].includes(label)||!Number.isInteger(rounds)||rounds<1||rounds>20) throw Error('Use old-game|three-replay [rounds]');
const full=label==='old-game', output=args.values.out?resolve(args.values.out):join(repo,'empire-native/local',live?'live-comparison':'comparison',label);
if (live && !full) throw Error('--live requires the old-game reference');
if (live && ['all','timing'].includes(mode)) {
  for (let round=1;round<=rounds;round++) {
    const target=join(output,'round-'+round,'run.json');
    if (await access(target).then(()=>true,()=>false)) throw Error('Existing timing run. Choose a fresh --out directory: '+target);
  }
}
const readJson=async path=>JSON.parse(await readFile(path));
const protocol=await readJson(join(history,'protocol.json'));
const setup={live,liveClock,recording:await readJson(replayFile),origin:protocol.camera.origin,path:protocol.camera.path};
const server=await serveReference(join(history,label),full);
const browser=await launchBrowser();
const start=Date.now();
function systemCpu() {
  // Windows GetSystemTimes via Node/libuv; read only at phase boundaries.
  const cores=cpus(),all=cores.reduce((s,c)=>s+Object.values(c.times).reduce((a,b)=>a+b,0),0);
  return {all,idle:cores.reduce((s,c)=>s+c.times.idle,0),model:cores[0].model,count:cores.length};
}
function utilization(a,b) {
  return b.all>a.all ? 100*(1-(b.idle-a.idle)/(b.all-a.all)) : null;
}
async function waitFor(page,predicate,timeout=180000) {
  const deadline=Date.now()+timeout;
  while(Date.now()<deadline){if(await page.evaluate(predicate)) return;await delay(200);}
  const status=await page.evaluate(()=>({doc:document.title,body:document.body.innerText.slice(-400),
    ready:globalThis.empireProbe?.ready,errors:globalThis.empireProbe?.errors,lastTick:globalThis.empireProbe?.lastTick,
    world:!!globalThis.empireProbe?.world,warming:globalThis.empireProbe?.world?.warming}));
  throw Error('Benchmark readiness timed out: '+JSON.stringify(status));
}
function configure(cfg) {
  globalThis.blackwoodSetup=cfg;
  localStorage.setItem('empire.game.preferences',JSON.stringify({graphicsQuality:'high',showFps:true,edgeScroll:false,autosaveMinutes:0}));
  const seats=cfg.recording.players.map((p,i)=>({civId:p.civId,team:Math.floor(i/3),difficulty:'grandmaster',autopilot:i===0}));
  localStorage.setItem('empire.skirmish.last',JSON.stringify({templateId:'blackwood_pass',mapSize:160,matchFormat:'3v3',seed:1000,maxPopulationCap:200,aiDifficulty:'grandmaster',seats}));
}
async function initialize(page) {
  if (full) await page.addInitScript(new Function('('+configure.toString()+')('+JSON.stringify(setup)+');'));
  await page.goto(server.url+(full?'/?play=1':'/'));
  if (!full) return page.evaluate(async()=>{const scene=await window.replay;await scene.warm();return scene.meta;},undefined,120000);
  await waitFor(page,()=>{const p=globalThis.empireProbe;return p?.ready&&p.world&&!p.world.warming;});
  const meta=await page.evaluate(()=>globalThis.empireProbe.arm());
  if (meta.installed.hash!==protocol.startHash||meta.startTick!==7180||meta.reliefTier!==2||meta.buffer.join()!==protocol.viewport.join())
    throw Error('Mismatched starting world or viewport '+JSON.stringify(meta));
  if (!/NVIDIA|RTX 5060/i.test(meta.adapter)) throw Error('Unexpected GPU '+meta.adapter);
  const settle=await page.evaluate(async()=>{
    const p=globalThis.empireProbe;
    for(let phase=0;phase<8;phase++){p.hold=phase;await new Promise(r=>setTimeout(r,150));}
    p.hold=0;
    let same=0,last=-1;
    for(let i=0;i<120;i++){
      await new Promise(r=>setTimeout(r,100));const n=performance.getEntriesByType('resource').length;
      same=n===last?same+1:0;last=n;if(same>=10) return {resources:n};
    }
    throw Error('Asset requests did not settle.');
  },undefined,16000);
  return {...meta,...settle};
}
async function photo(page,name,dir,phase) {
  if (full) {
    if (phase) {
      await page.evaluate(phase=>{globalThis.empireProbe.hold=phase;globalThis.empireProbe.step(phase*20);},phase);
      await waitFor(page,()=>globalThis.empireProbe.lastTick===7260,10000);
    }
    await delay(220);
    await captureFull(page,dir,name+'-hud');
    await page.evaluate(()=>{const style=document.createElement('style');style.id='benchmark-photo';style.textContent='body *{visibility:hidden!important} #game-canvas{visibility:visible!important}';document.head.append(style);});
  } else await page.evaluate(async phase=>(await window.replay).picture(phase),phase);
  await delay(60);
  if(full) await captureFull(page,dir,name);else await page.screenshot(join(dir,name+'.png'));
  if (full) await page.evaluate(()=>document.getElementById('benchmark-photo')?.remove());
}
async function captureFull(page,dir,name) {
  const [width,height]=protocol.viewport, cut=Math.floor(height/2), pieces=[];
  try {
    for(const [i,y,h] of [[0,0,cut],[1,cut,height-cut]]) {
      const target=join(dir,name+'.tile'+i+'.png');
      const data=await page.capture({format:'png',fromSurface:true,captureBeyondViewport:false,optimizeForSpeed:false,
        clip:{x:0,y,width,height:h,scale:1}});
      await persist(target,data);pieces.push(target);
    }
    await exec('python',['-c','from PIL import Image;import sys;a,b=map(Image.open,sys.argv[1:3]);o=Image.new("RGB",(a.width,a.height+b.height));o.paste(a,(0,0));o.paste(b,(0,a.height));o.save(sys.argv[3])',...pieces,join(dir,name+'.png')]);
  } finally {await Promise.all(pieces.map(file=>unlink(file)));}
}
async function film(page,meta) {
  if (!full) throw Error('Film driver requires the historical game.');
  const fps=12, count=96, dir=join(output,'film');
  await mkdir(dir,{recursive:true});
  let lastTick=7180;
  const indices=[];
  for (let index=0;index<count;index++) {
    const phase=index/fps, tick=7180+Math.floor(phase*20);
    const state=await page.evaluate(async({phase,tick,advance})=>{
      const p=globalThis.empireProbe;p.hold=phase;
      if(advance)p.step(advance);
      const deadline=performance.now()+6000;
      while(p.lastTick<tick&&performance.now()<deadline)await new Promise(r=>requestAnimationFrame(r));
      if(p.lastTick!==tick)throw Error('Film tick mismatch: '+p.lastTick+' vs '+tick);
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      return {tick:p.lastTick,hash:p.lastHash};
    },{phase,tick,advance:tick-lastTick},12000);
    lastTick=tick;
    const image=await page.capture({format:'png',fromSurface:true,captureBeyondViewport:false,optimizeForSpeed:false,
      clip:{x:0,y:0,width:protocol.viewport[0],height:protocol.viewport[1],scale:960/protocol.viewport[0]}});
    const file='frame-'+String(index).padStart(3,'0')+'.png';
    await persist(join(dir,file),image);indices.push({index,phase,file,...state});
    if(index%24===0)console.log('Film frame',index);
  }
  // CDP rounds the scaled height; normalize the final dimension without changing the source viewport.
  await exec('python',['-c','from PIL import Image;from pathlib import Path;import sys\nfor p in Path(sys.argv[1]).glob("frame-*.png"):\n with Image.open(p) as im:\n  if im.size!=(960,504): o=im.resize((960,504),Image.Resampling.LANCZOS)\n  else: continue\n o.save(p)',dir]);
  await persist(join(dir,'film.json'),JSON.stringify({fixtureSha256:protocol.fixtureSha256,revision,meta,
    fps,seconds:8,frames:count,viewport:[960,504],sourceViewport:protocol.viewport,hud:true,
    clock:'offline step-to-tick; not timing data',indices},null,2));
}
function distribution(frames) {
  const sorted=frames.map(f=>f.frameMs).filter(Number.isFinite).sort((a,b)=>a-b);
  const q=p=>sorted[Math.ceil(sorted.length*p)-1];
  return {count:sorted.length,fps:1000*sorted.length/sorted.reduce((a,b)=>a+b,0),p50:q(.5),p95:q(.95),p99:q(.99),max:q(1),
    over33:sorted.filter(n=>n>33.3334).length,over50:sorted.filter(n=>n>50).length};
}
try {
  const rows=[];
  for(let round=mode==='timing'?1:0;round<=(['photo','film'].includes(mode)?0:rounds);round++) {
    const dir=join(output,'round-'+Math.max(1,round));await mkdir(dir,{recursive:true});
    const page=await browser.newPage(...protocol.viewport),issues=[];
    page.onIssue(x=>{issues.push(x);if(x.kind==='pageerror')console.error(x);});
    try {
      console.log('Loading '+label+' '+(round||'picture round'));
      const meta=await initialize(page);
      if(mode==='film'){await film(page,meta);continue;}
      if (!round) { await photo(page,'near',dir,0);await photo(page,'far',dir,4);continue; }
      let frames,final,host;
      if (full) {
        const before=live?systemCpu():null;
        if (live) await delay(750);
        const from=live?systemCpu():null;
        await page.evaluate(()=>globalThis.empireProbe.begin());
        await waitFor(page,()=>globalThis.empireProbe.complete,20000);
        if (live) {
          const to=systemCpu();
          host={cpu:to.model,logicalCores:to.count,systemTotalCpuPctBefore:utilization(before,from),
            systemTotalCpuPctDuring:utilization(from,to),freeMemoryBytes:freemem(),totalMemoryBytes:totalmem(),
            finishedAt:new Date().toISOString()};
        }
        if (live) {
          await waitFor(page,()=>globalThis.empireProbe.endSnapshotMs!==undefined,120000);
          await page.evaluate(()=>globalThis.empireProbe.readWorker());
          await waitFor(page,()=>!!globalThis.empireProbe.workerStats,5000);
        }
        ({frames,...final}=await page.evaluate(()=>{const p=globalThis.empireProbe;return {frames:p.frames,tick:p.lastTick,hash:p.lastHash,errors:p.errors,
          live:p.workerStats && {...p.workerStats,clockDriver:globalThis.blackwoodSetup.liveClock,
            tickAtBoundary:p.tickAtBoundary,finalSnapshotSeconds:(p.endSnapshotMs-p.epoch)/1000}};}));
        if (live && (final.hash!==protocol.endHash || final.live.stateHash!==final.hash ||
          final.live.clock.length!==160 || final.live.clock.some((entry,i)=>entry.tick!==7181+i) ||
          new Set(final.live.seats.map(s=>s.playerId)).size!==6 || final.live.seats.some(s=>s.decisions===0)))
          throw Error('Historical worker failed its live-match checks '+JSON.stringify({tick:final.tick,hash:final.hash,seats:final.live.seats}));
      } else frames=await page.evaluate(async()=>(await window.replay).measure(),undefined,24000);
      if(frames.length<10 || final?.errors?.length || issues.some(i=>i.kind==='pageerror'))throw Error(JSON.stringify({count:frames.length,final,issues}));
      const summary=distribution(frames);
      const result={label,round,meta:{...meta,revision,fixtureSha256:protocol.fixtureSha256,camera:protocol.camera,viewport:protocol.viewport,
        browser:browser.description,clock:'requestAnimationFrame intervals',refresh:'browser vsync; headless foreground',liveWorker:full},
        frames,summary,final,host,issues,pictures:round===1?{near:'near.png',far:'far.png'}:undefined};
      await persist(join(dir,'run.json'),JSON.stringify(result));
      console.log(JSON.stringify(summary));rows.push(summary);
    } finally {await page.close().catch(error=>console.warn('Close page:',error.message));}
  }
  if (rows.length) await persist(join(output,'summary.json'),JSON.stringify({label,rounds,rows,elapsedS:(Date.now()-start)/1000,missing:server.failures},null,2));
} finally {await browser.close().catch(error=>console.warn('Close browser:',error.message));await server.close();}
