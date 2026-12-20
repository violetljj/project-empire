import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import { requireLease } from '../job-lock/queue.mjs';
import { openProxies } from './proxies.mjs';

async function tests(relay, local) {
  const cases = ['teams::two_vs_two'];
  if (local) {
    cases.push('conflicting_orders_under_jitter', 'delegation::shared_military_delegation', 'reconnect_one_co_ruler');
    if (process.env.EMPIRE_LAN_LONG === '1') cases.push('blackwood_20_minutes');
  }
  // An invitation can contain a private token. Never put the URL on the
  // command line, and suppress it in transport diagnostics as well.
  const url = new URL(relay);
  const secrets = [relay, url.href, ...url.searchParams.values(), url.password]
    .filter(Boolean).sort((a, b) => b.length - a.length);
  function clean(line) {
    for (const value of secrets) line = line.replaceAll(value, '[redacted]');
    return line.replace(/wss?:\/\/\S+/gi, '[relay]');
  }
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => !/^EMPIRE_257_/i.test(key)));
  const child = spawn(process.argv[2], [
    ...cases.map(name => 'network::tests::' + name),
    '--exact', '--ignored', '--nocapture', '--test-threads=1',
  ], { env: { ...env, ...local, EMPIRE_257_RELAY: relay }, windowsHide: true });
  const done = once(child, 'close');
  let passed = 0;
  async function consume(stream) {
    for await (const line of createInterface({ input: stream })) {
      const result = /^test result: ok\. (\d+) passed;/.exec(line);
      if (result) passed = Number(result[1]);
      console.log(clean(line));
    }
  }
  const [[code]] = await Promise.all([done, consume(child.stdout), consume(child.stderr)]);
  if (code !== 0 || passed !== cases.length) throw Error('联机验收失败或实跑项数不符。');
}

async function main() {
  await requireLease();
  if (process.env.EMPIRE_LAN_RELAY) return tests(process.env.EMPIRE_LAN_RELAY);
  const { createMpServer } = await import('../mp-server/src/server.ts');
  const relay = createMpServer();
  let proxies;
  try {
    const port = await relay.listen(0, '127.0.0.1');
    proxies = await openProxies(port);
    await tests('ws://127.0.0.1:' + port + '/', proxies.env);
  } finally {
    await proxies?.close();
    await relay.close();
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
