// Private end-to-end gate, not an Internet test. The packaged Node process has
// a clean environment and no npm search path. No transcript, address, room key
// or player token is ever attached to the diagnostic.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { on, once } from 'node:events';
import { createReadStream } from 'node:fs';
import { readdir, stat } from 'node:fs/promises';
import { createServer } from 'node:net';
import { join, resolve, basename, dirname } from 'node:path';
import { createInterface } from 'node:readline';
import { requireLease } from '../job-lock/queue.mjs';
import { prepareRelay } from '../desktop-package/relay.mjs';
import { provenance, saveReport } from './evidence.mjs';
import { ComparisonIssue, compareField, describeMatch, flowCase, portablePacing } from './field-flow.mjs';
import { testOutcome } from './field-player.mjs';
import { openProxies } from './proxies.mjs';

const [stage, duration, extra] = process.argv.slice(2);
const host = join(stage, 'host-test.exe');
const relay = join(stage, 'relay');
const tag = duration === '1' ? 'duel' : 'long';
const ttl = duration === '1' ? 130_000 : 1_600_000;
const paidCase = 'network::tests::economy_delivery::paid_orders_across_reclaim';
let phase = '准备';
function check(condition, problem) {
  if (!condition) {
    phase = problem;
    throw Error(problem);
  }
}

async function inventory() {
  const files = {};
  for (const name of (await readdir(relay, { recursive: true })).sort()) {
    const path = join(relay, name);
    const info = await stat(path);
    if (!info.isFile()) continue;
    const hash = createHash('sha256');
    for await (const bytes of createReadStream(path)) hash.update(bytes);
    files['relay/' + name.replaceAll('\\', '/')] = { size: info.size, sha256: hash.digest('hex') };
  }
  return files;
}

// One independent, single-room helper per scenario. Stop only our children
// and await all handles before handing the staging directory back to PowerShell.
async function trial(name, run) {
  phase = name;
  const children = [];
  function launch(exe, args, env, timeout = 24_000) {
    const { SystemRoot, TEMP, TMP } = process.env;
    const proc = spawn(exe, args, {
      cwd: stage, stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true, timeout,
      env: { SystemRoot, TEMP, TMP, PATH: join(SystemRoot, 'System32'), ...env },
    });
    const done = once(proc, 'close').then(([code]) => code, () => -1);
    const lines = createInterface({ input: proc.stdout, crlfDelay: Infinity });
    proc.stdin.on('error', () => {});
    function end(text) { if (!proc.stdin.destroyed) proc.stdin.end(text); }
    children.push({ proc, done, end, native: exe === host });
    return { proc, done, end, lines };
  }

  async function start(remote) {
    const child = launch(join(relay, 'node.exe'), [
      '--no-global-search-paths', join(relay, 'server.cjs'), '--test-direct', remote ? '--join-peer' : '--direct',
    ], { EMPIRE_LAN_TEST_LOOPBACK: '1' }, name === '双端终局' ? ttl : 45_000);
    const reply = once(child.lines, 'line', { signal: AbortSignal.timeout(15_000) });
    if (remote) child.proc.stdin.write(JSON.stringify({ url: remote }) + '\n');
    const info = JSON.parse((await reply)[0]);
    check(!info.error && Number.isInteger(info.port) && /^\/owner\/[0-9a-f]+$/.test(info.ownerPath), '便携助手启动');
    if (remote) {
      check(info.route?.local && info.route.remote && !info.route.reflexive, '本机直连');
    } else check(/^[0-9a-f]{32}$/.test(info.guestKey), '中继入口');
    const url = 'ws://127.0.0.1:' + info.port;
    return { owner: url + info.ownerPath, remote: url + '/' + info.guestKey, end: child.end };
  }

  function play(test, env, callback) {
    const child = launch(host, ['--exact', test, '--test-threads=1', '--ignored', '--nocapture'],
      env, test === flowCase ? ttl : 45_000);
    const rows = [];
    child.lines.on('line', line => { rows.push(line); callback?.(line); });
    return child.done.then(code => {
      check(code === 0 && rows.some(line => /^test result: ok\. 1 passed; 0 failed;/.test(line)), name);
      return rows;
    });
  }

  let result;
  try {
    const owner = await start();
    const guest = await start(owner.remote);
    result = await run(owner, guest, play);
  } finally {
    for (const child of children.reverse()) {
      if (child.native && child.proc.exitCode === null) child.proc.kill();
      else child.end();
    }
    const exits = await Promise.all(children.map(child => child.done));
    if (result) check(exits.every(code => code === 0), '子进程收尾');
  }
  return result;
}

