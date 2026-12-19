import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, realpathSync, statSync, watch, type FSWatcher } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { parseArgs } from 'node:util';
import { checkoutPath, Edits, focusPlan, root, sourcePath } from './focus.js';

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  once: { type: 'boolean' }, plan: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
} });

function fingerprint(path: string): string | undefined {
  try {
    const file = resolve(root, path);
    const stat = statSync(file, { throwIfNoEntry: false });
    if (stat?.isFile() && stat.size <= 1024 * 1024) return createHash('sha256').update(readFileSync(file)).digest('hex');
  } catch (error) {
    // The editor may still hold or rename the file. Always recheck if uncertain.
    console.warn('[watch] 无法比较本次保存，重新检查：' + String(error));
  }
}

function launch(edits: Edits, stop: AbortSignal, snapshot: Map<string, string>, compile: boolean): Promise<{ paths: string[]; ok: boolean }> {
  const command = ['--import', 'tsx', 'tools/verify-hub/src/cli.ts', '--mode', 'focus'];
  // Only a fixed list of JS/TS files can never acquire a Rust edit while queued.
  const args = process.platform === 'win32' && !process.env.EMPIRE_JOB_LOCK_LEASE
    ? ['tools/job-lock/cli.mjs', 'run', '--name', 'verify-watch', '--resource',
      ...(compile ? ['compile'] : ['light', '--threads', '6']), '--', process.execPath, ...command]
    : command;
  return new Promise((accept, reject) => {
    const child = spawn(process.execPath, args, { cwd: root, stdio: ['pipe', 'pipe', 'inherit'], windowsHide: true });
    // Until the handshake no check has started. After it, let in-flight work finish on 'q'.
    const cancelQueued = () => { child.kill(); };
    stop.addEventListener('abort', cancelQueued, { once: true });
    let sent: string[] | undefined;
    let fault: Error | undefined;
    child.once('error', error => { fault = error; });
    child.stdin.on('error', error => { fault = error; });
    createInterface({ input: child.stdout }).on('line', line => {
      if (sent || line !== '[verify] awaiting edits') return console.log(line);
      if (stop.aborted) return;
      stop.removeEventListener('abort', cancelQueued);
      const { paths, saves } = edits.take();
      sent = paths;
      snapshot.clear();
      for (const path of paths) {
        const digest = fingerprint(path);
        if (digest) snapshot.set(path, digest);
      }
      console.log(`[watch] ${saves} 个事件 → ${paths.length} 个文件 · ${paths.slice(0, 6).join(', ')}${paths.length > 6 ? ' …' : ''}`);
      child.stdin.end(JSON.stringify(paths) + '\n');
    });
    child.once('close', (code, signal) => {
      stop.removeEventListener('abort', cancelQueued);
      if (fault || !sent) reject(fault ?? new Error('检查进程未启动：' + (signal ?? code)));
      else accept({ paths: sent, ok: code === 0 && !signal });
    });
  });
}

