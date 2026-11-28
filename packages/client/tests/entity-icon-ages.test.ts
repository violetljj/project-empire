import { expect, it, vi } from 'vitest';
import { AssetManager } from '../src/assets/asset-manager.js';

it('keeps the last published portrait for later ages, including the western fallback family', async () => {
  const cottage = { logicalKey: 'cottage', category: 'building_standard', footprintTiles: [2, 2] };
  const models = [
    { ...cottage, id: 'west_dark', archStyle: 'west_europe', age: 'dark', url: '/west-dark.glb' },
    { ...cottage, id: 'east_dark', archStyle: 'east_asia', age: 'dark', url: '/east-dark.glb' },
    { ...cottage, id: 'west_castle', archStyle: 'west_europe', age: 'castle', url: '/west-castle.glb' },
    { ...cottage, id: 'east_castle', archStyle: 'east_asia', age: 'castle', url: '/east-castle.glb' },
  ];
  const icons = Object.fromEntries(models.map(model => [model.id, '/' + model.id + '.png']));
  vi.stubGlobal('fetch', async () => Response.json({ formatVersion: 1, generatedAt: 'test', models, icons }));
  try {
    const assets = new AssetManager();
    await assets.init({ preload: 'textures-only' });
    expect(assets.getIconUrl('cottage', 'east_asia', 'feudal')).toBe('/east_dark.png');
    expect(assets.getIconUrl('cottage', 'east_asia', 'imperial')).toBe('/east_castle.png');
    expect(assets.getIconUrl('cottage', 'ironforge_guild', 'imperial')).toBe('/west_castle.png');
  } finally {
    vi.unstubAllGlobals();
  }
});
