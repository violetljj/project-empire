/**
 * Deterministic Xoshiro128** PRNG seeded with SplitMix32.
 * Never calls Math.random(). Identical across all JS runtimes & platforms.
 */
function splitMix32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x9e3779b9) >>> 0;
    let t = a ^ (a >>> 16);
    t = Math.imul(t, 0x21f0aaad);
    t = t ^ (t >>> 15);
    t = Math.imul(t, 0x735a2d97);
    return (t ^ (t >>> 15)) >>> 0;
  };
}

function rotl32(x: number, k: number): number {
  return ((x << k) | (x >>> (32 - k))) >>> 0;
}

export class SeededRng {
  private s0: number;
  private s1: number;
  private s2: number;
  private s3: number;

  constructor(seed: number) {
    const sm = splitMix32(seed);
    this.s0 = sm();
    this.s1 = sm();
    this.s2 = sm();
    this.s3 = sm();
    if ((this.s0 | this.s1 | this.s2 | this.s3) === 0) {
      this.s0 = 0x6d2b79f5;
    }
  }

  nextUint32(): number {
    const result = Math.imul(rotl32(Math.imul(this.s1, 5) >>> 0, 7), 9) >>> 0;
    const t = (this.s1 << 9) >>> 0;

    this.s2 ^= this.s0;
    this.s3 ^= this.s1;
    this.s1 ^= this.s2;
    this.s0 ^= this.s3;
    this.s2 ^= t;
    this.s3 = rotl32(this.s3, 11);

    return result;
  }

  /** Inclusive integer range [min, max] */
  nextInt(min: number, max: number): number {
    if (max <= min) return min;
    const span = (max - min + 1) >>> 0;
    return min + (this.nextUint32() % span);
  }

  /** Deterministic integer percentage [0..99] */
  nextPercent(): number {
    return this.nextUint32() % 100;
  }

  /** Returns a deterministic sub-stream derived from a salt */
  fork(salt: number): SeededRng {
    return new SeededRng((this.nextUint32() ^ Math.imul(salt | 0, 0x9e3779b1)) >>> 0);
  }

  getState(): [number, number, number, number] {
    return [this.s0, this.s1, this.s2, this.s3];
  }

  setState(state: readonly [number, number, number, number]): void {
    this.s0 = state[0] >>> 0;
    this.s1 = state[1] >>> 0;
    this.s2 = state[2] >>> 0;
    this.s3 = state[3] >>> 0;
  }
}
