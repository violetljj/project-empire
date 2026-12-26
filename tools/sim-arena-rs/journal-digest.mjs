// Match checkpoint::input_digest on the file bytes, before gzip or UTF-8
// decoding. Keep both u32 words across chunks, without a BigInt per byte.
export class JournalDigest {
  #low = 0x84222325;
  #high = 0xcbf29ce4;

  update(bytes) {
    let low = this.#low, high = this.#high;
    for (const byte of bytes) {
      low = (low ^ byte) >>> 0;
      // FNV-1a multiplier = 2^40 + 435. The low product is below 2^41.
      const product = low * 435;
      high = (Math.imul(high, 435) + (low << 8) + Math.floor(product / 2 ** 32)) >>> 0;
      low = product >>> 0;
    }
    this.#low = low;
    this.#high = high;
    return this;
  }

  hex() {
    return this.#high.toString(16).padStart(8, '0') + this.#low.toString(16).padStart(8, '0');
  }
}

export const digest = bytes => new JournalDigest().update(bytes).hex();
