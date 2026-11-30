import * as THREE from 'three';
import { MEADOW_LOD_EDGE_ERROR } from './meadow-grass.js';
import { sceneryPixelsPerTile } from './scenery-instances.js';

const CELL_TILES = 6;

type Tile = { index: number; tufts: number[]; known: boolean };
type Cell = { bounds: THREE.Box3; tiles: Tile[]; visible: boolean };

function stream(size: number, components: number): THREE.InstancedBufferAttribute {
  const attr = new THREE.InstancedBufferAttribute(new Float32Array(size * components), components);
  // The initial buffer creation uploads all bytes, then Three handles subsequent ranges.
  return attr.setUsage(THREE.DynamicDrawUsage).onUpload(() => attr.clearUpdateRanges());
}

/** Coalesce changed destination slots, in components as required by WebGLAttributes. */
class DirtySlots {
  private readonly flags: Uint8Array;
  private readonly slots: number[] = [];

  constructor(count: number) { this.flags = new Uint8Array(count); }

  add(slot: number): void {
    if (!this.flags[slot]) {
      this.flags[slot] = 1;
      this.slots.push(slot);
    }
  }

  flush(count: number, attributes: THREE.InstancedBufferAttribute[]): void {
    if (!this.slots.length) return;
    this.slots.sort((a, b) => a - b);
    let start = -1, end = -1;
    for (const slot of this.slots) {
      this.flags[slot] = 0;
      if (slot >= count) continue;
      if (slot === end) { end++; continue; }
      if (start >= 0) this.range(attributes, start, end);
      start = slot;
      end = slot + 1;
    }
    if (start >= 0) {
      this.range(attributes, start, end);
      for (const attr of attributes) attr.needsUpdate = true;
    }
    this.slots.length = 0;
  }

  private range(attributes: THREE.InstancedBufferAttribute[], start: number, end: number): void {
    for (const attr of attributes) attr.addUpdateRange(start * attr.itemSize, (end - start) * attr.itemSize);
  }
}

/** A single grass draw. Track tile membership in six-tile cells; an evicted tuft
 * swaps with the last visible slot so panning never shifts the rest of the meadow. */
export class MeadowDrawList {
  readonly sourceMatrices: Float32Array;
  private readonly sourceTint: THREE.BufferAttribute;
  private readonly tint: THREE.InstancedBufferAttribute;
  private readonly height: THREE.InstancedBufferAttribute;
  private readonly shade: THREE.InstancedBufferAttribute;
  private readonly cells: Cell[] = [];
  private readonly visibleCells: Cell[] = [];
  private readonly previousFrustum = new THREE.Frustum();
  private readonly order: Int32Array;
  private readonly slotOf: Int32Array;
  private readonly moves: DirtySlots;
  private readonly heightEdits: DirtySlots;
  private readonly shadeEdits: DirtySlots;
  private readonly streams: THREE.InstancedBufferAttribute[];
  private readonly heightStream: THREE.InstancedBufferAttribute[];
  private readonly shadeStream: THREE.InstancedBufferAttribute[];
  private readonly detailedGeometry: THREE.BufferGeometry;
  private readonly lodEdgeError: number;
  private limit: number;
  private previousLimit = -1;
  private fogRevision = -1;
  private heightVersion = -1;
  private shadeVersion = -1;

