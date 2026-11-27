import * as THREE from 'three';

/** RGBA stores safe interior, explored, visible and inward feather distance. */
export function createTerrainFog(width: number, height: number) {
  const size = width * height;
  const previous = new Uint8Array(size);
  const oldWords = new DataView(previous.buffer);
  const rows = new Uint8Array(size);
  const data = new Uint8Array(size * 4);
  const texture = new THREE.DataTexture(data, width, height, THREE.RGBAFormat);
  texture.magFilter = texture.minFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  const fullyVisible = { value: false };
  let visibleTiles = 0;

  function updateFog(grid: Uint8Array): void {
    // Snapshots contain the whole byte grid. Compare four cells at a time, including unaligned views.
    const words = new DataView(grid.buffer, grid.byteOffset, grid.byteLength);
    const wordEnd = Math.min(grid.length, size) - 3;
    let left = width, right = -1, top = height, bottom = -1;
    for (let block = 0; block < size; block += 4) {
      if (block < wordEnd && words.getUint32(block) === oldWords.getUint32(block)) continue;
      for (let i = block; i < Math.min(size, block + 4); i++) {
        const state = grid[i] ?? 0, last = previous[i]!;
        if (state === last) continue;
        previous[i] = state;
        visibleTiles += Number(state === 2) - Number(last === 2);
        data[4*i + 1] = state > 0 ? 255 : 0;
        data[4*i + 2] = state === 2 ? 255 : 0;
        const x = i % width, z = (i - x) / width;
        left = Math.min(left, x); right = Math.max(right, x);
        top = Math.min(top, z); bottom = Math.max(bottom, z);
      }
    }
    if (right < 0) return;
    texture.needsUpdate = true;
    fullyVisible.value = visibleTiles === size;
    if (fullyVisible.value) {
      data.fill(255);
      rows.fill(7);
      return;
    }

    // A change only reaches the three-tile feather around this rectangle. Cache horizontal
    // runs so vertical neighbours just outside the rectangle retain their valid history.
    left = Math.max(0, left - 3); right = Math.min(width - 1, right + 3);
    for (let z = top; z <= bottom; z++) {
      const offset = z * width;
      for (let x = left; x <= right; x++) {
        const near = Math.min(previous[offset + x]!, previous[offset + Math.max(0, x-1)]!,
          previous[offset + Math.min(width-1, x+1)]!);
        const far = Math.min(near, previous[offset + Math.max(0, x-2)]!, previous[offset + Math.min(width-1, x+2)]!);
        // Bits are, respectively, known within one, known within two, visible within two.
        rows[offset + x] = Number(near > 0) | (Number(far > 0) << 1) | (Number(far === 2) << 2);
      }
    }
    for (let z = Math.max(0, top-3); z <= Math.min(height-1, bottom+3); z++) {
      const row = z * width;
      const up = Math.max(0,z-1)*width, down = Math.min(height-1,z+1)*width;
      const up2 = Math.max(0,z-2)*width, down2 = Math.min(height-1,z+2)*width;
      for (let x = left; x <= right; x++) {
        const i = row + x, state = previous[i]!;
        const near = rows[i]! & rows[up+x]! & rows[down+x]!;
        const far = near & rows[up2+x]! & rows[down2+x]!;
        data[4*i] = state === 2 ? (far & 4 ? 255 : 192) : state ? 128 : 0;
        // Exact Chebyshev distances 0, 1, 2 and 3+ to the nearest unknown tile.
        data[4*i + 3] = !state ? 0 : !(near & 1) ? 85 : far & 2 ? 255 : 170;
      }
    }
  }
  return { fogTexture: texture, fullyVisible, updateFog };
}
