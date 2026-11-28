import * as THREE from 'three';
import { FogState, type MapDocument } from '@empire/contracts';
import type { FogSubject } from './scenery-fog.js';
import type { TerrainRig } from './terrain-builder.js';

import { StaticRiverbank } from './static-riverbank.js';

const CAPTURE_INTERVAL = 1 / 5;
const BANK_TINTS = [0xffffff,0xd7ccae,0x9a8c74,0x686b65,0x38453c,0x8b633e,0x724247,0x647545,0x536f86,0x37363c]
  .map(hex => new THREE.Color(hex));
const BANK_RADIUS = 7;
const BUCKET_SIZE = 8; // A reflected bank can reach at most one neighbouring bucket.

interface BankMesh {
  source: THREE.Mesh;
  copy: THREE.Mesh;
}

interface WetTile {
  index: number;
  center: THREE.Vector3;
}

interface Bank {
  subject: FogSubject;
  key: number;
  copies?: BankMesh[];
}

/** An unlit, low-resolution bank-colour pass, clipped to objects and water currently in sight. */
export class RiverReflections {
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.OrthographicCamera();
  private readonly projection = new THREE.Matrix4();
  private readonly mainProjection = new THREE.Matrix4();
  private readonly waterGateView = new THREE.Matrix4();
  private readonly waterView = new THREE.Matrix4();
  private readonly inverseRoot = new THREE.Matrix4();
  private readonly relativeMatrix = new THREE.Matrix4();
  private readonly meshBox = new THREE.Box3();
  private readonly bankBox = new THREE.Box3();
  private readonly bounds = new Map<FogSubject, THREE.Box3>();
  private readonly frustum = new THREE.Frustum();
  private readonly tileSphere = new THREE.Sphere(new THREE.Vector3(), 0.9);
  private readonly direction = new THREE.Vector3();
  private readonly oldColor = new THREE.Color();
  private readonly target = new THREE.WebGLRenderTarget(192, 120, {
    type: THREE.UnsignedByteType, format: THREE.RGBAFormat, generateMipmaps: false,
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true, stencilBuffer: false,
  });
  private readonly material: THREE.MeshBasicMaterial;
  private readonly bankInks = new Map<string, THREE.MeshBasicMaterial>();
  private readonly sourceInks = new WeakMap<THREE.Material, THREE.MeshBasicMaterial>();
  private readonly scenery = new Set<StaticRiverbank>();
  private sceneryCount = 0;
  private resolution = 192;
  private shoreDetail: 1 | 2 = 2;
  private readonly sceneryTiles = new Set<number>();
  private readonly hiddenSceneryTiles = new Set<number>();
  private lastBankWasStatic = false;
  private readonly bucketColumns: number;
  private readonly wetBuckets = new Map<number, { tiles: WetTile[]; bounds: THREE.Box3 }>();
  private readonly wetBounds = new THREE.Box3();
  private waterInView?: boolean;
  private readonly bankBuckets = new Map<number, Set<Bank>>();
  private readonly visibleBuckets = new Set<number>();
  private readonly visibleTiles: number[] = [];
  private readonly nearWater: Uint8Array;
  private readonly seenWater: Uint8Array;
  private readonly waterLevels: Float32Array;
  private readonly wetExtent = new THREE.Box2();
  private readonly candidates = new Map<FogSubject, Bank>();
  private readonly active = new Set<FogSubject>();
  private readonly attached = new Set<Bank>();
  private readonly capturedFogTiles = new Set<number>();
  private readonly staticBanks = new Set<FogSubject>();
  private waterFogVersion = -1;
  private readonly uniforms: THREE.ShaderMaterial['uniforms'];
  private lastFogVersion = -1;
  private nextCapture = 0;
  private captureInterval = CAPTURE_INTERVAL;
  private enabled = true;
  private suspended = false;

