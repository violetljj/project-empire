import { spawn, type ChildProcess } from 'node:child_process';
import { createRequire } from 'node:module';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig, type Plugin } from 'vite';

const empireCore = /\/packages\/(?:contracts|data|math)\//;
const clientDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(clientDir, '../..');
const mpPort = Number(process.env.EMPIRE_MP_PORT || 8787);
const require = createRequire(import.meta.url);

function isPortListening(port: number, host = '127.0.0.1'): Promise<boolean> {
  return new Promise((resolve) => {
    const sock = net.createConnection({ port, host });
    const done = (ok: boolean) => { sock.destroy(); resolve(ok); };
    sock.setTimeout(250, () => done(false));
    sock.once('connect', () => done(true));
    sock.once('error', () => done(false));
  });
}

function embeddedMultiplayerRelay(): Plugin {
  let child: ChildProcess | undefined;
  const stop = () => {
    if (!child || child.killed) return;
    child.kill();
    child = undefined;
  };
  const ensureStarted = (httpServer?: { once(event: 'close', fn: () => void): unknown } | null) => {
    if (process.env.VITEST || process.env.EMPIRE_NO_EMBEDDED_MP === '1') return;
    void isPortListening(mpPort).then((alive) => {
      if (alive || child) return;
      const tsxCli = require.resolve('tsx/cli');
      const mpCli = path.join(repoRoot, 'tools/mp-server/src/cli.ts');
      const proc = spawn(process.execPath, [tsxCli, mpCli, '--port', String(mpPort)], {
        cwd: repoRoot,
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      child = proc;
      proc.stdout?.on('data', (chunk: Buffer) => {
        const line = chunk.toString('utf8').trim();
        if (line) console.log(`[mp-relay] ${line}`);
      });
      proc.stderr?.on('data', (chunk: Buffer) => {
        const line = chunk.toString('utf8').trim();
        if (line && !line.includes('EADDRINUSE')) console.error(`[mp-relay] ${line}`);
      });
      proc.once('exit', () => { if (child === proc) child = undefined; });
    });
    httpServer?.once('close', stop);
    process.once('exit', stop);
  };
  return {
    name: 'empire-embedded-mp-relay',
    configureServer(server) { ensureStarted(server.httpServer); },
    configurePreviewServer(server) { ensureStarted(server.httpServer); },
  };
}

function clientChunk(id: string): string | undefined {
  // Three publishes its renderer and its scene/math primitives as separate ES modules.
  if (id.endsWith('/three/build/three.core.js')) return 'vendor-three-core';
  if (id.includes('/node_modules/three/')) return 'vendor-three';
  if (empireCore.test(id)) return 'empire-core';
  // The WorldRenderer facade reads the live game state. Keep it with the app
  // while the graphics implementation can be cached independently.
  if (id.includes('/client/src/render/') && !id.endsWith('/world-renderer.ts')) return 'battlefield-render';
  if (/\/ui\/(?:postmatch-charts|tech-tree-modal|skirmish-lobby|archive-modal)\.ts$/.test(id)) {
    return 'campaign-dialogs';
  }
}

export default defineConfig({
  plugins: [embeddedMultiplayerRelay()],
  server: {
    host: process.env.HOST || '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/mp': { target: `ws://127.0.0.1:${mpPort}`, ws: true },
    },
    watch: {
      ignored: ['**/public/assets/.build-*', '**/public/assets/.build-*/**'],
    },
  },
  preview: {
    proxy: {
      '/mp': { target: `ws://127.0.0.1:${mpPort}`, ws: true },
    },
  },
  worker: {
    format: 'es',
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (empireCore.test(id)) return 'worker-core';
          if (id.includes('/packages/sim/dist/ai/')) return 'worker-ai';
        },
      },
    },
  },
  build: {
    target: 'es2022',
    outDir: 'dist',
    rollupOptions: { output: { manualChunks: clientChunk } },
  },
});
