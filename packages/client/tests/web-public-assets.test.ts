import { readFileSync } from 'node:fs';
import { AssetManifestSchema } from '@empire/contracts';
import { expect, it } from 'vitest';
import { checkWebManifest, isWebPublicAsset, sharedInterfaceFile } from '../web-public-assets.js';

it('keeps directly loaded web assets while skipping the desktop slice and private stages', () => {
  for (const file of ['assets/models/buildings/stone_wall_joints.glb', 'assets/models/units/archer_v2.glb',
    'assets/voices/zh/hero_move.mp3', 'assets/hud/era/castle.png', 'fonts/empire-serif.woff2']) {
    expect(isWebPublicAsset(file)).toBe(true);
  }
  for (const file of ['assets/models/v2', 'assets\\models\\v2\\review\\seat_readability.jpg',
    'assets/.build-draco-abc123', 'assets/.build-abc123/manifest.json', 'assets/.legacy-pbr-abc123']) {
    expect(isWebPublicAsset(file)).toBe(false);
  }
});

it('fails the build if a future web manifest depends on a filtered path', () => {
  const manifest = AssetManifestSchema.parse(JSON.parse(
    readFileSync(new URL('../public/assets/manifest.json', import.meta.url), 'utf8'),
  ));
  checkWebManifest(manifest);
  manifest.models[0]!.url = '/assets/models/v2/future.glb?revision=2';
  expect(() => checkWebManifest(manifest)).toThrow('future.glb');
});

it('resolves common HUD and type assets without promoting arbitrary URLs to filesystem paths', () => {
  for (const url of ['/fonts/empire-serif.woff2', '/assets/hud/selection/infantry.png', '/assets/ui/generated/buildings/house.png?v=1']) {
    expect(readFileSync(sharedInterfaceFile(url)!).length).toBeGreaterThan(0);
  }
  for (const url of ['/assets/hud/../secret.png', '/assets/hud/a/b%2fc.png', '/assets/models/barrel.glb']) {
    expect(sharedInterfaceFile(url)).toBeUndefined();
  }
});
