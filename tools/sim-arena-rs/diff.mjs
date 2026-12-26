import { createHash } from 'node:crypto';
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { Transform } from 'node:stream';
import { parseArgs, isDeepStrictEqual } from 'node:util';
import { createGunzip } from 'node:zlib';
import { JournalDigest } from './journal-digest.mjs';

// Completion order is arbitrary. Keep only fixed-size fingerprints from A;
// recover a single pair of complete rows after we know which one to inspect.
const hash = row => createHash('sha256').update(JSON.stringify(row)).digest('hex');
const fail = message => { throw new Error(message); };

async function* lines(stream) {
  let tail = '';
  for await (const chunk of stream.setEncoding('utf8')) {
    const batch = (tail + chunk).split('\n');
    tail = batch.pop();
    yield* batch;
    if (tail.length > 64 << 20) fail('Checkpoint row exceeds 64 MiB');
  }
  if (tail.length) fail('Uncommitted final row; use --resume first');
}

async function scan(dir, onGame) {
  const summary = JSON.parse(readFileSync(join(dir, 'summary.json'), 'utf8'));
  const plain = join(dir, 'checkpoint.jsonl'), zipped = plain + '.gz';
  const compact = existsSync(zipped);
  if (compact && existsSync(plain)) fail(dir + ': ambiguous journals');
  const source = createReadStream(compact ? zipped : plain);
  const receipt = new JournalDigest();
  const raw = new Transform({ transform(bytes, _, next) {
    receipt.update(bytes);
    next(null, bytes);
  } });
  const stream = compact ? raw.pipe(createGunzip()) : raw;
  source.on('error', error => stream.destroy(error));
  source.pipe(raw);
  let header, expected, ticks = 0;
  const seen = new Set();
  try {
    for await (const line of lines(stream)) {
      const row = JSON.parse(line);
      if (!header) {
        if (row.version !== 1 || !row.settings || !Array.isArray(row.civilizations)) fail(dir + ': invalid header');
        header = row;
        const s = row.settings, n = row.civilizations.length;
        expected = s.matches * (s.roundRobin ? n * (n - 1) : s.ladder ? n : 1);
        if (n < 2 || !Number.isSafeInteger(expected) || expected < 1 || !Number.isSafeInteger(s.maxTicks)) {
          fail(dir + ': invalid schedule');
        }
        continue;
      }
      const { index, seats, stateHash, replayCheck } = row;
      if (!Number.isSafeInteger(index) || index < 0 || index >= expected || seen.has(index)
          || (header.settings.fixture != null && header.settings.fixture !== index)
          || !Number.isSafeInteger(row.seed) || !row.map || !Array.isArray(seats)
          || seats.some(s => !header.civilizations.includes(s.civ) || !Array.isArray(s.samples))
          || !Number.isSafeInteger(row.ticks) || row.ticks < 1 || row.ticks > header.settings.maxTicks
          || stateHash !== (stateHash >>> 0) || seats?.length !== 2
          || !['win', 'draw', 'timeout'].includes(row.outcome?.kind)
          || (row.outcome.kind === 'win' && ![0, 1].includes(row.outcome.seat))
          || (replayCheck && (replayCheck.liveFinalStateHash !== stateHash || replayCheck.replayFinalStateHash !== stateHash))) {
        fail(dir + ': invalid or duplicate fixture ' + index);
      }
      const { verifyAll, fixture, cycleMaps, matches } = header.settings;
      if ((index % 1000 === 0 || fixture != null || verifyAll
          || (cycleMaps?.length && index % (expected / matches) === 0)) && !replayCheck) {
        fail(dir + ': missing replay receipt ' + index);
      }
      seen.add(index);
      ticks += row.ticks;
      onGame(row);
    }
  } finally {
    stream.destroy();
    raw.destroy();
    source.destroy();
  }
  if (!header || summary.schemaVersion !== 1 || summary.ticksPerSecond !== 20
      || seen.size !== (header.settings.fixture == null ? expected : 1)
      || seen.size !== summary.totals?.games || ticks !== summary.totals.totalTicks) {
    fail(dir + ': missing games or stale summary');
  }
  return { ...header, journalDigest: receipt.hex() };
}

