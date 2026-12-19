import { readFile, readdir } from 'node:fs/promises';
import { availableParallelism } from 'node:os';
import { basename, join, relative } from 'node:path';
import { Worker } from 'node:worker_threads';
import { NodeIO, type Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dequantize } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';
import sharp from 'sharp';
import { desktopAdditionalModels, desktopAnimalModels,
  desktopBuildingModels } from '../../../packages/assets-gen/src/desktop-models.js';
import { desktopShipModels, desktopSliceUnitModels } from '../../../packages/assets-gen/src/v2/slice-units.js';
import { syncAuthoredVat } from './authored-vat.js';
import { foldBuildingGrime } from './building-atlas.js';
import { optionalRead, publish, sha } from './files.js';
import { boundsOf, fingerprint, matchBounds } from './fingerprint.js';
import { desktopModelSource, legacyPaths, legacyReader } from './legacy-inputs.js';
import { syncDesktopMaterials } from './materials.js';
import { isMineModel, prepareMineSurfaces } from './mine-surfaces.js';
import { browserAssets, desktopAssets } from './paths.js';
import { syncV2Textures } from './v2-textures.js';
import { syncWard, wardModels } from './ward.js';
import { checkSliceUnitContract } from './slice-unit-contract.js';

export { repo, browserAssets, desktopAssets } from './paths.js';

const WEB_ONLY = ['KHR_draco_mesh_compression', 'KHR_mesh_quantization', 'EXT_texture_webp'];
const FINGERPRINT_VERSION = 2;
const sliceUnitsById = new Map(desktopSliceUnitModels.map(model => [model.id, model]));

interface Options {
  files?: string[];
  only?: ReadonlySet<string>;
  validate?: boolean;
  force?: boolean;
  source?: string;
  target?: string;
  materials?: boolean;
}

interface Receipt {
  version: number;
  mineSurface?: number;
  source: string;
  desktop: string;
  pixels: number;
}

export interface ModelBatch {
  source?: string;
  target: string;
  files: string[];
  validate?: boolean;
  force?: boolean;
}

interface ConversionReport {
  converted: number;
  checked: number;
  cached: number;
  failures: string[];
  bytes: number;
  pixels: number;
}

async function glbs(dir: string): Promise<string[]> {
  const files: string[] = [];
  const entries = await readdir(dir, { withFileTypes: true });
  for (const entry of entries) {
    const file = join(dir, entry.name);
    if (entry.isDirectory()) files.push(...await glbs(file));
    else if (entry.isFile() && entry.name.endsWith('.glb')) files.push(file);
  }
  return files.sort();
}

function findReceipt(bytes: Buffer | undefined): Receipt | undefined {
  if (!bytes) return undefined;
  try {
    return JSON.parse(bytes.toString('utf8')) as Receipt;
  } catch {
    return undefined;
  }
}

async function desktopReady(doc: Document) {
  await Promise.all(doc.getRoot().listTextures().map(async texture => {
    const bytes = texture.getImage();
    if (texture.getMimeType() !== 'image/webp' || !bytes) return;
    texture.setImage(new Uint8Array(await sharp(bytes).png().toBuffer())).setMimeType('image/png');
    texture.setURI(texture.getURI().replace(/\.webp$/i, '.png'));
  }));
  for (const extension of doc.getRoot().listExtensionsUsed()) {
    if (WEB_ONLY.includes(extension.extensionName)) extension.dispose();
  }
}

async function verify(io: NodeIO, file: string, input: Buffer, existing: Buffer | undefined) {
  const source = await io.readBinary(input);
  const beforeBounds = boundsOf(source);
  await source.transform(dequantize());
  await desktopReady(source);
  foldBuildingGrime(source);
  if (isMineModel(file)) prepareMineSurfaces(source);
  const before = fingerprint(source);
  const bytes = existing ?? await io.writeBinary(source);
  const written = await io.readBinary(bytes);
  const after = fingerprint(written);
  const changed: string[] = (Object.keys(before) as (keyof typeof before)[])
    .filter(key => JSON.stringify(before[key]) !== JSON.stringify(after[key]));
  if (!matchBounds(beforeBounds, boundsOf(written))) changed.push('bounds');
  const root = written.getRoot();
  const leftover = root.listExtensionsUsed().filter(ext => WEB_ONLY.includes(ext.extensionName));
  changed.push(...leftover.map(ext => ext.extensionName));
  if (root.listTextures().some(texture => texture.getMimeType() === 'image/webp')) changed.push('image/webp');
  if (changed.length) throw new Error('changed ' + changed.join(', '));
  const pixels = root.listTextures().reduce((sum, texture) => {
    const size = texture.getSize();
    return sum + (size ? size[0] * size[1] : 0);
  }, 0);
  return { bytes, pixels };
}

