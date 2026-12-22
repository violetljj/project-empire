import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import { requireLease } from '../job-lock/queue.mjs';
import { openProxies } from './proxies.mjs';
import { checkpoint, compare } from './checkpoints.mjs';
import { provenance, saveReport } from './evidence.mjs';

const role = process.env.EMPIRE_LAN_PEER ?? 'local';
const selected = role.split(':')[0];

async function tests(relay, local, peer = role, onRoom, signal) {
  const cases = peer === 'escort' ? ['escort::recover_stalled_convoy'] : ['teams::two_vs_two'];
  if (local) {
    cases.push('conflicting_orders_under_jitter', 'delegation::shared_military_delegation', 'reconnect_one_co_ruler');
    cases.push('delivery::signals_handback_and_delivery', 'delivery::cut_while_paused');
    cases.push('economy_delivery::paid_orders_across_reclaim', 'teams::duel_finishes_after_reclaim');
    cases.push('teams::primary_resigns_after_reclaim');
    if (process.env.EMPIRE_LAN_LONG === '1') cases.push('blackwood_20_minutes');
  }
  // An invitation can contain a private token. Never put the URL on the
  // command line, and suppress it in transport diagnostics as well.
  const url = new URL(relay);
  const secrets = [relay, url.href, ...url.searchParams.values(), url.password, peer.split(':')[1]]
    .filter(Boolean).sort((a, b) => b.length - a.length);
  function clean(line) {
    for (const value of secrets) line = line.replaceAll(value, '[redacted]');
    return line.replace(/wss?:\/\/\S+/gi, '[relay]')
      .replace(/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}/gi, '[player]');
  }
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => !/^EMPIRE_257_/i.test(key)));
  const child = spawn(process.argv[2], [
    ...cases.map(name => 'network::tests::' + name),
    '--exact', '--ignored', '--nocapture', '--test-threads=1',
  ], { env: { ...env, ...local, EMPIRE_LAN_PEER: peer, EMPIRE_257_RELAY: relay }, windowsHide: true, signal });
  const done = once(child, 'close');
  let passed = 0;
  const checkpoints = [];
  const observations = [];
  async function consume(stream) {
    for await (const line of createInterface({ input: stream })) {
      const result = /^test result: ok\. (\d+) passed;/.exec(line);
      if (result) passed = Number(result[1]);
      const point = checkpoint(line);
      if (point) checkpoints.push(point);
      const room = /LAN ROOM ([A-Z0-9]{6}) /.exec(line);
      if (onRoom && room) {
        onRoom(room[1]);
        continue;
      }
      const observation = /(?:TASK257|LAN|NETWORK) PASS [a-z0-9= .;,()_-]+$/i.exec(line);
      if (observation) observations.push(observation[0]);
      console.log(clean(line));
    }
  }
  const [[code]] = await Promise.all([done, consume(child.stdout), consume(child.stderr)]);
  if (code !== 0 || passed !== cases.length) throw Error('联机验收失败或实跑项数不符。');
  if (peer === 'escort') {
    if (!observations.some(row => row.startsWith('NETWORK PASS convoy '))) throw Error('未取得商车卸货凭据。');
  } else if (checkpoints.length !== (peer === 'local' ? 2 : 1)) {
    throw Error('未收到匹配的双方检查点，请重编测试程序。');
  }
  return { cases, checkpoints, observations };
}

// Same host, separate native processes, no public room. Stop only this run's
// subprocesses if either peer fails, rather than waiting five minutes.
async function pair(relay) {
  const stop = new AbortController();
  const { promise: invitation, resolve: invite } = Promise.withResolvers();
  const host = tests(relay, null, 'host', invite, stop.signal);
  const timer = setTimeout(() => stop.abort(), 75_000);
  let guest;
  try {
    const code = await Promise.race([invitation, host.then(() => { throw Error('未获得本地房间。'); })]);
    guest = tests(relay, null, 'join:' + code, null, stop.signal);
    const peers = await Promise.all([host, guest]);
    return {
      cases: ['teams::two_vs_two (host)', 'teams::two_vs_two (guest)'],
      checkpoints: peers.flatMap(peer => peer.checkpoints), observations: [],
    };
  } finally {
    clearTimeout(timer);
    stop.abort();
    await Promise.allSettled([host, guest]);
  }
}

async function play() {
  if (process.env.EMPIRE_LAN_RELAY) return tests(process.env.EMPIRE_LAN_RELAY);
  const { createMpServer } = await import('../mp-server/src/server.ts');
  const relay = createMpServer();
  let proxies;
  try {
    const port = await relay.listen(0, '127.0.0.1');
    const address = 'ws://127.0.0.1:' + port + '/';
    if (role === 'pair-local') return await pair(address);
    if (role === 'escort') return await tests(address, null);
    proxies = await openProxies(port);
    return await tests(address, proxies.env);
  } finally {
    await proxies?.close();
    await relay.close();
  }
}

async function main() {
  await requireLease();
  if (!['local', 'pair-local', 'host', 'join', 'escort'].includes(selected)) throw Error('未知联机验收模式。');
  if (selected === 'escort' && process.env.EMPIRE_LAN_RELAY) throw Error('护车验收只在本机启动。');
  const settings = {
    template: selected === 'escort' ? 'longwater_demesne' : 'blackwood_pass',
    ...(selected === 'escort' ? { peers: 3, seats: 2, coRule: true, reveal: 'visible' } : {}),
    seed: 1000, mode: selected, hashKind: 'world', long: process.env.EMPIRE_LAN_LONG === '1',
    transport: process.env.EMPIRE_LAN_RELAY ? 'user-selected-relay' : 'loopback',
  };
  const origin = await provenance(process.argv[2], settings);
  const result = await play();
  if (result.checkpoints.length === 2) result.agreement = compare(result.checkpoints);
  await saveReport('lan-check', selected, { ...origin, settings, ...result });
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