function fingerprint(row) {
  const { replayCheck, ...game } = row;
  return { schedule: hash([row.seed, row.map, row.seats.map(s => [s.civ, s.difficulty])]),
    hash: row.stateHash, outcome: JSON.stringify(row.outcome), ticks: row.ticks,
    result: hash(game), receipt: replayCheck ? hash(replayCheck) : null };
}

function firstSample(a, b) {
  let first = null;
  for (let i = 0; i < 2; i++) {
    const left = a.seats[i].samples, right = b.seats[i].samples;
    for (let j = 0; j < Math.min(left.length, right.length); j++) {
      if (left[j].tick !== right[j].tick) break;
      if (isDeepStrictEqual(left[j], right[j])) continue;
      if (!first || left[j].tick < first.tick) {
        first = { seat: i, tick: left[j].tick, before: left[j], after: right[j] };
      }
      break;
    }
  }
  return first;
}

// Return data, not a shell command: custom registry and map paths come from disk.
function replayArgs(s, index, dir) {
  const args = ['--matches', s.matches, '--seed', s.seed, '--max-ticks', s.maxTicks, '--fixture', index];
  if (s.desktop) args.push('--desktop');
  if (s.endgame) args.push('--endgame');
  if (s.roundRobin) args.push('--round-robin');
  if (s.mixedLadder) args.push('--mixed-ladder');
  else if (s.cycleMaps?.length) args.push('--cycle-maps', s.cycleMaps.join(','));
  else args.push('--map', s.map);
  if (s.trialPack) args.push('--trial-pack', dir);
  if (s.ladder) args.push('--ladder', s.ladder.join(','));
  else args.push('--difficulty', s.difficulty);
  if (!s.desktop && !s.ladder) args.push('--size', s.size);
  for (const key of ['civA', 'civB', 'registry']) {
    if (s[key]) args.push('--' + key, s[key]);
  }
  return args.map(String);
}

function measurement(dir, games, ticks, digest) {
  const ext = existsSync(join(dir, 'checkpoint.jsonl.gz')) ? '.gz' : '';
  const files = ['checkpoint.jsonl' + ext, 'games.json' + ext, 'summary.json', 'timing.json'].map(name => join(dir, name));
  const bytes = files.every(file => existsSync(file)) ? files.reduce((sum, file) => sum + statSync(file).size, 0) : null;
  const time = existsSync(files[3]) ? JSON.parse(readFileSync(files[3], 'utf8')) : null;
  const fresh = time?.journalDigest === digest && time.resumedGames === 0 && (time.reusedGames ?? 0) === 0
    && time.completedThisRun === games && time.ticksThisRun === ticks
    && Number.isFinite(time.elapsedSeconds) && time.elapsedSeconds > 0 && Number.isInteger(time.workers) && time.workers > 0;
  return { bytes, workers: fresh ? time.workers : null, batchSeconds: fresh ? time.elapsedSeconds : null };
}

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  json: { type: 'boolean' }, 'assert-identical': { type: 'boolean' }, help: { type: 'boolean' },
} });
const usage = 'pnpm sim:diff <before-dir> <after-dir> [--json] [--assert-identical]';

