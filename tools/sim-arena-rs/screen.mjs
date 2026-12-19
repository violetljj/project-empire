// Compare existing builds, not game parameters. One native round is eight
// mirrors; the next seed switches both map and GM seat for each civilization.
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { isDeepStrictEqual, parseArgs } from 'node:util';
import { gunzipSync } from 'node:zlib';

const maps = ['blackwood_pass', 'twin_river_crossings'];
const ladder = ['hard', 'grandmaster'];
const width = 8, step = 97;
const help = [
  'node tools/sim-arena-rs/screen.mjs --baseline old=old.exe --candidate a=a.exe --candidate b=b.exe',
  '  --reuse old=path/to/games.json[.gz]   仅用于筛选，旁边需有原生 checkpoint 和 timing',
  '  --rounds 1,2,3 --seed 1000           累计种子轮；每轮八文明各一局，双图各四局，跨轮换边',
  '  --holdout 3 --holdout-seed 10000     独立种子轮，仅基线和筛选首名；0 跳过但不通过',
  '  --max-ticks 108000 --workers 8 --out tmp/screen.json   不编译；不覆盖已有结果',
  '  只测桌面宗师对困难，同一局两方都用该版本。筛选与留出各 ≥24 局、宗师胜率 ≥70% 且均优于基线才通过。',
].join('\n');

function check(ok, message) { if (!ok) throw Error(message); }
function integer(s, min, max, name) {
  check(/^\d+$/.test(s) && +s >= min && +s <= max, name + ' 需要 ' + min + '..' + max + ' 的整数');
  return +s;
}
function named(value) {
  const parts = /^([\p{L}\p{N}_.-]+)=(.+)$/u.exec(value);
  check(parts, '需要 标签=路径：' + value);
  return { label: parts[1], path: resolve(parts[2]) };
}
function seeds(seed, rounds) {
  check(seed + (rounds - 1) * step <= 2147483647, '种子超出 i32');
  return Array.from({ length: rounds }, (_, i) => seed + step * i);
}

export function options(args) {
  const many = { type: 'string', multiple: true }, single = { type: 'string' };
  const { values: v } = parseArgs({ args, options: {
    baseline: many, candidate: many, reuse: many, rounds: single, seed: single, holdout: single,
    'holdout-seed': single, 'max-ticks': single, workers: single, out: single,
    help: { type: 'boolean', short: 'h' },
  } });
  if (v.help) return { help };
  check(v.baseline?.length === 1 && v.candidate?.length, help);
  const entries = [...v.baseline, ...v.candidate].map(named);
  check(new Set(entries.map(e => e.label)).size === entries.length, '版本标签重复');
  for (const { label, path } of (v.reuse ?? []).map(named)) {
    const entry = entries.find(e => e.label === label);
    check(entry && !entry.reuse && /^games\.json(\.gz)?$/.test(basename(path)), '无效或重复的 --reuse: ' + label);
    entry.reuse = path;
  }
  const rounds = (v.rounds ?? '1,2,3').split(',').map(n => integer(n, 1, 128, 'rounds'));
  check(rounds.every((n, i) => !i || n > rounds[i - 1]), '累计轮次须递增');
  const seed = integer(v.seed ?? 1000, 0, 2147483647, 'seed');
  const holdoutSeed = integer(v['holdout-seed'] ?? 10000, 0, 2147483647, 'holdout-seed');
  const holdout = integer(v.holdout ?? 3, 0, 128, 'holdout');
  const trainingSeeds = seeds(seed, rounds.at(-1)), holdoutSeeds = seeds(holdoutSeed, holdout);
  check(!trainingSeeds.some(s => holdoutSeeds.includes(s)), '筛选和留出种子重叠');
  return { entries, rounds, seed, holdoutSeed, holdout, trainingSeeds, holdoutSeeds,
    maxTicks: integer(v['max-ticks'] ?? 108000, 1, 4294967295, 'max-ticks'),
    workers: integer(v.workers ?? 8, 1, 8, 'workers'),
    out: resolve(v.out ?? ('tmp/screen-' + Date.now() + '.json')) };
}

