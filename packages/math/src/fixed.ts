import { MILLI_TILE, type Vec2i } from '@empire/contracts';

/**
 * Deterministic fixed-point integer math in milli-tiles (1 tile = 1000).
 * Uses BigInt for large squared distances so 256x256 maps never overflow 32-bit int.
 */

export function clampInt(val: number, min: number, max: number): number {
  const v = val | 0;
  if (v < min) return min | 0;
  if (v > max) return max | 0;
  return v;
}

export function lerpInt(a: number, b: number, num: number, den: number): number {
  if (den === 0) return a | 0;
  return (a + Math.trunc(((b - a) * num) / den)) | 0;
}

/** Exact deterministic integer square root for non-negative BigInt */
export function isqrtBigInt(n: bigint): bigint {
  if (n <= 0n) return 0n;
  if (n < 4n) return 1n;
  let x = n;
  let y = (x + 1n) >> 1n;
  while (y < x) {
    x = y;
    y = (x + n / x) >> 1n;
  }
  return x;
}

/** Exact deterministic integer square root for safe non-negative integer */
export function isqrt(n: number): number {
  if (n <= 0) return 0;
  const integer = Math.trunc(n);
  if (Number.isSafeInteger(integer)) {
    const r = Math.floor(Math.sqrt(integer));
    // Accept the hardware estimate only when integer bounds prove the exact floor.
    // A square above MAX_SAFE_INTEGER also compares greater than any safe input.
    if (r * r <= integer && (r + 1) * (r + 1) > integer) return r;
  }
  return Number(isqrtBigInt(BigInt(integer)));
}

export function distSqBigInt(ax: number, ay: number, bx: number, by: number): bigint {
  const dx = BigInt((bx | 0) - (ax | 0));
  const dy = BigInt((by | 0) - (ay | 0));
  return dx * dx + dy * dy;
}

export function distMilli(ax: number, ay: number, bx: number, by: number): number {
  const dx = (bx | 0) - (ax | 0), dy = (by | 0) - (ay | 0);
  const square = dx * dx + dy * dy;
  if (Number.isSafeInteger(square)) return isqrt(square);
  return Number(isqrtBigInt(distSqBigInt(ax, ay, bx, by)));
}

/** Returns unit vector scaled by MILLI_TILE (1000) */
export function normalizeMilli(dx: number, dy: number): Vec2i {
  const len = distMilli(0, 0, dx, dy);
  if (len === 0) return { x: 0, y: 0 };
  return {
    x: Math.trunc((dx * MILLI_TILE) / len),
    y: Math.trunc((dy * MILLI_TILE) / len),
  };
}

/** Precomputed 360-degree integer sin/cos lookup table scaled by 1000 */
const COS_LUT = new Int32Array(360);
const SIN_LUT = new Int32Array(360);
for (let deg = 0; deg < 360; deg++) {
  const rad = (deg * Math.PI) / 180;
  COS_LUT[deg] = Math.round(Math.cos(rad) * MILLI_TILE);
  SIN_LUT[deg] = Math.round(Math.sin(rad) * MILLI_TILE);
}

export function cosDegMilli(deg: number): number {
  const idx = ((Math.trunc(deg) % 360) + 360) % 360;
  return COS_LUT[idx] ?? MILLI_TILE;
}

export function sinDegMilli(deg: number): number {
  const idx = ((Math.trunc(deg) % 360) + 360) % 360;
  return SIN_LUT[idx] ?? 0;
}

/**
 * Deterministic integer atan2 returning milli-degrees in [0, 360000).
 * Uses integer rational octant approximation (max error < 0.28 deg, 100% deterministic).
 */
export function atan2MilliDeg(dy: number, dx: number): number {
  const ix = dx | 0;
  const iy = dy | 0;
  if (ix === 0 && iy === 0) return 0;

  const ax = Math.abs(ix);
  const ay = Math.abs(iy);
  let degMilli: number;

  if (ax >= ay) {
    // r in [0, 1000], approx atan(r) in degrees * 1000: 45000*r/1000 + 15700*r*(1000-r)/1_000_000
    const r = Math.trunc((ay * 1000) / ax);
    degMilli = Math.trunc(45 * r + (15700 * r * (1000 - r)) / 1_000_000);
  } else {
    const r = Math.trunc((ax * 1000) / ay);
    const comp = Math.trunc(45 * r + (15700 * r * (1000 - r)) / 1_000_000);
    degMilli = 90_000 - comp;
  }

  let angle: number;
  if (ix >= 0 && iy >= 0) angle = degMilli;
  else if (ix < 0 && iy >= 0) angle = 180_000 - degMilli;
  else if (ix < 0 && iy < 0) angle = 180_000 + degMilli;
  else angle = 360_000 - degMilli;

  return ((angle % 360_000) + 360_000) % 360_000;
}

export function tileToMilliCenter(tile: number): number {
  return (tile | 0) * MILLI_TILE + MILLI_TILE / 2;
}

export function milliToTile(milli: number): number {
  return Math.floor((milli | 0) / MILLI_TILE);
}
