import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createHash } from 'node:crypto';

export const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const read = path => JSON.parse(readFileSync(path, 'utf8').replace(/^\uFEFF/, ''));
// A Windows worktree can check out the very same registry with CRLF.
// Normalise only line endings, not content or key ordering.
export const inputHash = file => sha(readFileSync(file, 'utf8').replace(/\r\n/g,'\n'));
export const desktopRegistry = root => join(root, 'crates/empire-client/src/host/registry.generated.json');

// Define a small, deterministic suite, not another rules engine. IDs come from
// the actual opening. The same external batches are replayed across builds.
export function fordScripts(opening) {
  const { field, frames, actors } = opening.log;
  if (field.id !== 'hearthford_convoy') throw Error('ford 需要“护市守渡”的开局文件');
  function units(owner, def, expected, test = () => true) {
    const ids = frames[0].pieces.filter(([id, x, y]) => {
      const [seat, kind] = actors[id];
      return seat === owner && kind === def && test(x / 4, y / 4);
    }).map(([id]) => id);
    if (ids.length !== expected) throw Error('开局变动，需要重新校准 ' + def + '，实际为 ' + ids.length);
    return ids;
  }
  const west = units(0, 'spearman', 2, x => x < 35);
  const front = [...units(0, 'spearman', 8, x => x >= 35), ...units(0, 'knight', 4)];
  const bows = units(0, 'archer', 8);
  const scout = units(0, 'scout_cavalry', 1);
  const trader = units(0, 'trade_cart', 1);
  const [station] = units(-1, 'neutral_market', 1);
  const batch = (tick, type, entityIds, data) => ({ tick, commands: [{ type, playerId: 0, entityIds, ...data }] });
  function send(tick, action, ids, x, y) {
    return batch(tick, action, ids, { target: { x: x * 1000 + 500, y: y * 1000 + 500 } });
  }
  const reinforce = send(145, 'move', west, 28, 39);
  const trade = batch(180, 'trade', trader, { targetMarketId: station });
  const hold = batch(240, 'set_stance', scout, { stance: 'stand_ground' });
  const rush = send(70, 'attack_move', front, 46, 61);
  const volley = send(120, 'attack_move', bows, 46, 60);
  return [
    ['idle', '按兵不动', []],
    ['archers', '孤军抢桥', [volley]],
    ['assault', '枪骑先行，弓手跟进', [rush, volley]],
    ['cart', '只发商车', [trade]],
    ['escort', '护住两头再通商', [reinforce, trade, hold]],
    ['recall', '半途调走守军', [reinforce, trade, hold, send(3100, 'move', scout, 35, 39)]],
    ['dual', '夺桥与护商并行', [rush, volley, reinforce, trade, hold]],
  ].map(([id, title, tape]) => ({ id, title, tape }));
}

function pair(value, defaultValue) {
  const items = (value ?? defaultValue).split(',');
  if (items.length === 1) items.push(items[0]);
  if (items.length !== 2 || items.some(s => !s)) throw Error('请传一项或两项，以英文逗号分隔：' + value);
  return items;
}

export function duels(opts) {
  const civs = pair(opts.civs, 'aegis_kingdom,steppe_khanate');
  const teams = civs.map(s=>s.split('+'));
  if (teams[0].length !== teams[1].length || teams[0].length > 2 || teams.flat().some(c=>!c))
    throw Error('换边对局请用 --civs A,B 或 --civs A+B,C+D');
  const levels = pair(opts.levels, 'standard');
  const maps = (opts.map ?? 'blackwood_pass,twin_river_crossings').split(',');
  if (new Set(maps).size !== maps.length) throw Error('同一张地图请用 --seeds 换种子，不能重复列名');
  const cases = [];
  for (const map of maps) {
    for (let i = 0; i < opts.seeds; ++i) {
      const seed = opts.seed + 97 * i;
      if (!/^[a-z0-9_]+$/.test(map) || seed > 2147483647) throw Error('地图或种子无效');
      for (const leg of ['a', 'b']) {
        const seats = values => leg === 'a' ? values : [...values].reverse();
        const id = [map, seed, leg].join('-');
        cases.push({ id, title: (leg === 'a' ? '首局' : '换边') + ' · ' + seed,
          duel: { map, seed, civs: seats(civs), levels: seats(levels) }, tape: [] });
      }
    }
  }
  return cases;
}

