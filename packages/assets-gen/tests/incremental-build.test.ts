import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, it } from 'vitest';
import type { AssetManifest } from '@empire/contracts';
import { selectAssets } from '../src/asset-catalogue.js';
import { mergeManifest, publish } from '../src/publish-assets.js';

it('preserves unrelated entries, order and unknown fields when replacing and appending models', () => {
  const [ram, mangonel] = selectAssets(['group:siege', 'mangonel']).recipes.map(r => r.model);
  const previous = {
    formatVersion: 1, generatedAt: 'before', futureHeader: 5,
    models: [{id: 'external', custom: [3, 7]}, {...mangonel!, authoredBy: 'artist'}],
    icons: {external: '/external.png'}, textures: {external: '/external-tile.png'},
  };
  const update: AssetManifest = {
    formatVersion: 1, generatedAt: 'after', models: [ram!, mangonel!],
    icons: {mangonel: '/new.png'}, textures: {},
  };
  const merged = mergeManifest(previous, update);
  expect(merged.models).toEqual([previous.models[0], previous.models[1], ram]);
  expect(merged).toMatchObject({generatedAt: 'after', futureHeader: 5,
    icons: {external: '/external.png', mangonel: '/new.png'}, textures: previous.textures});
  expect(previous.models).toHaveLength(2);
});

it('restores replaced files if a later artifact cannot be published', () => {
  const here = fileURLToPath(new URL('.', import.meta.url));
  const scratch = fs.mkdtempSync(path.join(here, '.publish-test-'));
  const file = (name: string) => path.join(scratch, name);
  try {
    fs.writeFileSync(file('previous.glb'), 'original model');
    fs.writeFileSync(file('rebuilt.glb'), 'replacement');
    fs.writeFileSync(file('rebuilt.png'), 'new icon');
    fs.writeFileSync(file('manifest.json'), 'original manifest');
    expect(() => publish([
      {staged: file('rebuilt.glb'), target: file('previous.glb')},
      {staged: file('rebuilt.png'), target: file('new.png')},
      {staged: file('missing.json'), target: file('manifest.json')},
    ])).toThrow();
    expect(fs.readFileSync(file('previous.glb'), 'utf8')).toBe('original model');
    expect(fs.readFileSync(file('manifest.json'), 'utf8')).toBe('original manifest');
    expect(fs.existsSync(file('new.png'))).toBe(false);
  } finally {
    fs.rmSync(scratch, {recursive: true});
  }
});
