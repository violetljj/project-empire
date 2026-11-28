import * as THREE from 'three';

const CELL_TILES = 6;

function stream(size: number, components: number): THREE.InstancedBufferAttribute {
  return new THREE.InstancedBufferAttribute(new Float32Array(size * components), components)
    .setUsage(THREE.DynamicDrawUsage);
}

function upload(attribute: THREE.InstancedBufferAttribute, count: number): void {
  attribute.clearUpdateRanges();
  attribute.addUpdateRange(0, count * attribute.itemSize);
  attribute.needsUpdate = true;
}

/** Keep a single transparent grass batch, in authored blending order. Culling in
 * the vertex shader alone still submits both sides of every blade on the map. */
export class MeadowDrawList {
  readonly sourceMatrices: Float32Array;
  private readonly sourceTint: THREE.BufferAttribute;
  private readonly tint: THREE.InstancedBufferAttribute;
  private readonly height: THREE.InstancedBufferAttribute;
  private readonly shade: THREE.InstancedBufferAttribute;
  private readonly tiles: Int32Array;
  private readonly cells: Int32Array;
  private readonly bounds: THREE.Box3[] = [];
  private readonly inView: Uint8Array;
  private readonly order: Int32Array;
  private limit: number;
  private previousLimit = -1;
  private fogRevision = -1;
  private heightVersion = -1;
  private shadeVersion = -1;

  constructor(private readonly mesh: THREE.InstancedMesh, width: number,
    private readonly sourceHeight: THREE.InstancedBufferAttribute,
    private readonly sourceShade: THREE.InstancedBufferAttribute) {
    const count = mesh.count;
    this.limit = count;
    this.order = new Int32Array(count);
    this.tiles = new Int32Array(count);
    this.cells = new Int32Array(count);
    this.sourceMatrices = mesh.instanceMatrix.array as Float32Array;
    this.sourceTint = mesh.geometry.getAttribute('aTint') as THREE.BufferAttribute;
    const columns = Math.ceil(width / CELL_TILES);
    const lookup = new Map<number, number>();
    const matrix = new THREE.Matrix4(), point = new THREE.Vector3();
    let largestScale = 0;
    for (let i = 0; i < count; i++) {
      matrix.fromArray(this.sourceMatrices, i * 16);
      point.setFromMatrixPosition(matrix);
      largestScale = Math.max(largestScale, matrix.getMaxScaleOnAxis());
      const x = Math.floor(point.x), z = Math.floor(point.z);
      this.tiles[i] = z * width + x;
      const key = Math.floor(z / CELL_TILES) * columns + Math.floor(x / CELL_TILES);
      let cell = lookup.get(key);
      if (cell === undefined) {
        cell = this.bounds.length;
        lookup.set(key, cell);
        this.bounds.push(new THREE.Box3());
      }
      this.cells[i] = cell;
      this.bounds[cell]!.expandByPoint(point);
    }
    mesh.geometry.computeBoundingSphere();
    const blade = mesh.geometry.boundingSphere!;
    // Include all tilted/scaled blades and the shader's wind displacement at the boundary.
    const margin = (blade.center.length() + blade.radius) * largestScale + .25;
    for (const box of this.bounds) box.expandByScalar(margin);
    this.inView = new Uint8Array(this.bounds.length);
    mesh.instanceMatrix = stream(count, 16);
    mesh.geometry.setAttribute('aTint', this.tint = stream(count, 4));
    mesh.geometry.setAttribute('bladeHeight', this.height = stream(count, 1));
    mesh.geometry.setAttribute('woodland', this.shade = stream(count, 1));
    mesh.count = 0;
    mesh.visible = false;
  }

  setDensity(scale: number): void {
    this.limit = Math.round(this.order.length * THREE.MathUtils.clamp(scale, 0, 1));
  }

  update(frustum: THREE.Frustum, changedView: boolean, fog: Uint8Array | null, revision: number): void {
    let changed = this.limit !== this.previousLimit;
    if (!this.limit) {
      this.mesh.visible = false;
      this.mesh.count = this.previousLimit = 0;
      return;
    }
    if (changedView || this.previousLimit <= 0) {
      for (let cell = 0; cell < this.bounds.length; cell++) {
        const visible = Number(frustum.intersectsBox(this.bounds[cell]!));
        if (visible !== this.inView[cell]) changed = true;
        this.inView[cell] = visible;
      }
    }
    const heightsChanged = this.heightVersion !== this.sourceHeight.version;
    const shadeChanged = this.shadeVersion !== this.sourceShade.version;
    if (!changed && !heightsChanged && !shadeChanged && this.fogRevision === revision) return;
    let count = 0, moved = false;
    for (let i = 0; i < this.limit; i++) {
      if (!this.inView[this.cells[i]!] || fog?.[this.tiles[i]!] === 0 || this.sourceHeight.getX(i) <= .05) continue;
      if (count >= this.mesh.count || this.order[count] !== i) {
        this.order[count] = i;
        moved = true;
        for (let k = 0; k < 16; k++) this.mesh.instanceMatrix.array[count * 16 + k] = this.sourceMatrices[i * 16 + k]!;
        for (let k = 0; k < 4; k++) this.tint.array[count * 4 + k] = this.sourceTint.array[i * 4 + k]!;
        this.height.setX(count, this.sourceHeight.getX(i));
        this.shade.setX(count, this.sourceShade.getX(i));
      } else {
        if (heightsChanged) this.height.setX(count, this.sourceHeight.getX(i));
        if (shadeChanged) this.shade.setX(count, this.sourceShade.getX(i));
      }
      count++;
    }
    this.mesh.count = count;
    this.mesh.visible = count > 0;
    if (count) {
      if (moved) { upload(this.mesh.instanceMatrix, count); upload(this.tint, count); }
      if (moved || heightsChanged) upload(this.height, count);
      if (moved || shadeChanged) upload(this.shade, count);
    }
    this.previousLimit = this.limit;
    this.heightVersion = this.sourceHeight.version;
    this.shadeVersion = this.sourceShade.version;
    this.fogRevision = revision;
  }
}
