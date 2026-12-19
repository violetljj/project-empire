import { execFile, spawn, type ChildProcess } from 'node:child_process';
import { readFileSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { parseArgs, promisify } from 'node:util';
import { cargoEnvironment } from '../../build-cache/env.mjs';
import { coverage, plan, type Mode, type Step } from './planner.js';
import { cargoProgress, failureSummary, nativeLane, QueueTiming } from './feedback.js';
import { checkoutPath, focusPlan, root } from './focus.js';
import { cargoChain, chainJob, splitChain } from './cargo-chain.js';
import { outcome, publish, revision, runFolder, type Result } from './report.js';

const exec = promisify(execFile);
const seconds = (ms: number) => (ms / 1000).toFixed(2) + 's';
const active = new Set<ChildProcess>();
let interrupted = false;

async function changedPaths(since?: string, only?: string[], staged?: boolean): Promise<string[]> {
  const git = async (...args: string[]) => (await exec('git', ['--no-optional-locks', ...args], {
    cwd: root, windowsHide: true, encoding: 'utf8', maxBuffer: 32 * 1024 * 1024,
  })).stdout;
  if (only || staged) {
    // Select paths, not an alternate checkout. Include both sides of renames
    // and never treat a typo or an empty index as a successful scoped run.
    const paths = new Set<string>();
    if (staged) {
      const list = await git('diff', '--cached', '--name-only', '--no-renames', '-z', '--');
      for (const file of list.split('\0')) if (file) paths.add(file);
      if (!paths.size) throw new Error('暂存区没有改动');
    }
    if (only) {
      // One Git process, even for many --only arguments. --error-unmatch also
      // rejects a single miss among valid tracked and untracked paths.
      const inputs = new Set(only.map(checkoutPath));
      if (inputs.has('')) throw new Error('--only 需要文件或子目录');
      // Runtime GLBs/VAT are deployed, not necessarily tracked. Respect an
      // explicit existing asset path without walking GBs of ignored outputs.
      for (const path of inputs) {
        if (!/^(?:crates\/empire-client\/assets|(?:packages\/client\/)?public\/assets)(?:\/|$)/.test(path)) continue;
        const stat = statSync(resolve(root, path), { throwIfNoEntry: false });
        if (!stat) continue; // Deleted tracked entries can still be selected by Git.
        paths.add(path + (stat.isDirectory() ? '/' : ''));
        inputs.delete(path);
      }
      if (!inputs.size) return [...paths];
      const list = await git('--literal-pathspecs', 'ls-files', '-z', '--cached', '--others',
        '--exclude-standard', '--error-unmatch', '--', ...inputs);
      if (!list) throw new Error('找不到检查路径：' + [...inputs].join(', '));
      for (const file of list.split('\0')) if (file) paths.add(file);
    }
    return [...paths];
  }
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

function directCommand(step: Step) {
  const cwd = resolve(root, step.cwd ?? '.');
  const req = createRequire(join(cwd, 'package.json'));
  let args = step.args;
  if (step.command === 'cargo' && process.platform === 'win32' && !process.env.EMPIRE_JOB_LOCK_LEASE) {
    // The standalone manifests are outside the root workspace. Set up the shared
    // target (including any first-run wrapper build) inside the compile lease.
    return { cwd, env: process.env, file: process.execPath, args: [
      'tools/job-lock/cli.mjs', 'run', '--name', step.id, '--resource', 'compile', '--',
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
  if (step.command === 'pnpm' || step.command === 'python' || step.command === 'pwsh') {
    if (step.command === 'python') env.PYTHONUTF8 = '1';
    return step.command === 'pnpm' && process.platform === 'win32'
      ? { cwd, env, file: env.ComSpec ?? 'cmd.exe', args: ['/d', '/c', 'pnpm', ...args] }
      : { cwd, env, file: step.command, args };
  }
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

function invocation(step: Step) {
  const cmd = directCommand(step);
  if (process.platform !== 'win32' || process.env.EMPIRE_JOB_LOCK_LEASE) return cmd;
  // Cargo, sim:lab and the fixed-rule runner already acquire their own leases.
  const resources: string[] = [];
  if (step.id === 'qa:visual') resources.push('gpu', '--output', join(root, 'tools/qa-visual/out'));
  else if (step.command === 'vitest' || step.command === 'pnpm') resources.push('light', '--threads', '6');
  else if (step.command === 'vite' || step.command === 'tsc' || ['sim:arena', 'assets:validate'].includes(step.id)) {
    resources.push('light', '--threads', '2');
  }
  else if (step.id.startsWith('test:')) resources.push('light', '--threads', step.command === 'node' ? '4' : '1');
  if (!resources.length) return cmd;
  if (step.id === 'typecheck' || step.command === 'pnpm') resources.push('--output', join(root, 'packages/sim/dist'));
  if (step.command === 'vite' || step.command === 'pnpm') resources.push('--output', join(root, 'packages/client/dist'));
  return { ...cmd, file: process.execPath, args: [
    join(root, 'tools/job-lock/cli.mjs'), 'run', '--name', step.id, '--resource', ...resources, '--', cmd.file, ...cmd.args,
  ] };
}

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
    if (step.id === 'sim:fixed-rules' || step.id === 'sim:lab' || step.command === 'cargo' || args[1] === 'run') {
      const progress = cargoProgress();
      for (const stream of [child.stdout, child.stderr]) {
        createInterface({ input: stream }).on('line', line => {
          queue.observe(line, performance.now());
          if (line.startsWith('[cargo-chain] ')) console.log(line);
          if (progress(line)) console.log('[' + step.id + '] ' + line);
          if (/^\[fixed-rules\] (?:START|PROGRESS|REUSE|\d+\/\d+ passed) |^\[job-lock\]/.test(line)) console.log(line);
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
      if (status === 'PASS' && step.id === 'hud:web') console.log(tail.trim());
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
  const runInfo = runFolder(new Date().toISOString());
  const { values } = parseArgs({ options: {
    mode: { type: 'string', default: 'smart' }, full: { type: 'boolean' },
    since: { type: 'string' }, plan: { type: 'boolean' }, explain: { type: 'boolean' }, 'with-build': { type: 'boolean' },
    only: { type: 'string', multiple: true }, staged: { type: 'boolean' },
    'check-tests': { type: 'boolean' }, retry: { type: 'boolean' },
    visual: { type: 'boolean' }, 'extra-scenarios': { type: 'string' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) {
    console.log('verify-hub --mode fast|smart|gate|full|accept [--full] [--visual] [--extra-scenarios id,id]\n'
      + '--since <Git revision>  同时检查从该提交到 HEAD 的改动（fast/smart/accept）\n'
      + '--only <文件或目录>      仅按指定路径选检查项，可重复（fast/smart）\n'
      + '--staged                按暂存路径选检查项，执行时仍读工作树（fast/smart）\n'
      + '--check-tests           Rust 只检查含测试的编译，不链接、不执行（fast）\n'
      + '--retry                 本地复验，固定回放可复用完全匹配的成功记录（gate）\n'
      + '--with-build            用 pnpm build 代替单独的 Vite 构建（full）\n'
      + '--explain               说明哪些路径触发检查，可与 --plan 组合\n'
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
  const scoped = Boolean(values.only || values.staged);
  if (scoped && (mode !== 'fast' && mode !== 'smart' || values.since !== undefined || values.only && values.staged)) {
    throw new Error('--only 和 --staged 仅适用于 fast/smart，不能彼此组合或与 --since 同用');
  }
  if (values['check-tests'] && mode !== 'fast') throw new Error('--check-tests 仅适用于 fast');
  if (values.retry && mode !== 'gate') throw new Error('--retry 仅适用于本地 gate 复验');
  if (values['with-build'] && mode !== 'full') throw new Error('--with-build 仅适用于 full');
  const paths = mode === 'focus' ? await watchBatch() : scan ? await changedPaths(values.since, values.only, values.staged) : [];
  const options = {
    visual: values.visual, extraScenarios, scoped, checkTests: values['check-tests'], retry: values.retry,
    withBuild: values['with-build'], labOut: values.plan ? undefined : runInfo.folder + '/lab',
  };
  const steps = mode === 'focus' ? focusPlan(paths) : plan(mode as Mode, paths, options);
  const { uncovered, groups } = coverage(mode === 'focus' ? 'fast' : mode as Mode, paths, steps, values.explain, options);
  const label = mode + (scoped ? ':scoped' : '') + (values['check-tests'] ? ':check-only' : '')
    + (values.retry ? ':retry' : '') + (values['with-build'] ? ':with-build' : '');
  console.log(`[verify] ${label}` + (scan ? ` · ${paths.length} 个${scoped ? '指定' : '变更'}路径` : ''));
  if (values.staged) console.log('[verify] 按暂存路径选择，执行时读取当前工作树。');
  if (values.retry) console.log('[verify] 本地复验，复用项不计为本次实跑；正式合并请执行 pnpm verify。');
  if (values['check-tests']) console.log('[verify] Rust 仅编译检查（含测试代码），不运行测试。');
  if (scan && !paths.length) console.log('[verify] 工作区干净，运行轻量快检。');
  if (values.explain) {
    if (!scan) console.log('[verify] 全仓门禁不按改动裁剪；固定规则等待前置检查通过。');
    for (const [checks, files] of groups) {
      console.log(`[verify] ${files.slice(0, 5).join(', ')}${files.length > 5 ? ' 等 ' + files.length + ' 项' : ''} → ${checks}`);
    }
    if (steps.some(s => s.id === 'scripts:syntax')) console.log('[verify] 脚本检查只解析语法；行为自测另列，不会启动客户端。');
    if (steps.some(s => s.id === 'sim:fixed-rules' && s.args.includes('short'))) {
      console.log('[verify] 日常仅跑短固定规则，可复用完全匹配的通过记录；完整冻结规则请运行 pnpm verify。');
    }
  }
  if (uncovered.length) console.error('[verify] 以下路径未覆盖，不能判为通过：\n  ' + uncovered.join('\n  '));
  if (!steps.length) console.error('[verify] 没有匹配的检查，未运行验收。');
  if (mode === 'smart' && paths.some(p => p.startsWith('packages/client/')) && !steps.some(s => s.id === 'qa:visual')) {
    console.log('[verify] 加 --visual 可检查 home、main、villager 三个界面。');
  }
  await guardTestInputs(steps);
  const chain = process.platform === 'win32' && !process.env.EMPIRE_JOB_LOCK_LEASE ? cargoChain(steps) : [];
  if (chain.length) console.log('[verify] Cargo ' + chain.length + ' 步共用一次编译排队，仍按顺序验收。');
  if (values.plan) {
    console.log('[verify] 计划预览，未执行验收');
    for (const step of steps) {
      const prerequisites = step.after?.length ? ' ← ' + step.after.join(', ') : '';
      const location = step.cwd ? ' (' + step.cwd + ')' : '';
      console.log(`${step.id}${prerequisites}\n  ${step.command} ${step.args.join(' ')}${location}`);
    }
    if (!steps.length || uncovered.length) process.exitCode = 1;
    return;
  }

  if (process.env.EMPIRE_JOB_LOCK_LEASE && steps.some(s => s.command === 'cargo')) {
    const { requireLease } = await import('../../job-lock/queue.mjs');
    const lease = await requireLease();
    if (lease.exclusive) await requireLease(true);
    else if (lease.resource !== 'compile') throw new Error('Cargo 需 compile 或独占租约，请直接运行 verify。');
  }
  const version = revision(root, scan && !scoped && !values.since ? Boolean(paths.length) : undefined);
  const admit = nativeLane(Boolean(process.env.EMPIRE_JOB_LOCK_LEASE));
  const jobs = new Map<string, Promise<Result>>();
  if (chain.length) {
    const batch = run(chainJob(chain))
      .catch((error: unknown): Result => ({ status: 'FAIL', ms: 0, tail: String(error) }))
      .then(result => splitChain(chain, result));
    chain.forEach(({ id }, i) => jobs.set(id, batch.then(rows => {
      const row = rows[i]!;
      if (row.status === 'FAIL') console.error('[' + id + '] ' + failureSummary(row.tail));
      return row;
    })));
  }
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
  const [results, source] = await Promise.all([Promise.all(steps.map(schedule)), version]);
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
  const result = outcome(steps, results, uncovered, interrupted);
  const elapsedMs = Math.round(performance.now() - started);
  const receipt = await publish({ ...runInfo, folder: resolve(root, runInfo.folder) },
    { ...source, mode, label, paths, elapsedMs, ...result });
  const passed = results.filter(r => r.status === 'PASS').length;
  console.log('[verify] 回执 ' + receipt);
  console.log(`[verify] ${label} ${result.passed ? 'PASS' : 'FAIL'} · ${passed}/${results.length} · ${seconds(elapsedMs)}`);
  if (!result.passed && !interrupted) process.exitCode = 1;
  if (result.passed && ['gate', 'full', 'accept'].includes(mode) && process.platform === 'win32'
      && !process.env.EMPIRE_JOB_LOCK_DIR && process.env.EMPIRE_AUTO_CLEAN !== '0') {
    // The detached worker checks the daily cooldown and queue. No scan on fast/watch/build.
    const env = { ...process.env };
    delete env.EMPIRE_JOB_LOCK_LEASE;
    const child = spawn(process.execPath, [join(root, 'tools/clean-workspace/test-sweep.mjs'), '--automatic'],
      { cwd: root, env, stdio: 'ignore', detached: true, windowsHide: true });
    child.once('error', error => console.warn('[clean:tests] ' + error.message));
    child.unref();
  }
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
