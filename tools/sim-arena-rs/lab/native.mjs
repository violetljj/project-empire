import { spawn, spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { existsSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs';
import { delimiter, join, resolve } from 'node:path';
import { cargoEnvironment } from '../../build-cache/env.mjs';
import { sha } from './cases.mjs';

const windows = process.platform === 'win32';
const executable = name => windows ? name + '.exe' : name;

export function build(root) {
  // Cargo is the freshness check; never assume a binary left by another
  // worktree or a previous game's successful result belongs to this one.
  const start = performance.now();
  const env = cargoEnvironment(root);
  const build = spawnSync(process.execPath, ['tools/build-cache/cargo.mjs', 'build',
    '--release', '--jobs', '8', '--locked', '--manifest-path', 'tools/sim-arena-rs/Cargo.toml'],
    { cwd: root, stdio: 'inherit', windowsHide: true, env });
  if (build.error) throw build.error;
  if (build.status !== 0) throw Error('无头模拟器构建失败');
  const target = env.CARGO_TARGET_DIR;
  const binary = join(target, 'release', executable('empire-sim-arena'));
  return { target, binary, engine: sha(readFileSync(binary)), buildMs: Math.round(performance.now() - start) };
}

export function runCase(binary, input) {
  return new Promise((resolveCase, reject) => {
    const child = spawn(binary, ['lab'], { windowsHide: true });
    const output = [];
    const errors = [];
    child.stdout.on('data', bytes => output.push(bytes));
    child.stderr.on('data', bytes => errors.push(bytes));
    child.on('error', reject);
    child.stdin.on('error', error => { if (error.code !== 'EPIPE') reject(error); });
    child.on('close', code => {
      if (code !== 0) return reject(Error(Buffer.concat(errors).toString() || '模拟器异常退出：' + code));
      try {
        resolveCase(JSON.parse(Buffer.concat(output)));
      } catch (error) {
        reject(Error('模拟器返回的战报不完整：' + error.message));
      }
    });
    child.stdin.end(JSON.stringify(input));
  });
}

export async function pool(items, workers, task) {
  const rows = Array(items.length);
  let cursor = 0;
  let failure;
  const consume = async () => {
    while (!failure && cursor < items.length) {
      const index = cursor++;
      try { rows[index] = await task(items[index], index); }
      catch (error) { failure ??= error; }
    }
  };
  await Promise.all(Array.from({ length: Math.min(items.length, workers) }, consume));
  if (failure) throw failure;
  return rows;
}

// This is an engine save, not a reconstruction from sampled unit positions.
// A successful handoff is acknowledged by the client *after* Engine::from_save.
// The parent holds the interactive window, outside the worker's job lease.
// Only a small receipt and one transient game image pass between them.
export async function queueInspection(root, opts, queue) {
  const key = process.env.EMPIRE_LAB_PREPARE = randomUUID();
  const image = join(opts.out, 'inspect-'+key+'.empire-lab');
  const receipt = image+'.json';
  try {
    const code = await queue();
    if (code) return code;
    const prepared = JSON.parse(readFileSync(receipt,'utf8'));
    await launch(root, opts, image, prepared);
    return 0;
  } finally {
    delete process.env.EMPIRE_LAB_PREPARE;
    for (const path of [image,receipt]) if (existsSync(path)) unlinkSync(path);
  }
}

export async function inspect(root, target, out, row, opts, run) {
  const debug = join(target, 'debug');
  const client = join(debug, executable('empire-client'));
  if (!existsSync(client)) throw Error('未找到调试版桌面客户端：' + client);
  const key = process.env.EMPIRE_LAB_PREPARE;
  const image = join(out, 'inspect-' + (key || randomUUID()) + '.empire-lab');
  let handedOff = false;
  const shot = opts.shot && resolve(opts.shot);
  if (shot && existsSync(shot)) throw Error('截图已存在，请换一个文件名：' + shot);
  try {
    const result = await run({ ...row.input, image, ticks: opts.at, interval: 0, trace: false });
    if (opts.fixed && row.expectedOpening !== result.opening) throw Error('指令带开局与当前引擎不匹配');
    if (result.ticks !== opts.at) throw Error('对局已于 tick ' + result.ticks + ' 结束');
    if (opts.opening!=null && opts.opening!==result.opening)
      throw Error('当前开局与战报不一致，拒绝跳到另一局');
    const prepared = {debug, client, registry:row.input.registry, id:row.id,
      result:{ticks:result.ticks,hash:result.hash} };
    if (key && !shot) {
      writeFileSync(image+'.json',JSON.stringify(prepared),{flag:'wx'});
      handedOff = true;
    } else await launch(root,opts,image,prepared);
  } finally {
    if (!handedOff && existsSync(image)) unlinkSync(image);
  }
}

async function launch(root,opts,image,{debug,client,registry,id,result}) {
  const shot = opts.shot && resolve(opts.shot);
  const env = { ...process.env };
  for (const name of Object.keys(env)) if (name.startsWith('EMPIRE_')) delete env[name];
  const libs = windows ? spawnSync(process.env.ComSpec ?? 'cmd.exe',
    ['/d','/c','rustc','--print','target-libdir'], { encoding: 'utf8', windowsHide:true }).stdout?.trim() : '';
  for (const key of Object.keys(env)) if (key.toUpperCase()==='PATH') delete env[key];
  Object.assign(env, {
    PATH: [debug, join(debug, 'deps'), libs, process.env.PATH].filter(Boolean).join(delimiter),
    BEVY_ASSET_ROOT: join(root, 'crates/empire-client'),
    EMPIRE_CONTENT_REGISTRY: registry,
    EMPIRE_MATCH_CONFIG: image,
    EMPIRE_WEBVIEW2_HUD: shot ? '0' : '1',
    EMPIRE_PROBE_SIZE: '1600x900',
    EMPIRE_ASSET_WATCH: '0',
    RUST_LOG: 'warn',
  });
  if (opts.focus) env.EMPIRE_LAB_FOCUS = opts.focus;
  if (opts.zoom) env.EMPIRE_LAB_ZOOM = opts.zoom;
  if (shot) Object.assign(env, {
    EMPIRE_LAB_SHOT: shot, EMPIRE_LAB_SECONDS: '5', EMPIRE_PROBE_FPS: '1', EMPIRE_WINDOW_BACKGROUND: '1',
    EMPIRE_MATCH_PROBE: '1', EMPIRE_AUDIO: '0',
  });
  console.log(id + ' · tick ' + result.ticks + ' · ' + result.hash +
    (shot ? ' · 后台取景' : opts.fixed ? ' · 固定带已暂停，后续无自动指令' :
      ' · 已请求暂停进入，按 P 可继续；不自动执行后续外部指令'));
  await checkLaunch(client, root, env, result, Boolean(shot));
  if (shot) {
    const png = readFileSync(shot);
    if (png.toString('ascii', 1, 4) !== 'PNG' || !png.readUInt32BE(16)) throw Error('截图无效');
    console.log('实机画面（不包含独立的 WebView HUD）：' + shot);
  }
}

function checkLaunch(client, cwd, env, result, unattended) {
  return new Promise((done, reject) => {
    const proc = spawn(client, [], { cwd, env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
    const mark = 'EMPIRE_LAB_READY tick=' + result.ticks + ' hash=' + result.hash;
    let ready = false;
    let log = '';
    let tail = '';
    proc.stdout.on('data', bytes => {
      const line=tail+bytes;
      tail=line.slice(-4000);
      if (!ready && line.split(/\r?\n/).some(s => s.endsWith(mark))) {
        ready = true;
        console.log('桌面读档已核对：' + mark);
        if (!unattended) {
          try { unlinkSync(env.EMPIRE_MATCH_CONFIG); } catch { /* retry on close */ }
        }
      }
    });
    proc.stderr.on('data', bytes => { log = (log + bytes).slice(-1100); });
    proc.on('error', reject);
    const timeout = setTimeout(() => { if (!ready || unattended) proc.kill(); }, 90_000);
    proc.on('close', code => {
      clearTimeout(timeout);
      if (code === 0 && ready) done();
      else reject(Error('实机验收失败，退出码 ' + code + '。请确认客户端与模拟器版本相同。' + log + tail.slice(-260)));
    });
  });
}
