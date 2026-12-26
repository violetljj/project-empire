import test from 'node:test';
import assert from 'node:assert/strict';
import { options, reportHTML, validateSnapshot } from './run.mjs';
import { duels, experiments, fixOrders, inputHash, sampleRate, sha, validateBase } from './cases.mjs';
import { summarize, compare, series } from './audit.mjs';
import { pool } from './native.mjs';

test('pinned trials bind the same complete pack to both legs and the tape identity', async () => {
  const args = ['duel', '--map', 'blackwood_pass', '--trial-pack', 'a.json', '--prepared', 'pin'];
  const opts = { ...options(args), embeddedRegistry: 'bundled' };
  assert.equal(opts.prepared, 'pin');
  for (const conflict of [['--registry', 'b'], ['--at', '1:00']]) {
    assert.throws(() => options([...args, ...conflict]), /trial-pack/);
  }
  const pack = { id: 'desktop', version: 'one' };
  const jobs = await experiments('.', { ...opts, trialPack: pack });
  assert.equal(jobs.length, 2);
  for (const row of jobs) {
    assert.equal(row.input.trialPack, pack);
    assert.equal(row.input.registry, undefined);
    assert.equal(row.bundled, false);
  }
  const revised = await experiments('.', { ...opts, trialPack: { ...pack, version: 'two' } });
  assert.notEqual(jobs[0].fingerprint, revised[0].fingerprint);
  const changedBase = await experiments('.', { ...opts, embeddedRegistry: 'next', trialPack: pack });
  assert.notEqual(jobs[0].fingerprint, changedBase[0].fingerprint);
});

test('prepared lab duels never reopen a possibly changed workspace registry', async () => {
  for (const flags of [['--at', '120'], ['--at', '0', '--shot', 'test.png']]) {
    assert.throws(() => options(['duel', '--prepared', 'pin', ...flags]), /prepared.*--at/);
  }
  const opts = options(['duel', '--map', 'blackwood_pass', '--prepared', 'pin']);
  const jobs = await experiments('no-such-checkout', { ...opts, embeddedRegistry: 'fixed' });
  assert.equal(jobs.length, 2);
  for (const row of jobs) {
    assert.equal(row.input.registry, undefined);
    assert.equal(row.input.trialPack, undefined);
  }
});

test('only two-seat duel recordings use the bilateral endgame ledger', () => {
  assert.equal(options(['duel','--endgame']).endgame, true);
  assert.throws(() => options(['duel','--civs','A+B,C+D','--endgame']), /1 对 1/);
  assert.throws(() => options(['quick','--endgame']), /1 对 1/);
  assert.throws(() => options(['duel','--at','4:10','--endgame']), /1 对 1/);
});

test('each opening runs twice with the same seed; difficulty follows the civilization', () => {
  const opts = options(['duel','--civs','A,B','--levels','hard,standard','--seeds','2']);
  const games = duels(opts);
  assert.equal(games.length, 8);
  for (let i = 0; i < games.length; i += 2) {
    const a = games[i].duel;
    const b = games[i + 1].duel;
    assert.equal(a.seed, b.seed);
    assert.equal(a.map, b.map);
    assert.deepEqual(a.civs, b.civs.toReversed());
    assert.deepEqual(a.levels, b.levels.toReversed());
  }
  assert.equal(games[2].duel.seed - games[0].duel.seed, 97);
  assert.equal(options(['ford','--case','cart','--at','6:37']).at, 7940);
  assert.equal(options(['--at','0','--shot','scene.png']).at, 0);
  for (const args of [['--strict'],['--workers','9'],['--at','00:60'],['--save','../outside'],
    ['ford','--seed','2'],['custom'],['--shot','no.png']]) {
    assert.throws(() => options(args));
  }
});

test('only inspect a selected player at a single offline checkpoint', () => {
  for (const seat of [0,1,17])
    assert.equal(options(['--view',String(seat),'--at','01:10']).view,seat);
  for (const bad of ['','-1','1.5','2147483648'])
    assert.throws(() => options(['--view',bad,'--at','01:10']));
  assert.throws(() => options(['--view','1']));
});

