// Opt-in only: the relay listens on loopback; the connector forwards only to that ephemeral port.
// Fixed release and digest from https://github.com/cloudflare/cloudflared/releases/tag/2026.12.2
import { spawn } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createInterface } from 'node:readline';

const version = '2026.12.2';
const digest = '6957105acaf646bd45a85f651057bde93738a7124dc41d6324f8abfe530a7264';
const bytes = 56_006_800;
const url = 'https://github.com/cloudflare/cloudflared/releases/download/' + version + '/cloudflared-windows-amd64.exe';

function valid(body: Uint8Array) {
  return body.length === bytes && createHash('sha256').update(body).digest('hex') === digest;
}

async function connector(cache: string, downloading: () => void, signal: AbortSignal) {
  const path = join(cache, 'cloudflared.exe');
  // A developer can reuse the verified shared tool without modifying PATH or the game package.
  for (const candidate of [process.env.EMPIRE_CLOUDFLARED, path]) {
    if (candidate && await readFile(candidate).then(valid, () => false)) return candidate;
  }
  downloading();
  const response = await fetch(url, { signal: AbortSignal.any([signal, AbortSignal.timeout(150_000)]) });
  if (!response.ok || !response.body || Number(response.headers.get('content-length') ?? bytes) !== bytes) {
    throw new Error('connector download failed');
  }
  const body = Buffer.allocUnsafe(bytes);
  let offset = 0;
  for await (const chunk of response.body) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  if (offset !== bytes || !valid(body)) throw new Error('connector integrity check failed');
  const tmp = join(cache, randomUUID() + '.part');
  try {
    await writeFile(tmp, body, { flag: 'wx' });
    await rename(tmp, path);
  } finally {
    await rm(tmp, { force: true });
  }
  return path;
}

export function quickLabel(line: string): string | undefined {
  return /https:\/\/([a-z0-9][a-z0-9-]{0,62})\.trycloudflare\.com(?:\s|\/|$)/.exec(line)?.[1];
}

export async function quickTunnel(port: number, notify: (step: string) => void, signal: AbortSignal,
    lost: () => void) {
  const base = process.env.LOCALAPPDATA;
  if (!base || process.platform !== 'win32' || process.arch !== 'x64') throw new Error('unsupported platform');
  const cache = join(base, 'ProjectEmpire', 'relay', version);
  await mkdir(cache, { recursive: true });
  const executable = await connector(cache, () => notify('download'), signal);
  signal.throwIfAborted();
  notify('tunnel');
  // Do not adopt another cloudflared user's tunnel token, ingress or configuration.
  const env = { SystemRoot: process.env.SystemRoot, TEMP: process.env.TEMP, TMP: process.env.TMP,
    USERPROFILE: cache, HOME: cache, LOCALAPPDATA: cache, APPDATA: cache };
  const child = spawn(executable, ['tunnel', '--no-autoupdate', '--protocol', 'http2',
    '--metrics', '127.0.0.1:0', '--url', 'http://127.0.0.1:' + port],
    { env, cwd: cache, windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'], signal });
  return new Promise<string>((resolve, reject) => {
    let label: string | undefined;
    let connected = false;
    const timeout = setTimeout(() => reject(new Error('tunnel timeout')), 45_000);
    child.once('error', error => { clearTimeout(timeout); reject(error); });
    child.once('exit', () => {
      clearTimeout(timeout);
      reject(new Error('connector stopped'));
      if (!signal.aborted && label && connected) lost();
    });
    createInterface({ input: child.stderr }).on('line', line => {
      if (/status(?: code)?[: ]+429/i.test(line)) notify('busy');
      label ??= quickLabel(line);
      connected ||= line.includes('Registered tunnel connection');
      if (label && connected) {
        clearTimeout(timeout);
        resolve(label);
      }
    });
  });
}
