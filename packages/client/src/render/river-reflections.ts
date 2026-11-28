import * as THREE from 'three';
import { FogState, type MapDocument } from '@empire/contracts';
import type { FogSubject } from './scenery-fog.js';
import type { TerrainRig } from './terrain-builder.js';

const CAPTURE_INTERVAL = 1 / 9;
const BANK_RADIUS = 7;

interface BankMesh {
  source: THREE.Mesh;
  copy: THREE.Mesh;
}

interface WetTile {
  index: number;
  center: THREE.Vector3;
}

/** An unlit, low-resolution bank-colour pass, clipped to objects and water currently in sight. */
export class RiverReflections {
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.OrthographicCamera();
  private readonly projection = new THREE.Matrix4();
  private readonly mainProjection = new THREE.Matrix4();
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
  private readonly target = new THREE.WebGLRenderTarget(320, 192, {
    type: THREE.UnsignedByteType, format: THREE.RGBAFormat, generateMipmaps: false,
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true, stencilBuffer: false,
  });
  private readonly material: THREE.MeshBasicMaterial;
  private readonly bankInks = new Map<string, THREE.MeshBasicMaterial>();
  private readonly wetTiles: WetTile[] = [];
  private readonly nearWater: Uint8Array;
  private readonly seenWater: Uint8Array;
  private readonly waterLevels: Float32Array;
  private readonly wetExtent = new THREE.Box2();
  private readonly candidates = new Map<FogSubject, BankMesh[] | null>();
  private readonly active = new Set<FogSubject>();
  private readonly capturedFogTiles = new Set<number>();
  private readonly staticBanks = new Set<FogSubject>();
  private waterFogVersion = -1;
  private readonly uniforms: THREE.ShaderMaterial['uniforms'];
  private lastFogVersion = -1;
  private nextCapture = 0;
  private captureInterval = CAPTURE_INTERVAL;
  private enabled = true;

