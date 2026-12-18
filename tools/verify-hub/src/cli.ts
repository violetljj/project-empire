import { execFile, spawn, type ChildProcess } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import { cargoEnvironment } from '../../build-cache/env.mjs';
import { plan, type Mode, type Step } from './planner.js';
import { failureSummary, nativeLane, QueueTiming } from './feedback.js';
import { focusPlan } from './focus.js';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const exec = promisify(execFile);
const seconds = (ms: number) => (ms / 1000).toFixed(2) + 's';
const active = new Set<ChildProcess>();
let interrupted = false;

async function changedPaths(since?: string): Promise<string[]> {
  const git = async (...args: string[]) => (await exec('git', ['--no-optional-locks', ...args], {
    cwd: root, windowsHide: true, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024,
  })).stdout;
  const committed = async () => {
    // Porcelain already includes the index and worktree, even before the first commit.
    if (since === undefined) return '';
    if (!since.trim()) throw new Error('--since 需要 Git 提交或分支');
    const revision = await git('rev-parse', '--verify', '--end-of-options', since + '^{commit}');
    // Compare commits, not the checkout: an unstaged revert must not hide a changed file.
    return git('diff', '--name-only', '--no-renames', '-z', revision.trim(), 'HEAD', '--');
  };
  const [status, diff] = await Promise.all([git('status', '--porcelain=v1', '-z', '--untracked-files=all'), committed()]);
  const paths = new Set(diff.split('\0').filter(Boolean));
  const entries = status.split('\0');
  for (let i = 0; i < entries.length; i++) {
    const entry = entries[i];
    if (!entry) continue;
    paths.add(entry.slice(3));
    if (/[RC]/.test(entry.slice(0, 2))) {
      const source = entries[++i];
      if (source) paths.add(source);
    }
  }
  return [...paths];
}

// Vitest imports workspace packages via dist; some tool tests also import dist by
// relative path. Start tests alongside tsc only when their runtime inputs are current.
async function guardTestInputs(steps: Step[]): Promise<void> {
  const tests = steps.filter(s => s.command === 'vitest' && !s.after?.includes('typecheck'));
  if (!tests.length) return;
  const required = new Map<Step, string[]>();
  for (const test of tests) {
    const filters = test.args.filter(a => a.endsWith('/tests') || a.endsWith('.test.ts'));
    const packages = new Set<string>();
    for (const path of filters) {
      const name = path.split('/').slice(0, 2).join('/');
      if (['tools/verify-hub', 'tools/squad-status'].includes(name)) continue;
      if (['tools/asset-validator', 'packages/assets-gen'].includes(name)) packages.add('contracts');
      else if (name === 'tools/data-lint') packages.add('data');
      else packages.add(/^packages\/(data|math|contracts)$/.exec(name)?.[1] ?? 'sim');
    }
    if (!filters.length) packages.add('sim');
    if (!packages.size) continue;
    const ts = await import('typescript');
    const runtimeProjects = packages.has('sim') ? ['sim'] : [...packages];
    const stale = runtimeProjects.map(p => `packages/${p}/tsconfig.json`).filter(config => {
      const host = ts.createSolutionBuilderHost(ts.sys);
      return !!ts.createSolutionBuilder(host, [resolve(root, config)], {}).getNextInvalidatedProject();
    });
    if (stale.length) required.set(test, stale);
  }
  if (!required.size) return;
  let build = steps.find(s => s.id === 'typecheck');
  if (!build) {
    build = { id: 'typecheck', command: 'tsc', args: ['-b'] };
    steps.unshift(build);
  }
  const shared = new Set([...required.values()].flat());
  if (!['tsconfig.json', 'packages/client/tsconfig.json', 'packages/sim/tsconfig.json'].some(p => build.args.includes(p))) {
    build.args.push(...[...shared].filter(p => !build.args.includes(p)));
  }
  for (const test of required.keys()) test.after = [...new Set([...(test.after ?? []), build.id])];
  console.log('[verify] 共享包有待编译的改动，相关 Vitest 套件将在类型检查通过后启动。');
}

