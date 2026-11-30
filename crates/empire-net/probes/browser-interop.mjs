import { once } from 'node:events';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';

import { build } from 'esbuild';
import { launchBrowser } from '../../../tools/qa-visual/browser.mjs';

const [relay, probe] = process.argv.slice(2);
if (!relay || !probe) throw new Error('Usage: node crates/empire-net/probes/browser-interop.mjs ws://relay/ path/to/probe.exe');

const compiled = await build({
  entryPoints: [fileURLToPath(new URL('browser.ts', import.meta.url))], bundle: true,
  format: 'esm', write: false,
  define: { __EMPIRE_SIMULATION_BUILD__: JSON.stringify('task-225-echo-v1') },
});
const server = createServer((request, response) => {
  if (request.url === '/browser.js') {
    response.writeHead(200, { 'Content-Type': 'text/javascript' }).end(compiled.outputFiles[0].text);
  } else {
    response.writeHead(200, { 'Content-Type': 'text/html' }).end('<!doctype html><title>Empire lockstep probe</title>');
  }
});
server.listen(0, '127.0.0.1');
await once(server, 'listening');
let browser;
let child;
let gone;
try {
  browser = await launchBrowser();
  const page = await browser.newPage(960, 540);
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  child = spawn(probe, ['interop', relay], { windowsHide: true, stdio: ['ignore', 'pipe', 'inherit'] });
  gone = once(child, 'exit');
  const lines = createInterface({ input: child.stdout });
  let report;
  let room;
  const roomReady = new Promise((resolve, reject) => {
    lines.on('line', line => {
      const roomLine = line.match(/^ROOM ([A-Z0-9]+)$/);
      if (roomLine) { room = roomLine[1]; resolve(room); }
      const checkpoint = line.match(/^INTEROP (\d+) ([0-9a-f]{8})$/);
      if (checkpoint) report = { tick: Number(checkpoint[1]), hash: checkpoint[2] };
    });
    gone.then(([code]) => { if (!room) reject(new Error(`Rust probe exited (${code}) before creating a room`)); }, reject);
  });
  const roomCode = await roomReady;
  const fromBrowser = await page.evaluate(async ({ relay, roomCode }) => {
    const { connectProbe } = await import('/browser.js');
    return connectProbe(relay, roomCode);
  }, { relay, roomCode }, 25_000);
  const [code] = await gone;
  if (code !== 0 || fromBrowser.tick !== report?.tick || fromBrowser.hash !== report.hash ||
      fromBrowser.seats.join(',') !== '0,1') {
    throw new Error(`Mixed peer mismatch: ${JSON.stringify({ code, fromBrowser, report })}`);
  }
  console.log(`PASS ${browser.description}; room ${roomCode}, tick ${report.tick}, hash ${report.hash}, both seats' commands observed`);
} finally {
  if (child?.exitCode === null && child.signalCode === null) child.kill();
  await gone?.catch(() => {});
  await browser?.close();
  await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
}
