import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import { isResourceSunCaster, isStaticSunCaster, shadowCasterGeometry } from './shadow-geometry.js';

type ShadowRender = THREE.WebGLShadowMap['render'];
interface CasterState {
  matrix: THREE.Matrix4;
  geometry: THREE.BufferGeometry;
  material: THREE.Material;
  instances: number;
  movingUntil: number;
  lastStaticPass: number;
}

/** Store the packed colour depth AND the hardware depth of stationary casters.
 * The native Three depth shader can then depth-test moving silhouettes against
 * this copy, leaving all beauty receivers on the original single shadow sampler. */
export class StaticShadowCache {
  private target?: THREE.WebGLRenderTarget;
  private readonly stationary: THREE.Mesh[] = [];
  private readonly mobile: THREE.Mesh[] = [];
  private readonly swapped: THREE.Mesh[] = [];
  private readonly beauty: THREE.BufferGeometry[] = [];
  private readonly beautyMaterials: THREE.Material[] = [];
  private readonly resourceDepthSurface = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  private readonly casters = new WeakMap<THREE.Mesh, CasterState>();
  private pass = 0;
  private lastStaticCount = 0;
  private lastMobileCount = 0;
  private dirty = true;
  private now = 0;
  private viewLayers = new THREE.Layers();

  constructor(private readonly renderer: THREE.WebGLRenderer, private readonly scene: THREE.Scene,
    private readonly sun: THREE.DirectionalLight) {}

  invalidateProjection(): void { this.dirty = true; }

  private readonly classify = (object: THREE.Object3D): void => {
    if (!object.castShadow || !isModelMesh(object) || !object.layers.test(this.viewLayers)) return;
    const mesh = object;
    const material = mesh.material;
    if (!Array.isArray(material) && !material.visible) return;
    if (!isStaticSunCaster(mesh) || Array.isArray(material) ||
        material.clipShadows && material.clippingPlanes?.length) {
      this.mobile.push(mesh);
      return;
    }
    const instances = 'isInstancedMesh' in mesh ? (mesh as THREE.InstancedMesh).instanceMatrix.version : 0;
    let record = this.casters.get(mesh);
    if (!record) {
      record = { matrix: mesh.matrixWorld.clone(), geometry: mesh.geometry, material, instances,
        movingUntil: -Infinity, lastStaticPass: -2 };
      this.casters.set(mesh, record);
    } else {
      // Wind can flex an intact crown by less than a shadow texel. An opening
      // gate, falling trunk or sinking ruin leaves the cache until it settles.
      const previous = record.matrix.elements, current = mesh.matrixWorld.elements;
      let moved = false;
      for (let i = 0; i < 15; i++) {
        if (Math.abs(previous[i]! - current[i]!) > .025) { moved = true; break; }
      }
      if (moved || record.geometry !== mesh.geometry) {
        record.matrix.copy(mesh.matrixWorld);
        record.geometry = mesh.geometry;
        record.movingUntil = this.now + 450;
      }
      // Instanced arch bays / masonry update when visibility or membership changes.
      if (instances !== record.instances) { record.instances = instances; this.dirty = true; }
      if (record.material !== material) { record.material = material; this.dirty = true; }
    }
    if (record.movingUntil > this.now) this.mobile.push(mesh);
    else {
      this.dirty ||= record.lastStaticPass !== this.pass - 1;
      record.lastStaticPass = this.pass;
      this.stationary.push(mesh);
    }
    const depth = shadowCasterGeometry(mesh);
    if (depth !== mesh.geometry) {
      this.beauty.push(mesh.geometry);
      this.beautyMaterials.push(material);
      this.swapped.push(mesh);
      mesh.geometry = depth;
      // The closed envelope has no texture coordinates. Only the shadow pass drops the alpha cutout.
      if (isResourceSunCaster(mesh)) mesh.material = this.resourceDepthSurface;
    }
  };

  /** Both targets are single-sample RGBA8 with matching depth renderbuffers. */
  private readonly copyStaticDepth = (): void => {
    const live = this.sun.shadow.map!;
    const gl = this.renderer.getContext() as WebGL2RenderingContext;
    const source = this.renderer.properties.get(this.target!) as { __webglFramebuffer: WebGLFramebuffer };
    const dest = this.renderer.properties.get(live) as { __webglFramebuffer: WebGLFramebuffer };
    // Three has already bound live for both READ and DRAW. Only borrow READ,
    // and restore that exact binding before returning to renderer state tracking.
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, source.__webglFramebuffer);
    try {
      gl.blitFramebuffer(0, 0, live.width, live.height, 0, 0, live.width, live.height,
        gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST);
    } finally { gl.bindFramebuffer(gl.READ_FRAMEBUFFER, dest.__webglFramebuffer); }
  };

  readonly render = (native: ShadowRender, lights: THREE.Light[], scene: THREE.Scene, camera: THREE.Camera): void => {
    const map = this.renderer.shadowMap;
    if (!map.enabled || !map.autoUpdate && !map.needsUpdate) return;
    if (scene !== this.scene || lights.length !== 1 || lights[0] !== this.sun || map.type !== THREE.PCFSoftShadowMap) {
      native(lights, scene, camera);
      return;
    }
    const shadow = this.sun.shadow;
    this.pass++;
    this.now = performance.now();
    this.viewLayers = camera.layers;
    try {
      scene.traverseVisible(this.classify);
      this.dirty ||= this.lastStaticCount !== this.stationary.length || !shadow.map;
      if (!this.stationary.length) {
        native(lights, scene, camera);
      } else if (this.dirty || this.mobile.length || this.lastMobileCount) {
        const { x, y } = shadow.mapSize;
        if (!this.target || this.target.width !== x || this.target.height !== y) {
          this.target?.dispose();
          this.target = new THREE.WebGLRenderTarget(x, y, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
          this.target.texture.name = 'Stationary sunlight depth';
          this.dirty = true;
        }
        if (this.dirty) {
          const live = shadow.map;
          shadow.map = this.target;
          for (const mesh of this.mobile) mesh.castShadow = false;
          try { native(lights, scene, camera); }
          finally {
            shadow.map = live;
            for (const mesh of this.mobile) mesh.castShadow = true;
          }
        }
        for (const mesh of this.stationary) mesh.castShadow = false;
        map.needsUpdate = true;
        const clear = this.renderer.clear;
        this.renderer.clear = this.copyStaticDepth;
        try { native(lights, scene, camera); }
        finally {
          this.renderer.clear = clear;
          for (const mesh of this.stationary) mesh.castShadow = true;
        }
      } else { map.needsUpdate = false; }
      this.dirty = false;
      this.lastMobileCount = this.mobile.length;
      this.lastStaticCount = this.stationary.length;
    } finally {
      for (let i = 0; i < this.swapped.length; i++) {
        const mesh = this.swapped[i]!;
        mesh.geometry = this.beauty[i]!;
        mesh.material = this.beautyMaterials[i]!;
      }
      this.swapped.length = this.beauty.length = this.beautyMaterials.length = this.stationary.length = this.mobile.length = 0;
    }
  };

  dispose(): void {
    this.resourceDepthSurface.dispose();
    this.target?.dispose();
    this.target = undefined;
    this.dirty = true;
  }
}
