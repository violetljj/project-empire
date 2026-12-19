import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { type ColorSpace, type EncodeInput, type TextureShape, assertKtx, encodeBc7Batch, textureShape } from './bc7.js';
import { optionalRead, publish, sha } from './files.js';

export interface TexturePair extends TextureShape {
  png: string;
  ktx2: string;
  colorSpace: ColorSpace;
  alphaCutoff?: number;
}

export interface TextureSource {
  png: string;
  colorSpace: ColorSpace;
  alphaCutoff?: number;
  // A buffer comes from the GLB itself. Its PNG name is a content key, not
  // another runtime file. Only standalone materials and sidecars need a copy.
  input: string | Buffer;
  // A pinned auxiliary map can also arrive as bytes. Unlike a GLB's
  // embedded image, its PNG must remain independently loadable.
  external?: boolean;
}

interface TextureReceipt {
  version: number;
  pngHash: string;
  ktxHash: string;
  pair: TexturePair;
}

interface PendingTexture extends EncodeInput {
  png: Buffer;
  external: boolean;
  pngHash: string;
  pair: TexturePair;
  cachePath: string;
}

const ENCODER_VERSION = 1;
const BATCH_SIZE = 18;
const READ_CONCURRENCY = 4;

async function cachedPair(target: string, receiptBytes: Buffer, pngHash: string, sourcePng: Buffer, source: TextureSource) {
  let receipt: TextureReceipt;
  try {
    receipt = JSON.parse(receiptBytes.toString('utf8')) as TextureReceipt;
  } catch {
    return;
  }
  if (receipt.version !== ENCODER_VERSION || receipt.pngHash !== pngHash || receipt.pair?.png !== source.png
    || receipt.pair.ktx2 !== source.png.replace(/\.png$/u, '.ktx2') || receipt.pair.colorSpace !== source.colorSpace
    || receipt.pair.alphaCutoff !== source.alphaCutoff) return;
  const [ktx, png] = await Promise.all([
    optionalRead(join(target, receipt.pair.ktx2)),
    typeof source.input === 'string' || source.external ? optionalRead(join(target, receipt.pair.png)) : sourcePng,
  ]);
  if (!ktx || !png || !png.equals(sourcePng) || sha(ktx) !== receipt.ktxHash) return;
  assertKtx(ktx, receipt.pair, source.colorSpace);
  return receipt.pair;
}

async function inspectSource(target: string, cacheDir: string, source: TextureSource, force: boolean) {
  const cachePath = join(cacheDir, source.png + '.json');
  const [png, receipt] = await Promise.all([
    typeof source.input === 'string' ? readFile(source.input) : source.input,
    force ? undefined : optionalRead(cachePath),
  ]);
  const pngHash = sha(png);
  const cached = receipt && await cachedPair(target, receipt, pngHash, png, source);
  return { source, png, pngHash, cachePath, cached };
}

export async function syncTexturePairs(target: string, sources: TextureSource[], force = false) {
  const pairs = new Map<string, TexturePair>();
  let converted = 0;
  const cacheDir = join(target, '.desktop-cache', 'textures');
  await mkdir(cacheDir, { recursive: true });
  const scratch = await mkdtemp(join(cacheDir, '.encode-'));
  try {
    for (let offset = 0; offset < sources.length; offset += BATCH_SIZE) {
      const batch = sources.slice(offset, offset + BATCH_SIZE);
      const pending: PendingTexture[] = [];
      const batchScratch = join(scratch, String(offset));
      for (let first = 0; first < batch.length; first += READ_CONCURRENCY) {
        const inspected = await Promise.all(batch.slice(first, first + READ_CONCURRENCY)
          .map(source => inspectSource(target, cacheDir, source, force)));
        // Only reads overlap. Preserve input order for encoder names, receipts and publication.
        for (const { source, png, pngHash, cachePath, cached } of inspected) {
          const { png: pngPath, colorSpace, alphaCutoff } = source;
          if (cached) {
            pairs.set(pngPath, cached);
            continue;
          }
          if (!pending.length) await mkdir(batchScratch);
          const shape = await textureShape(png);
          const pair = { png: pngPath, ktx2: pngPath.replace(/\.png$/u, '.ktx2'), colorSpace, alphaCutoff, ...shape };
          const name = String(pending.length);
          const path = join(batchScratch, name + '.png');
          await writeFile(path, png);
          pending.push({ input: path, png, external: typeof source.input === 'string' || !!source.external,
            pngHash, pair, cachePath, name, colorSpace, alphaCutoff, shape });
        }
      }
      if (!pending.length) continue;
      const encoded = await encodeBc7Batch(pending, batchScratch);
      for (const { name, png, external, pngHash, pair, cachePath } of pending) {
        const ktx = encoded.get(name)!;
        await publish(join(target, pair.ktx2), ktx);
        if (external) await publish(join(target, pair.png), png);
        const receipt: TextureReceipt = { version: ENCODER_VERSION, pngHash, ktxHash: sha(ktx), pair };
        await publish(cachePath, JSON.stringify(receipt) + '\n');
        pairs.set(pair.png, pair);
        ++converted;
      }
      await rm(batchScratch, { recursive: true });
    }
  } finally {
    await rm(scratch, { recursive: true });
  }
  return { pairs, converted, cached: pairs.size - converted };
}
