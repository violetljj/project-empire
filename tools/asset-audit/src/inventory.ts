import { lstatSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { checkoutImages } from '../../desktop-assets/src/checkout-png.js';
import { AssetManifestSchema, type AssetManifest } from '../../../packages/contracts/src/assets.js';
import {
  authoredDesktopModel, authoredDesktopSource, desktopAdditionalModels, desktopAnimalModels, desktopAuthoring,
  desktopBuildingAtlases, desktopBuildingFiles, desktopHumanIds,
} from '../../../packages/assets-gen/src/desktop-models.js';

export const browser = 'packages/client/public/assets';
const desktop = 'crates/empire-client/assets';
const authoring = 'packages/assets-gen/blender/v2/authoring';
export const previews = ['packages/assets-gen/previews', 'packages/assets-gen/blender/v2/previews'];
const roots = [
  'packages/client/public', desktop, 'crates/empire-hud/src/webview/web', authoring,
  ...['materials', 'textures', 'concepts', 'glyphs', 'audio', 'vat', 'interface'].map(name => 'packages/assets-gen/' + name),
  ...previews, 'tools/qa-visual/out', 'tools/qa-desktop/out',
];

// Classify a file once, even when a review folder lives inside a published asset tree.
function bucket(file: string, root: string) {
  const v2 = browser + '/models/v2';
  if (file.startsWith(v2 + '/')) return file.startsWith(v2 + '/review/') ? v2 + '/review' : v2;
  for (const base of [browser, 'packages/client/public', desktop, authoring]) {
    if (!file.startsWith(base + '/')) continue;
    const end = file.indexOf('/', base.length + 1);
    return end === -1 ? base : file.slice(0, end);
  }
  return root;
}

export function inventory(repo: string) {
  const buckets = new Map<string, { rel: string; label: string; bytes: number; count: number }>();
  const paths = new Set<string>();
  function visit(dir: string, root: string) {
    for (const entry of readdirSync(join(repo, dir), { withFileTypes: true })) {
      const file = dir + '/' + entry.name;
      if (entry.isDirectory()) visit(file, root);
      else if (entry.isFile()) {
        const rel = bucket(file, root);
        const label = rel.replace('packages/client/', '').replace('packages/assets-gen/blender/v2/', 'v2/')
          .replace('packages/', '').replace(desktop, 'desktop/assets');
        const stats = buckets.get(rel) ?? { rel, label, bytes: 0, count: 0 };
        stats.count++;
        stats.bytes += statSync(join(repo, file)).size;
        buckets.set(rel, stats);
        paths.add(file);
      } else throw new Error('Cannot audit linked or special file: ' + file);
    }
  }
  for (const root of roots) {
    const info = lstatSync(join(repo, root), { throwIfNoEntry: false });
    if (!info) continue;
    if (!info.isDirectory()) throw new Error('Expected ordinary asset directory: ' + root);
    visit(root, root);
  }
  const under = (root: string) => [...paths].filter(file => file.startsWith(root + '/')).map(file => file.slice(root.length + 1));
  const read = (file: string) => AssetManifestSchema.parse(JSON.parse(readFileSync(join(repo, browser, file), 'utf8')));
  const main = read('manifest.json');
  const vertical = read('models/v2/manifest.json');
  const web = browserCoverage(new Set(under(browser)), main, vertical);
  const mapping = paths.has(desktop + '/texture-formats.json')
    ? JSON.parse(readFileSync(join(repo, desktop, 'texture-formats.json'), 'utf8')) : undefined;
  const local = new Set([...under(desktop), ...checkoutImages(join(repo, desktop), repo)]);
  const native = desktopCoverage(under(authoring), [...local], web.expected, mapping);
  return {
    buckets: [...buckets.values()].sort((a, b) => a.rel.localeCompare(b.rel)),
    browser: web.report, desktop: native, models: web.models,
    conceptsPngCount: under('packages/assets-gen/concepts').filter(file => file.endsWith('.png')).length,
  };
}

function duplicates(keys: string[]) {
  const seen = new Set<string>(), repeated = new Set<string>();
  for (const key of keys) {
    if (seen.has(key)) repeated.add(key);
    seen.add(key);
  }
  return [...repeated].sort();
}

const isModel = (file: string) => file.toLowerCase().endsWith('.glb');
const difference = (files: Iterable<string>, known: Set<string>) => [...files].filter(file => !known.has(file)).sort();

export function browserCoverage(files: Set<string>, main: AssetManifest, vertical: AssetManifest) {
  const entries = [...main.models, ...vertical.models];
  const expected = new Set<string>();
  const missing: string[] = [];
  function reference(url: string, kind: string) {
    const invalid = url.split('/').slice(1).some(s => !s || s === '..' || s === '.' || /[\\:]/.test(s));
    if (!url.startsWith('/assets/' + kind + '/') || invalid) {
      throw new Error('Invalid ' + kind + ' URL: ' + url);
    }
    const file = url.slice('/assets/'.length);
    if (!files.has(file)) missing.push(file);
    expected.add(file);
    return file;
  }
  const models = new Map<string, AssetManifest['models'][number]>();
  for (const manifest of [main, vertical]) {
    for (const entry of manifest.models) {
      const file = reference(entry.url, 'models');
      if (!isModel(file)) throw new Error('Expected a GLB: ' + file);
      if (files.has(file) && manifest === main) models.set(file, entry);
    }
  }
  // wall-bastions.ts loads the joints directly. Canopy LODs require a registered tree;
  // never exempt an entire folder or every file ending with _lod1.glb.
  const direct = ['models/buildings/stone_wall_joints.glb'];
  for (const file of expected) {
    if (/^models\/v2\/v2_(pine|oak|birch)_tree(?:_v[23])?\.glb$/.test(file)) {
      direct.push(file.replace('.glb', '_lod1.glb'));
    }
  }
  for (const file of direct) reference('/assets/' + file, 'models');
  const reviews = ['steppe_nomad', 'west_europe'].map(style => 'models/v2/review/v2_heraldry_' + style + '.glb');
  for (const file of reviews) if (files.has(file)) expected.add(file);
  const expectedModels = new Set(expected);
  for (const manifest of [main, vertical]) {
    for (const kind of ['icons', 'textures'] as const) {
      for (const url of Object.values(manifest[kind])) reference(url, kind);
    }
  }
  const unlisted = difference(files, expected);
  const extras = (dir: string) => unlisted.filter(file => file.startsWith(dir + '/')).map(file => file.slice(dir.length + 1));
  return {
    models, expected: expectedModels,
    report: {
      main: main.models.length, vertical: vertical.models.length, direct: direct.filter(f => files.has(f)),
      reviews: reviews.filter(f => files.has(f)), missing: [...new Set(missing)].sort(),
      duplicateIds: duplicates(entries.map(m => m.id)), duplicateUrls: duplicates(entries.map(m => m.url)),
      orphans: { models: extras('models').filter(isModel), icons: extras('icons'), textures: extras('textures') },
    },
  };
}

interface TextureMapping {
  schemaVersion: number;
  models: Record<string, { images: { ktx2: string }[]; auxiliary: { ktx2: string; png: string }[] }>;
}

export function desktopCoverage(sources: string[], local: string[], fromBrowser: Set<string>, mapping?: TextureMapping) {
  // Mirrors desktop-assets/pipeline.ts. The generated V2 manifest is not a complete catalogue.
  const registered = [
    ...desktopAdditionalModels,
    ...desktopAnimalModels.map(m => ({ id: m.id, file: m.url.slice('/assets/'.length) })),
    ...desktopHumanIds.map(id => ({ id, file: 'models/v2/' + id + '.glb' })),
  ];
  const atlases = new Set(desktopBuildingFiles.map(m => m.file));
  const authored = new Set(registered.map(({ file, id }) => {
    const source = atlases.has(file) ? join(desktopBuildingAtlases, id + '.glb') : authoredDesktopSource(file)?.source;
    if (!source) throw new Error('No authoring source resolver for ' + file);
    return relative(join(desktopAuthoring, '..'), source).replaceAll('\\', '/');
  }));
  const expected = new Set([...fromBrowser, ...registered.map(m => m.file)]);
  const sourceModels = sources.filter(f => !f.startsWith('sources/') && isModel(f));
  // buildingAtlasModel also prefers authoring overrides for browser V2 models.
  const unregistered = difference(sourceModels, authored).filter(f =>
    !f.startsWith('building-atlases/') || !fromBrowser.has(f.replace('building-atlases/', 'models/v2/')));
  const deployed = new Set(local.filter(f => f.startsWith('models/') && isModel(f)));
  const built = deployed.size > 0 || !!mapping;
  const vat = registered.filter(m => authoredDesktopModel(m.file)).flatMap(({ id }) =>
    ['positions.png', 'normals.png', 'vat.json'].map(name => 'vat/' + id + '/' + name));
  const outputs = new Set(local);
  const textureFiles = new Set<string>();
  if (mapping) {
    if (mapping.schemaVersion !== 1 || !Object.keys(mapping.models).length) throw new Error('Invalid desktop texture map');
    for (const [file, model] of Object.entries(mapping.models)) {
      textureFiles.add(file);
      textureFiles.add(file + '.meta');
      // images[].png is the embedded fallback's content key. Only sidecars need a physical PNG.
      for (const image of model.images) textureFiles.add(image.ktx2);
      for (const aux of model.auxiliary) { textureFiles.add(aux.ktx2); textureFiles.add(aux.png); }
    }
  }
  return {
    authored: sourceModels.length, missingSources: difference(authored, new Set(sourceModels)),
    missingSourceVat: difference(vat.map(file => 'desktop/' + file), new Set(sources)),
    unregistered, duplicateIds: duplicates(registered.map(m => m.id)), deployed: deployed.size,
    missingLocal: built ? difference(expected, deployed) : null,
    missingLocalVat: built ? difference(vat, outputs) : null,
    missingTextureFiles: mapping ? difference(textureFiles, outputs) : null,
    unmapped: built ? [...expected].filter(file => /^models\/v2\/v2_[\w-]+\.glb$/.test(file)
      && deployed.has(file) && !mapping?.models[file]).sort() : null,
    localOnly: difference(deployed, expected),
  };
}