function invocation(step: Step) {
  const cwd = resolve(root, step.cwd ?? '.');
  const req = createRequire(join(cwd, 'package.json'));
  let args = step.args;
  if (step.command === 'cargo' && process.platform === 'win32' && !process.env.EMPIRE_JOB_LOCK_LEASE) {
    // The standalone manifests are outside the root workspace. Set up the shared
    // target (including any first-run wrapper build) inside the compile lease.
    return { cwd, env: process.env, file: process.execPath, args: [
      'tools/job-lock/cli.mjs', 'run', '--name', step.id, '--exclusive', '--',
      process.execPath, 'tools/build-cache/cargo.mjs', ...args,
    ] };
  }
  const env = step.command === 'cargo' ? cargoEnvironment(root) : { ...process.env };
  // Only the managed runner checks TS references before scheduling Vitest.
  if (step.id === 'test:smoke' || step.args.includes('vitest.fast.config.ts')) {
    env.EMPIRE_SMOKE_COMPILED_INPUTS = '1';
  }
  if (step.command === 'cargo') {
    // Fixed planner arguments. CMD also accepts the Cargo .cmd shims used on Windows dev hosts.
    return process.platform === 'win32'
      ? { cwd, env, file: env.ComSpec ?? 'cmd.exe', args: ['/d', '/c', 'cargo', ...args] }
      : { cwd, env, file: 'cargo', args };
  }
  const node = process.execPath;
  if (step.command === 'tsx') {
    if (args[0] === '--tsconfig') {
      env.TSX_TSCONFIG_PATH = resolve(cwd, args[1]!);
      args = args.slice(2);
    }
    return { cwd, env, file: node, args: ['--import', 'tsx', ...args] };
  }
  if (step.command === 'node') return { cwd, env, file: node, args };
  const pkg = step.command === 'tsc' ? 'typescript' : step.command;
  const manifest = req.resolve(pkg + '/package.json');
  const bin = JSON.parse(readFileSync(manifest, 'utf8')).bin as string | Record<string, string>;
  const path = typeof bin === 'string' ? bin : bin[step.command];
  if (!path) throw new Error('找不到命令入口 ' + step.command);
  return { cwd, env, file: node, args: [resolve(dirname(manifest), path), ...args] };
}

type Result = { status: 'PASS' | 'FAIL' | 'SKIP'; ms: number; waitMs?: number; tail: string };
const tailLimit = 16_384;

