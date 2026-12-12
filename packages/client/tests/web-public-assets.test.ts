import { readFileSync } from 'node:fs';
import { AssetManifestSchema } from '@empire/contracts';
import { expect, it } from 'vitest';
import { checkWebManifest, isWebPublicAsset } from '../web-public-assets.js';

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