// The helper's owner control pipe and the host's player socket are distinct.
// Losing a socket alone must never be called a deliberate shutdown.
async function ownerExit(owner, guest, explicit) {
  const sockets = [];
  function connect(url) {
    const socket = new WebSocket(url);
    sockets.push(socket);
    const inbox = [];
    socket.addEventListener('message', e => inbox.push(JSON.parse(e.data)));
    const closed = once(socket, 'close', { signal: AbortSignal.timeout(12_000) }).then(() => true, () => false);
    const wait = async (type, accept = () => true) => {
      const deadline = performance.now() + 3_500;
      while (performance.now() < deadline) {
        const row = inbox.find(m => m.type === type && accept(m));
        if (row) return row;
        await new Promise(done => setTimeout(done, 10));
      }
      check(false, '控管消息 ' + type);
    };
    return { closed, close: () => socket.close(), wait,
      notices: () => inbox.filter(m => m.type === 'error' && m.code === 'owner_left').length,
      send: async data => socket.send(JSON.stringify({ protocolVersion: (await wait('welcome')).protocolVersion,
        simulationBuild: 'desktop-v1-release-check', ...data })),
    };
  }
  try {
    const a = connect(owner.owner), b = connect(guest.owner);
    await a.send({ type: 'create_room', playerName: 'A', seatCount: 4, config: { templateId: 'blackwood_pass', seed: 1000 } });
    const { room: { roomCode } } = await a.wait('room_state');
    await b.send({ type: 'join_room', roomCode, playerName: 'B', seatIndex: 1 });
    await b.wait('room_state');
    await b.send({ type: 'update_seat', seatIndex: 1, ready: true });
    await a.wait('room_state', msg => msg.room.seats[1].ready);
    await a.send({ type: 'start_match' });
    await b.wait('match_started');
    a.close();
    check(await a.closed && b.notices() === 0, '误报主动退出');
    const at = performance.now();
    owner.end(explicit ? 'owner-left\n' : '');
    check(await b.closed && b.notices() === Number(explicit), '离场告知');
    return { explicit, notices: b.notices(), closedMs: Math.round(performance.now() - at) };
  } finally {
    for (const socket of sockets) socket.close();
  }
}

async function paid(owner, guest, play) {
  let cuts = 0;
  const signal = createServer(socket => { cuts++; socket.end(); guest.end(); });
  try {
    signal.listen(0, '127.0.0.1');
    await once(signal, 'listening');
    const rows = await play(paidCase, {
      EMPIRE_257_RELAY: owner.owner, EMPIRE_257_CUT_PROXY: guest.owner, EMPIRE_257_LOCAL_FALLBACK: owner.remote,
      EMPIRE_257_CUT_CONTROL: '127.0.0.1:' + signal.address().port,
    });
    const match = rows.map(row => /NETWORK PASS paid orders turns=(\d+) houses=1 queue=1 wood=(\d+) expired=3 merged=4/.exec(row)).filter(Boolean);
    check(cuts === 1 && match.length === 1, '切链后建造、训练、取消');
    return { turns: Number(match[0][1]), wood: Number(match[0][2]), houses: 1, queue: 1, expired: 3, merged: 4, cuts };
  } finally {
    if (signal.listening) await new Promise(done => signal.close(done));
  }
}

async function reject(url, roomCode, rules, expected) {
  const socket = new WebSocket(url);
  const messages = on(socket, 'message', { signal: AbortSignal.timeout(4_000), close: ['close', 'error'] });
  const read = async () => JSON.parse((await messages.next()).value[0].data);
  try {
    const hello = await read();
    check(hello.type === 'welcome' && /\+field\d+$/.test(hello.serverVersion), '中继能力版本');
    socket.send(JSON.stringify({ type: 'join_room', roomCode, seatIndex: 1, playerName: 'probe',
      simulationBuild: 'desktop-v1-' + rules + '-0000000000000000', protocolVersion: hello.protocolVersion }));
    const result = await read();
    check(result.type === 'error' && result.code === expected, '版本拒绝 ' + expected);
    return result.code;
  } finally {
    socket.close();
    await messages.return();
  }
}