  constructor(private readonly map: MapDocument, private readonly terrain: TerrainRig) {
    this.scene.matrixWorldAutoUpdate = false;
    this.target.texture.name = 'Visible riverbank colour';
    this.nearWater = new Uint8Array(map.width * map.height);
    this.seenWater = new Uint8Array(this.nearWater.length);
    this.waterLevels = new Float32Array(this.nearWater.length);
    for (let i = 0; i < map.terrain.length; i++) {
      const kind = map.terrain[i];
      if (kind !== 'shallow_water' && kind !== 'deep_water') continue;
      const x = i % map.width, z = Math.floor(i / map.width);
      const y = terrain.getWaterHeightAtWorld(x + 0.5, z + 0.5);
      this.waterLevels[i] = y;
      this.wetTiles.push({ index: i, center: new THREE.Vector3(x + 0.5, y, z + 0.5) });
      const left = Math.max(0, x - BANK_RADIUS), right = Math.min(map.width, x + BANK_RADIUS + 1);
      for (let row = Math.max(0, z - BANK_RADIUS); row <= Math.min(map.height - 1, z + BANK_RADIUS); row++) {
        this.nearWater.fill(1, row * map.width + left, row * map.width + right);
      }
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

  track(subject: FogSubject): void {
    if (this.wetTiles.length && !this.candidates.has(subject)) this.candidates.set(subject, null);
  }

  untrack(subject: FogSubject): void {
    for (const { copy } of this.candidates.get(subject) ?? []) {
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
    const { width, height } = this.map;
    if (!this.nearWater[tile]) return false;
    const x = tile % width, z = Math.floor(tile / width);
    if (x + BANK_RADIUS < this.wetExtent.min.x || z + BANK_RADIUS < this.wetExtent.min.y ||
        x - BANK_RADIUS > this.wetExtent.max.x || z - BANK_RADIUS > this.wetExtent.max.y) return false;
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
    const { min, max } = this.bankBox;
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
  }

  private makeCopies(subject: FogSubject): BankMesh[] {
    return subject.parts.map(({mesh: source, lit}) => {
      // Keep the source skeleton, morph arrays and shared geometry. Never reparent a battle model.
      const pigment = Array.isArray(lit) ? lit.map(m => this.bankInk(m)) : this.bankInk(lit);
      const copy = source instanceof THREE.SkinnedMesh || source instanceof THREE.InstancedMesh
        ? source.clone(false) : new THREE.Mesh(source.geometry, pigment);
      copy.material = pigment;
      copy.matrixAutoUpdate = copy.matrixWorldAutoUpdate = false;
      copy.castShadow = copy.receiveShadow = false;
      this.scene.add(copy);
      return { source, copy };
    });
  }

  // Only the reflected albedo is needed. Reuse the source's painted texture, vertex tint and cutout.
  private bankInk(source: THREE.Material): THREE.MeshBasicMaterial {
    if (!(source instanceof THREE.MeshStandardMaterial || source instanceof THREE.MeshBasicMaterial)) return this.material;
    const key = [source.map?.uuid, source.color.getHex(), source.vertexColors, source.alphaMap?.uuid, source.alphaTest].join('/');
    let ink = this.bankInks.get(key);
    if (!ink) {
      ink = new THREE.MeshBasicMaterial({ color: source.color, map: source.map, vertexColors: source.vertexColors,
        alphaMap: source.alphaMap, alphaTest: source.alphaTest, side: THREE.DoubleSide, toneMapped: false });
      ink.onBeforeCompile = this.material.onBeforeCompile;
      this.bankInks.set(key, ink);
    }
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

  setCaptureConfig(intervalSec: number): void {
    const enabled = intervalSec > 0;
    if (this.enabled && !enabled) {
      this.invalidate();
      this.target.dispose();
      this.uniforms.uBankReflection!.value = null;
    }
    this.enabled = enabled;
    this.captureInterval = intervalSec > 0 ? intervalSec : CAPTURE_INTERVAL;
    if (enabled) this.uniforms.uBankReflection!.value = this.target.texture;
  }

  render(renderer: THREE.WebGLRenderer, main: THREE.OrthographicCamera, elapsedSec: number): void {
    if (!this.enabled || !this.wetTiles.length || !this.candidates.size) return;
    const fog = this.terrain.fogTexture;
    const pixels = fog.image.data as Uint8Array;
    if (fog.version !== this.lastFogVersion) {
      this.lastFogVersion = fog.version;
      for (const tile of this.capturedFogTiles) {
        if (pixels[tile*4+2] !== 255) { this.invalidate(); break; }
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
    for (const subject of this.active) {
      for (const pair of this.candidates.get(subject) ?? []) pair.copy.visible = false;
    }
    this.active.clear();
    this.capturedFogTiles.clear();
    this.mainProjection.multiplyMatrices(main.projectionMatrix, main.matrixWorldInverse);
    const sameWater = fog.version === this.waterFogVersion && this.mainProjection.equals(this.waterView);
    if (!sameWater) {
      this.waterFogVersion = fog.version;
      this.waterView.copy(this.mainProjection);
      this.seenWater.fill(0);
      this.frustum.setFromProjectionMatrix(this.mainProjection);
      this.wetExtent.makeEmpty();
      for (const { index, center } of this.wetTiles) {
        if (pixels[index*4+2] !== 255) continue;
        this.tileSphere.center.copy(center);
        if (!this.frustum.intersectsSphere(this.tileSphere)) continue;
        this.seenWater[index] = 1;
        this.wetExtent.min.x = Math.min(this.wetExtent.min.x, center.x - 0.5);
        this.wetExtent.max.x = Math.max(this.wetExtent.max.x, center.x - 0.5);
        this.wetExtent.min.y = Math.min(this.wetExtent.min.y, center.z - 0.5);
        this.wetExtent.max.y = Math.max(this.wetExtent.max.y, center.z - 0.5);
      }
    }
    if (this.wetExtent.isEmpty()) return;

    const { width, height } = this.map;
    main.getWorldDirection(this.direction);
    this.direction.y *= -1;
    for (const [subject, existing] of this.candidates) {
      if (subject.state !== FogState.VISIBLE || !subject.root.visible || !this.touchesVisibleWater(subject)) continue;
      const copies = existing ?? this.makeCopies(subject);
      if (!copies.length) continue;
      if (!existing) this.candidates.set(subject, copies);
      if (!this.syncCopies(subject, copies)) continue;
      this.active.add(subject);
      // If a previously seen crown, buttress, etc. loses sight, retire its old silhouette immediately.
      const { min, max } = this.bankBox;
      for (let row = Math.max(0,Math.floor(min.z)); row <= Math.min(height-1,Math.floor(max.z)); row++) {
        for (let col = Math.max(0,Math.floor(min.x)); col <= Math.min(width-1,Math.floor(max.x)); col++) {
          const tile = row*width+col;
          if (pixels[tile*4+2] === 255) this.capturedFogTiles.add(tile);
        }
      }
    }
    if (!this.active.size) return;
    // MapScenery supplies detached, fixed-matrix bank props; gameplay actors are parented.
    // Reuse only an identical, purely static bank. A ship entering view, a moving camera,
    // changing visibility or an animated actor still captures the normal live pass.
    let sameBank = hadCapture && sameWater && this.staticBanks.size === this.active.size;
    for (const subject of this.active) {
      if (!this.staticBanks.has(subject) || subject.root.parent || subject.root.matrixAutoUpdate) sameBank = false;
    }
    if (sameBank) {
      this.uniforms.uReflectionStrength!.value = 1;
      return;
    }
    this.staticBanks.clear();
    for (const subject of this.active) {
      if (subject.root.parent || subject.root.matrixAutoUpdate) {
        this.staticBanks.clear();
        break;
      }
      this.staticBanks.add(subject);
    }
    this.aim(main);
    const captureHeight = THREE.MathUtils.clamp(Math.round(320*(main.top-main.bottom)/(main.right-main.left)), 96, 320);
    if (this.target.height !== captureHeight) this.target.setSize(320,captureHeight);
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

  dispose(): void {
    this.invalidate();
    this.uniforms.uBankReflection!.value = null;
    this.active.clear();
    for (const copies of this.candidates.values()) {
      for (const { copy } of copies ?? []) if (copy instanceof THREE.InstancedMesh) copy.dispose();
    }
    this.candidates.clear();
    this.bounds.clear();
    this.capturedFogTiles.clear();
    this.scene.clear();
    this.target.dispose();
    for (const ink of this.bankInks.values()) ink.dispose();
    this.bankInks.clear();
    this.material.dispose();
  }
}
