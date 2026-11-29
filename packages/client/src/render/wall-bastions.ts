import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { EntityGroup } from './render-budget.js';

type Kind = 'stone' | 'wood';
type Assets = Pick<AssetManager, 'getTexture'>;
type Swatch = readonly [number, number, number];
type Point = readonly [number, number];
type Ring = readonly [number, number];

// Interior UVs of the authored wall atlases (albedo, normal and ORM share the same layout).
const ASHLAR: Swatch = [.025, .025, .43];
const BARK: Swatch = [.012, .762, .218];
const CUT_WOOD: Swatch = [.762, .762, .218];
const ROPE: Swatch = [.262, .512, .218];

/** Loft flat-hewn faces straight into one indexed geometry with a single material. */
function bastionGeometry(kind: Kind): THREE.BufferGeometry {
  const positions: number[] = [], uvs: number[] = [], colors: number[] = [], indices: number[] = [];
  const morphs: number[][] = [];
  const ink = new THREE.Color();
  function loft(x: number, z: number, outline: Point[], levels: Ring[], colour: number, swatch: Swatch, capped = true) {
    ink.setHex(colour);
    function vertex(i: number, level: number, u: number, v: number) {
      const [dx, dz] = outline[i]!, [y, scale] = levels[level]!;
      positions.push(x + dx * scale, y, z + dz * scale);
      colors.push(ink.r, ink.g, ink.b);
      uvs.push(swatch[0] + u * swatch[2], swatch[1] + (1 - v) * swatch[2]);
    }
    for (let level = 1; level < levels.length; level++) {
      const y0 = levels[0]![0], height = levels[levels.length - 1]![0] - y0;
      const v0 = (levels[level - 1]![0] - y0) / height, v1 = (levels[level]![0] - y0) / height;
      for (let i = 0; i < outline.length; i++) {
        const j = (i + 1) % outline.length, b = positions.length / 3;
        const u = (i % 3) * .16;
        vertex(i, level - 1, u, v0); vertex(i, level, u, v1);
        vertex(j, level, u + .62, v1); vertex(j, level - 1, u + .62, v0);
        indices.push(b, b + 1, b + 2, b, b + 2, b + 3);
      }
    }
    if (!capped) return;
    const cap = positions.length / 3;
    const span = Math.max(...outline.flatMap(([dx, dz]) => [Math.abs(dx), Math.abs(dz)])) * 2;
    for (let i = 0; i < outline.length; i++)
      vertex(i, levels.length - 1, .5 + outline[i]![0] / span, .5 + outline[i]![1] / span);
    for (let i = 1; i < outline.length - 1; i++) indices.push(cap, cap + i + 1, cap + i);
  }
  function rectangle(width: number, depth: number): Point[] {
    const w = width / 2, d = depth / 2;
    return [[w, -d], [w, d], [-w, d], [-w, -d]];
  }

  if (kind === 'stone') {
    loft(0, 0, rectangle(.76, .76), [[0, 1.025], [.08, 1.025], [.105, 1], [.63, 1],
      [.65, 1.015], [.68, 1.015]], 0x9b9588, ASHLAR);
    // One morph per compass side. Opening it extends the walk to the tile
    // boundary and folds the parapet into the masonry, including in the shadow pass.
    for (let side = 0; side < 4; side++) {
      const alongX = side < 2, sign = side % 2 ? 1 : -1;
      const prism = (out: number, lateral: number, width: number, length: number,
        levels: Ring[], color: number) => loft(alongX ? sign * out : lateral, alongX ? lateral : sign * out,
        rectangle(alongX ? width : length, alongX ? length : width), levels, color, ASHLAR);
      const deltas: number[] = [], begin = positions.length;
      prism(.374, 0, .012, .76, [[0, 1], [.679, 1]], 0x979183);
      const rails = positions.length;
      prism(.343, 0, .084, .65, [[.68, 1], [.782, 1]], 0x958e80);
      for (const t of [-.221, .221]) prism(.343, t, .092, .154,
        [[.781, 1], [.934, 1], [.95, .88]], 0xa0998b);
      for (let p = begin; p < positions.length; p += 3) {
        const axis = alongX ? p : p + 2;
        if (p < rails) {
          if (sign * positions[axis]! > .375) deltas[axis] = sign * .12;
        } else {
          deltas[p] = -positions[p]!; deltas[p + 1] = .62 - positions[p + 1]!; deltas[p + 2] = -positions[p + 2]!;
        }
      }
      morphs.push(deltas);
    }
  } else {
    const bark = [0x80634e, 0x715848, 0x8b7057, 0x765b47];
    for (let log = 0; log < 7; log++) {
      const angle = log * Math.PI / 3, x = log < 6 ? Math.cos(angle) * .124 : 0;
      const z = log < 6 ? Math.sin(angle) * .124 : 0, radius = log < 6 ? .080 : .084;
      const top = log < 6 ? .88 + .044 * Math.sin(log * 2.3) : 1;
      const outline: Point[] = [];
      for (let k = 0; k < 6; k++) {
        const a = k * Math.PI / 3 + angle * .24;
        outline.push([Math.cos(a) * radius, Math.sin(a) * radius]);
      }
      loft(x, z, outline, [[0, 1.03], [top - .13, .92]], bark[log % 4]!, BARK, false);
      loft(x, z, outline, [[top - .13, .92], [top, .025]], 0xc3a077, CUT_WOOD);
    }
    const hoop: Point[] = [];
    for (let i = 0; i < 10; i++) {
      const a = i * Math.PI / 5;
      hoop.push([.196 * Math.cos(a), .196 * Math.sin(a)]);
    }
    for (const base of [.27, .64])
      loft(0, 0, hoop, [[base, 1], [base + .018, 1.035], [base + .035, 1]], 0xb09873, ROPE, false);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  if (morphs.length) {
    geometry.morphTargetsRelative = true;
    geometry.morphAttributes.position = morphs.map(deltas => new THREE.Float32BufferAttribute(
      positions.map((_, index) => deltas[index] ?? 0), 3));
    // Three's automatic relative-target bound sums all extrema, including
    // retracted parapets. The physical envelope is fixed for all 16 masks.
    geometry.boundingBox = new THREE.Box3(new THREE.Vector3(-.5, 0, -.5), new THREE.Vector3(.5, .95, .5));
    geometry.boundingSphere = geometry.boundingBox.getBoundingSphere(new THREE.Sphere());
  }
  return geometry;
}

/** If the model is still streaming, use terrain grain or a small tile of hewn grain. */
function fallbackGrain(kind: Kind): THREE.DataTexture {
  const size = 96, data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = x / size * 2 * Math.PI, v = y / size * 2 * Math.PI;
    const pores = Math.cos(19 * u + 7 * v) * Math.sin(11 * u - 17 * v);
    const grain = kind === 'wood' ? Math.sin(12 * u + .65 * Math.sin(2 * v) + .24 * Math.sin(v + 3 * u)) : Math.cos(4 * u - 3 * v);
    const value = Math.round(216 + 15 * grain + 14 * pores), offset = (y * size + x) * 4;
    data[offset] = data[offset + 1] = data[offset + 2] = value;
    data[offset + 3] = 255;
  }
  const map = new THREE.DataTexture(data, size, size);
  map.colorSpace = THREE.SRGBColorSpace;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.needsUpdate = true;
  return map;
}

