import { cpSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { AssetManifestSchema, type AssetManifest } from '@empire/contracts';
import type { Plugin } from 'vite';

// Keep dynamic HUD/audio paths and directly loaded stone_wall_joints.glb.
// Only the desktop source tree and private Blender staging directories stay behind.
export function isWebPublicAsset(relative: string): boolean {
  const url = relative.replaceAll('\\', '/');
  return !/^assets\/(?:models\/v2(?:\/|$)|\.(?:build|legacy-pbr)-)/i.test(url);
}

export function checkWebManifest(manifest: AssetManifest): void {
  const urls = [...manifest.models.map(model => model.url), ...Object.values(manifest.icons), ...Object.values(manifest.textures)];
  for (const url of urls) {
    const relative = decodeURIComponent(new URL(url, 'http://localhost/').pathname).slice(1);
    if (!isWebPublicAsset(relative)) throw new Error(`Web manifest references an excluded asset: ${url}`);
  }
}

export function webPublicAssets(): Plugin {
  return {
    name: 'empire-web-public-assets',
    apply: 'build',
    config: () => ({ build: { copyPublicDir: false } }),
    generateBundle({ dir }, _bundle, isWrite) {
      const { publicDir } = this.environment.config;
      if (!isWrite || !publicDir) return;
      if (!dir) throw new Error('Web public assets require a directory output');
      // Vite has emptied this output, including the custom --outDir used by web:package.
      cpSync(publicDir, dir, {
        recursive: true,
        filter: file => isWebPublicAsset(path.relative(publicDir, file)),
      });
      // Check the exact manifest that shipped, even when Blender is publishing concurrently.
      const manifest = readFileSync(path.join(dir, 'assets/manifest.json'), 'utf8');
      checkWebManifest(AssetManifestSchema.parse(JSON.parse(manifest)));
    },
  };
}
