import { networkInterfaces } from 'node:os';
import { parseArgs } from 'node:util';
import { createMpServer } from './server.js';

async function main(): Promise<void> {
  const { values } = parseArgs({ options: {
    port: { type: 'string' }, host: { type: 'string', default: '0.0.0.0' }, static: { type: 'string' },
  } });
  const raw = values.port ?? process.env.PORT ?? '8787';
  const port = Number(raw);
  if (!/^\d+$/.test(raw) || !Number.isSafeInteger(port) || port > 65535) {
    throw new Error('端口必须为 0 到 65535 之间的整数');
  }
  const server = createMpServer({ staticDir: values.static });
  const bound = await server.listen(port, values.host);
  const wildcard = values.host === '0.0.0.0' || values.host === '::';
  const addresses = new Set([wildcard ? '127.0.0.1' : values.host]);
  if (wildcard) {
    for (const iface of Object.values(networkInterfaces()).flat()) {
      if (iface?.family === 'IPv4' && !iface.internal) addresses.add(iface.address);
    }
  }
  for (const address of addresses) {
    const authority = `${address.includes(':') ? '[' + address + ']' : address}:${bound}`;
    if (values.static) console.log(`游戏主页  http://${authority}/`);
    console.log(`联机中继  ws://${authority}/`);
  }
  const stop = () => { void server.close().catch(reportError); };
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
}

function reportError(error: unknown): void {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}

main().catch(reportError);