function main() {
  if (values.help) {
    console.log('pnpm verify:watch [目录或文件 ...] [--once | --plan]\n'
      + '不传路径：等待 packages、crates、tools 和根配置的源码改动。目录从下次保存开始，文件先检查一次。\n'
      + '--once 只检查指定文件一次。--plan 仅预览这些文件的检查。\n'
      + 'Rust 跑对应包测试，Node 脚本优先同目录测试，只改 Vitest 测试则跑这些文件（含慢测），其余走智能检查。不是提交门禁。\n'
      + '回车重跑上轮，q 结束；失败和运行中变动的范围会随下一次保存重新检查。');
    return;
  }
  if (values.once && values.plan) throw new Error('请只选 --once 或 --plan 之一');
  const single = values.once || values.plan;
  const files = new Set<string>();
  const dirs = new Set<string>();
  for (const arg of positionals.length ? positionals : ['packages', 'crates', 'tools', '.cargo']) {
    const path = checkoutPath(arg);
    const abs = resolve(root, path);
    checkoutPath(realpathSync(abs));
    if (statSync(abs).isDirectory()) {
      if (single) throw new Error('--once 和 --plan 需要指定源码文件，不接受目录');
      if (!path || !sourcePath(path + '/sample.ts')) throw new Error('请指定源码子目录，或不传路径');
      dirs.add(path);
    } else {
      if (!sourcePath(path)) throw new Error('不是可监听的源码文件：' + path);
      files.add(path);
    }
  }
  if (values.plan) {
    for (const step of focusPlan([...files])) console.log(step.id + ': ' + [step.command, ...step.args].join(' '));
    return;
  }

  const edits = new Edits();
  const snapshot = new Map<string, string>();
  const compile = dirs.size > 0 || !files.size ||
    [...files].some(path => !/^(packages|tools)\/.+\.[cm]?[jt]sx?$/.test(path));
  const stop = new AbortController();
  const handles: FSWatcher[] = [];
  let timer: NodeJS.Timeout | undefined;
  let busy = false;
  let closed = false;
  let previous: string[] = [];
  let input: ReturnType<typeof createInterface> | undefined;
  function close() {
    closed = true;
    stop.abort();
    clearTimeout(timer);
    input?.close();
    // On Windows a paused, still-open pipe can keep Node alive after readline.close().
    if (input && !process.stdin.isTTY) process.stdin.destroy();
    for (const handle of handles) handle.close();
    if (edits.dirty) process.exitCode = 1;
  }
  function fail(error: unknown) {
    close();
    console.error('[watch] ' + String(error));
    process.exitCode = 1;
  }
  async function run() {
    busy = true;
    const { paths, ok } = await launch(edits, stop.signal, snapshot, compile);
    busy = false;
    previous = paths;
    edits.complete(paths, ok);
    if (!ok || edits.dirty) snapshot.clear();
    if (closed) {
      if (!ok) process.exitCode = 1;
      return;
    }
    process.exitCode = ok ? 0 : 1;
    if (single) return;
    if (edits.dirty) {
      console.log('[watch] 运行期间文件发生变化，上轮不是最终结果，合并重验。');
      schedule();
    } else {
      console.log(ok ? '[watch] 本轮通过，等待保存。' : '[watch] 本轮失败，下一轮将带上本次文件。');
    }
  }
  function schedule() {
    if (busy || closed) return;
    clearTimeout(timer);
    timer = setTimeout(() => { run().catch(fail); }, 120);
  }
  function listen(dir: string, recursive: boolean) {
    const abs = resolve(root, dir);
    const handle = watch(abs, { recursive }, (_, file) => {
      if (closed) return;
      if (!file) return fail('文件事件缺少路径，请重新开始并执行完整检查。');
      try {
        const path = checkoutPath(resolve(abs, file));
        if (!sourcePath(path) || (!recursive && positionals.length && !files.has(path))) return;
        // No saved pass is reused across runs, failures or an overlapping write.
        // Enter always bypasses this duplicate-notification filter.
        if (!busy && !edits.dirty && snapshot.has(path) && snapshot.get(path) === fingerprint(path)) {
          console.log('[watch] 内容未变，忽略重复通知：' + path);
          return;
        }
        edits.add(path);
        schedule();
      } catch (error) { fail(error); }
    });
    handle.on('error', fail);
    handles.push(handle);
  }
  try {
    if (!single) {
      for (const dir of dirs) listen(dir, true);
      if (!positionals.length) listen('', false);
      for (const parent of new Set([...files].map(dirname))) listen(parent, false);
      input = createInterface({ input: process.stdin });
      input.on('SIGINT', close);
      input.on('line', line => {
        if (line.trim() === 'q') close();
        else if (!line.trim() && previous.length) {
          for (const path of previous) edits.add(path);
          schedule();
        }
      });
      process.once('SIGINT', close);
      process.once('SIGTERM', close);
      console.log('[watch] 正在监听源码保存 · 局部检查，不代替提交门禁 · 回车重跑，q 退出');
    }
    for (const path of files) edits.add(path);
    if (edits.dirty) run().catch(fail);
  } catch (error) { fail(error); }
}

try { main(); } catch (error) { console.error('[watch] ' + String(error)); process.exitCode = 1; }
