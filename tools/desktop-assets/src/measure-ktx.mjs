import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { performance } from 'node:perf_hooks';
import sharp from 'sharp';
import { browserAssets } from './pipeline.ts';

const sdk = resolve(process.argv[2] ?? '');
if (!sdk.endsWith('.cjs')) throw new Error('Pass Khronos KTX-Software 4.4.2 libktx.js copied as libktx.cjs');
const createKtx = createRequire(import.meta.url)(sdk);
const ktx = await createKtx({ wasmBinary: await readFile(join(dirname(sdk), 'libktx.wasm')) });

function check(result) {
  if (result !== ktx.error_code.SUCCESS) throw new Error(`libktx error ${result?.value ?? result}`);
}

function withTexture(bytes, operation) {
  const texture = new ktx.texture(new Uint8Array(bytes.buffer, bytes.byteOffset, bytes.byteLength));
  try { return operation(texture); }
  finally { texture.delete(); }
}

function makeBasis(rgba, width, height) {
  const info = new ktx.textureCreateInfo();
  info.vkFormat = ktx.VkFormat.R8G8B8A8_SRGB;
  info.baseWidth = width;
  info.baseHeight = height;
  info.baseDepth = 1;
  info.numDimensions = 2;
  info.numLevels = 1;
  info.numLayers = 1;
  info.numFaces = 1;
  const texture = new ktx.texture(info, ktx.TextureCreateStorageEnum.ALLOC_STORAGE);
  const options = new ktx.basisParams();
  try {
    options.uastc = true;
    options.threadCount = 1;
    options.uastcFlags = 2;
    check(texture.setImageFromMemory(0, 0, 0, rgba));
    check(texture.compressBasis(options));
    check(texture.deflateZstd(9));
    return Buffer.from(texture.writeToMemory());
  } finally {
    options.delete();
    texture.delete();
    info.delete();
  }
}

function transcode(texture, format) {
  check(texture.transcodeBasis(format));
  return texture.getImage(0, 0, 0);
}

function quality(reference, decoded) {
  if (reference.length !== decoded.length) throw new Error('Unexpected RGBA payload size');
  let square = 0, max = 0, alpha = 0;
  for (let i = 0; i < decoded.length; i++) {
    const error = Math.abs(reference[i] - decoded[i]);
    if (i % 4 === 3) alpha = Math.max(alpha, error);
    else { square += error * error; max = Math.max(max, error); }
  }
  return { rgbPsnrDb: +(10 * Math.log10(255 ** 2 * decoded.length * 0.75 / square)).toFixed(2),
    maxRgb: max, maxAlpha: alpha };
}

async function median(operation) {
  for (let i = 0; i < 5; i++) await operation();
  const durations = [];
  for (let i = 0; i < 25; i++) {
    const start = performance.now();
    await operation();
    durations.push(performance.now() - start);
  }
  return +durations.sort((a, b) => a - b)[12].toFixed(3);
}

const rows = [];
for (const name of ['grass', 'dirt_path', 'cliff_rock', 'meadow_flowers']) {
  const png = await readFile(join(browserAssets, 'textures', name + '.png'));
  const decodePng = () => sharp(png).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { data: rgba, info: { width, height } } = await decodePng();
  const basis = makeBasis(rgba, width, height);
  const bc7 = withTexture(basis, texture => {
    transcode(texture, ktx.transcode_fmt.BC7_RGBA);
    return Buffer.from(texture.writeToMemory());
  });
  const errors = withTexture(basis, texture => quality(rgba, transcode(texture, ktx.transcode_fmt.RGBA32)));
  rows.push({ name, size: [width, height], pngBytes: png.length, rgbaBytes: rgba.length,
    basisBytes: basis.length, bc7Bytes: bc7.length,
    bc7GpuBytes: withTexture(bc7, texture => texture.getImage(0, 0, 0).length),
    pngDecodeMs: await median(decodePng),
    basisToBc7Ms: await median(() => withTexture(basis, texture => transcode(texture, ktx.transcode_fmt.BC7_RGBA))),
    bc7ReadMs: await median(() => withTexture(bc7, texture => texture.getImage(0, 0, 0))), ...errors });
}
console.log(JSON.stringify(rows, null, 2));
