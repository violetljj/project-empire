import { readdirSync, readFileSync, statSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

const root = fileURLToPath(new URL('../sim-parity/out/fixed-rules/', import.meta.url));
const seconds = ms => ms == null ? '—' : (ms / 1000).toFixed(2) + 's';

export function intervals(log, ticks) {
  let from = 0, previous = 0;
  const windows = [];
  for (const line of log.matchAll(/^FIXED_RULES_PROGRESS (\d+) (\d+) (\d+)\s*$/gm)) {
    const [, to, total, elapsed] = line.map(Number);
    if (total !== ticks || to <= from || to > ticks || elapsed < previous) {
      throw Error('Invalid FIXED_RULES_PROGRESS interval');
    }
    const ms = elapsed - previous;
    windows.push({ from, to, ms, msPerTick: ms / (to - from) });
    from = to;
    previous = elapsed;
  }
  return windows;
}

export function sample(result, name) {
  if (!Array.isArray(result?.cases)) return;
  const item = result.cases.find(row => row?.id === name);
  if (!result.passed || !item?.matched || item.reused || !(item.hashChecks > 0) || !(item.elapsedMs > 0)) return;
  return { ticks: item.ticks, hashChecks: item.hashChecks, caseMs: item.elapsedMs,
    totalMs: result.elapsedMs, queueMs: result.queueMs, buildMs: result.buildMs,
    replayMs: result.replayMs, engine: result.engineSha256, registry: result.registrySha256 };
}

function profile(name, location) {
  if (!/^[a-zA-Z0-9_-]+$/.test(name)) throw Error('Expected a fixture ID');
  const candidates = location ? [resolve(location)] : readdirSync(root)
    .filter(dir => dir.startsWith('run-')).map(dir => join(root, dir))
    .map(dir => ({ dir, ms: statSync(join(dir, 'result.json'), { throwIfNoEntry: false })?.mtimeMs }))
    .filter(row => row.ms).sort((a, b) => b.ms - a.ms).map(row => row.dir);
  const recent = [];
  for (const dir of candidates) {
    let result;
    try { result = JSON.parse(readFileSync(join(dir, 'result.json'), 'utf8')); }
    catch (error) { if (location) throw error; continue; }
    const row = sample(result, name);
    const first = recent[0];
    if (!row || (first && (row.ticks !== first.ticks || row.hashChecks !== first.hashChecks ||
      row.registry !== first.registry))) continue;
    recent.push({ ...row, dir });
    if (recent.length === 6) break;
  }
  if (!recent.length) throw Error(`No fresh successful run for ${name}. Run node tools/sim-parity/fixed-rules.mjs --case ${name} or check --run.`);
  const selected = recent[0];
  const sorted = recent.map(row => row.caseMs).sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  const medianMs = (sorted[middle] + sorted[Math.floor((sorted.length - 1) / 2)]) / 2;
  const log = readFileSync(join(selected.dir, name + '.log'), 'utf8');
  const windows = intervals(log, selected.ticks);
  const phases = [...log.matchAll(/^  (.+?) ticks=\d+ mean_ms=([\d.]+) p99_ms=([\d.]+)/gm)]
    .map(([, phase, mean, p99]) => ({ phase, meanMs: Number(mean), p99Ms: Number(p99) }));
  return { name, recent, medianMs, phases, windows };
}

function main() {
  const { values } = parseArgs({ options: {
    case: { type: 'string', default: 'blackwood-blackwood-3v3' },
    run: { type: 'string' }, json: { type: 'boolean' }, help: { type: 'boolean' },
  } });
  if (values.help) return console.log('pnpm sim:timing [--case <id>] [--run <run-dir>] [--json]');
  const data = profile(values.case, values.run);
  if (values.json) return console.log(JSON.stringify(data, null, 2));
  const row = data.recent[0];
  console.log(`${data.name} · ${row.ticks} tick / ${row.hashChecks} 次哈希 · ${row.dir}`);
  console.log(`用例 ${seconds(row.caseMs)} · 同刻度最近 ${data.recent.length} 次实跑中位 ${seconds(data.medianMs)}（可跨版本，非同机负载对照）`);
  console.log(`整批执行（不含排队） ${seconds(row.totalMs)} · 构建 ${seconds(row.buildMs)} · 回放 ${seconds(row.replayMs)} · 另计排队 ${seconds(row.queueMs)} · 旧记录缺项以 — 表示`);
  for (const line of data.phases) console.log(`${line.phase}: mean ${line.meanMs} / p99 ${line.p99Ms} ms`);
  if (!data.windows.length) console.log('该次无分段进度。下次可指定 --progress-every。');
  const max = Math.max(...data.windows.map(row => row.msPerTick));
  for (const { from, to, ms, msPerTick } of data.windows) {
    const bar = '▰'.repeat(Math.round(20 * msPerTick / (max || 1)));
    console.log(`${String(from).padStart(6)}–${String(to).padEnd(6)} ${seconds(ms).padStart(8)}   ${msPerTick.toFixed(3)} ms/tick  ${bar}`);
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { main(); } catch (error) { console.error(error.message); process.exitCode = 1; }
}
