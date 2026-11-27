import { defineConfig } from 'vite';

const empireCore = /\/packages\/(?:contracts|data|math)\//;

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
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    watch: {
      ignored: ['**/public/assets/.build-*', '**/public/assets/.build-*/**'],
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