test('2v2 reverses whole teams and scores the winning cell exactly once', () => {
  const games=duels(options(['duel','--map','blackwood_pass','--civs','A+B,C+D','--levels','hard,standard']));
  assert.deepEqual(games[1].duel.civs,['C+D','A+B']);
  assert.deepEqual(games[1].duel.levels,['standard','hard']);
  const players=[1,1,2,2].map((team,playerId)=>({team,playerId}));
  const table=series(games.map((g,i)=>({...g, players, result:{winnerTeam:i+1,reason:'conquest'}})));
  assert.deepEqual(table.wins,[2,0]);
  assert.deepEqual(table.seatWins,[1,1]);
  for(const civs of ['A+B,C','A+,C+D','A+B+C,D+E+F']) {
    assert.throws(()=>duels(options(['duel','--civs',civs])));
  }
});

test('resume validates one offline image; no accidental overwrite or second input', () => {
  const run=['resume','--config','a.empire-lab'];
  assert.equal(options(run).ticks,600);
  const trace=options([...run,'--trace','--interval','7','--out','segment']);
  assert.equal(trace.interval,7);
  assert.ok(trace.out.endsWith('segment'));
  assert.ok(options([...run,'--trace']).interval>0);
  assert.throws(()=>options([...run,'--interval','7']),/--trace/);
  assert.throws(()=>options([...run,'--trace','--interval','0']),/--interval/);
  assert.throws(()=>options([...run,'--trace','--fixed','dev']));
  assert.equal(options([...run,'--ticks','20']).ticks,20);
  assert.ok(options([...run,'--snapshot','b.empire-lab']).snapshot.endsWith('b.empire-lab'));
  assert.ok(options(['duel','--snapshot','c.empire-lab']).snapshot.endsWith('c.empire-lab'));
  for(const args of [[...run,'--snapshot','a.empire-lab'],[...run,'--snapshot','b.empiresave'],
    ['duel','--at','100','--snapshot','b.empire-lab'],['duel','--fixed','x','--snapshot','b.empire-lab'],['resume'],['resume','--config','p.empiresave'],[...run,'--ticks','1'],[...run,'--save','over']]) {
    assert.throws(()=>options(args));
  }
});

test('persistent images cannot strand scripted orders at or beyond the save boundary', () => {
  const tape = [145, 180, 240, 3100].map(tick => ({tick, commands:[{type:'move'}]}));
  const jobs = ticks => [{id:'recall', input:{ticks, tape}}];
  const save = options(['ford','--case','recall','--snapshot','scene.empire-lab']);
  assert.throws(() => validateSnapshot(save, jobs(179)), /tick 180.*--ticks 3101.*--at 179/);
  assert.throws(() => validateSnapshot({...save, check:true}, jobs(3100)), /tick 3100.*--ticks 3101/);
  validateSnapshot(save, jobs(3101));
  validateSnapshot(save, [{id:'duel', input:{ticks:1, tape:[]}}]);
  validateSnapshot(options(['ford','--case','recall','--at','179']), jobs(179));
  assert.throws(() => validateSnapshot(save, [...jobs(3101), ...jobs(3101)]), /--case/);
});

test('a recovered territorial lead reports only its final leg', () => {
  const log = { field:{ flags:[], goals:{ diplomacy:1200 } }, frames:[{stats:[]}],
    events:[{tick:801,type:'lead',seat:0,route:'diplomacy',left:399}], commands:{}, rejections:{} };
  const row = summarize({id:'x', title:'', input:{tape:[]}}, {
    log, ticks:1200, tps:20, appliedBatches:0,
    result:{reason:'diplomatic_hegemony',winnerTeam:42}, players:[{playerId:0,team:42}],
  });
  assert.match(row.diagnosis[0], /恢复.*20 秒/);
});