class BastionBatch {
  private mesh: THREE.InstancedMesh;
  private readonly geometry: THREE.BufferGeometry;
  private readonly material = new THREE.MeshStandardMaterial({vertexColors: true, roughness: .96});
  private ownedTexture?: THREE.Texture;
  private atlasReady = false;
  private readonly members: WallBastionNode[] = [];
  private readonly transform = new THREE.Matrix4();
  private readonly shape: THREE.Mesh;

  constructor(private readonly scene: THREE.Object3D, private readonly kind: Kind, model: THREE.Group, assets: Assets) {
    this.geometry = bastionGeometry(kind);
    this.shape = new THREE.Mesh(this.geometry, this.material);
    this.useAtlas(model);
    if (!this.atlasReady) {
      const map = (kind === 'stone' && assets.getTexture('cliff_rock')) || (this.ownedTexture = fallbackGrain(kind));
      this.material.map = this.material.bumpMap = map;
      this.material.bumpScale = .014;
    }
    this.mesh = this.allocate(16);
  }

  useAtlas(model: THREE.Group): void {
    if (this.atlasReady) return;
    model.traverse(child => {
      if (this.atlasReady || !(child instanceof THREE.Mesh)) return;
      const inks = Array.isArray(child.material) ? child.material : [child.material];
      for (const ink of inks) {
        if (!(ink instanceof THREE.MeshStandardMaterial) || ink.name === 'MAT_TEAM_COLOR') continue;
        if (!ink.map) {
          if (ink.customProgramCacheKey().includes('/empire-scenery-fog')) {
            this.material.onBeforeCompile = ink.onBeforeCompile;
            this.material.customProgramCacheKey = ink.customProgramCacheKey.bind(ink);
            this.material.needsUpdate = true;
          }
          continue;
        }
        this.material.map = ink.map;
        this.material.normalMap = ink.normalMap;
        this.material.normalScale.copy(ink.normalScale);
        this.material.roughnessMap = ink.roughnessMap;
        this.material.color.copy(ink.color);
        this.material.onBeforeCompile = ink.onBeforeCompile;
        this.material.customProgramCacheKey = ink.customProgramCacheKey.bind(ink);
        this.material.bumpMap = null;
        this.material.needsUpdate = true;
        this.ownedTexture?.dispose();
        this.ownedTexture = undefined;
        this.atlasReady = true;
        break;
      }
    });
  }

