import * as THREE from 'three';

const KNOWN_RADIUS = 5;
const LIVE_RADIUS = 3;
const KNOWN_SQUARED = KNOWN_RADIUS * KNOWN_RADIUS;
const FEATHER = Uint8Array.from({ length: KNOWN_SQUARED + 1 },
  (_, squared) => Math.round(Math.sqrt(squared) / KNOWN_RADIUS * 255));

// Each dependency fits in the current block and its immediate neighbours.
const BLOCK = 8;
const KNOWN_DIRTY = 1;
const LIVE_DIRTY = 2;

/**
 * RGBA fog field: settled live interior, exact explored mask, animated live
 * visibility and animated exact Euclidean distance to the nearest unknown tile.
 */
export function createTerrainFog(width: number, height: number) {
  const size = width * height;
  const previous = new Uint8Array(size);
  const oldWords = new DataView(previous.buffer);
  const target = new Uint8Array(size * 4);
  const data = new Uint8Array(size * 4);
  const active = new Set<number>();
  const texture = new THREE.DataTexture(data, width, height, THREE.RGBAFormat);
  texture.magFilter = texture.minFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  const fullyVisible = { value: false };
  let visibleTiles = 0;
  let initialized = false;

  const cols = Math.ceil(width / BLOCK), rows = Math.ceil(height / BLOCK);
  const dirty = new Uint8Array(cols * rows);
  const horizontalDirty = new Uint8Array(dirty.length);
  const rowUnknownSquared = new Uint8Array(size);
  const rowFullyLive = new Uint8Array(size);

  function updateRows(x0: number, z0: number, mask: number): void {
    const xEnd = Math.min(width, x0 + BLOCK), zEnd = Math.min(height, z0 + BLOCK);
    for (let z = z0; z < zEnd; z++) {
      const row = z * width;
      for (let x = x0; x < xEnd; x++) {
        const i = row + x;
        if (mask & KNOWN_DIRTY) {
          let dx = 0;
          if (previous[i] !== 0) {
            for (dx = 1; dx < KNOWN_RADIUS; dx++) {
              if ((x >= dx && previous[i - dx] === 0) || (x + dx < width && previous[i + dx] === 0)) break;
            }
          }
          rowUnknownSquared[i] = dx * dx;
        }
        if (mask & LIVE_DIRTY) {
          let live = previous[i] === 2;
          const end = row + Math.min(width - 1, x + LIVE_RADIUS);
          for (let j = row + Math.max(0, x - LIVE_RADIUS); live && j <= end; j++) live = previous[j] === 2;
          rowFullyLive[i] = Number(live);
        }
      }
    }
  }

  function updateBlock(x0: number, z0: number, mask: number): void {
    const xEnd = Math.min(width, x0 + BLOCK), zEnd = Math.min(height, z0 + BLOCK);
    for (let z = z0; z < zEnd; z++) {
      const row = z * width;
      const dzStart = Math.max(1 - KNOWN_RADIUS, -z), dzEnd = Math.min(KNOWN_RADIUS - 1, height - 1 - z);
      const liveStart = Math.max(-LIVE_RADIUS, -z), liveEnd = Math.min(LIVE_RADIUS, height - 1 - z);
      for (let x = x0; x < xEnd; x++) {
        const i = row + x, p = 4 * i, state = previous[i]!;
        if (mask & KNOWN_DIRTY) {
          // Minimum of dx² + dz² over neighbouring rows. Beyond radius 5 the field saturates.
          let squared = rowUnknownSquared[i]!;
          for (let dz = dzStart; squared > 0 && dz <= dzEnd; dz++) {
            squared = Math.min(squared, rowUnknownSquared[i + dz * width]! + dz * dz);
          }
          target[p + 3] = FEATHER[squared]!;
        }
        let safe = state ? 128 : 0;
        if (state === 2) {
          let deep = target[p + 3] === 255;
          for (let dz = liveStart; deep && dz <= liveEnd; dz++) deep = rowFullyLive[i + dz * width] === 1;
          safe = deep ? 255 : 192;
        }

        target[p] = safe;
        if (!initialized) {
          data[p + 2] = target[p + 2]!;
          data[p + 3] = target[p + 3]!;
        }
        if (data[p + 2] !== target[p + 2] || data[p + 3] !== target[p + 3]) {
          data[p] = Math.min(safe, 192);
          active.add(i);
        } else {
          data[p] = safe;
        }
      }
    }
  }

  /** Logical grid changes drive culling; texture.version also advances during visual fades. */
  function updateFog(grid: Uint8Array): boolean {
    const words = new DataView(grid.buffer, grid.byteOffset, grid.byteLength);
    const wordEnd = Math.min(grid.length, size) - 3;
    // Most snapshots contain the same grid. Keep that scan out of the dirty-block loop.
    let block = 0;
    while (block < wordEnd && words.getUint32(block) === oldWords.getUint32(block)) block += 4;
    if (block === size) return false;
    let changed = false;
    for (; block < size; block += 4) {
      if (block < wordEnd && words.getUint32(block) === oldWords.getUint32(block)) continue;
      for (let i = block; i < Math.min(size, block + 4); i++) {
        const state = grid[i] ?? 0, last = previous[i]!;
        if (state === last) continue;
        changed = true;
        previous[i] = state;
        visibleTiles += Number(state === 2) - Number(last === 2);
        data[4 * i + 1] = state > 0 ? 255 : 0;
        target[4 * i + 2] = state === 2 ? 255 : 0;
        const x = i % width, z = (i - x) / width;
        const tile = Math.floor(z / BLOCK) * cols + Math.floor(x / BLOCK);
        const mask = ((state === 0) !== (last === 0) ? KNOWN_DIRTY : 0) |
          ((state === 2) !== (last === 2) ? LIVE_DIRTY : 0);
        dirty[tile] = dirty[tile]! | mask;
      }
    }
    if (!changed) return false;
    fullyVisible.value = visibleTiles === size;
    if (fullyVisible.value) {
      target.fill(255);
      data.fill(255);
      rowUnknownSquared.fill(KNOWN_SQUARED);
      rowFullyLive.fill(1);
      active.clear();
    } else {
      // Finish every horizontal dependency before reading it from neighbouring rows.
      for (let bz = 0; bz < rows; bz++) {
        for (let bx = 0; bx < cols; bx++) {
          const b = bz * cols + bx;
          const mask = dirty[b]! | (bx > 0 ? dirty[b - 1]! : 0) | (bx + 1 < cols ? dirty[b + 1]! : 0);
          horizontalDirty[b] = mask;
          if (mask) updateRows(bx * BLOCK, bz * BLOCK, mask);
        }
      }
      for (let bz = 0; bz < rows; bz++) {
        for (let bx = 0; bx < cols; bx++) {
          const b = bz * cols + bx;
          const mask = horizontalDirty[b]! | (bz > 0 ? horizontalDirty[b - cols]! : 0) |
            (bz + 1 < rows ? horizontalDirty[b + cols]! : 0);
          if (mask) updateBlock(bx * BLOCK, bz * BLOCK, mask);
        }
      }
    }
    dirty.fill(0);
    initialized = true;
    texture.needsUpdate = true;
    return true;
  }

  function stepFog(dtSec: number): void {
    if (!active.size || dtSec <= 0) return;
    const step = Math.max(3, Math.min(255, Math.round(dtSec * 1280)));
    for (const i of active) {
      const p = 4 * i;
      const tb = target[p + 2]!, ta = target[p + 3]!;
      const db = tb - data[p + 2]!, da = ta - data[p + 3]!;
      data[p + 2] = Math.abs(db) <= step ? tb : data[p + 2]! + Math.sign(db) * step;
      data[p + 3] = Math.abs(da) <= step ? ta : data[p + 3]! + Math.sign(da) * step;
      if (data[p + 2] === tb && data[p + 3] === ta) {
        data[p] = target[p]!;
        active.delete(i);
      }
    }
    texture.needsUpdate = true;
  }

  return { fogTexture: texture, fullyVisible, updateFog, stepFog };
}
