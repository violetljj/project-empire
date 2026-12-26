// Explicit, opt-in LAN timing gate. The public modes use a single temporary
// room. Never put the invitation in an argument, in the result or in a log.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { existsSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { provenance, saveReport } from './evidence.mjs';
import { queueJob } from '../job-lock/run.mjs';
import { inheritedLease, requireLease } from '../job-lock/queue.mjs';
import { summarize } from './metrics.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const { values: flags, positionals } = parseArgs({ allowPositionals: true, options: {
  built: { type: 'boolean' }, help: { type: 'boolean' }, 'audit-worlds': { type: 'boolean' },
  'probe-bin': { type: 'string' }, orders: { type: 'string' },
  warm: { type: 'string' }, duration: { type: 'string' }, delay: { type: 'string' }, wire: { type: 'string' },
} });
// Prefer an explicitly pinned example when other builds share the target directory.
const pinned = flags['probe-bin'];
const exe = pinned === undefined ? resolve(root, 'target/debug/examples/lan-latency.exe') : resolve(pinned);
const mode = positionals[0] ?? 'direct';
const audit = !!flags['audit-worlds'];
const online = ['public-direct', 'public-relay'].includes(mode);
const direct = ['direct', 'cut', 'nat', 'mapped', 'public-direct'].includes(mode);
const ms = Number(flags.duration ?? (online ? 42000 : mode === 'cut' ? 23000 : 16000));
const warm = Number(flags.warm ?? (online ? 7500 : 2500));
const delay = Number(flags.delay ?? 25);

function helper(children, args, stun) {
  const child = spawn(process.execPath, ['--import', 'tsx', 'tools/mp-server/src/embedded.ts', ...args], {
    cwd: root, windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'],
    env: { ...process.env, EMPIRE_LAN_TEST_LOOPBACK: '1', EMPIRE_LAN_TEST_STUN: stun },
  });
  child.stdin.on('error', () => {});
  const done = once(child, 'close');
  const lines = createInterface({ input: child.stdout });
  children.unshift(async () => {
    child.stdin.end();
    const timer = setTimeout(() => child.kill(), 4500);
    try {
      const [code] = await done;
      if (code !== 0) throw Error('连接助手未正常退出');
    } finally { clearTimeout(timer); }
  });
  return {
    cut() { child.stdin.end(); },
    async ready(url) {
      const timer = setTimeout(() => child.stdin.end(), 40_000);
      if (url) child.stdin.write(JSON.stringify({ url }) + '\n');
      try {
        for await (const line of lines) {
          const report = JSON.parse(line);
          if (report.error) throw Error('连接助手无法建立所选通道');
          if (report.port) return { ...report, ws: 'ws://127.0.0.1:' + report.port + report.ownerPath };
        }
        throw Error('连接助手提前退出');
      } finally { clearTimeout(timer); }
    },
  };
}

async function measure(host, guest, fallback, cut, wire) {
  const child = spawn(exe, [], { cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
    timeout: warm + ms + 60000, env: {
      ...process.env, TIMING_A: host, TIMING_B: guest, TIMING_FALLBACK: fallback ?? '',
      EMPIRE_LAN_AUDIT: audit ? '1' : '0',
      TIMING_ORDERS: flags.orders ?? 'scout',
      TIMING_MODE: direct ? 'direct' : online ? 'relay' : mode, TIMING_WARM_MS: String(warm),
      TIMING_DURATION_MS: String(ms),
    },
  });
  const raw = [];
  let interruption;
  const done = once(child, 'close');
  createInterface({ input: child.stdout }).on('line', text => {
    if (/^(BEGIN |END |[TSAR] \d+ )/.test(text)) raw.push(text);
    if (wire) {
      const update = /^T (\d+) 1 /.exec(text);
      if (update && Number(update[1]) >= warm) wire.capture(Number(update[1]));
    }
    if (text.startsWith('BEGIN ') && cut) interruption = setTimeout(cut, warm + 4700);
  });
  createInterface({ input: child.stderr }).on('line', line => {
    if (/^Error: /.test(line) && !/[:/]{2}|[0-9a-f]{32}/i.test(line)) console.error(line.slice(0, 180));
  });
  try {
    const [code] = await done;
    if (code !== 0) throw Error('对战探针未通过，不能把未完成的样本报为成功。');
    const summary = summarize(raw);
    if (flags.orders && summary.orderPattern !== flags.orders) throw Error('探针缺少所选发令模式，请重新构建。');
    if (summary.hashKind !== (audit ? 'world' : 'checkpoint') || !summary.finalWorldHashes) {
      throw Error('该探针未提供所需的世界校验，请不带 --built 重新构建。');
    }
    if (direct && summary.routeChanges?.[0]?.[1] !== 'direct') throw Error('未走直连');
    if (mode === 'cut' && summary.guestRoute !== 'relay') throw Error('未完成回退');
    if (mode !== 'cut' && (summary.guest.disconnects || summary.host.disconnects)) throw Error('测量时发生断线');
    return { raw, summary, ...(wire && { wire: wire.summary() }) };
  } finally { clearTimeout(interruption); }
}

