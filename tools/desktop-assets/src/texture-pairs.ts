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
  input: string | Buffer;
}

interface TextureReceipt {
  version: number;
  pngHash: string;
  ktxHash: string;
  pair: TexturePair;
}

interface PendingTexture extends EncodeInput {
  png: Buffer;
  pair: TexturePair;
  cachePath: string;
}

const ENCODER_VERSION = 1;
const BATCH_SIZE = 18;

async function cachedPair(target: string, cachePath: string, pngHash: string, source: TextureSource) {
  const receiptBytes = await optionalRead(cachePath);
  if (!receiptBytes) return;
  let receipt: TextureReceipt;
  try {
    receipt = JSON.parse(receiptBytes.toString('utf8')) as TextureReceipt;
  } catch {
    return;
  }
  if (receipt.version !== ENCODER_VERSION || receipt.pngHash !== pngHash || receipt.pair.colorSpace !== source.colorSpace
    || receipt.pair.alphaCutoff !== source.alphaCutoff) return;
  const [ktx, png] = await Promise.all([
    optionalRead(join(target, receipt.pair.ktx2)), optionalRead(join(target, receipt.pair.png)),
  ]);
  if (!ktx || !png || sha(ktx) !== receipt.ktxHash || sha(png) !== pngHash) return;
  assertKtx(ktx, receipt.pair, source.colorSpace);
  return receipt.pair;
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
      await mkdir(batchScratch);
      for (const source of batch) {
        const { input, png: pngPath, colorSpace, alphaCutoff } = source;
        const png = typeof input === 'string' ? await readFile(input) : input;
        const pngHash = sha(png);
        const cachePath = join(cacheDir, pngPath + '.json');
        const cached = !force && await cachedPair(target, cachePath, pngHash, source);
        if (cached) {
          pairs.set(pngPath, cached);
          continue;
        }
        const shape = await textureShape(png);
        const pair = { png: pngPath, ktx2: pngPath.replace(/\.png$/u, '.ktx2'), colorSpace, alphaCutoff, ...shape };
        const name = String(pending.length);
        const path = join(batchScratch, name + '.png');
        await writeFile(path, png);
        pending.push({ input: path, png, pair, cachePath, name, colorSpace, alphaCutoff, shape });
      }
      const encoded = await encodeBc7Batch(pending, batchScratch);
      for (const { name, png, pair, cachePath } of pending) {
        const ktx = encoded.get(name)!;
        await publish(join(target, pair.ktx2), ktx);
        await publish(join(target, pair.png), png);
        const receipt: TextureReceipt = { version: ENCODER_VERSION, pngHash: sha(png), ktxHash: sha(ktx), pair };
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