  constructor(private readonly map: MapDocument, private readonly terrain: TerrainRig) {
    this.scene.matrixWorldAutoUpdate = false;
    this.target.texture.name = 'Visible riverbank colour';
    this.bucketColumns = Math.ceil(map.width / BUCKET_SIZE);
    this.nearWater = new Uint8Array(map.width * map.height);
    this.seenWater = new Uint8Array(this.nearWater.length);
    this.waterLevels = new Float32Array(this.nearWater.length);
    for (let i = 0; i < map.terrain.length; i++) {
      const kind = map.terrain[i];
      if (kind !== 'shallow_water' && kind !== 'deep_water') continue;
      const x = i % map.width, z = Math.floor(i / map.width);
      const y = terrain.getWaterHeightAtWorld(x + 0.5, z + 0.5);
      this.waterLevels[i] = y;
      const key = this.bucketKey(x, z);
      let bucket = this.wetBuckets.get(key);
      if (!bucket) this.wetBuckets.set(key, bucket = { tiles: [], bounds: new THREE.Box3() });
      const center = new THREE.Vector3(x + .5, y, z + .5);
      bucket.tiles.push({ index: i, center });
      bucket.bounds.expandByPoint(center);
      const left = Math.max(0, x - BANK_RADIUS), right = Math.min(map.width, x + BANK_RADIUS + 1);
      for (let row = Math.max(0, z - BANK_RADIUS); row <= Math.min(map.height - 1, z + BANK_RADIUS); row++) {
        this.nearWater.fill(1, row * map.width + left, row * map.width + right);
      }
    }
    for (const bucket of this.wetBuckets.values()) {
      bucket.bounds.expandByScalar(this.tileSphere.radius);
      this.wetBounds.union(bucket.bounds);
    }

    this.material = new THREE.MeshBasicMaterial({ color: 0x456057, side: THREE.DoubleSide, toneMapped: false });
    this.material.onBeforeCompile = (shader) => {
      shader.uniforms.uSourceFog = { value: terrain.fogTexture };
      shader.uniforms.uMapInverse = { value: new THREE.Vector2(1 / map.width, 1 / map.height) };
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vBankXZ;')
        .replace('#include <project_vertex>', `#include <project_vertex>
          vec4 bankPosition = vec4(transformed, 1.);
          #ifdef USE_INSTANCING
            bankPosition = instanceMatrix * bankPosition;
          #endif
          vBankXZ = (modelMatrix * bankPosition).xz;`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vBankXZ; uniform sampler2D uSourceFog; uniform vec2 uMapInverse;')
        .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
          if (texture2D(uSourceFog,(floor(vBankXZ)+0.5)*uMapInverse).b < 0.99) discard;`);
    };
    this.uniforms = (terrain.waterMesh.material as THREE.ShaderMaterial).uniforms;
    this.uniforms.uBankReflection!.value = this.target.texture;
    this.uniforms.uReflectionProjection!.value = this.projection;
    this.uniforms.uReflectionStrength!.value = 0;
  }

  private bucketKey(x: number, z: number): number {
    return Math.floor(z / BUCKET_SIZE) * this.bucketColumns + Math.floor(x / BUCKET_SIZE);
  }

  trackScenery(template: THREE.Group, poses: THREE.Matrix4[]): (() => void) | undefined {
    const { width, height } = this.map;
    const bankPoses = poses.filter(({ elements }) => {
      const x = Math.floor(elements[12]!), z = Math.floor(elements[14]!);
      return x >= 0 && x < width && z >= 0 && z < height && this.nearWater[z * width + x];
    });
    if (!bankPoses.length) return;
    const batch = new StaticRiverbank(this.scene, template, bankPoses, width, material => this.bankInk(material));
    this.scenery.add(batch);
    this.waterFogVersion = -1;
    this.invalidate();
    return () => {
      if (!this.scenery.delete(batch)) return;
      batch.dispose();
      this.waterFogVersion = -1;
      this.invalidate();
    };
  }

  updateTile(subject: FogSubject, index: number): void {
    if (subject.tileIndex === index) return;
    subject.tileIndex = index;
    this.track(subject);
  }

  track(subject: FogSubject): void {
    const tile = subject.tileIndex;
    const previous = this.candidates.get(subject);
    if (!this.nearWater[tile]) {
      if (previous) this.untrack(subject);
      return;
    }
    const key = this.bucketKey(tile % this.map.width, Math.floor(tile / this.map.width));
    if (previous?.key === key) return;
    const bank = previous ?? { subject, key };
    if (previous) this.bankBuckets.get(previous.key)!.delete(bank);
    else this.candidates.set(subject, bank);
    bank.key = key;
    let bucket = this.bankBuckets.get(key);
    if (!bucket) this.bankBuckets.set(key, bucket = new Set());
    bucket.add(bank);
  }

  untrack(subject: FogSubject): void {
    const bank = this.candidates.get(subject);
    if (!bank) return;
    this.bankBuckets.get(bank.key)!.delete(bank);
    this.attached.delete(bank);
    for (const { copy } of bank.copies ?? []) {
      this.scene.remove(copy);
      if (copy instanceof THREE.InstancedMesh) copy.dispose();
    }
    this.bounds.delete(subject);
    this.candidates.delete(subject);
    if (this.active.delete(subject)) this.invalidate();
  }

  private invalidate(): void {
    this.uniforms.uReflectionStrength!.value = 0;
    this.staticBanks.clear();
    this.nextCapture = 0;
  }

  private touchesVisibleWater(subject: FogSubject): boolean {
    const tile = subject.tileIndex;
    if (!this.nearWater[tile]) return false;
    subject.root.updateWorldMatrix(true, false);
    let local = this.bounds.get(subject);
    if (!local) {
      local = new THREE.Box3();
      subject.root.updateMatrixWorld(true);
      this.inverseRoot.copy(subject.root.matrixWorld).invert();
      for (const { mesh } of subject.parts) {
        const shape = mesh instanceof THREE.InstancedMesh ? mesh : mesh.geometry;
        if (!shape.boundingBox) shape.computeBoundingBox();
        if (!shape.boundingBox) continue;
        this.relativeMatrix.multiplyMatrices(this.inverseRoot, mesh.matrixWorld);
        this.meshBox.copy(shape.boundingBox).applyMatrix4(this.relativeMatrix);
        local.union(this.meshBox);
      }
      // Allow for animated limbs and a gently sloping river surface.
      local.expandByScalar(0.22);
      this.bounds.set(subject, local);
    }
    this.bankBox.copy(local).applyMatrix4(subject.root.matrixWorld);
    return this.touchesWater(tile, this.bankBox);
  }

  private readonly touchesWater = (tile: number, box: THREE.Box3): boolean => {
    const { width, height } = this.map, { min, max } = box;
    const x = tile % width, z = Math.floor(tile / width);
    if (x + BANK_RADIUS < this.wetExtent.min.x || z + BANK_RADIUS < this.wetExtent.min.y ||
        x - BANK_RADIUS > this.wetExtent.max.x || z - BANK_RADIUS > this.wetExtent.max.y) return false;
    const sx = -this.direction.x / this.direction.y, sz = -this.direction.z / this.direction.y;
    const left = Math.max(0, x - BANK_RADIUS), right = Math.min(width - 1, x + BANK_RADIUS);
    for (let row = Math.max(0, z - BANK_RADIUS); row <= Math.min(height - 1, z + BANK_RADIUS); row++) {
      for (let col = left; col <= right; col++) {
        const index = row * width + col;
        if (!this.seenWater[index]) continue;
        const h = this.waterLevels[index]!;
        if (max.y < h) continue;
        const a = Math.max(0, min.y - h), b = max.y - h;
        if (col + 1 < min.x + Math.min(sx*a,sx*b) || col > max.x + Math.max(sx*a,sx*b)) continue;
        if (row + 1 < min.z + Math.min(sz*a,sz*b) || row > max.z + Math.max(sz*a,sz*b)) continue;
        return true;
      }
    }
    return false;
  };

  private makeCopies(subject: FogSubject): BankMesh[] {
    return subject.parts.map(({mesh: source, lit}) => {
      // Keep the source skeleton, morph arrays and shared geometry. Never reparent a battle model.
      const pigment = Array.isArray(lit) ? lit.map(m => this.bankInk(m)) : this.bankInk(lit);
      const copy = source instanceof THREE.SkinnedMesh || source instanceof THREE.InstancedMesh
        ? source.clone(false) : new THREE.Mesh(source.geometry, pigment);
      copy.material = pigment;
      copy.matrixAutoUpdate = copy.matrixWorldAutoUpdate = false;
      copy.castShadow = copy.receiveShadow = false;
      return { source, copy };
    });
  }

  // Only the reflected albedo is needed. Reuse the source's painted texture, vertex tint and cutout.
  private bankInk(source: THREE.Material): THREE.MeshBasicMaterial {
    if (!(source instanceof THREE.MeshStandardMaterial || source instanceof THREE.MeshBasicMaterial)) return this.material;
    const cached = this.sourceInks.get(source);
    if (cached) return cached;
    const { r, g, b } = source.color;
    let tint = 0, distance = Infinity;
    for (const [i, c] of BANK_TINTS.entries()) {
      const d = (c.r-r)**2 + (c.g-g)**2 + (c.b-b)**2;
      if (d < distance) { distance = d; tint = i; }
    }
    const key = [source.map?.uuid, tint, source.vertexColors, source.alphaMap?.uuid, source.alphaTest].join('/');
    let ink = this.bankInks.get(key);
    if (!ink) {
      ink = new THREE.MeshBasicMaterial({ color: BANK_TINTS[tint]!, map: source.map, vertexColors: source.vertexColors,
        alphaMap: source.alphaMap, alphaTest: source.alphaTest, side: THREE.DoubleSide, toneMapped: false });
      ink.onBeforeCompile = this.material.onBeforeCompile;
      this.bankInks.set(key, ink);
    }
    this.sourceInks.set(source, ink);
    return ink;
  }

  private syncCopies(subject: FogSubject, copies: BankMesh[]): boolean {
    subject.root.parent?.updateWorldMatrix(true,false);
    subject.root.updateMatrixWorld(true);
    let visible = false;
    for (const { source, copy } of copies) {
      let part: THREE.Object3D | null = source;
      while (part && part.visible) part = part.parent;
      copy.visible = part === null;
      visible ||= copy.visible;
      copy.matrixWorld.copy(source.matrixWorld);
      copy.morphTargetInfluences = source.morphTargetInfluences;
      if (copy instanceof THREE.SkinnedMesh && source instanceof THREE.SkinnedMesh) {
        copy.bindMatrixInverse.copy(source.bindMatrixInverse);
      }
      if (copy instanceof THREE.InstancedMesh && source instanceof THREE.InstancedMesh) {
        copy.count = source.count;
        if (copy.userData.captureMatrixVersion !== source.instanceMatrix.version) {
          copy.instanceMatrix.copyArray(source.instanceMatrix.array);
          copy.instanceMatrix.needsUpdate = true;
          copy.userData.captureMatrixVersion = source.instanceMatrix.version;
        }
      }
    }
    return visible;
  }

  private aim(main: THREE.OrthographicCamera): void {
    this.camera.position.copy(main.position);
    this.camera.position.y *= -1;
    main.getWorldDirection(this.direction);
    this.direction.y *= -1;
    this.direction.add(this.camera.position);
    this.camera.up.setFromMatrixColumn(main.matrixWorld,1);
    // Reverse one image axis to keep the reflected camera right-handed.
    this.camera.up.set(-this.camera.up.x, this.camera.up.y, -this.camera.up.z);
    this.camera.lookAt(this.direction);
    this.camera.projectionMatrix.copy(main.projectionMatrix);
    this.camera.projectionMatrixInverse.copy(main.projectionMatrixInverse);
    this.camera.updateMatrixWorld();
    this.projection.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse);
  }

  /** Shore details share the same quality and adaptive load budget as the river pass. */
  get bridgeDetail(): 0 | 1 | 2 {
    if (!this.enabled || this.suspended) return 0;
    return this.shoreDetail;
  }

  setCaptureConfig(intervalSec: number, suspended = false): void {
    const enabled = intervalSec > 0 || suspended;
    const resolution = intervalSec <= .09 ? 224 : intervalSec <= .13 ? 192 : 128;
    const coarse = suspended || !enabled || resolution === 128;
    if (this.uniforms.uCoarseWater) this.uniforms.uCoarseWater.value = coarse;
    if (suspended !== this.suspended || resolution !== this.resolution) this.invalidate();
    this.resolution = resolution;
    this.shoreDetail = intervalSec >= .22 ? 1 : 2;
    this.suspended = suspended;
    if (this.enabled && !enabled) {
      this.invalidate();
      this.target.dispose();
      this.uniforms.uBankReflection!.value = null;
    }
    this.enabled = enabled;
    this.captureInterval = resolution === 224 ? .125 : resolution === 192 ? CAPTURE_INTERVAL : Math.max(.35, 2 * intervalSec);
    if (enabled) this.uniforms.uBankReflection!.value = this.target.texture;
  }

  private hasWaterInView(main: THREE.OrthographicCamera): boolean {
    this.mainProjection.multiplyMatrices(main.projectionMatrix, main.matrixWorldInverse);
    if (this.waterInView !== undefined && this.mainProjection.equals(this.waterGateView)) return this.waterInView;
    this.waterGateView.copy(this.mainProjection);
    this.frustum.setFromProjectionMatrix(this.mainProjection);
    this.waterInView = false;
    if (!this.frustum.intersectsBox(this.wetBounds)) return false;
    for (const bucket of this.wetBuckets.values()) {
      if (!this.frustum.intersectsBox(bucket.bounds)) continue;
      for (const { center } of bucket.tiles) {
        this.tileSphere.center.copy(center);
        if (this.frustum.intersectsSphere(this.tileSphere)) return this.waterInView = true;
      }
    }
    return false;
  }

  render(renderer: THREE.WebGLRenderer, main: THREE.OrthographicCamera, elapsedSec: number,
         fogVersion = this.terrain.fogTexture.version): void {
    if (!this.enabled || this.suspended || (!this.candidates.size && !this.scenery.size)) return;
    if (this.terrain.waterMesh.visible === false || !this.hasWaterInView(main)) {
      if (this.nextCapture !== 0 || this.uniforms.uReflectionStrength!.value !== 0) {
        this.invalidate();
        this.active.clear();
        this.capturedFogTiles.clear();
      }
      return;
    }
    const fog = this.terrain.fogTexture;
    const pixels = fog.image.data as Uint8Array;
    if (fogVersion !== this.lastFogVersion) {
      this.lastFogVersion = fogVersion;
      for (const tiles of [this.capturedFogTiles, this.sceneryTiles]) {
        for (const tile of tiles) if (pixels[tile*4+2] !== 255) { this.invalidate(); break; }
      }
      for (const tile of this.hiddenSceneryTiles) {
        if (pixels[tile*4+2] === 255) { this.invalidate(); break; }
      }
    }
    if (elapsedSec < this.nextCapture) {
      for (const subject of this.active) {
        if (subject.state !== FogState.VISIBLE || !subject.root.visible) { this.invalidate(); break; }
      }
      if (elapsedSec < this.nextCapture) return;
    }
    this.nextCapture = elapsedSec + this.captureInterval;
    const hadCapture = this.uniforms.uReflectionStrength!.value === 1;
    this.uniforms.uReflectionStrength!.value = 0;
    this.active.clear();
    this.capturedFogTiles.clear();
    const sameView = this.mainProjection.equals(this.waterView);
    const sameWater = fogVersion === this.waterFogVersion && sameView;
    if (!sameWater) {
      this.waterFogVersion = fogVersion;
      this.waterView.copy(this.mainProjection);
      for (const tile of this.visibleTiles) this.seenWater[tile] = 0;
      this.visibleTiles.length = 0;
      this.visibleBuckets.clear();
      this.wetExtent.makeEmpty();
      for (const [key, bucket] of this.wetBuckets) {
        if (!this.frustum.intersectsBox(bucket.bounds)) continue;
        const start = this.visibleTiles.length;
        for (const { index, center } of bucket.tiles) {
          if (pixels[index*4+2] !== 255) continue;
          this.tileSphere.center.copy(center);
          if (!this.frustum.intersectsSphere(this.tileSphere)) continue;
          this.seenWater[index] = 1;
          this.visibleTiles.push(index);
          this.wetExtent.min.x = Math.min(this.wetExtent.min.x, center.x - 0.5);
          this.wetExtent.max.x = Math.max(this.wetExtent.max.x, center.x - 0.5);
          this.wetExtent.min.y = Math.min(this.wetExtent.min.y, center.z - 0.5);
          this.wetExtent.max.y = Math.max(this.wetExtent.max.y, center.z - 0.5);
        }
        if (this.visibleTiles.length === start) continue;
        const column = key % this.bucketColumns, row = Math.floor(key / this.bucketColumns);
        for (let z = Math.max(0, row - 1); z <= row + 1; z++) {
          for (let x = Math.max(0, column - 1); x <= Math.min(this.bucketColumns - 1, column + 1); x++) {
            this.visibleBuckets.add(z * this.bucketColumns + x);
          }
        }
      }
    }
    if (this.wetExtent.isEmpty()) return;

    main.getWorldDirection(this.direction);
    this.direction.y *= -1;
    let sceneryChanged = false;
    if (!sameWater) {
      this.sceneryCount = 0;
      this.sceneryTiles.clear();
      this.hiddenSceneryTiles.clear();
      for (const batch of this.scenery) {
        if (batch.collect(pixels, this.touchesWater)) sceneryChanged = true;
        this.sceneryCount += batch.count;
        batch.collectVisibleTiles(this.recordSceneryFog);
      }
    }
    for (const key of this.visibleBuckets) {
      const bucket = this.bankBuckets.get(key);
      if (!bucket) continue;
      for (const bank of bucket) this.collectBank(bank, pixels);
    }
    for (const bank of this.attached) {
      if (this.active.has(bank.subject)) continue;
      for (const { copy } of bank.copies!) this.scene.remove(copy);
      this.attached.delete(bank);
    }
    if (!this.active.size && !this.sceneryCount) return;
    // Static scenery uses fixed instance buffers; gameplay actors are parented.
    // Reuse only an identical, purely static bank. A ship entering view, a moving camera,
    // changing visibility or an animated actor still captures the normal live pass.
    // Moving the fog elsewhere on the map leaves a fixed shoreline's pixels intact.
    const sameCaptureArea = sameWater || (sameView && !this.active.size && !sceneryChanged);
    let sameBank = hadCapture && this.lastBankWasStatic && sameCaptureArea && this.staticBanks.size === this.active.size;
    for (const subject of this.active) {
      if (!this.staticBanks.has(subject) || subject.root.parent || subject.root.matrixAutoUpdate) sameBank = false;
    }
    if (sameBank) {
      this.uniforms.uReflectionStrength!.value = 1;
      return;
    }
    this.staticBanks.clear();
    this.lastBankWasStatic = true;
    for (const subject of this.active) {
      if (subject.root.parent || subject.root.matrixAutoUpdate) {
        this.lastBankWasStatic = false;
        this.staticBanks.clear();
        break;
      }
      this.staticBanks.add(subject);
    }
    this.aim(main);
    const width = this.resolution;
    const height = THREE.MathUtils.clamp(Math.round(width*(main.top-main.bottom)/(main.right-main.left)), 64, width);
    if (this.target.width !== width || this.target.height !== height) this.target.setSize(width,height);
    const previous = renderer.getRenderTarget();
    const face = renderer.getActiveCubeFace(), level = renderer.getActiveMipmapLevel();
    const alpha = renderer.getClearAlpha(), autoClear = renderer.autoClear;
    renderer.getClearColor(this.oldColor);
    try {
      renderer.setRenderTarget(this.target);
      renderer.autoClear = false;
      renderer.setClearColor(0,0);
      renderer.clear(true,true,false);
      renderer.render(this.scene,this.camera);
      this.uniforms.uReflectionStrength!.value = 1;
    } finally {
      renderer.setRenderTarget(previous,face,level);
      renderer.setClearColor(this.oldColor,alpha);
      renderer.autoClear = autoClear;
    }
  }

  private collectBank(bank: Bank, pixels: Uint8Array): void {
    const { subject } = bank;
    if (subject.state !== FogState.VISIBLE || !subject.root.visible || !this.touchesVisibleWater(subject)) return;
    const copies = bank.copies ??= this.makeCopies(subject);
    if (!this.syncCopies(subject, copies)) return;
    if (!this.attached.has(bank)) {
      for (const { copy } of copies) this.scene.add(copy);
      this.attached.add(bank);
    }
    this.active.add(subject);
    this.recordFogTiles(this.bankBox, pixels, this.capturedFogTiles);
  }

  private readonly recordSceneryFog = (box: THREE.Box3, centre: number) => {
    this.sceneryTiles.add(centre);
    this.recordFogTiles(box, this.terrain.fogTexture.image.data as Uint8Array, this.sceneryTiles, this.hiddenSceneryTiles);
  };

  private recordFogTiles(box: THREE.Box3, pixels: Uint8Array, tiles: Set<number>, hidden?: Set<number>): void {
    const { width, height } = this.map, { min, max } = box;
    for (let row = Math.max(0,Math.floor(min.z)); row <= Math.min(height-1,Math.floor(max.z)); row++) {
      for (let col = Math.max(0,Math.floor(min.x)); col <= Math.min(width-1,Math.floor(max.x)); col++) {
        const tile = row*width+col;
        if (pixels[tile*4+2] === 255) tiles.add(tile);
        else hidden?.add(tile);
      }
    }
  }

  dispose(): void {
    this.invalidate();
    this.uniforms.uBankReflection!.value = null;
    this.active.clear();
    for (const { copies } of this.candidates.values()) {
      for (const { copy } of copies ?? []) if (copy instanceof THREE.InstancedMesh) copy.dispose();
    }
    this.candidates.clear();
    this.bankBuckets.clear();
    this.attached.clear();
    this.bounds.clear();
    this.capturedFogTiles.clear();
    for (const batch of this.scenery) batch.dispose();
    this.scenery.clear();
    this.sceneryTiles.clear();
    this.hiddenSceneryTiles.clear();
    this.scene.clear();
    this.target.dispose();
    for (const ink of this.bankInks.values()) ink.dispose();
    this.bankInks.clear();
    this.material.dispose();
  }
}
