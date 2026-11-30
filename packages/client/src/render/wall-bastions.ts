import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { EntityGroup } from './render-budget.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { isModelMesh } from '../assets/model-nodes.js';
import { isStandardInk } from './actor-batch-materials.js';
import { surfaceOrigins } from './entity-death-fx.js';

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
function fallbackGeometry(kind: Kind): THREE.BufferGeometry {
  const positions: number[] = [], uvs: number[] = [], colors: number[] = [], indices: number[] = [];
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
    // Lightweight open-walk proxy while the dressed joints are in flight. Three
    // battered courses with clipped quoins keep the silhouette readable at a distance.
    const octagon: Point[] = [[.37,-.29],[.37,.29],[.29,.37],[-.29,.37],
      [-.37,.29],[-.37,-.29],[-.29,-.37],[.29,-.37]];
    for (const [low, high, tint] of [[0,.19,0x716f5a],[.185,.42,0x938a76],[.415,.68,0xa09986]] as const)
      loft(0,0,octagon,[[low,1.02],[low+.02,1.03],[high,1]],tint,ASHLAR);
    for (const x of [-.31,.31]) for (const z of [-.31,.31])
      loft(x,z,rectangle(.11,.11),[[.676,1],[.92,1],[.95,.91]],0x9d9682,ASHLAR);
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

type Joint = 'joint_corner_L' | 'joint_t' | 'joint_cross' | 'joint_end';
type StonePart = THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
const openings: ReadonlyArray<readonly [Joint, number]> = [
  ['joint_corner_L', 2 | 8], ['joint_t', 1 | 2 | 8], ['joint_cross', 15], ['joint_end', 8],
];

// W,E,N,S are bits 1,2,4,8. A positive Three.js quarter-turn takes +Z to +X.
const jointPoses = new Map<number, { joint: Joint; yaw: number }>();
for (const [joint, canonical] of openings) {
  let mask = canonical;
  for (let turn = 0; turn < 4; turn++) {
    if (!jointPoses.has(mask)) jointPoses.set(mask,{ joint, yaw: turn*Math.PI/2 });
    mask = ((mask&1)<<3) | ((mask&2)<<1) | ((mask&4)>>2) | ((mask&8)>>2);
  }
}
jointPoses.set(0,{ joint:'joint_end', yaw:0 });

function releaseLibrary(scene: THREE.Object3D): void {
  const materials = new Set<THREE.Material>(), geometries = new Set<THREE.BufferGeometry>();
  const textures = new Set<THREE.Texture>();
  scene.traverse(node => {
    if (!isModelMesh(node)) return;
    geometries.add(node.geometry);
    for (const mat of Array.isArray(node.material) ? node.material : [node.material]) materials.add(mat);
  });
  for (const mat of materials) {
    for (const property of Object.values(mat))
      if (property?.isTexture) textures.add(property as THREE.Texture);
    mat.dispose();
  }
  for (const geometry of geometries) geometry.dispose();
  for (const texture of textures) texture.dispose();
}

class BastionBatch {
  private mesh: THREE.InstancedMesh;
  private readonly geometry: THREE.BufferGeometry;
  private readonly material: THREE.MeshStandardMaterial;
  private ownedTexture?: THREE.Texture;
  private atlasReady = false;
  private readonly members: WallBastionNode[] = [];
  private readonly transform = new THREE.Matrix4();

  constructor(private readonly scene: THREE.Object3D, private readonly kind: Kind, model: THREE.Group,
    assets: Assets, private readonly template?: StonePart) {
    this.geometry = template?.geometry ?? fallbackGeometry(kind);
    this.material = template?.material ?? new THREE.MeshStandardMaterial({vertexColors:true, roughness:.96});
    this.useAtlas(model);
    if (!template && !this.atlasReady) {
      const map = (kind === 'stone' && assets.getTexture('cliff_rock')) || (this.ownedTexture = fallbackGrain(kind));
      this.material.map = this.material.bumpMap = map;
      this.material.bumpScale = .014;
    }
    this.mesh = this.allocate(16);
  }

  useAtlas(model: THREE.Group): void {
    if (this.atlasReady) return;
    model.traverse(child => {
      if (this.atlasReady || !isModelMesh(child)) return;
      const inks = Array.isArray(child.material) ? child.material : [child.material];
      for (const slot of inks) {
        const ink = surfaceOrigins.get(slot) ?? slot;
        if (!isStandardInk(ink) || ink.name === 'MAT_TEAM_COLOR') continue;
        if (this.template) {
          // The GLB owns the UVs and its PBR maps. Borrow the stone wall's
          // battlefield-specific fog, sediment and calibrated roughness only.
          if (ink.customProgramCacheKey().includes('/empire-scenery-fog')) {
            this.material.onBeforeCompile = ink.onBeforeCompile;
            this.material.customProgramCacheKey = ink.customProgramCacheKey.bind(ink);
            this.material.normalScale.copy(ink.normalScale);
            this.material.roughness = Math.max(this.material.roughness,ink.roughness);
            this.material.needsUpdate = true;
            this.atlasReady = true;
          }
          continue;
        }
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
    mesh.name = 'WallBastions:' + (this.template?.name ?? this.kind);
    if (this.template) mesh.userData.staticSunCaster = true;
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
        old.removeFromParent().dispose();
      }
      node.slot = this.members.push(node) - 1;
      this.mesh.count = this.members.length;
      this.mesh.visible = true;
    }
    const level = THREE.MathUtils.smoothstep(node.progress, 0, 1);
    this.transform.makeRotationY(this.template ? jointPoses.get(node.mask)!.yaw : 0);
    this.transform.elements[5] = (this.kind === 'stone' ? 1 : node.height) * Math.max(.0001, level);
    this.transform.setPosition(node.root.position);
    if (this.template) this.transform.multiply(this.template.matrixWorld);
    this.storeMatrix(node.slot);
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
    }
    node.slot = -1;
    this.mesh.count = this.members.length;
    this.mesh.visible = this.mesh.count > 0;
  }

  dispose(): void {
    this.mesh.removeFromParent().dispose();
    if (!this.template) { this.geometry.dispose(); this.material.dispose(); }
    this.ownedTexture?.dispose();
  }
}

// The stride leaves room beyond either end of a map row for neighbour probes.
const STRIDE = 65536;
const neighbours = [-1, 1, -STRIDE, STRIDE];
const CHUNK = 4;
class BastionField {
  readonly tiles = new Map<number, WallBastionNode>();
  readonly batches = new Map<Kind | Joint, BastionBatch>();
  private stoneLibrary?: THREE.Group;
  private loading = false;
  private readonly chunks = new Map<number, Set<WallBastionNode>>();
  private x0 = -Infinity; private x1 = Infinity;
  private z0 = -Infinity; private z1 = Infinity;
  private base = Infinity; private crown = -Infinity;
  private heightChanged = true;
  constructor(readonly scene: THREE.Object3D) {}

  batch(kind: Kind, model: THREE.Group, assets: Assets, mask: number): BastionBatch | undefined {
    const joint = kind === 'stone' && this.stoneLibrary ? jointPoses.get(mask)?.joint : undefined;
    if (this.stoneLibrary && kind === 'stone' && !joint) return;
    const key = joint ?? kind;
    let batch = this.batches.get(key);
    if (!batch) {
      const part = joint ? this.stoneLibrary!.getObjectByName(joint) as StonePart : undefined;
      batch = new BastionBatch(this.scene,kind,model,assets,part);
      this.batches.set(key,batch);
    } else batch.useAtlas(model);
    if (kind === 'stone' && !this.loading) {
      this.loading = true;
      void new GLTFLoader().loadAsync('/assets/models/buildings/stone_wall_joints.glb').then(({ scene }) => {
        if (fields.get(this.scene) !== this || !openings.every(([name]) => {
          const part = scene.getObjectByName(name);
          return part && isModelMesh(part) && isStandardInk(part.material);
        })) { releaseLibrary(scene); return; }
        this.stoneLibrary = scene;
        scene.updateMatrixWorld(true);
        for (const node of this.tiles.values()) node.retarget(true);
        this.batches.get('stone')?.dispose();
        this.batches.delete('stone');
      }, () => { /* The shared low-poly fallback stays in use for this battlefield. */ });
    }
    return batch;
  }

  dispose(): void {
    for (const batch of this.batches.values()) batch.dispose();
    if (this.stoneLibrary) releaseLibrary(this.stoneLibrary);
    fields.delete(this.scene);
  }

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
  private facing = 0;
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
      // The generic variety pass varies wall height by up to 3%. Keep the
      // 0.68 walkway flush with the authored joints even on otherwise level runs.
      this.straight.scale.y = model.scale.x / model.scale.y;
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
        width === this.width && depth === this.depth) {
      if (this.facing !== e.facingMilliDeg) {
        this.facing = e.facingMilliDeg; this.retarget(true);
      }
      return;
    }
    this.detach();
    let field = fields.get(scene);
    if (!field) fields.set(scene, field = new BastionField(scene));
    this.field = field;
    this.facing = e.facingMilliDeg ?? 0;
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
    if (visible && this.target) this.batch?.write(this); else this.batch?.remove(this);
  }

  retarget(force = false): void {
    if (!this.kind) return;
    let mask = 0;
    for (let i = 0; i < 4; i++) {
      const other = this.field!.tiles.get(this.key + neighbours[i]!);
      if (other && other !== this && other.owner === this.owner && (!other.kind || other.kind === this.kind)) mask |= 1 << i;
    }
    // Only two opposite neighbours form a through span. All other footprints are buttressed.
    const target = mask === 3 || mask === 12 ? 0 : 1;
    if (!force && this.target === target && this.mask === mask) return;
    const batch = this.field!.batch(this.kind,this.model,this.assets,mask);
    if (batch !== this.batch) { this.batch?.remove(this); this.batch = batch; }
    this.mask = mask;
    this.target = target;
    if (this.straight) {
      // The straight GLB's parapets would otherwise cut across a turning walk.
      this.straight.visible = !target;
      if (!target) {
        const yaw = THREE.MathUtils.degToRad(this.facing / 1000);
        const axis = mask === 12 ? Math.PI/2 : 0;
        this.straight.rotation.y = axis + Math.round((yaw-axis)/Math.PI)*Math.PI - yaw;
      }
      if (this.root instanceof EntityGroup) this.root.invalidateMatrix();
      this.progress = target;
      if (target && this.inView) this.batch!.write(this); else this.batch?.remove(this);
    } else if (!this.presented || !this.inView) {
      this.progress = this.target;
      if (this.target && this.inView) this.batch!.write(this); else this.batch?.remove(this);
    }
  }

  frame(dt: number): void {
    if (!this.batch || !this.inView) return;
    this.presented = true;
    if (this.target === this.progress || dt <= 0) return;
    const step = dt / .3;
    this.progress = this.target ? Math.min(1, this.progress + step) : Math.max(0, this.progress - step);
    if (this.progress > 0) this.batch!.write(this); else this.batch?.remove(this);
  }

  private restoreModel(): void {
    if (!this.straight) return;
    this.straight.visible = true;
    this.straight.rotation.y = 0;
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
    if (!field.tiles.size) field.dispose();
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
