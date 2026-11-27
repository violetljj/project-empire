import { parseArgs } from 'node:util';
import { createMpServer } from './server.js';

async function main(): Promise<void> {
  const { values } = parseArgs({ options: { port: { type: 'string' } } });
  const raw = values.port ?? process.env.PORT ?? '8787';
  const port = Number(raw);
  if (!/^\d+$/.test(raw) || !Number.isSafeInteger(port) || port > 65535) {
    throw new Error('端口必须为 0 到 65535 之间的整数');
  }
  const server = createMpServer();
  const bound = await server.listen(port);
  console.log(`联机中继服已监听 ws://0.0.0.0:${bound}`);
  const stop = () => { void server.close().catch(reportError); };
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
}

function reportError(error: unknown): void {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}

main().catch(reportError);
