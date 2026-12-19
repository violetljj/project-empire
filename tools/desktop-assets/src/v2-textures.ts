import { readFile, readdir } from 'node:fs/promises';
import { basename, join } from 'node:path';
import type { AssetManifest, ModelAssetEntry } from '../../../packages/contracts/src/assets.js';
import { NodeIO, type JSONDocument } from '@gltf-transform/core';
import sharp from 'sharp';
import { type ColorSpace } from './bc7.js';
import { readableCanopyPair } from './canopy-textures.js';
import { optionalRead, publish, sha } from './files.js';
import { legacyPaths, legacyReader } from './legacy-inputs.js';
import { type TextureSource, syncTexturePairs } from './texture-pairs.js';

interface Use {
  materialIndex: number;
  slot: string;
}

interface TextureUsage {
  colorSpace: ColorSpace;
  alphaCutoff?: number;
  uses: Use[];
}

interface ModelImage {
  imageIndex: number;
  pngChunks: string;
  name?: string;
  uses: Use[];
  png: string;
}

interface ModelTextures {
  images: ModelImage[];
  auxiliary: string[];
}

const v2Dir = 'models/v2';
const srgbSlots = new Set([
  'baseColorTexture', 'diffuseTexture', 'emissiveTexture', 'sheenColorTexture',
  'specularColorTexture', 'diffuseTransmissionColorTexture', 'specularGlossinessTexture',
]);
const pngIdentifier = Buffer.from('89504e470d0a1a0a', 'hex');

// Bevy selects this loader only for the desktop GLBs published with a texture mapping.
const loaderMeta = '(meta_format_version: "1.0", asset: Load(loader: "empire::MappedGltfLoader", settings: ()))\n';

// Compare the existing chunk CRCs at load time without hashing or decoding every PNG texel.
function pngChunks(png: Buffer): string {
  const chunks: string[] = [];
  for (let offset = 8; offset + 12 <= png.length;) {
    const length = png.readUInt32BE(offset);
    chunks.push(png.readUInt32BE(offset + 8 + length).toString(16).padStart(8, '0'));
    offset += 12 + length;
  }
  return chunks.join('');
}

export function isV2Model(file: string) {
  return /^models\/v2\/v2_[\w-]+\.glb$/u.test(file);
}

function asJsonObject(value: unknown): Record<string, unknown> | undefined {
  return value !== null && typeof value === 'object' ? value as Record<string, unknown> : undefined;
}

function visitTextureSlots(
  object: Record<string, unknown>, callback: (index: number, slot: string, colorSpace: ColorSpace) => void,
  path = '',
) {
  for (const [key, value] of Object.entries(object)) {
    const nested = asJsonObject(value);
    if (!nested) continue;
    const slot = path ? path + '.' + key : key;
    if (key.endsWith('Texture') && typeof nested.index === 'number') {
      callback(nested.index, slot, srgbSlots.has(key) ? 'srgb' : 'linear');
    } else visitTextureSlots(nested, callback, slot);
  }
}

function glbTextureUses(gltf: JSONDocument['json']) {
  const uses = new Map<number, Map<string, TextureUsage>>();
  for (const [materialIndex, material] of (gltf.materials ?? []).entries()) {
    visitTextureSlots(asJsonObject(material)!, (textureIndex, slot, colorSpace) => {
      const imageIndex = gltf.textures?.[textureIndex]?.source;
      if (imageIndex === undefined || !gltf.images?.[imageIndex]) throw new Error(`Missing image for glTF slot ${slot}`);
      const mappings = uses.get(imageIndex) ?? new Map<string, TextureUsage>();
      let alphaCutoff: number | undefined;
      if (material.alphaMode === 'MASK' && slot === 'pbrMetallicRoughness.baseColorTexture') {
        const factor = material.pbrMetallicRoughness?.baseColorFactor?.[3] ?? 1;
        const cutoff = (material.alphaCutoff ?? 0.5) / factor;
        if (cutoff > 0 && cutoff < 1) alphaCutoff = cutoff;
      }
      const key = `${colorSpace}:${alphaCutoff ?? ''}`;
      const variant = mappings.get(key) ?? { colorSpace, alphaCutoff, uses: [] };
      variant.uses.push({ materialIndex, slot });
      mappings.set(key, variant);
      uses.set(imageIndex, mappings);
    });
  }
  return uses;
}

async function embeddedPng(doc: JSONDocument, imageIndex: number): Promise<Buffer> {
  const view = doc.json.bufferViews?.[doc.json.images?.[imageIndex]?.bufferView ?? -1];
  const bin = doc.resources['@glb.bin'];
  if (!bin || !view || view.buffer !== 0) throw new Error(`GLB image ${imageIndex} is not embedded`);
  const offset = view.byteOffset ?? 0;
  const encoded = Buffer.from(bin.subarray(offset, offset + view.byteLength));
  return encoded.subarray(0, 8).equals(pngIdentifier) ? encoded : sharp(encoded).png().toBuffer();
}

