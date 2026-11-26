import type { SeededRng } from '@empire/math';

/** Q8 smoothstep-interpolated integer value noise. The random lattice is sampled once. */
export function noiseField(w: number, h: number, period: number, rng: SeededRng): Uint8Array {
  const cols = Math.ceil(w / period) + 1;
  const rows = Math.ceil(h / period) + 1;
  const lattice = Uint8Array.from({ length: cols * rows }, () => rng.nextInt(0, 255));
  const blend = new Uint16Array(period);
  for (let i = 0; i < period; i++) {
    const t = Math.trunc(i * 256 / period);
    blend[i] = (t * t * (768 - 2 * t)) >> 16;
  }
  const out = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    const row = Math.floor(y / period) * cols;
    const ty = blend[y % period]!;
    for (let x = 0; x < w; x++) {
      const cell = row + Math.floor(x / period);
      const tx = blend[x % period]!;
      const a = lattice[cell]! * (256 - tx) + lattice[cell + 1]! * tx;
      const b = lattice[cell + cols]! * (256 - tx) + lattice[cell + cols + 1]! * tx;
      out[y * w + x] = (a * (256 - ty) + b * ty) >> 16;
    }
  }
  return out;
}
