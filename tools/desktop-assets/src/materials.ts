import { readFile, readdir } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { type TexturePair, type TextureSource, syncTexturePairs } from './texture-pairs.js';
import { optionalRead, publish } from './files.js';
import { desktopAssets, materialLibrary } from './paths.js';

interface SourceCatalogue {
  materials: Array<{ id: string; repeat_tiles: [number, number] }>;
  biomes?: Record<string, Record<string, string>>;
}

interface Options {
  target?: string;
  force?: boolean;
}

async function materialMaps(folder: string, destination: string): Promise<TextureSource[]> {
  const images = (await readdir(folder, { withFileTypes: true }))
    .filter(entry => entry.isFile() && /^[a-z_]+\.png$/u.test(entry.name))
    .map(entry => entry.name)
    .sort();
  for (const required of ['basecolor.png', 'normal.png', 'orm.png']) {
    if (!images.includes(required)) throw new Error(`${folder} is missing ${required}`);
  }
  return images.map(name => ({
    png: destination + '/' + name,
    colorSpace: name === 'basecolor.png' ? 'srgb' : 'linear',
    input: join(folder, name),
  }));
}

function describeMaps(sources: TextureSource[], pairs: Map<string, TexturePair>) {
  return Object.fromEntries(sources.map(({ png }) => [basename(png, '.png'), pairs.get(png)!]));
}

export async function syncDesktopMaterials({ target = desktopAssets, force }: Options = {}) {
  const src = JSON.parse(await readFile(join(materialLibrary, 'catalogue.json'), 'utf8')) as SourceCatalogue;
  const materials = await Promise.all(src.materials.map(async material => {
    if (!/^[a-z0-9_]+$/u.test(material.id)) throw new Error(`Invalid shared material ID: ${material.id}`);
    return {
      material,
      // Keep the terrain renderer's existing asset paths valid for the PNG fallback.
      textures: await materialMaps(join(materialLibrary, 'shared', material.id), 'materials/' + material.id),
    };
  }));

  const trimsRoot = join(materialLibrary, 'trims');
  const trims = [];
  for (const entry of (await readdir(trimsRoot, { withFileTypes: true })).sort((a, b) => a.name.localeCompare(b.name))) {
    if (!entry.isDirectory() || !/^[a-z0-9_]+$/u.test(entry.name)) continue;
    const source = join(trimsRoot, entry.name);
    const layout = await optionalRead(join(source, 'layout.json'));
    if (!layout) continue;
    const destination = 'materials/trims/' + entry.name;
    trims.push({ id: entry.name, layout, destination, textures: await materialMaps(source, destination) });
  }

  const sources = [...materials.flatMap(record => record.textures), ...trims.flatMap(record => record.textures)];
  const report = await syncTexturePairs(target, sources, force);
  for (const { destination, layout } of trims) {
    await publish(join(target, destination, 'layout.json'), layout);
  }

  const catalogue = {
    ...src,
    schemaVersion: 1,
    materials: materials.map(({ material, textures }) => ({ ...material, textures: describeMaps(textures, report.pairs) })),
    trims: trims.map(({ id, destination, textures }) => ({
      id, layout: destination + '/layout.json', textures: describeMaps(textures, report.pairs),
    })),
  };
  await publish(join(target, 'materials/catalogue.json'), JSON.stringify(catalogue, null, 2) + '\n');
  console.table([{
    materials: materials.length, trims: trims.length, textures: sources.length,
    encoded: report.converted, cached: report.cached,
  }]);
  return catalogue;
}