// Same byte identity as checkpoint::input_digest. The native receipt alone
// is not enough: an old directory must also belong to the named executable.
export function digest(bytes) {
  let hash = 0xcbf29ce484222325n;
  for (const b of bytes) hash = BigInt.asUintN(64, (hash ^ BigInt(b)) * 0x100000001b3n);
  return hash.toString(16).padStart(16, '0');
}

export function fixtures(rows, civs, seed, rounds, maxTicks) {
  check(Array.isArray(civs) && civs.length === width && new Set(civs).size === width
    && civs.every(id => typeof id === 'string' && id), '需要八个不同文明');
  check(Array.isArray(rows) && rows.length === width * rounds, '场数不齐');
  return rows.slice().sort((a, b) => a.index - b.index).map((row, i) => {
    const round = Math.floor(i / width), slot = i % width, gm = (round + slot) % 2;
    const { map, seats, outcome, stateHash, replayCheck: receipt, ticks } = row;
    const civ = civs[slot];
    check(row.index === i && row.seed === seed + step * round && map === maps[(round + (slot >> 1)) % 2]
      && seats?.length === 2 && seats.every(s => s.civ === civ)
      && seats[gm].difficulty === 'grandmaster' && seats[1 - gm].difficulty === 'hard',
    '赛程不符或重复 #' + i);
    check(Number.isInteger(ticks) && ticks > 0 && ticks <= maxTicks && stateHash === (stateHash >>> 0)
      && (outcome?.kind === 'win' && [0, 1].includes(outcome.seat) || outcome?.kind === 'draw'
        || outcome?.kind === 'timeout' && ticks === maxTicks), '结果无效 #' + i);
    check(receipt ? receipt.liveFinalStateHash === stateHash && receipt.replayFinalStateHash === stateHash
      : i % 1000 !== 0, '缺少或不一致的重放校验 #' + i);
    const result = outcome.kind === 'win' ? (outcome.seat === gm ? 'W' : 'L')
      : outcome.kind === 'draw' ? 'D' : 'T';
    return { key: [row.seed, map, civ, gm], result, ticks, stateHash,
      reason: outcome.reason ?? null, replay: !!receipt };
  });
}

export function readBatch(file, entry, seed, config, read = readFileSync) {
  const dir = dirname(file), gz = file.endsWith('.gz');
  const decode = bytes => (gz ? gunzipSync(bytes) : bytes).toString('utf8');
  const journal = read(join(dir, 'checkpoint.jsonl' + (gz ? '.gz' : '')));
  const timing = JSON.parse(read(join(dir, 'timing.json'), 'utf8'));
  check(timing.journalDigest === digest(journal), dir + ': 未完成或改动的流水');
  const lines = decode(journal).trimEnd().split('\n');
  const header = JSON.parse(lines.shift()), s = header.settings;
  check(header.version === 1 && header.executable_hash === entry.arenaHash
    && !header.map_file_hash && !header.registry_hash && s.desktop && s.mixedLadder
    && isDeepStrictEqual(s.ladder, ladder) && !s.roundRobin && !s.endgame && !s.registry
    && s.fixture == null && s.maxTicks === config.maxTicks && s.seed === seed
    && Number.isSafeInteger(s.matches) && s.matches > 0, dir + ': 版本、赛制、种子或时长不符');
  const rows = JSON.parse(decode(read(file)));
  const games = fixtures(rows, header.civilizations, seed, s.matches, config.maxTicks);
  const committed = lines.map(line => JSON.parse(line)).sort((a, b) => a.index - b.index);
  check(isDeepStrictEqual(committed, rows), dir + ': 流水和 games 不一致');
  return { dir, games, rounds: s.matches };
}

