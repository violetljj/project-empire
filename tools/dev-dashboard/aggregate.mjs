import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { readFile, readdir, stat } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { desktopReport } from './desktop.mjs';

const execute = promisify(execFile);
const fileOf = (root, absolute) => relative(root, absolute).replaceAll('\\', '/');
const validTime = s => typeof s === 'string' && Number.isFinite(Date.parse(s));
const shownTime = (data, fallback) => validTime(data.finishedAt) ? data.finishedAt : fallback;
const text = (s, max = 180) => typeof s === 'string' ? s.slice(0, max) : '';
const ms = n => Number.isFinite(n) && n >= 0 ? n : null;

async function run(root, program, args) {
  const options = { cwd: root, windowsHide: true, timeout: 12000, maxBuffer: 16 * 1024 * 1024 };
  return (await execute(program, args, options)).stdout;
}

async function gitState(root) {
  const output = await run(root, 'git', ['--no-optional-locks', 'status', '--branch', '--porcelain=v2',
    '-z', '--untracked-files=all', '--ignore-submodules=dirty']);
  const fields = output.split('\0');
  const state = { branch: '', commit: '', changes: 0, staged: 0, untracked: 0, conflicts: 0 };
  for (let i = 0; i < fields.length; i++) {
    const row = fields[i];
    if (row.startsWith('# branch.oid ')) state.commit = row.slice(13);
    if (row.startsWith('# branch.head ')) state.branch = row.slice(14);
    if (!row || row.startsWith('#')) continue;
    state.changes++;
    if (row.startsWith('?')) state.untracked++;
    else if (row.startsWith('u')) state.conflicts++;
    else if (row[2] !== '.') state.staged++;
    if (row.startsWith('2 ')) i++; // rename source
  }
  return state;
}

// Keep old outcomes visible but never infer source identity from dates or an executable name.
export function freshness(row, git, current) {
  if (!row) return '暂无报告';
  if (!git?.commit || !row.commit) return '版本未知';
  if (row.commit !== git.commit) return '其他提交';
  if (row.kind === 'desktop') {
    if (['stale', 'changed'].includes(row.freshness)) return '输入已变化';
    const keys = ['sourceSha256', 'assetsSha256', 'binarySha256'];
    if (keys.some(k => current?.[k] && row.inputs[k] && current[k] !== row.inputs[k])) return '指纹不同';
    return keys.every(k => current?.[k] && row.inputs[k]) ? '指纹相符' : '构建待核';
  }
  if (row.dirty || git.changes) return '含本地改动';
  if (row.dirty !== false || !validTime(row.finishedAt) || Date.parse(row.finishedAt) > Date.now()) return '状态未知';
  if (row.kind === 'playtest') {
    if (row.mode !== 'full') return row.mode === 'focused' ? '仅定向' : '范围未知';
    if (!row.binary || !current?.binarySha256) return '构建待核';
    return row.binary === current.binarySha256 ? '同提交及程序' : '指纹不同';
  }
  if (row.kind === 'release' && row.mode !== 'full') return row.mode === 'smoke' ? '仅冒烟' : '范围未知';
  return '同一提交';
}

export function receipt(data, kind, file, timestamp) {
  if (data.schema !== 1 || !Array.isArray(data.steps) || typeof data.passed !== 'boolean')
    throw new Error('无有效步骤或版本不兼容');
  const steps = data.steps.map(s => ({
    id: text(s.id), status: text(s.status), ms: ms(s.ms), waitMs: ms(s.waitMs), runMs: ms(s.runMs),
    detail: text(s.detail || (s.status !== 'PASS' && s.tail), 1800),
    command: [s.command, ...(Array.isArray(s.args) ? s.args : [])].filter(Boolean).join(' ').slice(0, 520),
  }));
  const paths = Array.isArray(data.paths) ? data.paths : [];
  const uncovered = Array.isArray(data.uncovered) ? data.uncovered : [];
  const expected = !Array.isArray(data.expected) || (steps.length === data.expected.length &&
    data.expected.every((id, i) => id === steps[i].id));
  const complete = expected && steps.length > 0 && !data.interrupted && !uncovered.length && steps.every(s => s.status === 'PASS');
  const passed = !data.passed ? false : complete ? true : null;
  return {
    kind, file, passed, steps, uncovered, paths: paths.slice(0, 80), pathCount: paths.length,
    id: text(data.id), commit: text(data.commit), dirty: data.dirty,
    binary: text(data.binarySha256), mode: text(kind === 'verify' ? data.mode : data.scope), label: text(data.label),
    error: text(data.error, 1200),
    finishedAt: data.finishedAt, timestamp: shownTime(data, timestamp), elapsedMs: ms(data.elapsedMs),
  };
}