async function readModelTextures(io: NodeIO, file: string, sources: Map<string, TextureSource>): Promise<ModelImage[]> {
  const doc = await io.binaryToJSON(await readFile(file));
  const uses = glbTextureUses(doc.json);
  const textures = [];
  for (const [imageIndex, image] of (doc.json.images ?? []).entries()) {
    // A portable GLB may also embed a complete KHR_texture_basisu mip chain.
    // The desktop binding consumes its PNG fallback; the KTX2 is already compressed.
    if (image.mimeType === 'image/ktx2') continue;
    const png = await embeddedPng(doc, imageIndex);
    const digest = sha(png);
    const variants: Iterable<TextureUsage> = uses.get(imageIndex)?.values() ?? [{ colorSpace: 'linear', uses: [] }];
    for (const { colorSpace, alphaCutoff, uses } of variants) {
      const coverage = alphaCutoff === undefined ? '' : `-mask-${String(alphaCutoff).replace('.', '_')}`;
      const name = `textures/v2/${digest}-${colorSpace}${coverage}.png`;
      if (!sources.has(name)) sources.set(name, { input: png, png: name, colorSpace, alphaCutoff });
      textures.push({ imageIndex, name: image.name, uses, png: name, pngChunks: pngChunks(png) });
    }
  }
  return textures;
}

export async function syncV2Textures(
  source: string | undefined, target: string, files: string[], complete: boolean, force?: boolean,
  desktopModels: readonly ModelAssetEntry[] = [],
) {
  const selected = files.filter(isV2Model);
  if (!selected.length) return;
  const sources = new Map<string, TextureSource>();
  const models = new Map<string, ModelTextures>();
  const sidecars = source === undefined
    ? legacyPaths.filter(path => path.endsWith('.png')).map(path => basename(path))
    : (await readdir(join(source, v2Dir), { withFileTypes: true }))
      .filter(entry => entry.isFile() && /^v2_[\w-]*\.png$/u.test(entry.name))
      .map(entry => entry.name).sort();
  const prefixes = selected.map(file => basename(file, '.glb') + '_');
  const legacy = legacyReader(sidecars.filter(name => prefixes.some(prefix => name.startsWith(prefix)))
    .map(name => v2Dir + '/' + name));
  const io = new NodeIO();
  for (const file of selected) {
    const modelId = basename(file, '.glb');
    const auxiliary = sidecars.filter(name => name.startsWith(modelId + '_')).map(name => v2Dir + '/' + name);
    for (const png of auxiliary) {
      const input = source === undefined ? await legacy(png) : join(source, png);
      sources.set(png, { input, png, external: true, colorSpace: 'linear' });
    }
    models.set(file, { images: await readModelTextures(io, join(target, file), sources), auxiliary });
  }
  const report = await syncTexturePairs(target, [...sources.values()], force);
  const tree = /^models\/v2\/v2_(?:(?:pine|oak|birch|palm|sakura)_tree|bamboo_grove)(?:_v[23])?(?:_lod1)?\.glb$/;
  const canopyPairs = new Map<string, Awaited<ReturnType<typeof readableCanopyPair>>>();
  for (const [file, model] of models) {
    if (!tree.test(file)) continue;
    for (const { png } of model.images) {
      const pair = report.pairs.get(png)!;
      if (pair.alphaCutoff !== undefined && !canopyPairs.has(png)) {
        const input = sources.get(png)!.input;
        if (!Buffer.isBuffer(input)) throw new Error(`Canopy must use an embedded texture: ${png}`);
        canopyPairs.set(png, await readableCanopyPair(target, pair, input));
      }
    }
  }
  const next = Object.fromEntries([...models].map(([file, model]) => [file, {
    images: model.images.map(({ png, ...texture }) => ({
      ...texture, ...(tree.test(file) ? canopyPairs.get(png) ?? report.pairs.get(png)! : report.pairs.get(png)!),
    })),
    auxiliary: model.auxiliary.map(png => report.pairs.get(png)!),
  }]));

  // The source renderer manifest still resolves ordinary GLBs with embedded PNGs.
  const manifestPath = join(target, 'texture-formats.json');
  const saved = complete ? undefined : await optionalRead(manifestPath);
  const existing = saved ? (JSON.parse(saved.toString('utf8')) as { models: typeof next }).models : {};
  const entries = Object.entries({ ...existing, ...next }).sort(([a], [b]) => a.localeCompare(b));
  const formats = { schemaVersion: 1, models: Object.fromEntries(entries) };
  await publish(manifestPath, JSON.stringify(formats, null, 2) + '\n');
  for (const file of selected) await publish(join(target, file + '.meta'), loaderMeta);
  const manifest = source === undefined ? await legacy(v2Dir + '/manifest.json') : await optionalRead(join(source, v2Dir, 'manifest.json'));
  if (manifest) {
    const v2 = JSON.parse(manifest.toString('utf8')) as AssetManifest;
    const existingIds = new Set(v2.models.map(model => model.id));
    const authored = desktopModels.filter(model => !existingIds.has(model.id) &&
      model.url.slice('/assets/'.length) in formats.models);
    if (authored.length) v2.models.push(...authored);
    await publish(join(target, v2Dir, 'manifest.json'), authored.length ? JSON.stringify(v2, null, 2) + '\n' : manifest);
  }
  console.table([{
    v2Models: selected.length, uniqueV2Textures: sources.size, encoded: report.converted, cached: report.cached,
  }]);
}
