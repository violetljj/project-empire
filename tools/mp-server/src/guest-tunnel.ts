// Optional anonymous localhost.run connector. No shell, private keys, agent, user SSH
// configuration or trust prompts. Pin checked against https://localhost.run/docs/security .
import { execFileSync, spawn } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';
import { request } from 'node:http';
import { createServer } from 'node:net';
import { join } from 'node:path';
import { createInterface } from 'node:readline';

const trusted = 'localhost.run ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILVqOuSMnyeGDVO1lG6EaG5In/dXABCchhmHKkuRU2s9\n';

export function guestLabel(line: string) {
  try {
    const event = JSON.parse(line);
    if (event.type !== 'run.localhost.tunnel.registered' || typeof event.data?.address !== 'string') return;
    return /^([a-z0-9-]{1,63}(?:\.app)?)\.lhr\.life$/.exec(event.data.address)?.[1];
  } catch { return; }
}

// If Windows tools already use a local HTTP proxy, tunnel the one SSH session via it.
// Never forward arbitrary destinations, read proxy credentials or spawn a ProxyCommand.
export function localProxy(raw: string | undefined): URL | undefined {
  if (!raw || !URL.canParse(raw)) return;
  const url = new URL(raw);
  if (url.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)
      && !url.username && !url.password && !url.search && !url.hash && url.pathname === '/') return url;
}

export function windowsProxy(value: string) {
  const fields = value.trim().split(';');
  const plain = fields.find(field => /^http=/i.test(field))?.slice(5)
    ?? fields.find(field => /^https=/i.test(field))?.slice(6)
    ?? fields.find(field => !field.includes('='));
  return plain && localProxy(plain.includes('://') ? plain : 'http://' + plain) || undefined;
}

function configuredProxy() {
  if (process.env.HTTPS_PROXY) return localProxy(process.env.HTTPS_PROXY);
  if (!process.env.SystemRoot) return;
  // Explorer-launched games normally have no proxy environment variables. Consult
  // only the enabled static setting; never evaluate PAC or forward credentials.
  const registry = join(process.env.SystemRoot, 'System32', 'reg.exe');
  const key = 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings';
  const query = (name: string) => execFileSync(registry, ['query', key, '/v', name],
    { windowsHide: true, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 1200 });
  try {
    if (/ProxyEnable\s+REG_DWORD\s+0x1\s*$/i.test(query('ProxyEnable'))) {
      const server = /ProxyServer\s+REG_SZ\s+(.+)/i.exec(query('ProxyServer'))?.[1];
      if (server) return windowsProxy(server);
    }
  } catch { /* No explicit system setting; use the ordinary SSH connection. */ }
}

async function sshTarget(signal: AbortSignal) {
  const proxy = configuredProxy();
  if (!proxy) return ['nokey@localhost.run'];
  const bridge = createServer(socket => {
    bridge.close(); // one local connection; OpenSSH still verifies the remote service key
    const req = request({ hostname: proxy.hostname.replace(/^\[|\]$/g, ''), port: proxy.port || 80,
      method: 'CONNECT', path: 'localhost.run:22', headers: { host: 'localhost.run:22' }, signal });
    socket.on('error', () => socket.destroy());
    req.once('error', () => socket.destroy());
    req.once('connect', (res, tunnel, head) => {
      const close = () => { socket.destroy(); tunnel.destroy(); };
      if (res.statusCode !== 200 || socket.destroyed) return close();
      socket.once('close', close);
      tunnel.on('error', close).once('close', close);
      if (head.length) socket.write(head);
      tunnel.pipe(socket).pipe(tunnel);
    });
    socket.once('close', () => req.destroy());
    req.end();
  });
  signal.addEventListener('abort', () => { if (bridge.listening) bridge.close(); }, { once: true });
  await new Promise<void>((resolve, reject) => {
    bridge.once('error', reject);
    bridge.listen(0, '127.0.0.1', resolve);
  });
  const address = bridge.address();
  if (!address || typeof address === 'string' || signal.aborted) {
    bridge.close();
    throw new Error('proxy not ready');
  }
  return ['-p', String(address.port), 'nokey@127.0.0.1'];
}

export async function guestTunnel(port: number, signal: AbortSignal, lost: () => void) {
  const { LOCALAPPDATA, SystemRoot } = process.env;
  if (!LOCALAPPDATA || !SystemRoot) throw new Error('Windows OpenSSH required');
  const cwd = join(LOCALAPPDATA, 'ProjectEmpire', 'relay');
  await mkdir(cwd, { recursive: true });
  await writeFile(join(cwd, 'localhost-run.host'), trusted);
  signal.throwIfAborted();
  const target = await sshTarget(signal);
  const args = [
    'IdentityFile=none', 'IdentitiesOnly=yes', 'IdentityAgent=none', 'BatchMode=yes',
    'StrictHostKeyChecking=yes', 'GlobalKnownHostsFile=NUL', 'UserKnownHostsFile=localhost-run.host',
    'HostKeyAlias=localhost.run', 'HostKeyAlgorithms=ssh-ed25519', 'UpdateHostKeys=no',
    'ConnectTimeout=15', 'ExitOnForwardFailure=yes', 'ServerAliveInterval=20', 'ServerAliveCountMax=3',
  ].flatMap(option => ['-o', option]);
  const ssh = spawn(join(SystemRoot, 'System32', 'OpenSSH', 'ssh.exe'),
    ['-T', '-F', 'none', ...args, '-R', '80:127.0.0.1:' + port, ...target, '--', '--output', 'json'],
    { cwd, windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'], signal });
  return new Promise<string>((resolve, reject) => {
    let ready = false;
    const timeout = setTimeout(() => reject(new Error('tunnel timeout')), 30_000);
    ssh.once('error', error => { clearTimeout(timeout); reject(error); });
    ssh.once('exit', () => {
      clearTimeout(timeout);
      if (!signal.aborted && ready) lost();
      else reject(new Error('connector stopped'));
    });
    createInterface({ input: ssh.stdout }).on('line', line => {
      const label = guestLabel(line);
      if (!label || signal.aborted) return;
      clearTimeout(timeout);
      ready = true;
      resolve(label);
    });
  });
}