  private allocate(capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(this.geometry, this.material, capacity);
    if (this.shape.morphTargetInfluences) mesh.setMorphAt(0, this.shape);
    mesh.name = 'WallBastions:' + this.kind;
    mesh.count = 0;
    mesh.visible = false;
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage).onUpload(() => mesh.instanceMatrix.clearUpdateRanges());
    this.scene.add(mesh);
    return mesh;
  }

  write(node: WallBastionNode): void {
    if (node.slot < 0) {
      if (this.members.length === this.mesh.instanceMatrix.count) {
        const old = this.mesh;
        this.mesh = this.allocate(this.members.length * 2);
        this.mesh.instanceMatrix.array.set(old.instanceMatrix.array);
        for (const member of this.members) this.setShape(member);
        old.removeFromParent().dispose();
      }
      node.slot = this.members.push(node) - 1;
      this.mesh.count = this.members.length;
      this.mesh.visible = true;
    }
    const level = THREE.MathUtils.smoothstep(node.progress, 0, 1);
    this.transform.makeScale(1, (this.kind === 'stone' ? 1 : node.height) * Math.max(.0001, level), 1);
    this.transform.setPosition(node.root.position);
    this.storeMatrix(node.slot);
    this.setShape(node);
  }

  private setShape(node: WallBastionNode): void {
    const weights = this.shape.morphTargetInfluences;
    if (!weights) return;
    for (let i = 0; i < 4; i++) weights[i] = (node.mask >> i) & 1;
    this.mesh.setMorphAt(node.slot, this.shape);
    this.mesh.morphTexture!.needsUpdate = true;
  }

  private storeMatrix(slot: number): void {
    this.mesh.setMatrixAt(slot, this.transform);
    this.mesh.instanceMatrix.addUpdateRange(slot * 16, 16);
    this.mesh.instanceMatrix.needsUpdate = true;
  }

  remove(node: WallBastionNode): void {
    if (node.slot < 0) return;
    const last = this.members.pop()!;
    if (last !== node) {
      this.members[node.slot] = last;
      this.mesh.getMatrixAt(last.slot, this.transform);
      this.storeMatrix(node.slot);
      last.slot = node.slot;
      this.setShape(last);
    }
    node.slot = -1;
    this.mesh.count = this.members.length;
    this.mesh.visible = this.mesh.count > 0;
  }

  dispose(): void {
    this.mesh.removeFromParent().dispose();
    this.geometry.dispose();
    this.material.dispose();
    this.ownedTexture?.dispose();
  }
}

// The stride leaves room beyond either end of a map row for neighbour probes.
const STRIDE = 65536;
const neighbours = [-1, 1, -STRIDE, STRIDE];
const CHUNK = 4;
class BastionField {
  readonly tiles = new Map<number, WallBastionNode>();
  readonly batches = new Map<Kind, BastionBatch>();
  private readonly chunks = new Map<number, Set<WallBastionNode>>();
  private x0 = -Infinity; private x1 = Infinity;
  private z0 = -Infinity; private z1 = Infinity;
  private base = Infinity; private crown = -Infinity;
  private heightChanged = true;
  constructor(readonly scene: THREE.Object3D) {}

  index(node: WallBastionNode, add: boolean): void {
    const p = node.root.position, x = Math.floor(p.x / CHUNK), z = Math.floor(p.z / CHUNK);
    const key = add ? x + STRIDE * z : node.chunkKey;
    let chunk = this.chunks.get(key);
    if (!add) {
      chunk?.delete(node);
      if (!chunk?.size) this.chunks.delete(key);
      return;
    }
    if (!chunk) this.chunks.set(key, chunk = new Set());
    chunk.add(node);
    node.chunkKey = key;
    node.inView = x >= this.x0 && x <= this.x1 && z >= this.z0 && z <= this.z1;
    if (p.y < this.base || p.y + node.height > this.crown) {
      this.base = Math.min(this.base, p.y);
      this.crown = Math.max(this.crown, p.y + node.height);
      this.heightChanged = true;
    }
  }