  constructor(private readonly mesh: THREE.InstancedMesh, width: number,
    private readonly sourceHeight: THREE.InstancedBufferAttribute,
    private readonly sourceShade: THREE.InstancedBufferAttribute,
    private readonly compactGeometry?: THREE.BufferGeometry) {
    const count = mesh.count;
    this.limit = count;
    this.order = new Int32Array(count).fill(-1);
    this.slotOf = new Int32Array(count).fill(-1);
    this.moves = new DirtySlots(count);
    this.heightEdits = new DirtySlots(count);
    this.shadeEdits = new DirtySlots(count);
    this.sourceMatrices = mesh.instanceMatrix.array as Float32Array;
    this.detailedGeometry = mesh.geometry;
    this.sourceTint = mesh.geometry.getAttribute('aTint') as THREE.BufferAttribute;
    const columns = Math.ceil(width / CELL_TILES);
    const lookup = new Map<number, { cell: Cell; tiles: Map<number, Tile> }>();
    const matrix = new THREE.Matrix4(), point = new THREE.Vector3();
    let largestScale = 0;
    for (let i = 0; i < count; i++) {
      matrix.fromArray(this.sourceMatrices, i * 16);
      point.setFromMatrixPosition(matrix);
      largestScale = Math.max(largestScale, matrix.getMaxScaleOnAxis());
      const x = Math.floor(point.x), z = Math.floor(point.z);
      const index = z * width + x;
      const key = Math.floor(z / CELL_TILES) * columns + Math.floor(x / CELL_TILES);
      let bucket = lookup.get(key);
      if (!bucket) {
        const cell = { bounds: new THREE.Box3(), tiles: [], visible: false };
        bucket = { cell, tiles: new Map() };
        lookup.set(key, bucket);
        this.cells.push(cell);
      }
      bucket.cell.bounds.expandByPoint(point);
      let tile = bucket.tiles.get(index);
      if (!tile) {
        tile = { index, tufts: [], known: false };
        bucket.tiles.set(index, tile);
        bucket.cell.tiles.push(tile);
      }
      tile.tufts.push(i);
    }
    mesh.geometry.computeBoundingSphere();
    const blade = mesh.geometry.boundingSphere!;
    const margin = (blade.center.length() + blade.radius) * largestScale + .25;
    this.lodEdgeError = MEADOW_LOD_EDGE_ERROR * largestScale;
    for (const cell of this.cells) cell.bounds.expandByScalar(margin);
    mesh.instanceMatrix = stream(count, 16);
    mesh.geometry.setAttribute('aTint', this.tint = stream(count, 4));
    mesh.geometry.setAttribute('bladeHeight', this.height = stream(count, 1));
    mesh.geometry.setAttribute('woodland', this.shade = stream(count, 1));
    compactGeometry?.setAttribute('aTint', this.tint);
    compactGeometry?.setAttribute('bladeHeight', this.height);
    compactGeometry?.setAttribute('woodland', this.shade);
    this.streams = [mesh.instanceMatrix, this.tint, this.height, this.shade];
    this.heightStream = [this.height];
    this.shadeStream = [this.shade];
    mesh.count = 0;
    mesh.visible = false;
  }

  setDensity(scale: number): void {
    this.limit = Math.round(this.order.length * THREE.MathUtils.clamp(scale, 0, 1));
  }

