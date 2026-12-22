import { execFileSync, spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { inheritedLease } from '../job-lock/queue.mjs';
import { queueJob } from '../job-lock/run.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = realpathSync.native(resolve(here, '../..'));
const script = join(here, 'portable.py');
const usage = `pnpm verify:release [--plan] [--out-dir <new-directory>] [--temp-stage] [--upgrade-from <quick.empiresave>]
pnpm verify:release --smoke (--zip <file> | --dir <folder>) [--plan] [--temp-stage] [--upgrade-from <quick.empiresave>]
pnpm verify:release --check [--zip <file> | --dir <folder>]

Full: verify:full with queued pnpm build, desktop build + QA, fresh ZIP + external launch.
Out dir: reserve a fresh directory for the new ZIP only. No existing package is replaced.
Smoke: trusted local portable build only. New packages run in the background; legacy builds may activate.
Upgrade: copy a previous build's seat-0 F5 save into a second, isolated profile. Use a test game in progress.
Temp stage: put only the throwaway installation and test profiles in the Windows user's local Temp folder.
Check: read-only source inventory or package layout; no extraction, build, launch or report.
Plan: print steps without running them. Smoke and check do NOT constitute a full release.`;

export function options(args) {
  const { values: v } = parseArgs({ args, options: {
    plan: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
    smoke: { type: 'boolean' }, check: { type: 'boolean' }, 'temp-stage': { type: 'boolean' },
    'upgrade-from': { type: 'string', multiple: true }, 'out-dir': { type: 'string', multiple: true },
    zip: { type: 'string', multiple: true }, dir: { type: 'string', multiple: true },
  } });
  if (v.help) return v;
  if (v.smoke && v.check) throw Error('Choose --smoke or --check.');
  if (v.check && v['temp-stage']) throw Error('Read-only checks never stage a copy.');
  const outputs = v['out-dir'] ?? [];
  if (outputs.length && (v.check || v.smoke || outputs.length !== 1 || !outputs[0].trim())) {
    throw Error('Use --out-dir once, with a new ZIP directory in full verification.');
  }
  const previous = v['upgrade-from'] ?? [];
  if (previous.length && (v.check || previous.length !== 1 || !/\.empiresave$/i.test(previous[0]))) {
    throw Error('Use --upgrade-from with a single .empiresave and an actual launch.');
  }
  const files = [...(v.zip ?? []), ...(v.dir ?? [])];
  if (files.length > 1 || files.some(file => !file.trim()) || (v.smoke && !files.length)) {
    throw Error('Specify exactly one --zip <file> or --dir <folder>.');
  }
  if (files.length && !v.smoke && !v.check) throw Error('Existing packages require --smoke or --check.');
  return { ...v, scope: v.check ? 'check' : v.smoke ? 'smoke' : 'full',
    output: outputs.length ? resolve(outputs[0]) : undefined,
    previous: previous.length ? resolve(previous[0]) : undefined,
    source: files.length ? resolve(files[0]) : undefined, kind: v.dir ? 'dir' : 'zip' };
}

function invoke(program, args) {
  const env = { ...process.env, PYTHONUTF8: '1' };
  delete env.EMPIRE_PROBE_EXE;
  return new Promise((accept, reject) => {
    const child = spawn(program, args, { cwd: root, env, stdio: 'inherit', windowsHide: true });
    child.once('error', reject);
    child.once('close', (code, signal) => code === 0 ? accept() : reject(Error(`exit ${signal ?? code}`)));
  });
}

// Prefer the pnpm JS entry over a shell. The direct node CLI fallback receives
// only fixed script names and generated run IDs, never the user's input paths.
function pnpm(...args) {
  const cli = process.env.npm_execpath;
  if (cli && /(?:^|[\\/])pnpm\.[cm]?js$/i.test(cli)) return invoke(process.execPath, [cli, ...args]);
  return invoke(process.env.ComSpec ?? 'cmd.exe', ['/d', '/c', 'pnpm', ...args]);
}

export function plan(v, id, folder) {
  const steps = [];
  const add = (name, detail, run) => steps.push({ id: name, detail, run });
  const out = v.output ?? `dist/desktop/${id}`;
  const version = JSON.parse(readFileSync(join(root, 'package.json'))).version;
  const source = v.source ?? resolve(root, out, `ProjectEmpire-${version}-win64.zip`);
  const python = (...args) => invoke('python.exe', ['-B', script, ...args]);
  if (v.check) {
    if (v.source) add('layout', `read-only ${v.kind}: ${source}`, () => python('check', v.kind, source));
    else add('inventory', 'node tools/desktop-package/cli.mjs --check',
      () => invoke(process.execPath, ['tools/desktop-package/cli.mjs', '--check']));
    return steps;
  }
  if (!v.smoke) {
    add('verify:full', 'pnpm verify:full --with-build (queued pnpm build replaces build:vite)',
      () => pnpm('verify:full', '--with-build'));
    for (const gate of ['desktop:build', 'qa:desktop', 'qa:play']) add(gate, `pnpm ${gate}`, () => pnpm(gate));
    // Pass arbitrary paths as one argument even when run outside pnpm on Windows.
    add('desktop:package', `pnpm desktop:package --out-dir ${out}`,
      () => invoke(process.execPath, ['tools/desktop-package/cli.mjs', '--out-dir', out]));
  }
  let scratch;
  const stageNote = v['temp-stage'] ? 'user Temp copy' : 'external copy';
  add('stage', `${stageNote} from ${v.kind}: ${source}`, async () => {
    // Resolve the same Windows known folder as cleanup and install-mode.
    // Never accept a caller-supplied path for a recursive delete.
    const parent = v['temp-stage'] ? execFileSync('pwsh.exe',
      ['-NoProfile', '-NonInteractive', '-File', join(here, 'staging.ps1'), '-UserTemp'],
      { encoding: 'utf8', windowsHide: true }).trim() : dirname(root);
    scratch = mkdtempSync(join(parent, '.empire-release-'));
    writeFileSync(join(scratch, '.owner'), id, { flag: 'wx' });
    await python('stage', v.kind, source, scratch);
    if (v.kind === 'zip') return `${statSync(source).size} compressed bytes`;
  });
  const extra = v.previous ? [v.previous] : [];
  const activity = 'GPU queue: isolated profile, P2P + LAN, window + local assets + WebView2 + tick 20; current builds: play/save/load/verdict/restart';
  add('launch', activity + (v.previous ? '; independent previous-save upgrade' : ''), async () => {
    const code = await queueJob('portable smoke', ['python.exe', '-B', script, 'launch', scratch, folder, ...extra],
      { cwd: root, resource: 'gpu', env: { ...process.env, PYTHONUTF8: '1' } });
    if (code) throw Error(`exit ${code}; see ${join(folder, 'game.log')}`);
    const result = JSON.parse(readFileSync(join(folder, 'launch.json')));
    const trace = result.journey
      ? `; build ${result.identity.revision.slice(0,12)}${result.identity.dirty ? '+dirty' : ''}, load ${result.journey.restoredTick}, verdict, restart, missing HUD/data, install preserved`
      : '; legacy layout only';
    if (v.previous && !result.upgrade?.sourceUnchanged) throw Error('Missing previous-save proof');
    const upgraded = result.upgrade ? `; upgraded ${result.upgrade.tick} → ${result.upgrade.advancedTick}` : '';
    return `P2P: ${result.p2pRuntime}, LAN: ${result.loopbackRelay}, ${result.startupMs} ms, seed ${result.seed}, checkpoint ${result.checkpointHash}${trace}${upgraded}`;
  });
  add('cleanup', 'remove only this external copy and private profile', async () => {
    if (scratch) await invoke('pwsh.exe', ['-NoProfile', '-NonInteractive', '-File', join(here, 'cleanup.ps1'), scratch, id]);
  });
  return steps;
}

export async function runSteps(steps, stopped = () => false) {
  const rows = [];
  let failed = false;
  for (const { id, detail, run } of steps) {
    if ((failed || stopped()) && id !== 'cleanup') {
      rows.push({ id, status: 'SKIP', ms: 0, detail: stopped() ? 'interrupted' : 'earlier step failed' });
      continue;
    }
    const start = performance.now();
    console.log(`[release] ${id}: ${detail}`);
    const row = { id, detail, status: 'PASS' };
    try {
      const result = await run();
      if (result) row.detail += `; ${result}`;
    }
    catch (error) {
      failed = true;
      row.status = 'FAIL';
      row.detail = `${detail}: ${error.message}`;
      console.error(`[release] ${id} FAIL: ${error.message}`);
    }
    rows.push({ ...row, ms: Math.round(performance.now() - start) });
  }
  return rows;
}

async function main() {
  const v = options(process.argv.slice(2));
  if (v.help) return console.log(usage);
  const startedAt = new Date().toISOString();
  const start = performance.now();
  const id = v.plan ? '<run>' : `${startedAt.slice(0, 19).replace(/[-:]/g, '')}-${randomUUID()}`;
  const folder = join(root, 'tmp/release-check', id);
  const steps = plan(v, id, folder);
  console.log(`[release] scope=${v.scope}${v.scope !== 'full' ? ' (not a full release)' : ''}`);
  if (v.plan) {
    for (const step of steps) console.log(`  ${step.id}: ${step.detail}`);
    return;
  }
  if (process.platform !== 'win32') throw Error('The Windows desktop release requires Windows.');
  if (v.output && existsSync(v.output)) throw Error('--out-dir must be a new directory.');
  if (v.previous && !statSync(v.previous).isFile()) throw Error('Expected a previous build’s F5 file.');
  if (!v.check && inheritedLease()) throw Error('Run verify:release directly; its steps acquire their own leases.');
  const git = (...args) => execFileSync('git', ['--no-optional-locks', ...args],
    { cwd: root, windowsHide: true, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 }).trim();
  const report = v.check ? null : { schema: 1, id, scope: v.scope, startedAt,
    commit: git('rev-parse', 'HEAD'), dirty: !!git('status', '--porcelain') };
  if (report) {
    mkdirSync(dirname(folder), { recursive: true });
    mkdirSync(folder);
  }
  let stopped = false;
  for (const signal of ['SIGINT', 'SIGTERM', 'SIGBREAK']) process.once(signal, () => { stopped = true; });
  const rows = await runSteps(steps, () => stopped);
  const passed = !stopped && rows.every(row => row.status === 'PASS');
  if (report) {
    const path = join(folder, 'report.json');
    writeFileSync(path, JSON.stringify({ ...report, passed, finishedAt: new Date().toISOString(),
      elapsedMs: Math.round(performance.now() - start), steps: rows }, null, 2) + '\n', { flag: 'wx' });
    console.log(`[release] ${passed ? 'PASS' : 'FAIL'} (${v.scope}) ${path}`);
  }
  if (!passed) process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error('[release]', error.message); process.exitCode = 1; });
}
