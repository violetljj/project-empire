// Run from the repository root: node crates/empire-host/examples/grass_link/run.mjs
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { requireLease } from '../../../../tools/job-lock/queue.mjs';
import { openProxies } from '../../../../tools/lan-check/proxies.mjs';

const root = fileURLToPath(new URL('../../../../', import.meta.url));
const queue = 'tools/job-lock/cli.mjs';

async function execute(command, args, env = process.env) {
  const child = spawn(command, args, { env, cwd: root, windowsHide: true, stdio: 'inherit' });
  const [code] = await once(child, 'close');
  if (code !== 0) throw Error(`Grass Sea network probe failed (${code}).`);
}

async function play() {
  await requireLease();
  const { createMpServer } = await import('../../../../tools/mp-server/src/server.ts');
  const relay = createMpServer();
  let proxies;
  try {
    const port = await relay.listen(0, '127.0.0.1');
    proxies = await openProxies(port);
    const binary = resolve(root, 'target/release/examples', process.platform === 'win32' ? 'grass_link.exe' : 'grass_link');
    await execute(binary, [], {
      ...process.env, ...proxies.env, EMPIRE_257_RELAY: `ws://127.0.0.1:${port}/`, EMPIRE_LAN_AUDIT: '1',
    });
    if (proxies.admissions() !== 2) throw Error('Expected exactly one successful reconnect.');
  } finally {
    await proxies?.close();
    await relay.close();
  }
}

if (process.argv[2] === '--play') {
  await play();
} else {
  await execute(process.execPath, [queue, 'run', '--name', 'grass-link:build', '--resource', 'compile',
    '--', 'cargo', 'build', '--locked', '-p', 'empire-host', '--release', '--example', 'grass_link', '--jobs', '8']);
  await execute(process.execPath, [queue, 'run', '--name', 'grass-link:play', '--resource', 'sim', '--threads', '6',
    '--', process.execPath, '--import', 'tsx', fileURLToPath(import.meta.url), '--play']);
}