export function fixedRun(data, file, timestamp, manifest) {
  if (!Array.isArray(data.cases) || !data.cases.length || typeof data.passed !== 'boolean')
    throw new Error('缺少指令带结果');
  const cases = data.cases;
  const full = data.registrySha256 && manifest?.registry?.sha256 === data.registrySha256 &&
    cases.length === manifest.cases?.length && cases.every(c => manifest.cases.some(m => m.id === c.id && m.ticks === c.ticks))
    && new Set(cases.map(c => c.id)).size === cases.length;
  const everyTick = data.everyTick ?? (cases.every(c => c.hashChecks === c.ticks + 1) ? true :
    cases.every(c => c.hashChecks === Math.ceil(c.ticks / 100) + 1) ? false : null);
  const slowest = cases.filter(c => !c.reused).sort((a, b) => b.elapsedMs - a.elapsedMs)[0];
  return {
    kind: 'fixed', file, timestamp: shownTime(data, timestamp), commit: text(data.commit),
    passed: data.passed && cases.every(c => c.matched === true), full: !!full, everyTick,
    elapsedMs: ms(data.elapsedMs), reused: data.reused === cases.filter(c => c.reused).length ? data.reused : null,
    hashChecks: ms(data.hashChecks),
    engine: text(data.engineSha256), registry: text(data.registrySha256),
    buildMs: ms(data.buildMs), replayMs: ms(data.replayMs), queueMs: ms(data.queueMs),
    matched: cases.filter(c => c.matched).length, total: cases.length,
    failures: cases.filter(c => !c.matched).map(c => c.id), slowest: slowest && { id: slowest.id, ms: ms(slowest.elapsedMs) },
  };
}

// QA evidence paths come from mutable reports. Never let those reports supply a URL or absolute path.
export function desktopRun({ data, file, summary }) {
  const info = data.provenance ?? {};
  const base = /^[a-zA-Z0-9_-]+$/.test(data.artifactsDirectory ?? '') ?
    'tools/qa-desktop/out/' + data.artifactsDirectory + '/' : '';
  const image = name => base && typeof name === 'string' && /^(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9._-]+\.png$/i.test(name)
    ? base + name : null;
  const cases = data.sessions.flatMap(s => s.checks.map(r => ({
    scene: text(r.scene), size: Array.isArray(r.size) ? r.size.join('×') : '未知',
    fps: ms(r.performance?.fps), hash: r.checkpointHash, passed: r.passed === true,
    failures: Array.isArray(r.failures) ? r.failures.map(f => text(f, 360)) : [],
    diff: r.maxDifference, peak: ms(r.evidence?.peak), band: text(r.evidence?.band),
    pair: Array.isArray(r.evidence?.pair) ? r.evidence.pair.slice(0, 2) : null,
    regions: Array.isArray(r.evidence?.regions) ?
      r.evidence.regions.map(v => ({ name: text(v?.name), share: ms(v?.share), gateShare: ms(v?.gateShare) })) : [],
    hotspots: Array.isArray(r.evidence?.hotspots) ? r.evidence.hotspots.slice(0, 5)
      .filter(v => Array.isArray(v?.bounds))
      .map(v => ({ bounds: v.bounds.slice(0, 4), share: ms(v.share), gateShare: ms(v.gateShare) })) : [],
    screenshot: image(r.screenshot), before: image(r.evidence?.before), after: image(r.evidence?.after),
    heatmap: image(r.evidence?.heatmap),
  })));
  return {
    ...summary, kind: 'desktop', file, timestamp: summary.recordedAt, inferredTime: !validTime(data.finishedAt),
    immutable: base && base + 'report.json', cases, overview: image('overview.png'),
    errors: [data.montageError, data.runtimeCleanupError, data.overBudget && '超出巡检时间预算'].filter(Boolean),
    threshold: data.limits?.maximumDifferenceExclusive, binaryPath: text(data.executableSource),
    inputs: { sourceSha256: text(info.sourceSha256), assetsSha256: text(info.assetsSha256), binarySha256: summary.binary },
    notes: Array.isArray(info.notes) ? info.notes.map(n => text(n)) : [],
  };
}

const latestFirst = (a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp);

function labRun(d, file, timestamp) {
  return {
    file, timestamp, mode: text(d.mode), verified: d.verified === true, repeated: d.repeated === true,
    engine: text(d.engine), count: d.rows.length, ticks: d.rows.reduce((n, r) => n + r.ticks, 0),
    simMs: ms(d.timing.simMs), rejected: d.rows.reduce((n, r) => n + r.rejected, 0),
    outcomes: d.rows.slice(0, 16).map(r => text(r.outcome)),
  };
}

