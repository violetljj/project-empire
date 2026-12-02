import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import sharp from 'sharp';
import { writeKtx } from './bc7.js';
import { optionalRead, publish } from './files.js';
import { type TexturePair } from './texture-pairs.js';
import { textureTools } from './texture-tools.js';

// solid_crown reads the base colour as CPU RGBA to fill gaps with shaded leaves. Give those
// three atlases byte-identical levels to mips.rs; all other material slots use the BC7 pairs.
const cutoff = Math.fround(Math.fround(.52) * 255);
function coverage(rgba: Buffer, scale: number) {
  const threshold = Math.fround(cutoff / scale);
  let passing = 0;
  for (let alpha = 3; alpha < rgba.length; alpha += 4) if (rgba[alpha]! >= threshold) passing++;
  return Math.fround(passing / (rgba.length / 4));
}

function boostCoverage(rgba: Buffer, target: number) {
  let low = .25, high = 8;
  for (let i = 0; i < 16; i++) {
    const mid = Math.fround(Math.fround(low + high) / 2);
    if (coverage(rgba, mid) < target) low = mid;
    else high = mid;
  }
  for (let a = 3; a < rgba.length; a += 4) rgba[a] = Math.min(255, Math.round(Math.fround(rgba[a]! * high)));
}

function mipChain(base: Buffer, width: number, height: number) {
  const levels = [base];
  const target = coverage(base, 1);
  const cutOut = target > 0 && target < 1;
  let level = base;
  while (width > 1 || height > 1) {
    const w = Math.max(1, width >> 1), h = Math.max(1, height >> 1);
    const next = Buffer.alloc(w * h * 4);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const a = 4 * (Math.min(2 * y, height - 1) * width + Math.min(2 * x, width - 1));
      const dx = 2 * x + 1 < width ? 4 : 0, dy = 2 * y + 1 < height ? 4 * width : 0;
      const texels = [a, a + dx, a + dy, a + dx + dy];
      const alpha = texels.reduce((sum, off) => sum + level[off + 3]!, 0);
      const out = 4 * (y * w + x);
      for (let c = 0; c < 3; c++) {
        if (cutOut && alpha) {
          const sum = texels.reduce((n, off) => n + level[off + c]! * level[off + 3]!, 0);
          next[out + c] = Math.floor((sum + Math.floor(alpha / 2)) / alpha);
        } else {
          next[out + c] = Math.floor((texels.reduce((n, off) => n + level[off + c]!, 0) + 2) / 4);
        }
      }
      next[out + 3] = Math.floor((alpha + 2) / 4);
    }
    if (cutOut) boostCoverage(next, Math.min(1, Math.fround(target * 1.25)));
    levels.push(next);
    level = next;
    width = w; height = h;
  }
  return levels;
}

export async function readableCanopyPair(target: string, bc7: TexturePair): Promise<TexturePair> {
  const ktx2 = bc7.ktx2.replace(/\.ktx2$/, '-canopy-rgba8.ktx2');
  const {data, info} = await sharp(await readFile(join(target, bc7.png))).ensureAlpha().raw().toBuffer({resolveWithObject:true});
  const levels = mipChain(data, info.width, info.height);
  const shape = {width: info.width, height: info.height, mipLevels: levels.length};
  const [, ktx] = await textureTools();
  const encoded = writeKtx(ktx, shape, ktx.VkFormat.R8G8B8A8_SRGB, levels);
  if (!(await optionalRead(join(target, ktx2)))?.equals(encoded)) await publish(join(target, ktx2), encoded);
  return { ...bc7, ...shape, ktx2 };
}