  update(frustum: THREE.Frustum, changedView: boolean, fog: Uint8Array | null, revision: number): void {
    const densityChanged = this.limit !== this.previousLimit;
    const heightsChanged = this.heightVersion !== this.sourceHeight.version;
    const shadeChanged = this.shadeVersion !== this.sourceShade.version;
    const fogChanged = this.fogRevision !== revision;
    if (!this.limit) {
      this.mesh.count = this.previousLimit = 0;
      this.mesh.visible = false;
      return;
    }
    if (this.compactGeometry && (changedView || this.previousLimit <= 0)) {
      const error = this.lodEdgeError * sceneryPixelsPerTile(frustum);
      const compact = this.mesh.geometry === this.compactGeometry;
      // Opacity-weighted edge displacement, with a small hysteresis band around the cutoff.
      this.mesh.geometry = error <= (compact ? .44 : .40) ? this.compactGeometry : this.detailedGeometry;
    }
    if (!changedView && !densityChanged && !fogChanged && !heightsChanged && !shadeChanged) return;
    // RenderBudget also signals view changes for new fog or quality. A stationary
    // camera keeps its visible cells, even if line of sight changes every tick.
    const cull = this.previousLimit <= 0 || (changedView && this.frustumMoved(frustum));
    if (cull) {
      this.previousFrustum.copy(frustum);
      this.visibleCells.length = 0;
    }
    if (densityChanged) this.slotOf.fill(-1);
    for (const cell of cull ? this.cells : this.visibleCells) {
      const visible = cull ? frustum.intersectsBox(cell.bounds) : true;
      if (cull && visible) this.visibleCells.push(cell);
      const crossed = visible !== cell.visible;
      cell.visible = visible;
      if (!visible && !crossed) continue;
      if (!crossed && !densityChanged && !fogChanged && !heightsChanged && !shadeChanged) continue;
      for (const tile of cell.tiles) {
        const known = visible && fog?.[tile.index] !== 0;
        const visibilityChanged = known !== tile.known;
        tile.known = known;
        if (!known && (densityChanged || !visibilityChanged)) continue;
        if (!densityChanged && !visibilityChanged && !heightsChanged && !shadeChanged) continue;
        for (const id of tile.tufts) {
          if (id >= this.limit) continue;
          const stand = this.sourceHeight.getX(id);
          const allowed = known && stand > .05;
          if (densityChanged) {
            if (allowed) this.slotOf[id] = 0;
            continue;
          }
          const slot = this.slotOf[id]!;
          if (!allowed) {
            if (slot >= 0) this.remove(id, slot);
          } else if (slot < 0) {
            const destination = this.mesh.count++;
            this.place(id, destination);
            this.moves.add(destination);
          } else {
            if (heightsChanged && this.height.getX(slot) !== stand) {
              this.height.setX(slot, stand);
              this.heightEdits.add(slot);
            }
            if (shadeChanged && this.shade.getX(slot) !== this.sourceShade.getX(id)) {
              this.shade.setX(slot, this.sourceShade.getX(id));
              this.shadeEdits.add(slot);
            }
          }
        }
      }
    }
    if (densityChanged) {
      // Walk the authored prefix once: slotOf also holds the visibility marks above.
      let count = 0;
      for (let id = 0; id < this.limit; id++) if (this.slotOf[id] === 0) this.place(id, count++);
      this.mesh.count = count;
      if (count) for (const attr of this.streams) {
        attr.addUpdateRange(0, count * attr.itemSize);
        attr.needsUpdate = true;
      }
    }
    const count = this.mesh.count;
    this.moves.flush(count, this.streams);
    this.heightEdits.flush(count, this.heightStream);
    this.shadeEdits.flush(count, this.shadeStream);
    this.mesh.visible = count > 0;
    this.previousLimit = this.limit;
    this.heightVersion = this.sourceHeight.version;
    this.shadeVersion = this.sourceShade.version;
    this.fogRevision = revision;
  }

  dispose(): void {
    this.mesh.geometry = this.detailedGeometry;
    this.compactGeometry?.dispose();
  }

  private frustumMoved(frustum: THREE.Frustum): boolean {
    for (let i = 0; i < 6; i++) {
      if (!this.previousFrustum.planes[i]!.equals(frustum.planes[i]!)) return true;
    }
    return false;
  }

  private remove(id: number, slot: number): void {
    this.slotOf[id] = -1;
    const last = --this.mesh.count;
    if (slot !== last) {
      this.place(this.order[last]!, slot);
      this.moves.add(slot);
    }
  }

  private place(id: number, slot: number): void {
    this.order[slot] = id;
    this.slotOf[id] = slot;
    const source = id * 16, destination = slot * 16;
    for (let k = 0; k < 16; k++) this.mesh.instanceMatrix.array[destination + k] = this.sourceMatrices[source + k]!;
    for (let k = 0; k < 4; k++) this.tint.array[slot * 4 + k] = this.sourceTint.array[id * 4 + k]!;
    this.height.setX(slot, this.sourceHeight.getX(id));
    this.shade.setX(slot, this.sourceShade.getX(id));
  }
}