test('a shorter ETA due to the council is not a resumed lead', () => {
  const log = { field:{ flags:[], goals:{ diplomacy:1200, councilTick:2000 } }, frames:[{stats:[]}],
    events:[{tick:1601,type:'lead',seat:0,route:'diplomacy',left:799,resumed:false}], commands:{}, rejections:{} };
  const row = summarize({id:'x',title:'',input:{tape:[]}}, {
    log, ticks:2400, tps:20, appliedBatches:0,
    result:{reason:'diplomatic_hegemony',winnerTeam:42}, players:[{playerId:0,team:42}],
  });
  assert.match(row.diagnosis[0], /控地本段用时 40 秒.*会盟/);
  assert.doesNotMatch(row.diagnosis[0], /恢复|未计时/);
});

test('seat clocks do not leak into one another; a break discards the first lead and a queue is not scored', () => {
  const log = { events:[
    { tick:1,type:'lead',seat:0,route:'economy',left:99 },
    { tick:2,type:'lead',seat:1,route:'diplomacy',left:499 },
    { tick:80,type:'break',seat:0,route:'economy' },
    { tick:120,type:'lead',seat:0,route:'economy',left:99 },
  ], frames:[{stats:[]}], commands:{}, rejections:{}, field:{flags:[]} };
  const row = summarize({id:'x',title:'',input:{tape:[]}}, {
    log, ticks:229, tps:20, appliedBatches:0,
    result:{reason:'economic_hegemony',winnerTeam:42}, players:[{playerId:0,team:42}],
  });
  assert.equal(row.changes,1);
  assert.equal(row.outcome,'P1 · 商贸');
  assert.match(row.diagnosis[0],/0:06.*5 秒.*0.5 秒/);
});

test('mismatched experimental inputs are refused; the report identifies the first divergent checkpoint', () => {
  const old = { id:'attempt',fingerprint:'same',opening:9,hash:77,ticks:600,
    checksums:[{tick:0,stateHash:42},{tick:100,stateHash:91}] };
  const base = { rows:[old] };
  assert.throws(()=>compare({...old,fingerprint:'other'},base));
  assert.throws(()=>compare({...old,opening:7},base));
  assert.equal(compare({...old,checksums:[old.checksums[0],{tick:100,stateHash:11}]},base).divergedAt,100);
  assert.equal(compare({...old, checksums:[old.checksums[0]]},base).divergedAt,100);
  assert.equal(compare(old,base).divergedAt,null);
  const html=reportHTML({untrusted:'</script><img src=x>'});
  assert(!html.includes('<img src=x>') && !html.includes('@@'));
});

test('bounded runner keeps a stable output order and drains any running job on failure', async () => {
  const delay = ms => new Promise(r => setTimeout(r,ms));
  let running=0,peak=0;
  const xs=await pool([4,1,2],2,async n=>{
    peak=Math.max(peak,++running);await delay(n);--running;return n;
  });
  assert.deepEqual(xs,[4,1,2]);
  assert.equal(peak,2);
  let done=false;
  await assert.rejects(pool([0,1,2],2,async n=>{
    if(n===0)throw Error('abort');
    await delay(1);done=true;
  }));
  assert(done);
});