async function run() {
  await requireLease();
  const settings = {
    template: 'blackwood_pass', seed: 1000, mapSize: 112, mode, warmMs: warm,
    durationMs: ms, auditWorlds: audit, ...(mode === 'nat' ? { oneWayMs: delay } : {}),
    ...(flags.wire && { guestWire: flags.wire }),
    ...(flags.orders && { orders: flags.orders }),
  };
  const origin = await provenance(exe, settings);
  const cleanup = [];
  let result;
  try {
    const sandbox = direct && !online ? ['--test-direct'] : [];
    const nat = mode === 'nat' ? await (await import('./nat.mjs')).openNat(delay) : undefined;
    if (nat) cleanup.push(nat.close);
    const mapping = mode === 'mapped' ? 'stun:stun.cloudflare.com:3478' : undefined;
    const host = await helper(cleanup, [...sandbox, ...(online ? ['--localhost-run'] : []),
      ...(direct ? ['--direct'] : [])], mapping ?? nat?.host).ready();
    const remote = online ? 'wss://' + host.label + '.lhr.life/' + host.guestKey
      : 'ws://127.0.0.1:' + host.port + '/' + host.guestKey;
    const proxy = mode === 'jitter' ? await (await import('./proxies.mjs')).openProxies(host.port) : undefined;
    if (proxy) cleanup.unshift(proxy.close);
    const guest = direct ? helper(cleanup, [...sandbox, '--join-peer'], mapping ?? nat?.guest) : undefined;
    const link = await guest?.ready(remote);
    if (direct && !link?.route) throw Error('直连未建立，不能作为直连样本');
    console.log('Timing', mode, link?.route ?? 'WebSocket', 'warm', warm, 'ms; sample', ms, 'ms');
    const endpoint = link?.ws ?? proxy?.env.EMPIRE_257_JITTER_PROXY ?? remote;
    const wire = flags.wire && await (await import('./wire.mjs')).compareWire(host.ws, endpoint, Number(flags.wire), nat);
    if (wire) cleanup.unshift(wire.close);
    result = await measure(wire?.owner ?? host.ws, wire?.guest ?? endpoint,
      direct ? remote : undefined, mode === 'cut' ? guest?.cut : undefined, wire);
    result.mode = mode;
    result.route = link?.route;
    if (nat) {
      result.nat = { delay, ...nat.stats() };
      if (!(result.nat.hostToGuest && result.nat.guestToHost)) throw Error('数据绕过了 NAT 仿真');
    }
  } finally {
    const failures = [];
    for (const close of cleanup) {
      try { await close(); } catch (error) { failures.push(error); }
    }
    if (failures.length) throw Error('连接助手未正常清理');
  }
  console.log('Verified', result.summary.turns, 'turns;', result.summary.hashKind, 'hashes; guest',
    JSON.stringify(result.summary.guest));
  if (result.wire) console.log('WebSocket bytes (without TCP/IP); optional UDP payload:', JSON.stringify(result.wire));
  await saveReport('lan-latency', mode, { ...origin, settings, ...result });
}

async function main() {
  const usage = 'node tools/lan-check/timing.mjs [local|direct|cut|nat|jitter|mapped|public-direct|public-relay] ' +
    '[--duration ms] [--warm ms] [--delay oneWayMs] [--audit-worlds] [--wire 2|3] [--orders scout|formation] [--built | --probe-bin <lan-latency.exe>]\n' +
    '--orders formation 连续选择本席开局侦骑和村民，下达列队行军令，并核实确认后多名成员移动。默认只测侦骑发令。\n' +
    'local / nat 的 --wire 指定访客传输版本，房主取另一个。统计预热后同局两端 WebSocket 帧；nat 另计直连 UDP 载荷。\n' +
    '--built 使用现有编译结果；--probe-bin 指定另存的延迟探针，两者均不重新编译。\n' +
    '默认记录周期检查点，--audit-worlds 额外计算每一回合的世界校验，会增加开销。\n' +
    'public-* 短暂开启 localhost.run；nat 本机模拟两个映射；mapped 强制 Cloudflare STUN 映射回流。';
  if (flags.help) return console.log(usage);
  if (flags.orders !== undefined && !['scout', 'formation'].includes(flags.orders)) throw Error(usage);
  if (flags.wire !== undefined && (!['2', '3'].includes(flags.wire) || !['local', 'nat'].includes(mode))) throw Error(usage);
  if (positionals.length > 1 || !['local', 'jitter', 'nat', 'cut'].includes(mode) && !direct && !online
      || ![warm, ms, delay].every(Number.isSafeInteger) || warm < 0 || warm > 30000
      || ms < (mode === 'cut' ? 16000 : 6000) || ms > 180000 || delay < 0 || delay > 500) throw Error(usage);
  if (pinned !== undefined && (flags.built || !statSync(exe, { throwIfNoEntry: false })?.isFile())) {
    throw Error('请单独用 --probe-bin 指定已构建的 lan-latency 探针文件。');
  }
  if (inheritedLease()) return run();
  if (!flags.built && pinned === undefined) {
    const build = await queueJob('lan-timing:build', ['cargo', 'build', '--locked', '-p', 'empire-host',
      '--example', 'lan-latency', '--jobs', '8'], { cwd: root, resource: 'compile' });
    if (build) throw Error('延迟探针编译失败');
  }
  if (!existsSync(exe)) throw Error('请先构建 lan-latency');
  process.exitCode = await queueJob('lan-timing:' + mode, [process.execPath, ...process.argv.slice(1)],
    { cwd: root, resource: 'sim', threads: 2 });
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