async function compare(before, after) {
  const prior = new Map();
  const a = await scan(before, game => prior.set(game.index, fingerprint(game)));
  let games = 0, resultChanges = 0, hashChanges = 0, outcomeChanges = 0, durationChanges = 0, receiptChanges = 0;
  let focus = null, ticks = 0, baselineTicks = 0;
  const b = await scan(after, game => {
    const baseline = prior.get(game.index), current = fingerprint(game);
    if (!baseline || baseline.schedule !== current.schedule) fail('Different fixtures at index ' + game.index);
    prior.delete(game.index);
    games++;
    ticks += game.ticks;
    baselineTicks += baseline.ticks;
    if (baseline.receipt !== current.receipt) receiptChanges++;
    if (baseline.result === current.result) return;
    resultChanges++;
    if (baseline.hash !== current.hash) hashChanges++;
    if (baseline.outcome !== current.outcome) outcomeChanges++;
    if (baseline.ticks !== current.ticks) durationChanges++;
    if (!focus || game.index < focus.index) focus = game;
  });
  const rules = ({ settings: s, map_file_hash }) => [!!s.desktop, !!s.endgame, s.maxTicks, s.difficulty, s.size, map_file_hash];
  if (prior.size || !isDeepStrictEqual(rules(a), rules(b))) fail('Incompatible schedule, map, rules, difficulty or horizon');
  const report = { games, resultChanges, hashChanges, outcomeChanges, durationChanges, receiptChanges,
    trialPackChanged: !isDeepStrictEqual(a.settings.trialPack, b.settings.trialPack),
    executableChanged: a.executable_hash !== b.executable_hash, customRegistryChanged: a.registry_hash !== b.registry_hash };
  const left = measurement(before, games, baselineTicks, a.journalDigest);
  const right = measurement(after, games, ticks, b.journalDigest);
  report.batch = { before: left, after: right,
    speedup: !resultChanges && !receiptChanges && !report.trialPackChanged
      && !report.customRegistryChanged && left.workers && left.workers === right.workers
      ? left.batchSeconds / right.batchSeconds : null };
  if (focus) {
    let baseline;
    const second = await scan(before, game => { if (game.index === focus.index) baseline = game; });
    if (!baseline || second.journalDigest !== a.journalDigest) fail('Baseline changed during comparison');
    report.first = { index: focus.index, map: focus.map, seed: focus.seed, seats: focus.seats.map(s => s.civ),
      hash: [baseline.stateHash, focus.stateHash], outcome: [baseline.outcome, focus.outcome],
      ticks: [baseline.ticks, focus.ticks], firstDifferentSharedSample: firstSample(baseline, focus),
      replayArgs: replayArgs(b.settings, focus.index, after) };
  }
  return report;
}

try {
  if (values.help) console.log(usage);
  else {
    if (positionals.length !== 2) fail(usage);
    const report = await compare(...positionals);
    if (values.json) console.log(JSON.stringify(report));
    else {
      const { games, resultChanges, hashChanges, outcomeChanges, durationChanges, receiptChanges, first } = report;
      console.log(`配对 ${games} 局 · 记录变化 ${resultChanges} · 末态哈希变化 ${hashChanges} · 结局变化 ${outcomeChanges} · 时长变化 ${durationChanges} · 回放凭据变化 ${receiptChanges}`);
      const { before, after, speedup } = report.batch;
      if (before.bytes && after.bytes) console.log(`四份输出文件 ${before.bytes} → ${after.bytes} B`);
      if (speedup) console.log(`同结果、同 ${before.workers} 路全新批次 ${before.batchSeconds.toFixed(3)} → ${after.batchSeconds.toFixed(3)} s（${speedup.toFixed(2)}×，不含启动与汇总）`);
      if (first) {
        const { replayArgs: args, ...detail } = first;
        console.log('首个不同场次：' + JSON.stringify(detail));
        console.log('采样点只反映当时人口和库存，不是首次分叉 tick。按 B 的配置复打（新目录）：');
        if (args.every(arg => /^[\w./,\-]+$/.test(arg))) {
          console.log(`pnpm sim:arena:rs ${args.join(' ')} --out tmp/replay-${first.index}`);
        } else console.log('sim:arena:rs 参数（另加 --out）：' + JSON.stringify(args));
      }
    }
    if (values['assert-identical'] && (report.resultChanges || report.receiptChanges)) process.exitCode = 1;
  }
} catch (error) {
  console.error('[sim:diff] ' + error.message);
  process.exitCode = 2;
}