export function compare(label, games, baseline) {
  check(games.length && games.length === baseline.length, '对照场数不齐');
  const table = {}, counts = { W: 0, L: 0, D: 0, T: 0 };
  games.forEach(({ key, result }, i) => {
    const before = baseline[i];
    check(isDeepStrictEqual(key, before.key), '不同地图、种子、文明或席位 #' + i);
    const pair = before.result + result;
    table[pair] = (table[pair] ?? 0) + 1;
    counts[result]++;
  });
  return { label, games: games.length, wins: counts.W, losses: counts.L, draws: counts.D, timeouts: counts.T,
    flips: table.LW ?? 0, regressions: table.WL ?? 0, transitions: table };
}

export function halve(base, attempts, last) {
  const ranking = attempts.map(({ label, games }) => compare(label, games, base.games))
    .sort((a, b) => b.wins - a.wins || a.regressions - b.regressions || a.timeouts - b.timeouts
      || b.flips - a.flips || (a.label < b.label ? -1 : Number(a.label > b.label)));
  const keep = last ? 1 : Math.ceil(ranking.length / 2);
  return { baseline: compare(base.label, base.games, base.games), ranking,
    eliminated: ranking.slice(keep).map(a => a.label) };
}

export function verdict(training, holdout, maxTicks) {
  const reasons = [];
  for (const [name, batch] of [['筛选', training], ['留出', holdout]]) {
    if (!batch) { reasons.push(name + '未运行'); continue; }
    const { baseline, ranking: [top] } = batch;
    check(top.label === training.ranking[0].label && baseline.label === training.baseline.label,
      '留出版本与筛选不符');
    if (top.games < 24) reasons.push(name + '不足24局');
    if (top.wins <= baseline.wins) reasons.push(name + (top.wins < baseline.wins ? '退步' : '未优于基线'));
    if (top.wins * 10 < top.games * 7) reasons.push(name + '未达70%');
  }
  if (maxTicks !== 108000) reasons.push('非正式90分钟时长');
  return { finalist: training.ranking[0].label, passed: !reasons.length, reasons };
}

function play(entry, seed, rounds, config, previous, scratch) {
  if (previous?.rounds >= rounds) return previous;
  const dir = mkdtempSync(resolve('tmp/arena-screen-'));
  scratch.push(dir);
  const args = ['--desktop', '--mixed-ladder', '--ladder', ladder.join(','), '--matches', rounds,
    '--seed', seed, '--max-ticks', config.maxTicks, '--workers', config.workers, '--out', dir];
  if (previous) args.push('--extend-from', previous.dir);
  else args.push('--compact');
  const fresh = width * (rounds - (previous?.rounds ?? 0));
  console.error(entry.label + ' · 种子 ' + seed + ' · 新跑 ' + fresh + ' 局');
  const result = spawnSync(entry.path, args.map(String), { windowsHide: true, encoding: 'utf8' });
  if (result.error) throw result.error;
  check(result.status === 0, entry.label + ': ' + (result.stderr || 'arena 中断'));
  const file = join(dir, 'games.json');
  const data = readBatch(existsSync(file) ? file : file + '.gz', entry, seed, config);
  check(data.rounds === rounds, '原生轮次不符');
  return data;
}