  updateView(frustum: THREE.Frustum, moved: boolean): void {
    if (!moved && !this.heightChanged) return;
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    // Intersections of adjacent frustum side planes with the two horizontal wall limits.
    // This conservative rectangle covers the pitched camera, including the tops of hill forts.
    for (let i = 0; i < 2; i++) for (let j = 2; j < 4; j++) {
      const a = frustum.planes[i]!, b = frustum.planes[j]!, n = a.normal, m = b.normal;
      const det = n.x * m.z - n.z * m.x;
      if (Math.abs(det) < .000001) return;
      for (let k = 0; k < 2; k++) {
        const y = k ? this.crown : this.base, q = -a.constant - n.y * y, r = -b.constant - m.y * y;
        const x = (q * m.z - n.z * r) / det, z = (n.x * r - q * m.x) / det;
        minX = Math.min(minX, x); maxX = Math.max(maxX, x);
        minZ = Math.min(minZ, z); maxZ = Math.max(maxZ, z);
      }
    }
    this.heightChanged = false;
    const x0 = Math.floor((minX - .4) / CHUNK), x1 = Math.floor((maxX + .4) / CHUNK);
    const z0 = Math.floor((minZ - .4) / CHUNK), z1 = Math.floor((maxZ + .4) / CHUNK);
    if (x0 === this.x0 && x1 === this.x1 && z0 === this.z0 && z1 === this.z1) return;
    if (!Number.isFinite(this.x0)) {
      // Only the first camera sample needs to classify the entire existing layout.
      for (const chunk of this.chunks.values()) for (const node of chunk) {
        const x = Math.floor(node.root.position.x / CHUNK), z = Math.floor(node.root.position.z / CHUNK);
        node.showChunk(x >= x0 && x <= x1 && z >= z0 && z <= z1);
      }
    } else {
      for (let z = this.z0; z <= this.z1; z++) for (let x = this.x0; x <= this.x1; x++)
        if (x < x0 || x > x1 || z < z0 || z > z1) this.showChunk(x, z, false);
      for (let z = z0; z <= z1; z++) for (let x = x0; x <= x1; x++)
        if (x < this.x0 || x > this.x1 || z < this.z0 || z > this.z1) this.showChunk(x, z, true);
    }
    this.x0 = x0; this.x1 = x1; this.z0 = z0; this.z1 = z1;
  }

  private showChunk(x: number, z: number, visible: boolean): void {
    const chunk = this.chunks.get(x + STRIDE * z);
    if (chunk) for (const node of chunk) node.showChunk(visible);
  }

  refresh(key: number): void {
    this.tiles.get(key)?.retarget();
    for (const offset of neighbours) this.tiles.get(key + offset)?.retarget();
  }
}
const fields = new WeakMap<THREE.Object3D, BastionField>();

export function updateWallBastionView(scene: THREE.Scene, frustum: THREE.Frustum, viewChanged: boolean): void {
  fields.get(scene)?.updateView(frustum, viewChanged);
}

export interface WallBastion {
  readonly active: boolean;
  sync(entity: EntityRenderState, visible: boolean): void;
  frame(dt: number): void;
  dispose(): void;
}

class WallBastionNode implements WallBastion {
  private field?: BastionField;
  private batch?: BastionBatch;
  private key = 0;
  private width = 0;
  private depth = 0;
  private readonly straight?: THREE.Group;
  private owner = -1;
  private target = 0;
  private presented = false;
  private firstPlacement = true;
  private disposed = false;
  inView = true;
  chunkKey = 0;
  progress = 0;
  slot = -1;
  mask = -1;

  get active(): boolean { return this.inView && this.progress !== this.target; }

  constructor(private readonly kind: Kind | undefined, readonly root: THREE.Group, private readonly model: THREE.Group,
    readonly height: number, private readonly assets: Assets) {
    if (kind === 'stone') {
      // Keep one visibility switch above both full and reduced GLB meshes.
      // Zoom-driven LOD swaps and remembered-fog material swaps remain independent.
      this.straight = new THREE.Group();
      for (const part of [...model.children]) this.straight.add(part);
      model.add(this.straight);
    }
  }