function run(step: Step, laneWait?: number): Promise<Result> {
  const started = performance.now();
  console.log('▶ ' + step.id);
  return new Promise(resolveResult => {
    const queue = new QueueTiming();
    let tail = '';
    const { cwd, args, env, file } = invocation(step);
    const child = spawn(file, args, {
      cwd, env, shell: false, windowsHide: true, detached: process.platform !== 'win32',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    active.add(child);
    for (const pipe of [child.stdout, child.stderr]) {
      pipe.setEncoding('utf8');
      pipe.on('data', (chunk: string) => { tail = (tail + chunk).slice(-tailLimit); });
    }
    if (step.id === 'sim:fixed-rules' || step.command === 'cargo') {
      for (const stream of [child.stdout, child.stderr]) {
        createInterface({ input: stream }).on('line', line => {
          queue.observe(line, performance.now());
          if (/^\[fixed-rules\] (?:START|PROGRESS) |^\[job-lock\]/.test(line)) console.log(line);
        });
      }
    }
    child.once('error', error => { tail += '\n' + error.message; });
    child.once('close', (code, signal) => {
      active.delete(child);
      const status = code === 0 && !signal ? 'PASS' : 'FAIL';
      const ms = performance.now() - started + (laneWait ?? 0);
      console.log(`${status === 'PASS' ? '✓' : '✗'} ${step.id}  ${seconds(ms)}`);
      if (status === 'FAIL') tail += '\n' + (signal ?? 'exit ' + code);
      resolveResult({ status, ms, tail, waitMs: queue.waitMs ?? laneWait });
    });
  });
}

function stop(signal: NodeJS.Signals) {
  if (interrupted) return;
  interrupted = true;
  process.exitCode = signal === 'SIGINT' ? 130 : 143;
  for (const child of active) {
    if (!child.pid || child.exitCode !== null || child.signalCode !== null) continue;
    if (process.platform === 'win32') {
      spawn('taskkill', ['/pid', String(child.pid), '/t', '/f'], { windowsHide: true, stdio: 'ignore' })
        .on('error', () => child.kill());
    } else {
      try { process.kill(-child.pid, 'SIGTERM'); } catch { child.kill(); }
    }
  }
}

async function main() {
  const started = performance.now();
  const { values } = parseArgs({ options: {
    mode: { type: 'string', default: 'smart' }, full: { type: 'boolean' },
    since: { type: 'string' }, plan: { type: 'boolean' },
    visual: { type: 'boolean' }, 'extra-scenarios': { type: 'string' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) {
    console.log('verify-hub --mode fast|smart|gate|full|accept [--full] [--visual] [--extra-scenarios id,id]\n'
      + '--since <Git revision>  同时检查从该提交到 HEAD 的改动（fast/smart/accept）\n'
      + '--plan                  只看步骤、命令和前置依赖，不执行验收');
    return;
  }
  const mode = values.full ? 'full' : values.mode;
  if (!['fast', 'smart', 'gate', 'full', 'accept', 'focus'].includes(mode)) throw new Error('未知模式 ' + mode);
  const extraScenarios = values['extra-scenarios']?.split(',').map(s => s.trim());
  if (extraScenarios?.some(s => !/^[a-z0-9][a-z0-9_-]*$/i.test(s))) throw new Error('--extra-scenarios 需要逗号分隔的场景 ID');
  if ((values.visual || extraScenarios) && mode !== 'smart' && mode !== 'accept') {
    throw new Error('--visual 与 --extra-scenarios 适用于 smart 和 accept 模式');
  }
  const scan = mode === 'fast' || mode === 'smart' || mode === 'accept';
  if (!scan && values.since !== undefined) throw new Error('--since 适用于 fast、smart 和 accept 模式');
  const paths = mode === 'focus' ? await watchBatch() : scan ? await changedPaths(values.since) : [];
  const steps = mode === 'focus' ? focusPlan(paths) : plan(mode as Mode, paths, { visual: values.visual, extraScenarios });
  console.log(`[verify] ${mode}` + (scan ? ` · ${paths.length} 个变更路径` : ''));
  if (scan && !paths.length) console.log('[verify] 工作区干净，运行轻量快检。');
  if (mode === 'smart' && paths.some(p => p.startsWith('packages/client/')) && !steps.some(s => s.id === 'qa:visual')) {
    console.log('[verify] 加 --visual 可检查 home、main、villager 三个界面。');
  }
  await guardTestInputs(steps);
  if (values.plan) {
    console.log('[verify] 计划预览，未执行验收');
    for (const step of steps) {
      const prerequisites = step.after?.length ? ' ← ' + step.after.join(', ') : '';
      const location = step.cwd ? ' (' + step.cwd + ')' : '';
      console.log(`${step.id}${prerequisites}\n  ${step.command} ${step.args.join(' ')}${location}`);
    }
    return;
  }

  const admit = nativeLane(Boolean(process.env.EMPIRE_JOB_LOCK_LEASE));
  const jobs = new Map<string, Promise<Result>>();
  const schedule = (step: Step): Promise<Result> => {
    const existing = jobs.get(step.id);
    if (existing) return existing;
    const dependencies = step.after ?? [];
    const job = Promise.all(dependencies.map(id => {
      const dependency = steps.find(s => s.id === id);
      if (!dependency) throw new Error('缺少前置步骤 ' + id);
      return schedule(dependency);
    })).then(async results => {
      const blocked = dependencies.filter((_, i) => results[i]!.status !== 'PASS');
      if (interrupted || blocked.length) {
        return { status: 'SKIP', ms: 0, tail: interrupted ? '验收已中断' : '前置未通过 ' + blocked.join(', ') } as Result;
      }
      const result = await admit(step, async (waitMs): Promise<Result> => {
        if (interrupted) return { status: 'SKIP', ms: waitMs ?? 0, waitMs, tail: '验收已中断' };
        return run(step, waitMs);
      }).catch((error: unknown): Result => ({ status: 'FAIL', ms: 0, tail: String(error) }));
      // Don't hold the first actionable error behind a long replay or a queued build.
      if (result.status === 'FAIL') console.error('[' + step.id + '] ' + failureSummary(result.tail));
      return result;
    });
    jobs.set(step.id, job);
    return job;
  };
  const results = await Promise.all(steps.map(schedule));
  console.table(results.map((r, i) => ({ 检查: steps[i]!.id,
    状态: { PASS: '✅ PASS', FAIL: '❌ FAIL', SKIP: '— SKIP' }[r.status], 总耗时: seconds(r.ms),
    队列等待: r.waitMs === undefined ? '—' : seconds(r.waitMs),
    扣除排队: r.waitMs === undefined ? '—' : seconds(r.ms - r.waitMs) })));
  for (const [i, result] of results.entries()) {
    const lines = result.tail.trim().split(/\r?\n/);
    if (result.status === 'SKIP') console.error('[' + steps[i]!.id + '] ' + result.tail);
    if (result.status === 'PASS' && steps[i]!.command === 'vitest') {
      console.log(lines.filter(line => /^\s*(Test Files|Tests)\s/.test(line)).join('\n').trim());
    } else if (result.status === 'PASS' && steps[i]!.id === 'test:node') {
      console.log(lines.filter(line => /^(?:ℹ|#) (?:tests|pass|fail|skipped) /.test(line)).join(' · '));
    }
    if (steps[i]!.id === 'qa:visual' && result.status !== 'SKIP') {
      if (result.status === 'PASS') console.log(lines.find(line => line.startsWith('[qa:visual] PASS')) ?? '视觉巡检通过');
      console.log('视觉截图 ' + join(root, 'tools/qa-visual/out'));
    }
  }
  const failed = results.filter(r => r.status !== 'PASS').length;
  console.log(`[verify] ${mode} ${failed ? 'FAIL' : 'PASS'} · ${results.length - failed}/${results.length} · ${seconds(performance.now() - started)}`);
  if (failed && !interrupted) process.exitCode = 1;
}

// Private pipe from watch.ts. Read only after job-lock grants this child a slot.
async function watchBatch(): Promise<string[]> {
  if (process.platform === 'win32' && !process.env.EMPIRE_JOB_LOCK_LEASE) throw new Error('请通过 pnpm verify:watch 启动');
  console.log('[verify] awaiting edits');
  const lines = createInterface({ input: process.stdin });
  for await (const line of lines) {
    const paths: unknown = JSON.parse(line);
    if (Array.isArray(paths) && paths.every(p => typeof p === 'string')) return paths;
    break;
  }
  throw new Error('未收到有效的变更列表');
}

process.once('SIGINT', () => stop('SIGINT'));
process.once('SIGTERM', () => stop('SIGTERM'));
main().catch(error => { console.error('[verify] ' + String(error)); process.exitCode = 1; });
