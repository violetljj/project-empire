const PRIME = 0x01000193;
const PRIME_2 = Math.imul(PRIME, PRIME);
const PRIME_4 = Math.imul(PRIME_2, PRIME_2);

// A missing entity ID is encoded as four 0xff bytes. Two input hashes with
// the same low byte remain congruent mod 256 through every XOR, so their
// difference after four rounds is exactly their original difference * PRIME^4.
const missingIdHashes = Int32Array.from({ length: 256 }, (_, low) => {
  let h = low;
  for (let i = 0; i < 4; i++) h = Math.imul(h ^ 255, PRIME);
  return h;
});

/**
 * Deterministic 32-bit FNV-1a rolling state hasher for replay & lockstep verification.
 */
export class StateHasher {
  private hash = 0x811c9dc5;

  writeInt(value: number): void {
    const v = value | 0;
    const h = this.hash;
    if ((v >>> 8) === 0) {
      // Counters, flags and empty string lengths end in three zero bytes.
      this.hash = Math.imul(h ^ v, PRIME_4);
    } else if (v === -1) {
      this.hash = (Math.imul(h & ~255, PRIME_4) + missingIdHashes[h & 255]!) | 0;
    } else {
      let next = Math.imul(h ^ (v & 255), PRIME);
      next = Math.imul(next ^ ((v >>> 8) & 255), PRIME);
      next = Math.imul(next ^ ((v >>> 16) & 255), PRIME);
      this.hash = Math.imul(next ^ (v >>> 24), PRIME);
    }
  }

  writeByte(b: number): void {
    this.hash = Math.imul(this.hash ^ (b & 255), PRIME);
  }

  writeString(str: string): void {
    this.writeInt(str.length);
    for (let i = 0; i < str.length; i++) {
      const code = str.charCodeAt(i);
      if (code <= 255) this.hash = Math.imul(this.hash ^ code, PRIME_2);
      else {
        this.writeByte(code);
        this.writeByte(code >>> 8);
      }
    }
  }

  digest(): number {
    return this.hash >>> 0;
  }
}