async function duel(owner, guest, play) {
  const { promise, resolve: invite } = Promise.withResolvers();
  let rules, cuts = 0;
  const a = play(flowCase, {
    EMPIRE_257_RELAY: owner.owner, EMPIRE_LAN_PEER: 'host', EMPIRE_FIELD_MINUTES: duration,
  }, line => {
    const rule = /LAN FIELD RULE (desktop-\d{1,6})\.r(\d{1,5})$/.exec(line);
    if (rule) rules = rule.slice(1);
    const room = /LAN ROOM ([A-Z0-9]{6}) /.exec(line);
    if (room) invite(room[1]);
  });
  const room = await Promise.race([promise, a.then(() => check(false, '未产生对战入口'))]);
  check(rules && Number(rules[1]) > 1, '宿主没有输出规则版本，请重编');
  const current = rules[0] + '.r' + rules[1];
  const prior = rules[0] + '.r' + (Number(rules[1]) - 1);
  const gates = [
    await reject(owner.remote, room, prior, 'simulation_mismatch'),
    await reject(owner.remote, room, current, 'content_mismatch'),
  ];
  // The direct path still uses the actual helpers. Interrupt the loopback
  // fallback only after command 30 has committed, not during the first cut.
  const url = new URL(owner.remote);
  const proxy = await openProxies(Number(url.port));
  let rows, dropped = 0;
  try {
    const b = play(flowCase, {
      EMPIRE_257_RELAY: guest.owner, EMPIRE_LAN_PEER: 'join:' + room, EMPIRE_FIELD_MINUTES: duration,
      EMPIRE_257_LOCAL_FALLBACK: new URL(url.pathname, proxy.env.EMPIRE_257_CUT_PROXY).href,
    }, line => {
      if (line.includes('LAN FIELD INTERRUPT 1')) { cuts++; guest.end(); }
      if (line.includes('LAN FIELD RESTORED')) console.log('本机访客已断开直连，转由中继恢复。');
      if (line.endsWith('LAN FIELD SYNC 30')) {
        dropped += proxy.interrupt();
        console.log('访客第 30 道命令已确认，暂断中继 2.3 秒。');
      }
    });
    rows = await Promise.all([a, b]);
  } finally {
    await proxy.close();
  }
  const seats = rows.map((lines, i) => {
    const mode = tag + (i ? 'guest' : 'host');
    const receipt = testOutcome(lines, mode);
    check(receipt.ok, '逐端回合核对');
    return { ...receipt, mode };
  });
  check(cuts === 1 && dropped === 1 && proxy.admissions() === 2, '直连与回退各断流一次');
  return { current, prior, gates, cuts: cuts + dropped, relayConnections: proxy.admissions(),
    seats, comparison: compareField(seats), pacing: portablePacing(seats) };
}

async function main() {
  await requireLease();
  check(dirname(stage) === resolve('tmp/lan-check') && /^portable-work-[a-f0-9]{32}$/.test(basename(stage)) &&
    ['1', '20'].includes(duration) && !extra, '临时目录');
  delete process.env.EMPIRE_PUBLIC_RELAY;
  await prepareRelay(relay);
  const files = await inventory();
  const settings = { minutes: Number(duration), template: 'blackwood_pass', seed: 1000,
    route: ['direct', 'relay', 'relay'], relayOutageMs: 2300, internet: false, relay: files };
  const report = { ...await provenance(host, settings), settings, passed: false };
  try {
    report.endings = [];
    for (const explicit of [true, false]) {
      report.endings.push(await trial('房主退出', (owner, guest) => ownerExit(owner, guest, explicit)));
    }
    report.paid = await trial('付费指令切链', paid);
    console.log('直连关房、控制管道中断和付费切链已核对。开始双端 ' + duration + ' 分钟实测。');
    report.match = await trial('双端终局', duel);
    // In this controlled pair both disconnects occur on the guest, with
    // no desync or roster change requiring a full replay. Check both paths.
    const [host, guest] = report.match.comparison.players;
    if (host.restoredTurns || guest.restoredTurns) {
      check(host.restoredTurns?.length === 0 && guest.restoredTurns?.length === 2 &&
        guest.restoredTurns.every(([kept]) => kept > 0) &&
        guest.restoredTurns[1][0] > guest.restoredTurns[0][1], '两次重连未保留已核对的历史');
    }
    for (const p of report.match.pacing) {
      console.log('第 ' + p.first + '–' + p.last + ' 令 · 同回合 ' + p.sameTurn +
        ' 对 · 房主 / 访客确认耗时中位数（毫秒）' + p.ackMedianMs.join(' / '));
      // Permit isolated scheduling hiccups, not a player consistently
      // landing an extra turn behind for the majority of an interval.
      check(Math.max(p.hostLate, p.guestLate) * 2 <= p.last - p.first + 1, '持续错轮');
    }
    check(JSON.stringify(files) === JSON.stringify(await inventory()), '中继文件发生变化');
    report.passed = true;
    console.log(describeMatch(report.match.comparison));
  } catch (error) {
    if (error instanceof ComparisonIssue) {
      report.comparisonFailure = { reason: error.message, firstDifference: error.detail };
      console.error('比对未通过：' + error.message);
    }
    throw error;
  } finally {
    if (!report.passed) report.stopped = phase;
    await saveReport('lan-check', 'portable', report);
  }
}

main().catch(() => {
  console.error('本地便携中继核对未完成：' + phase + '。未连接外部网络。');
  process.exitCode = 1;
});
