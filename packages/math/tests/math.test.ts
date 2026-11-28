import { describe, expect, it } from 'vitest';
import {
  SeededRng,
  SpatialHashGrid,
  StateHasher,
  atan2MilliDeg,
  distMilli,
  isqrt,
  normalizeMilli,
} from '../src/index.js';

describe('@empire/math determinism', () => {
  it('SeededRng produces identical streams for identical seeds', () => {
    const a = new SeededRng(42);
    const b = new SeededRng(42);
    for (let i = 0; i < 100; i++) {
      expect(a.nextUint32()).toBe(b.nextUint32());
    }
  });

  it('fixed-point integer math computes exact distances and angles', () => {
    expect(isqrt(0)).toBe(0);
    expect(isqrt(1_000_000)).toBe(1000);
    expect(distMilli(0, 0, 3000, 4000)).toBe(5000);
    const n = normalizeMilli(3000, 4000);
    expect(n).toEqual({ x: 600, y: 800 });

    expect(atan2MilliDeg(0, 1000)).toBe(0);
    expect(atan2MilliDeg(1000, 0)).toBe(90_000);
    expect(atan2MilliDeg(0, -1000)).toBe(180_000);
    expect(atan2MilliDeg(-1000, 0)).toBe(270_000);
  });

  it('keeps replay hashes identical to byte-by-byte little-endian FNV-1a', () => {
    const hash = new StateHasher();
    let reference = 0x811c9dc5;
    const byte = (b: number) => { reference = Math.imul(reference ^ (b & 255), 0x01000193); };
    const int = (v: number) => { for (let shift = 0; shift < 32; shift += 8) byte(v >>> shift); };
    for (let prefix = 0; prefix < 256; prefix++) {
      hash.writeByte(prefix);
      byte(prefix);
      for (const value of [-1, 0, prefix, 256, 65535, -99, 0x80000000, 0xffffffff, 12.75]) {
        int(value);
        hash.writeInt(value);
        expect(hash.digest()).toBe(reference >>> 0);
      }
    }
    for (const s of ['', 'empire', 'é', '帝国🏰']) {
      hash.writeString(s);
      int(s.length);
      for (let i = 0; i < s.length; i++) {
        byte(s.charCodeAt(i));
        byte(s.charCodeAt(i) >>> 8);
      }
      expect(hash.digest()).toBe(reference >>> 0);
    }
  });

  it('proves the integer distance near square-root rounding and world-coordinate limits', () => {
    const r = 94_906_265;
    expect(isqrt(r * r - 1)).toBe(r - 1);
    expect(isqrt(r * r)).toBe(r);
    expect(isqrt(r * r + 1)).toBe(r);
    expect(isqrt(Number.MAX_SAFE_INTEGER)).toBe(r);
    expect(distMilli(-2_147_483_648, 0, 2_147_483_647, 0)).toBe(4_294_967_295);
    expect(distMilli(-2_147_483_648, -2_147_483_648, 2_147_483_647, 2_147_483_647)).toBe(6_074_000_998);
  });

  it('SpatialHashGrid returns sorted deterministic entity IDs', () => {
    const grid = new SpatialHashGrid(4000);
    grid.insertOrUpdate(10, 5000, 5000);
    grid.insertOrUpdate(2, 5500, 5200);
    grid.insertOrUpdate(7, 4800, 4900);
    grid.insertOrUpdate(99, 50000, 50000);
    expect(grid.queryRadius(5000, 5000, 2000)).toEqual([2, 7, 10]);
  });
});