export async function aggregate(root, options = {}) {
  const warnings = [];
  async function observe(label, action, optional = false) {
    try { return await action(); }
    catch (e) {
      if (!optional || e.code !== 'ENOENT') warnings.push(label + ' · ' + e.message);
      return null;
    }
  }
  async function read(file, map, optional = true) {
    return observe(file, async () => {
      const path = resolve(root, file);
      const meta = await stat(path);
      if (!meta.isFile() || meta.size > 24 * 1024 * 1024) throw new Error('仅支持 24 MiB 内的 JSON 摘要');
      return map(JSON.parse(await readFile(path, 'utf8')), file, meta.mtime.toISOString());
    }, optional);
  }
  async function history(directory, name, map) {
    const folder = resolve(root, directory);
    const entries = await observe(directory, () => readdir(folder, { withFileTypes: true }), true);
    const runs = (entries ?? []).filter(d => d.isDirectory() && (name !== 'result.json' || d.name.startsWith('run-')));
    const files = await Promise.all(runs.map(async d => {
      const file = join(folder, d.name, name);
      const meta = await observe(d.name, () => stat(file), true);
      return meta && { file, time: meta.mtimeMs };
    }));
    const newest = files.filter(Boolean).sort((a, b) => b.time - a.time).slice(0, 36);
    const rows = await Promise.all(newest.map(r => read(fileOf(root, r.file), map)));
    return rows.filter(Boolean).sort(latestFirst);
  }
  async function qa(scope) {
    const result = await desktopReport(root, scope);
    if (!result) return null;
    if (result.error) { warnings.push(result.file + ' · ' + result.error); return null; }
    const row = desktopRun(result);
    if (row.overview && !existsSync(join(root, row.overview))) row.overview = null;
    if (row.immutable && !existsSync(join(root, row.immutable))) row.immutable = null;
    return row;
  }
  async function replays() {
    const manifest = await read('tools/sim-parity/fixtures/fixed-rules/manifest.json', d => d, false);
    return history('tools/sim-parity/out/fixed-rules', 'result.json', (d, f, t) => fixedRun(d, f, t, manifest));
  }
  const receipts = async (directory, kind) => history(directory, 'report.json', (d, f, t) => receipt(d, kind, f, t));
  const provenance = 'tools/qa-desktop/provenance.py';
  const checksPromise = receipts(process.env.EMPIRE_VERIFY_OUT || 'tmp/verify-hub', 'verify');
  async function latestLab() {
    const files = ['tmp/sim-lab/latest.json', 'tmp/sim-lab/batch.json'];
    // --no-html under verify writes a private batch, not the operator's rolling latest.json.
    for (const run of await checksPromise) {
      if (run.steps.some(s => s.id === 'sim:lab')) files.push(fileOf(root, resolve(root, dirname(run.file), 'lab/batch.json')));
    }
    const labs = await Promise.all(files.map(file => read(file, labRun)));
    return labs.filter(Boolean).sort(latestFirst)[0] ?? null;
  }
  const [git, queue, current, full, focused, checks, playtest, release, fixed, lab, arena] = await Promise.all([
    observe('Git', () => gitState(root)),
    observe('队列', async () => JSON.parse(await run(root, process.execPath, ['tools/job-lock/cli.mjs', 'status', '--json']))),
    !options.quick && existsSync(join(root, provenance)) && existsSync(join(root, 'target/debug/empire-client.exe')) ?
      observe('本地指纹', async () => JSON.parse(await run(root, 'python', ['-B', provenance]))) : null,
    observe('全量巡检', () => qa('full')), observe('定向巡检', () => qa('focused')), checksPromise,
    receipts('tmp/desktop-playtest', 'playtest'), receipts('tmp/release-check', 'release'), replays(),
    latestLab(),
    read(options.arena ? fileOf(root, resolve(root, options.arena, 'summary.json')) : 'tmp/sim-arena-rs/summary.json',
      (d, file, timestamp) => ({
        file, timestamp, count: d.totals.games, wins: d.totals.decisiveGames, draws: d.totals.draws,
        timeouts: d.totals.timeouts, replayed: d.replayCheckedIndices?.length,
      }), !options.arena),
  ]);
  for (const row of [full, focused, ...checks, ...playtest, ...release]) {
    if (row) row.identity = freshness(row, git, current);
  }
  return {
    generatedAt: new Date().toISOString(), quick: !!options.quick, git, queue, current, qa: { full, focused },
    receipts: [...checks, ...playtest, ...release].sort(latestFirst), fixed, lab, arena, warnings,
  };
}