test('league distinguishes mirrored roles, seats, time limits and actual draws', () => {
  const games=duels(options(['duel','--civs','A,B','--levels','hard,standard']));
  const rows=games.map((g,i)=>({...g, players:[{team:10},{team:20}],
    result:i<2?{winnerTeam:i?20:10,reason:'conquest'}:null, draw:i===3}));
  const tally=series(rows);
  assert.deepEqual(tally.wins,[2,0]);
  assert.deepEqual(tally.seatWins,[1,1]);
  assert.deepEqual([tally.pending,tally.draws,tally.games,tally.pairs],[1,1,4,2]);
  assert.equal(tally.routes.conquest,2);
  assert.equal(series(rows.slice(1,2)).pairs,0);
  assert.deepEqual(series(rows.slice(1,2)).civs,['A','B']);
  assert.equal(series([{id:'custom'}]),null);
});
test('a fixed stream replaces live inputs rather than adding a second AI, and refuses a stale tape',()=>{
  const job={id:'duel',fingerprint:'x',input:{tape:[],ticks:6000}};
  const tape=[{tick:8,commands:[{type:'move',playerId:0}]}];
  const record={id:job.id,fingerprint:'x',opening:42,ticks:100,limit:6000,tape,digest:sha(JSON.stringify(tape))};
  const [fixed]=fixOrders([job],[record]);
  assert(fixed.input.fixed);
  assert.equal(fixed.expectedOpening,42);
  assert.equal(fixed.input.ticks,100);
  assert.equal(fixed.limit,6000);
  assert.throws(()=>fixOrders([job],[record],101),/只录到/);
  assert.throws(()=>fixOrders([job],[{...record,ticks:8}]),/录制范围/);
  const base={rows:[{...job,recording:{ticks:100,digest:record.digest}}]};
  validateBase(fixed,base);
  base.rows[0].recording.digest='another';
  assert.throws(()=>validateBase(fixed,base),/长度不符/);
  assert.deepEqual(fixed.input.tape,tape);
  assert.deepEqual(fixed.external,[]);
  assert.deepEqual(job.input.tape,[]);
  assert.throws(()=>fixOrders([job],[{...record,tape:[]}]));
  assert.throws(()=>fixOrders([job],[{...record,fingerprint:'different'}]));
});

test('dense map sampling is preflighted without changing simulation or compact mode', () => {
  const opts=options(['duel','--interval','1']);
  const jobs=[{input:{ticks:72000}},{input:{ticks:72000}}];
  assert.throws(()=>sampleRate(opts,jobs),/--interval/);
  assert.equal(sampleRate({...opts,'no-html':true},jobs),0);
  assert.equal(sampleRate(opts,[{input:{ticks:600}}]),1);
  assert.throws(()=>duels(options(['--map','a,a'])),/重复/);
});

test('interactive handoff leaves no scratch when a job is cancelled', async t => {
  const { mkdirSync, mkdtempSync, rmSync, writeFileSync, readdirSync } = await import('node:fs');
  const { join, resolve } = await import('node:path');
  const { queueInspection } = await import('./native.mjs');
  const root=resolve(import.meta.dirname,'../../..');
  mkdirSync(join(root,'tmp'),{recursive:true});
  const out=mkdtempSync(join(root,'tmp/lab-test-'));
  t.after(()=>rmSync(out,{recursive:true}));
  const input=join(out,'registry.json');
  writeFileSync(input,'{"v":1}\r\n');
  assert.equal(inputHash(input),sha('{"v":1}\n'));
  assert.notEqual(inputHash(input),sha('{"v":2}\n'));
  const code = await queueInspection(root,{out}, async()=>{
    const image=join(out,'inspect-'+process.env.EMPIRE_LAB_PREPARE+'.empire-lab');
    writeFileSync(image,'partial');
    return 130;
  });
  assert.equal(code,130);
  assert.deepEqual(readdirSync(out),['registry.json']);
});


test('a truncated recording cannot hide a scripted recall from --check', () => {
  const external = [{tick:145},{tick:3100}];
  const job = {id:'recall',input:{tape:[external[0]]}, external};
  const cut = {ticks:3100, appliedBatches:1, players:[],
    log:{events:[],frames:[{stats:[]}],rejections:{},field:{flags:[]}}};
  assert.equal(summarize(job,cut).unreached,1);
  job.input.tape=external;
  assert.equal(summarize(job,cut).unreached,1);
  assert.equal(summarize(job,{...cut,ticks:3101,appliedBatches:2}).unreached,0);
});

test('a live contest at the clock limit is unresolved, not a draw or a stuck AI', () => {
  const log = {frames:[{stats:[]}],rejections:{},field:{flags:[]},events:[
    {tick:65000,type:'loss'}, {tick:66000,type:'flag'}, {tick:70222,type:'loss'}, {tick:72000,type:'flag'},
  ]};
  const row = summarize({input:{tape:[]}}, {log,ticks:72000,tps:20,appliedBatches:0,players:[]});
  assert.equal(row.outcome,'到时未决');
  assert.deepEqual(row.tail,{since:66000,flags:1,losses:1});
});