export async function convertModels({ source, target, files, validate, force }: ModelBatch): Promise<ConversionReport> {
  const failures: string[] = [];
  const authoredPaths = new Map(files.map(file => [file, source === undefined || source === browserAssets
    ? desktopModelSource(file) : undefined]));
  const legacy = legacyReader(files.filter(file => !authoredPaths.get(file)));
  let bytes = 0, pixels = 0, converted = 0, cached = 0, checked = 0;
  let decoder: Promise<NodeIO> | undefined;
  const readIO = () => decoder ??= draco3d.createDecoderModule().then(draco =>
    new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'draco3d.decoder': draco }));
  async function processFile(file: string) {
    if (!/^models\/(?:[\w-]+\/)*[\w.-]+\.glb$/.test(file)) {
      failures.push(file + ' · expected a GLB under models/');
      return;
    }
    const out = join(target, file);
    const authored = authoredPaths.get(file);
    const receiptPath = authored
      ? join(target, 'models', 'v2', '.desktop-cache', basename(file) + '.json')
      : join(target, '.desktop-cache', file + '.json');
    try {
      const skipReadback = force && !validate;
      const [input, existing, receiptBytes] = await Promise.all([
        authored ? readFile(authored.source) : source === undefined ? legacy(file) : readFile(join(source, file)),
        skipReadback ? undefined : optionalRead(out),
        force ? undefined : optionalRead(receiptPath),
      ]);
      const inputHash = sha(input);
      const unit = authored && sliceUnitsById.get(authored.id);
      if (unit) await checkSliceUnitContract(await readIO(), unit, input, inputHash, desktopShipModels.includes(unit));
      const receipt = findReceipt(receiptBytes);
      const mineSurface = isMineModel(file) ? 1 : undefined;
      if (!force && existing && receipt?.version === FINGERPRINT_VERSION
          && receipt.mineSurface === mineSurface
          && receipt.source === inputHash && receipt.desktop === sha(existing)) {
        cached++;
        bytes += existing.byteLength;
        pixels += receipt.pixels;
        return;
      }
      const validated = await verify(await readIO(), file, input, validate ? existing : undefined);
      if (!validate || !existing) {
        await publish(out, validated.bytes);
        converted++;
      } else checked++;
      const next: Receipt = {
        version: FINGERPRINT_VERSION, mineSurface, source: inputHash, desktop: sha(validated.bytes), pixels: validated.pixels,
      };
      await publish(receiptPath, JSON.stringify(next) + '\n');
      bytes += validated.bytes.byteLength;
      pixels += validated.pixels;
    } catch (error) {
      failures.push(file + ' · ' + (error instanceof Error ? error.message : String(error)));
    }
  }
  const pending = files.values();
  await Promise.all(Array.from({ length: Math.min(files.length, 2) }, async () => {
    for (const file of pending) await processFile(file);
  }));
  return { converted, checked, cached, failures, bytes, pixels };
}

function convertInWorker(batch: ModelBatch): Promise<ConversionReport> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./worker.ts', import.meta.url), {
      workerData: batch, execArgv: ['--import', 'tsx'],
    });
    worker.once('message', resolve);
    worker.once('error', reject);
    worker.once('exit', status => reject(new Error('Desktop asset worker exited without a report: ' + status)));
  });
}

export async function syncDesktopAssets(options: Options = {}) {
  const source = options.source;
  const native = source === undefined || source === browserAssets;
  const target = options.target ?? desktopAssets;
  const files = options.files ?? [
    ...(source === undefined
      ? legacyPaths.filter(file => file.endsWith('.glb'))
      : (await glbs(join(source, 'models'))).map(path => relative(source, path).replaceAll('\\', '/'))),
    ...(native
      ? [...desktopAnimalModels.map(entry => entry.url.slice('/assets/'.length)), ...desktopAdditionalModels.map(entry => entry.file),
        ...wardModels.map(entry => entry.file)]
      : []),
  ];
  const fileId = (file: string) => file.split('/').at(-1)!.slice(0, -4);
  const selected = [...new Set(files)].filter(file => !options.only || options.only.has(fileId(file)));
  if (options.only) {
    const found = new Set(selected.map(fileId));
    const unknown = [...options.only].filter(id => !found.has(id));
    if (unknown.length) throw new Error('No GLB matched: ' + unknown.join(', '));
  }
  const ward = new Set(native ? wardModels.map(entry => entry.file).filter(file => selected.includes(file)) : []);
  const batch = { source, target, validate: options.validate, force: options.force, files: selected.filter(file => !ward.has(file)) };
  const workers = Math.max(1, Math.min(4, availableParallelism(), Math.ceil(selected.length / 32)));
  const reports = workers === 1 || options.validate
    ? [await convertModels(batch)]
    : (await Promise.allSettled(Array.from({ length: workers }, (_, worker) => convertInWorker({
      ...batch, files: batch.files.filter((_, index) => index % workers === worker),
    })))).map(result => {
      if (result.status === 'rejected') throw result.reason;
      return result.value;
    });
  if (ward.size) reports.push(await syncWard(ward, target, options.validate ?? false));
  const sum = (metric: Exclude<keyof ConversionReport, 'failures'>) => reports.reduce((total, report) => total + report[metric], 0);
  const failures = reports.flatMap(report => report.failures);
  if (!failures.length && native) {
    try {
      await syncAuthoredVat(selected, target, options.validate ?? false);
    } catch (error) {
      failures.push(error instanceof Error ? error.message : String(error));
    }
  }
  if (!failures.length && !options.validate && batch.files.length) {
    try {
      if (options.materials ?? native) {
        await syncDesktopMaterials({ target, force: options.force });
      }
      await syncV2Textures(source, target, selected, !options.files && !options.only, options.force,
        native ? [...desktopBuildingModels, ...desktopSliceUnitModels] : []);
      const manifest = source === undefined ? await legacyReader()('manifest.json') : await readFile(join(source, 'manifest.json'));
      await publish(join(target, 'manifest.json'), manifest);
    } catch (error) {
      failures.push(error instanceof Error ? error.message : String(error));
    }
  }
  const converted = sum('converted'), checked = sum('checked'), cached = sum('cached');
  const bytes = sum('bytes'), pixels = sum('pixels');
  console.table([{ models: selected.length, converted, checked, cached, failures: failures.length,
    MiB: (bytes / 1048576).toFixed(2), texturePixels: pixels }]);
  for (const failure of failures.sort()) console.error('[desktop-assets]', failure);
  return { converted, checked, cached, failures, bytes, pixels };
}