export async function experiments(root, opts, run) {
  const folder = process.env.EMPIRE_LAB_FORD ?? join(root, 'dist/hearthford/LivingWard');
  const config = opts.config ? resolve(opts.config) : opts.mode === 'ford' ? join(folder, 'convoy.json') : null;
  const registry = opts.registry ? resolve(opts.registry)
    : opts.mode === 'ford' ? join(config ? resolve(config, '..') : folder, 'convoy.registry.json') : desktopRegistry(root);
  const embedded = !opts.registry && opts.mode !== 'ford' && opts.embeddedRegistry;
  const base = embedded || inputHash(registry);
  const content = opts.trialPack ? sha(JSON.stringify([base, opts.trialPack])) : base;
  const setup = config && inputHash(config);
  let rows;
  if (opts.mode === 'ford') {
    rows = fordScripts(await run({ config, registry, ticks: 0, interval: 0 }));
  } else if (config) {
    const tape = opts.tape ? read(opts.tape) : [];
    if (!Array.isArray(tape)) throw Error('指令带必须是 [{tick, commands:[...]}]，只放外部操作');
    rows = [{ id: 'custom', title: '指定开局', tape }];
  } else {
    rows = duels(opts);
  }
  if (opts.case) {
    const keep = new Set(opts.case.split(','));
    rows = rows.filter(item => keep.delete(item.id));
    if (keep.size) throw Error('不存在的试验：' + [...keep].join(', '));
  }
  return rows.map(({ id, title, tape, duel }) => {
    const input = { config, ...(opts.trialPack ? { trialPack: opts.trialPack } : embedded ? {} : { registry }),
      tape, duel, ticks: opts.ticks, interval: opts.interval,
      verify: opts.verify, trace: opts.trace };
    const fingerprint = sha(JSON.stringify({ duel, setup, content, tape, ticks: opts.ticks }));
    const bundled = !opts.registry && !opts.trialPack && !opts.config && !opts.tape;
    return { id, title, fingerprint, input, bundled };
  });
}

// A recording stops when play did, not at the configured time limit. In a
// changed engine it is wrong to simulate beyond that point without decisions.
export function fixOrders(jobs, recordings, at) {
  return jobs.map(job=>{
    const record = recordings.find(r=>r.id===job.id);
    if (!record || !Array.isArray(record.tape) || record.fingerprint!==job.fingerprint ||
        record.digest!==sha(JSON.stringify(record.tape))) {
      throw Error(job.id+'：指令带缺失、损坏或与本次开局不匹配');
    }
    if (record.limit!==job.input.ticks || !Number.isInteger(record.ticks) ||
        record.ticks < 0 || record.ticks>record.limit || record.tape.at(-1)?.tick>=record.ticks)
      throw Error(job.id+'：指令带缺少有效录制范围，请重新 --trace');
    if (at!=null && at>record.ticks) throw Error(job.id+'：指令带只录到 tick '+record.ticks);
    return {...job, external:job.input.tape, expectedOpening:record.opening,
      source:{ digest:record.digest, ticks:record.ticks }, limit:record.limit,
      input:{ ...job.input, fixed:true, ticks:record.ticks, tape:record.tape }};
  });
}

export function validateBase(job, base) {
  const row=base.rows?.find(r=>r.id===job.id && r.fingerprint===job.fingerprint);
  if (!row) throw Error(job.id + '：缺少完全相同输入的基线');
  if (job.source && ![row.recording,row.source].some(r=>r?.digest===job.source.digest && r.ticks===job.source.ticks))
    throw Error(job.id+'：对照基线与录制的双方指令或长度不符，请用同一版 --save 名称 --trace');
}

export function sampleRate(opts,jobs) {
  if (opts['no-html']) return 0;
  // Bound the offline map payload before asking V8 to assemble a single string.
  // Exact commands, events and checksums are independent of map sampling.
  const ticks=jobs.reduce((n,j)=>n+j.input.ticks,0);
  const min=Math.max(1,Math.ceil(ticks / Math.max(1,20000-2*jobs.length)));
  if (opts.interval>=min) return opts.interval;
  const msg='预计位置帧过多，可用 --interval '+min+'、--case 选少量对局或 --no-html';
  if (opts.explicitInterval) throw Error(msg);
  console.log('位置采样自动调至 '+min+' tick/帧，事件与校验点不变。');
  return min;
}
