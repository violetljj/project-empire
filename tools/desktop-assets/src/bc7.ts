import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import sharp from 'sharp';
import { type LibKtx, runTool, textureTools } from './texture-tools.js';

export type ColorSpace = 'srgb' | 'linear';

export interface TextureShape {
  width: number;
  height: number;
  mipLevels: number;
}

export interface EncodeInput {
  input: string;
  name: string;
  colorSpace: ColorSpace;
  alphaCutoff?: number;
  shape: TextureShape;
}

const ktxIdentifier = Buffer.from('ab4b5458203230bb0d0a1a0a', 'hex');

export async function textureShape(png: Buffer): Promise<TextureShape> {
  const { width, height } = await sharp(png).metadata();
  if (!width || !height) throw new Error('A PNG texture must have nonzero dimensions');
  // wgpu requires the largest BC7 mip to be block-aligned. Resize in normalized UV space.
  const blockAligned = (value: number) => Math.ceil(value / 4) * 4;
  const outputWidth = blockAligned(width);
  const outputHeight = blockAligned(height);
  return {
    width: outputWidth,
    height: outputHeight,
    mipLevels: Math.floor(Math.log2(Math.max(outputWidth, outputHeight))) + 1,
  };
}

function blockBytes(shape: TextureShape, level: number): number {
  const width = Math.max(1, shape.width >> level);
  const height = Math.max(1, shape.height >> level);
  return Math.ceil(width / 4) * Math.ceil(height / 4) * 16;
}

function mipBlocks(dds: Buffer, shape: TextureShape, colorSpace: ColorSpace): Buffer[] {
  const dxgiFormat = colorSpace === 'srgb' ? 99 : 98;
  if (dds.length < 148 || dds.toString('ascii', 0, 4) !== 'DDS ' || dds.readUInt32LE(4) !== 124
    || dds.toString('ascii', 84, 88) !== 'DX10' || dds.readUInt32LE(128) !== dxgiFormat
    || dds.readUInt32LE(132) !== 3 || dds.readUInt32LE(136) !== 0 || dds.readUInt32LE(140) !== 1
    || dds.readUInt32LE(12) !== shape.height || dds.readUInt32LE(16) !== shape.width
    || dds.readUInt32LE(28) !== shape.mipLevels) {
    throw new Error('texconv output is not the expected BC7 DDS mip chain');
  }
  const levels = [];
  let offset = 148;
  for (let level = 0; level < shape.mipLevels; ++level) {
    const end = offset + blockBytes(shape, level);
    levels.push(dds.subarray(offset, end));
    offset = end;
  }
  if (offset !== dds.length) throw new Error('DDS contains the wrong number of BC7 blocks');
  return levels;
}

export function assertKtx(bytes: Buffer, shape: TextureShape, colorSpace: ColorSpace) {
  const vkFormat = colorSpace === 'srgb' ? 146 : 145;
  if (bytes.length < 80 + 24 * shape.mipLevels || !bytes.subarray(0, 12).equals(ktxIdentifier)
    || bytes.readUInt32LE(12) !== vkFormat || bytes.readUInt32LE(16) !== 1
    || bytes.readUInt32LE(20) !== shape.width || bytes.readUInt32LE(24) !== shape.height
    || bytes.readUInt32LE(28) !== 0 || bytes.readUInt32LE(32) !== 0 || bytes.readUInt32LE(36) !== 1
    || bytes.readUInt32LE(40) !== shape.mipLevels || bytes.readUInt32LE(44) !== 2) {
    throw new Error('KTX2 must be a 2D BC7 texture with a full Zstd mip chain');
  }
  for (let level = 0; level < shape.mipLevels; ++level) {
    const entry = 80 + 24 * level;
    const offset = bytes.readBigUInt64LE(entry);
    const packedLength = bytes.readBigUInt64LE(entry + 8);
    const unpackedLength = bytes.readBigUInt64LE(entry + 16);
    if (offset < BigInt(80 + 24 * shape.mipLevels) || packedLength < 1n
      || offset + packedLength > BigInt(bytes.length)
      || unpackedLength !== BigInt(blockBytes(shape, level))) {
      throw new Error(`KTX2 index describes invalid data at mip ${level}`);
    }
  }
}

export function writeKtx(ktx: LibKtx, shape: TextureShape, vkFormat: object, blocks: Buffer[]) {
  const info = new ktx.textureCreateInfo();
  info.vkFormat = vkFormat;
  info.baseWidth = shape.width;
  info.baseHeight = shape.height;
  info.baseDepth = 1;
  info.numDimensions = 2;
  info.numLevels = shape.mipLevels;
  info.numLayers = 1;
  info.numFaces = 1;
  const texture = new ktx.texture(info, ktx.TextureCreateStorageEnum.ALLOC_STORAGE);
  try {
    for (const [level, bytes] of blocks.entries()) {
      const result = texture.setImageFromMemory(level, 0, 0, new Uint8Array(bytes.buffer, bytes.byteOffset, bytes.length));
      if (result !== ktx.error_code.SUCCESS) throw new Error(`Khronos KTX could not store mip ${level}: ${result.value}`);
    }
    const result = texture.deflateZstd(9);
    if (result !== ktx.error_code.SUCCESS) throw new Error(`Khronos KTX could not apply Zstd: ${result.value}`);
    return Buffer.from(texture.writeToMemory());
  } finally {
    texture.delete();
    info.delete();
  }
}

export async function encodeBc7Batch(inputs: EncodeInput[], scratch: string): Promise<Map<string, Buffer>> {
  if (!inputs.length) return new Map();
  const output = join(scratch, 'dds');
  await mkdir(output);
  const [texconv, ktx] = await textureTools();
  const sourceFormat = new Map<string, EncodeInput[]>();
  for (const input of inputs) {
    const { width, height } = input.shape;
    const batchKey = `${input.colorSpace}:${width}x${height}:${input.alphaCutoff ?? ''}`;
    const list = sourceFormat.get(batchKey) ?? [];
    list.push(input);
    sourceFormat.set(batchKey, list);
  }
  // texconv reuses its DirectCompute device and shaders across files with the same settings.
  for (const batch of sourceFormat.values()) {
    const { shape, colorSpace, alphaCutoff } = batch[0]!;
    const format = colorSpace === 'srgb' ? 'BC7_UNORM_SRGB' : 'BC7_UNORM';
    const colors = colorSpace === 'srgb' ? ['-srgb'] : ['--ignore-srgb'];
    const gpu = process.env.EMPIRE_TEXCONV_CPU === '1' ? ['-nogpu', '--single-proc'] : [];
    const coverage = alphaCutoff === undefined ? [] : ['--keep-coverage', String(alphaCutoff)];
    await runTool(texconv, [
      '-nologo', '-y', '-dx10', '-m', '0', '-f', format, '-if', 'LINEAR', '-nowic',
      '-w', String(shape.width), '-h', String(shape.height), ...gpu, ...colors, ...coverage,
      '-o', output, '--', ...batch.map(input => input.input),
    ]);
  }

  const results = new Map<string, Buffer>();
  for (const { name, shape, colorSpace } of inputs) {
    const blocks = mipBlocks(await readFile(join(output, name + '.dds')), shape, colorSpace);
    const vkFormat = colorSpace === 'srgb' ? ktx.VkFormat.BC7_SRGB_BLOCK : ktx.VkFormat.BC7_UNORM_BLOCK;
    const bytes = writeKtx(ktx, shape, vkFormat, blocks);
    assertKtx(bytes, shape, colorSpace);
    results.set(name, bytes);
  }
  return results;
}
