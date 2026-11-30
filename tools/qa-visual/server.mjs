import { mkdtemp, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer as createSocket } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const clientManifest = new URL('../../packages/client/package.json', import.meta.url);
const clientRoot = dirname(fileURLToPath(clientManifest));
const clientRequire = createRequire(clientManifest);

async function availablePort() {
  const socket = createSocket();
  return new Promise((resolve, reject) => {
    socket.once('error', reject);
    socket.listen(0, '127.0.0.1', () => {
      const { port } = socket.address();
      socket.close(error => error ? reject(error) : resolve(port));
    });
  });
}

export async function connectServer(requested, { reuse = true } = {}) {
  if (reuse) try {
    const response = await fetch(requested, { redirect: 'manual', signal: AbortSignal.timeout(1800) });
    await response.body?.cancel();
    // An HTTP error is still a reachable target. Let Chromium report its actual status.
    return { url: requested, reused: true, close: async () => {} };
  } catch {
    // Use a private dev server so an offline target never displaces a developer's server.
  }
  const viteManifest = clientRequire.resolve('vite/package.json');
  const viteEntry = join(dirname(viteManifest), clientRequire(viteManifest).main);
  const { createServer, searchForWorkspaceRoot } = await import(pathToFileURL(viteEntry).href);
  const cacheDir = await mkdtemp(join(tmpdir(), 'empire-qa-vite-'));
  let server;
  async function close() {
    try { await server?.close(); }
    finally { await rm(cacheDir, { recursive: true, force: true, maxRetries: 5 }); }
  }
  try {
    server = await createServer({
      root: clientRoot,
      cacheDir,
      logLevel: 'error',
      server: {
        host: '127.0.0.1', port: await availablePort(), strictPort: false,
        fs: { allow: [searchForWorkspaceRoot(clientRoot), cacheDir] },
      },
    });
    await server.listen();
    const url = new URL(requested);
    url.protocol = 'http:';
    url.host = '127.0.0.1:' + server.httpServer.address().port;
    return { url: url.href, reused: false, close };
  } catch (error) {
    await close();
    throw error;
  }
}
