/**
 * Deterministic 32-bit FNV-1a rolling state hasher for replay & lockstep verification.
 */
export class StateHasher {
  private hash = 0x811c9dc5;

  writeInt(value: number): void {
    const v = value | 0;
    this.writeByte(v & 0xff);
    this.writeByte((v >>> 8) & 0xff);
    this.writeByte((v >>> 16) & 0xff);
    this.writeByte((v >>> 24) & 0xff);
  }

  writeByte(b: number): void {
    this.hash ^= b & 0xff;
    this.hash = Math.imul(this.hash, 0x01000193) >>> 0;
  }

  writeString(str: string): void {
    this.writeInt(str.length);
    for (let i = 0; i < str.length; i++) {
      const code = str.charCodeAt(i);
      this.writeByte(code & 0xff);
      this.writeByte((code >>> 8) & 0xff);
    }
  }

  digest(): number {
    return this.hash >>> 0;
  }
}
