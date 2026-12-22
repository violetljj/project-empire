// Packaged launcher, independent process per seat, one isolated report folder.
// Only the disposable loopback guest link can be cut. No public discovery.
import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { connect } from 'node:net';
import { join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { requireLease } from '../job-lock/queue.mjs';
import { createMpServer } from '../mp-server/src/server.ts';
import { compareReports } from './checkpoints.mjs';
import { ComparisonIssue, describeMatch } from './field-flow.mjs';
import { checkKit } from './field-player.mjs';
import { openProxies } from './proxies.mjs';

async function local() {
  await requireLease();
  const [folder, duration = '1', extra] = process.argv.slice(2);
  if (!folder || extra || !['1', '20'].includes(duration)) throw Error();
  const kit = resolve(folder);
  const origin = await checkKit(kit);
  if (!origin) throw Error();
  const trial = 'field-' + randomUUID();
  const directory = fileURLToPath(new URL('../../tmp/lan-check/' + trial, import.meta.url));
  await mkdir(directory, { recursive: true });
  console.log('tmp/lan-check/' + trial);
  const service = createMpServer();
  const children = new Set();
  const tasks = [];
  const { promise: invitation, resolve: invite } = Promise.withResolvers();
  const close = () => { for (const child of children) child.stdin.end(); };
  const expiry = setTimeout(close, duration === '1' ? 135_000 : 1_700_000);
  let proxy, interrupted = false;

  async function play(asHost, relay, room = '') {
    const mode = (duration === '1' ? 'duel' : 'long') + (asHost ? 'host' : 'guest');
    const env = Object.fromEntries(Object.entries(process.env)
      .filter(([key]) => !/^(PATH|NODE_.+|EMPIRE_.+|LOCALAPPDATA)$/i.test(key)));
    Object.assign(env, { PATH:process.env.SystemRoot + '\\System32;' + process.env.SystemRoot,
      LOCALAPPDATA: directory, EMPIRE_FIELD_SUPERVISED: '1', EMPIRE_LAN_RELAY: relay, EMPIRE_LAN_JOIN: room });
    const child = spawn(join(kit, 'node.exe'), ['field-player.mjs', mode],
      { env, cwd: kit, windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] });
    children.add(child);
    const closed = once(child, 'close');
    let name;
    for await (const line of createInterface({ input: child.stdout, crlfDelay: Infinity })) {
      const code = /5 分钟内进入：([A-Z0-9]{6})$/.exec(line);
      if (code && asHost) invite(code[1]);
      if (!asHost && line.includes('访客短断：') && !interrupted) {
        const socket = connect(Number(proxy.env.EMPIRE_257_CUT_CONTROL.split(':')[1]), '127.0.0.1');
        await once(socket, 'close');
        interrupted = true;
        console.log('已中断访客本机链路 2.3 秒。');
      }
      const sent = /^本席已同步 (10|20|30|40) \/ 40$/.exec(line);
      if (sent) console.log(mode + ' ' + sent[1] + '/40');
      const file = /([a-z]+-[a-f0-9-]{36}\.json)$/.exec(line);
      if (file) name = file[1];
    }
    const [status] = await closed;
    children.delete(child);
    if (status !== 0 || !name?.startsWith(mode + '-')) throw Error();
    const text = await readFile(join(directory, 'ProjectEmpire-QA', name), 'utf8');
    if (/wss?:|127\.0\.0\.1|:\\\\|reconnectToken/i.test(text) || text.includes(await invitation)) throw Error();
    const record = JSON.parse(text);
    if (record.exeSha256 !== origin.exeSha256 || record.inputSha256 !== origin.inputSha256) throw Error();
    return { name, record };
  }

  try {
    const port = await service.listen(0, '127.0.0.1');
    proxy = await openProxies(port);
    const host = play(true, 'ws://127.0.0.1:' + port + '/');
    tasks.push(host);
    const code = await Promise.race([invitation, host.then(() => { throw Error(); })]);
    tasks.push(play(false, proxy.env.EMPIRE_257_CUT_PROXY, code));
    const pair = await Promise.all(tasks);
    if (!interrupted) throw Error();
    const comparison = compareReports(pair.map(p => p.record));
    await writeFile(join(directory, 'summary.json'), JSON.stringify({ ...origin, runMode:'fresh',
      localOnly:true, processes:2, cutMs:2300, reports:pair.map(p => p.name), comparison }, null, 2) + '\n', { flag: 'wx' });
    console.log(describeMatch(comparison));
  } finally {
    clearTimeout(expiry);
    close();
    await proxy?.close();
    await service.close();
    await Promise.allSettled(tasks);
  }
}

local().catch(error => {
  console.error(error instanceof ComparisonIssue ? '比对未通过：' + error.message
    : '本机验证未完成。请核对包内文件、宿主版本和双方独立报告。');
  process.exitCode = 1;
});