  sync(e: EntityRenderState, visible: boolean): void {
    if (this.disposed) return;
    const scene = this.root.parent;
    if (!visible || (e.constructionProgress ?? 1) < 1 || e.action === 'dead' || e.hp <= 0 || !scene) {
      this.detach();
      return;
    }
    const width = e.footprintTilesX ?? 1, depth = e.footprintTilesY ?? 1;
    const key = Math.floor(this.root.position.x - (width > 1 ? width / 2 : 0)) +
      STRIDE * Math.floor(this.root.position.z - (depth > 1 ? depth / 2 : 0));
    if (this.field?.scene === scene && this.key === key && this.owner === e.ownerId &&
        width === this.width && depth === this.depth) return;
    this.detach();
    let field = fields.get(scene);
    if (!field) fields.set(scene, field = new BastionField(scene));
    this.field = field;
    if (this.kind) {
      let batch = field.batches.get(this.kind);
      if (!batch) field.batches.set(this.kind, batch = new BastionBatch(scene, this.kind, this.model, this.assets));
      else batch.useAtlas(this.model);
      this.batch = batch;
    }
    this.owner = e.ownerId;
    this.key = key;
    this.width = width;
    this.depth = depth;
    // Freshly extended walls grow as the former end lowers. Initial snapshots and
    // walls returning from fog must show their observed silhouette immediately.
    this.presented = false;
    if (this.firstPlacement) for (const step of neighbours) {
      const prior = field.tiles.get(key + step);
      if (prior?.presented && prior.kind === this.kind && prior.owner === this.owner) {
        this.presented = true;
        break;
      }
    }
    this.firstPlacement = false;
    this.eachTile(tile => field.tiles.set(tile, this));
    if (this.kind) field.index(this, true);
    this.eachTile(tile => field.refresh(tile));
  }

  private eachTile(visit: (key: number) => void): void {
    for (let z = 0; z < this.depth; z++) for (let x = 0; x < this.width; x++)
      visit(this.key + z * STRIDE + x);
  }

  showChunk(visible: boolean): void {
    if (this.inView === visible) return;
    this.inView = visible;
    this.progress = this.target;
    if (visible && this.target) this.batch!.write(this); else this.batch!.remove(this);
  }

  retarget(): void {
    if (!this.kind) return;
    let mask = 0;
    for (let i = 0; i < 4; i++) {
      const other = this.field!.tiles.get(this.key + neighbours[i]!);
      if (other && other !== this && other.owner === this.owner && (!other.kind || other.kind === this.kind)) mask |= 1 << i;
    }
    // Only two opposite neighbours form a through span. All other footprints are buttressed.
    const target = mask === 3 || mask === 12 ? 0 : 1;
    if (this.target === target && this.mask === mask) return;
    this.mask = mask;
    this.target = target;
    if (this.straight) {
      // The straight GLB's parapets would otherwise cut across a turning walk.
      this.straight.visible = !target;
      if (this.root instanceof EntityGroup) this.root.invalidateMatrix();
      this.progress = target;
      if (target && this.inView) this.batch!.write(this); else this.batch!.remove(this);
    } else if (!this.presented || !this.inView) {
      this.progress = this.target;
      if (this.target && this.inView) this.batch!.write(this); else this.batch!.remove(this);
    }
  }

  frame(dt: number): void {
    if (!this.batch || !this.inView) return;
    this.presented = true;
    if (this.target === this.progress || dt <= 0) return;
    const step = dt / .3;
    this.progress = this.target ? Math.min(1, this.progress + step) : Math.max(0, this.progress - step);
    if (this.progress > 0) this.batch!.write(this); else this.batch!.remove(this);
  }

  private restoreModel(): void {
    if (!this.straight || this.straight.visible) return;
    this.straight.visible = true;
    if (this.root instanceof EntityGroup) this.root.invalidateMatrix();
  }

  private detach(): void {
    const field = this.field;
    if (!field) return;
    this.restoreModel();
    this.batch?.remove(this);
    if (this.kind) field.index(this, false);
    this.eachTile(tile => { if (field.tiles.get(tile) === this) field.tiles.delete(tile); });
    this.eachTile(tile => field.refresh(tile));
    this.progress = this.target = 0;
    this.mask = -1;
    this.field = this.batch = undefined;
    if (!field.tiles.size) {
      for (const batch of field.batches.values()) batch.dispose();
      fields.delete(field.scene);
    }
  }

  dispose(): void {
    this.disposed = true;
    this.detach();
  }
}

export function createWallBastion(defId: string, root: THREE.Group, model: THREE.Group,
  height: number, assets: Assets): WallBastion | undefined {
  if (defId === 'stone_wall') return new WallBastionNode('stone', root, model, height, assets);
  if (defId === 'palisade_wall' || defId === 'wood_wall') return new WallBastionNode('wood', root, model, height, assets);
  if (['stone_gate','palisade_gate','watch_tower','keep_tower','castle','stone_bastion'].includes(defId))
    return new WallBastionNode(undefined, root, model, height, assets);
  return undefined;
}