export function screen(config, fetch) {
  let [base, ...active] = config.entries;
  const stages = [], audit = new Map(config.entries.map(e => [e.label, { ...e }]));
  const schedule = {};
  function run(phase, rounds, last) {
    const expected = phase === 'screen' ? config.trainingSeeds : config.holdoutSeeds;
    const [baseline, ...candidates] = [base, ...active].map(entry => {
      const games = fetch(entry, phase, rounds).slice(0, rounds * width);
      check(games.length === rounds * width, '累计场数不足');
      check(games.every((g, i) => g.key[0] === expected[Math.floor(i / width)]), '分组种子不符：' + phase);
      const version = audit.get(entry.label);
      const evidence = games.map(g => [g.result, g.ticks, g.stateHash, g.reason, g.replay]);
      if (version[phase]) check(isDeepStrictEqual(evidence.slice(0, version[phase].length), version[phase]),
        '续跑更改已有对局：' + entry.label);
      version[phase] = evidence;
      if (phase === 'screen') version.reused = Math.min(entry.cached ?? 0, games.length);
      return { label: entry.label, games };
    });
    schedule[phase] = baseline.games.map(g => g.key);
    const stage = { phase, rounds, ...halve(baseline, candidates, last) };
    const summary = [stage.baseline, ...stage.ranking].map(s =>
      s.label + ' ' + [s.wins, s.losses, s.draws, s.timeouts].join('/') + ' +' + s.flips + '/-' + s.regressions);
    console.error((phase === 'screen' ? '筛选' : '留出') + ' ' + rounds + '轮×8 = ' + rounds * width +
      '局/版 · 宗师胜/负/平/未决 翻盘/回退 · ' + summary.join('  ') +
      (stage.eliminated.length ? ' · 淘汰 ' + stage.eliminated.join(',') : ''));
    active = active.filter(e => !stage.eliminated.includes(e.label));
    return stage;
  }
  for (const n of config.rounds) stages.push(run('screen', n, n === config.rounds.at(-1)));
  const holdout = config.holdout ? run('holdout', config.holdout, true) : null;
  const versions = [...audit.values()];
  const freshGames = versions.reduce((n, v) => n + v.screen.length - v.reused + (v.holdout?.length ?? 0), 0);
  return { schema: 'empire-screen/1', ladder, maxTicks: config.maxTicks, workers: config.workers, freshGames, stages, holdout,
    verdict: verdict(stages.at(-1), holdout, config.maxTicks),
    key: ['seed', 'map', 'civ', 'grandmasterSeat'], schedule,
    row: ['GM:W/L/D/T', 'ticks', 'stateHash', 'reason', 'replayVerified'], versions };
}

function main(config) {
  check(!existsSync(config.out), '输出已存在：' + config.out);
  const cached = new Map(), scratch = [];
  for (const entry of config.entries) {
    const bytes = readFileSync(entry.path);
    entry.sha256 = createHash('sha256').update(bytes).digest('hex');
    entry.arenaHash = digest(bytes);
    if (!entry.reuse) continue;
    const previous = readBatch(entry.reuse, entry, config.seed, config);
    check(!previous.games.some(g => config.holdoutSeeds.includes(g.key[0])), '复用数据与留出集重叠');
    entry.cached = previous.games.length;
    cached.set(entry.label, previous);
  }
  mkdirSync('tmp', { recursive: true });
  mkdirSync(dirname(config.out), { recursive: true });
  try {
    const report = screen(config, (entry, phase, rounds) => {
      const prior = phase === 'screen' ? cached.get(entry.label) : null;
      const start = phase === 'screen' ? config.seed : config.holdoutSeed;
      const batch = play(entry, start, rounds, config, prior, scratch);
      if (phase === 'screen') cached.set(entry.label, batch);
      return batch.games;
    });
    writeFileSync(config.out, JSON.stringify(report) + '\n', { flag: 'wx' });
    console.log((report.verdict.passed ? '通过筛选和独立留出' : '未通过：' + report.verdict.reasons.join('、'))
      + ' · ' + report.verdict.finalist + ' · ' + config.out);
  } finally {
    // Only directories obtained from mkdtemp; never the caller's cached games.
    for (const dir of scratch) {
      for (const name of readdirSync(dir)) unlinkSync(join(dir, name));
      rmdirSync(dir);
    }
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const config = options(process.argv.slice(2));
    if (config.help) console.log(config.help);
    else if (process.env.EMPIRE_JOB_LOCK_LEASE) main(config);
    else {
      const { queueJob } = await import(pathToFileURL(resolve('tools/job-lock/run.mjs')));
      process.exitCode = await queueJob('arena-screen', [process.execPath, ...process.argv.slice(1)], { exclusive: true });
    }
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
