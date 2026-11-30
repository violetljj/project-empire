import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import { isModelMesh } from '../assets/model-nodes.js';
import type { ShadowActor } from './render-budget.js';
import { isLiveOnlySunCaster, isResourceSunCaster, isStaticSunCaster, shadowCasterGeometry } from './shadow-geometry.js';

type ShadowRender = THREE.WebGLShadowMap['render'];
type Reason = 'initial' | 'projection' | 'caster-changed' | 'caster-removed' | 'caster-settled';
const SETTLE_MS = 450;
const VALIDATE_MS = 150;
const ADD_BATCH_MS = 3000;
const REMOVE_BATCH_MS = 1000;
const ADD_BATCH_SIZE = 12;
const STATIC_MATRIX_TOLERANCE = Math.fround(0.025);
const keepDepth = () => {};

interface Caster {
  mesh: THREE.Mesh;
  actor?: ShadowActor;
  matrix: THREE.Matrix4;
  geometry: THREE.BufferGeometry;
  position: THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
  index: THREE.BufferAttribute | null;
  positionVersion: number;
  indexVersion: number;
  drawStart: number;
  drawCount: number;
  side: THREE.Side;
  quietSince: number;
  observations: number;
  bake: number;
  seen: number;
  instances?: { version: number; count: number; members: THREE.Matrix4[] };
}

function sameStaticMatrix(a: THREE.Matrix4, b: THREE.Matrix4): boolean {
  // Wind can flex an intact tree crown by less than a shadow texel without changing cast depth.
  const ae = a.elements, be = b.elements;
  for (let i = 0; i < 16; i++) if (Math.abs(ae[i]! - be[i]!) > STATIC_MATRIX_TOLERANCE) return false;
  return true;
}

function instanceCell(value: number): number {
  return Math.round(value / (2 * STATIC_MATRIX_TOLERANCE));
}

function alignInstanceMembers(anchors: THREE.Matrix4[], members: THREE.Matrix4[]): THREE.Matrix4[] | undefined {
  if (anchors.length !== members.length) return;
  const cells = new Map<string, THREE.Matrix4[]>();
  for (const matrix of anchors) {
    const key = `${instanceCell(matrix.elements[12]!)},${instanceCell(matrix.elements[14]!)}`;
    const cell = cells.get(key);
    if (cell) cell.push(matrix);
    else cells.set(key, [matrix]);
  }
  // A sub-tolerance move can cross a cell boundary. Use nearby keys to find
  // candidates and compare all matrix elements against their original poses.
  const aligned: THREE.Matrix4[] = [];
  member: for (const matrix of members) {
    const x = instanceCell(matrix.elements[12]!), z = instanceCell(matrix.elements[14]!);
    for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
      const cell = cells.get(`${x+dx},${z+dz}`);
      if (!cell) continue;
      const index = cell.findIndex(anchor => sameStaticMatrix(anchor, matrix));
      if (index < 0) continue;
      aligned.push(cell[index]!);
      cell[index] = cell[cell.length - 1]!;
      cell.pop();
      continue member;
    }
    return;
  }
  return aligned;
}

function hasActorFog(object: THREE.Object3D): object is ShadowActor & { fog: NonNullable<ShadowActor['fog']> } {
  return 'matrixVersion' in object && 'fog' in object && !!object.fog;
}

/** r175's native sun pass recursively visits every bone, including on fully baked and
 * contact-only actors. Index renderable descendants in native preorder. Visibility,
 * layers, depth materials, skinning and frustum tests still use the actual objects. */
class ShadowBranch {
  private readonly parts: THREE.Object3D[] = [];
  // Jump past descendants when their drawable ancestor is submitted to native Three.
  private readonly end: number[] = [];
  private readonly watched: THREE.Object3D[] = [];
  private readonly draw: THREE.Object3D[] = [];
  private original?: THREE.Object3D[];
  private dirty = true;
  private readonly invalidate = () => { this.dirty = true; };

  constructor(private readonly root: ShadowActor, private readonly release: () => void) {
    root.addEventListener('removed', this.dispose);
  }

  private index(node: THREE.Object3D): void {
    node.addEventListener('childadded', this.invalidate);
    node.addEventListener('childremoved', this.invalidate);
    this.watched.push(node);
    const part = isModelMesh(node) || 'isLine' in node || 'isPoints' in node;
    const slot = this.parts.length;
    if (part) this.parts.push(node);
    for (const child of node.children) this.index(child);
    if (part) this.end[slot] = this.parts.length;
  }

  compact(layers: THREE.Layers): void {
    if (this.dirty) {
      this.unwatch();
      this.index(this.root);
      this.dirty = false;
    }
    for (let i = 0; i < this.parts.length;) {
      const part = this.parts[i++]!;
      if (!part.castShadow || !part.visible || !part.layers.test(layers)) continue;
      let parent = part.parent;
      while (parent && parent !== this.root && parent.visible) parent = parent.parent;
      if (parent !== this.root) continue;
      this.draw.push(part);
      i = this.end[i - 1]!;
    }
    this.original = this.root.children;
    this.root.children = this.draw;
  }

  restore(): void {
    if (this.original) this.root.children = this.original;
    this.original = undefined;
    this.draw.length = 0;
  }

  private unwatch(): void {
    for (const node of this.watched) {
      node.removeEventListener('childadded', this.invalidate);
      node.removeEventListener('childremoved', this.invalidate);
    }
    this.parts.length = this.end.length = this.watched.length = 0;
  }

  readonly dispose = (): void => {
    this.restore();
    this.unwatch();
    this.root.removeEventListener('removed', this.dispose);
    this.release();
  };
}

/** The cached pass owns light-space membership. Beauty batches remain free to
 * compact, reorder and cull their draw lists without changing that membership. */
export class StaticShadowCache {
  private target?: THREE.WebGLRenderTarget;
  private readonly casters = new WeakMap<THREE.Mesh, Caster>();
  private readonly baked: Caster[] = [];
  private readonly settled: Caster[] = [];
  private readonly newcomers: Caster[] = [];
  private bake = 0;
  private observation = 0;
  private retained = 0;
  private readonly pendingOwners = new Set<THREE.Object3D>();
  private readonly stationary: THREE.Mesh[] = [];
  private readonly aliases: THREE.Mesh[] = [];
  private readonly masonry = new Set<THREE.BufferGeometry>();
  private readonly mobile: THREE.Mesh[] = [];
  private readonly renderedMobile = new Set<THREE.Mesh>();
  private readonly reveal = new Set<ShadowActor>();
  private readonly fogHidden: ShadowActor[] = [];
  private readonly unmask: THREE.Mesh[] = [];
  private readonly swapped: THREE.Mesh[] = [];
  private readonly branches = new Map<ShadowActor, ShadowBranch>();
  private readonly compacted: ShadowBranch[] = [];
  private readonly originalGeometry: THREE.BufferGeometry[] = [];
  private readonly originalMaterial: THREE.Mesh['material'][] = [];
  private readonly projection = new THREE.Matrix4();
  private readonly instanceWorld = new THREE.Matrix4();
  private readonly sphere = new THREE.Sphere();
  private readonly actorMatrices = new WeakMap<ShadowActor, number>();
  private readonly actorSphere = new THREE.Sphere();
  private readonly staticScene = new THREE.Scene();
  private readonly staticBatches = new Map<string, THREE.InstancedMesh>();
  private readonly uploadedAnchors = new WeakMap<THREE.InstancedMesh, THREE.Matrix4[]>();
  private readonly reflection = new THREE.Matrix4().makeScale(-1, 1, 1);
  private readonly batchBuffers = new Set<THREE.InstancedMesh>();
  private readonly depthInks = new Map<THREE.Side, THREE.MeshBasicMaterial>();
  private readonly resourceDepthSurface = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  private reason?: Reason = 'initial';
  private lastReason: Reason | 'observing' = 'initial';
  private projected = false;
  private observed = false;
  private lastMobile = false;
  private casterChanged = false;
  private hits = 0;
  private rebuilds = 0;
  private now = -Infinity;
  private observeDue = Infinity;
  private addDue = Infinity;
  private removeDue = Infinity;
  private layers = new THREE.Layers();
  private updatedHiddenActor?: ShadowActor;

  constructor(private readonly renderer: THREE.WebGLRenderer, private readonly scene: THREE.Scene,
    private readonly sun: THREE.DirectionalLight, private readonly actorBatches = false) {}

  getStats(): Readonly<{ hits: number; rebuilds: number; hitRate: number; lastReason: string }> {
    const passes = this.hits + this.rebuilds;
    return { hits: this.hits, rebuilds: this.rebuilds, hitRate: passes ? this.hits / passes : 0, lastReason: this.lastReason };
  }

  invalidateProjection(): void { this.reason = 'projection'; }

  private inLight(geometry: THREE.BufferGeometry, world: THREE.Matrix4): boolean {
    if (!geometry.boundingSphere) geometry.computeBoundingSphere();
    return this.sun.shadow.getFrustum().intersectsSphere(this.sphere.copy(geometry.boundingSphere!).applyMatrix4(world));
  }

  private sameInstanceOrder(mesh: THREE.InstancedMesh, geometry: THREE.BufferGeometry, anchors: THREE.Matrix4[]): boolean {
    let count = 0;
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, this.instanceWorld);
      this.instanceWorld.premultiply(mesh.matrixWorld);
      if (!this.inLight(geometry, this.instanceWorld)) continue;
      const anchor = anchors[count++];
      if (!anchor || !sameStaticMatrix(anchor, this.instanceWorld)) return false;
    }
    return count === anchors.length;
  }

  private instanceMembers(mesh: THREE.InstancedMesh, geometry: THREE.BufferGeometry): THREE.Matrix4[] {
    const members: THREE.Matrix4[] = [];
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, this.instanceWorld);
      this.instanceWorld.premultiply(mesh.matrixWorld);
      if (this.inLight(geometry, this.instanceWorld)) members.push(this.instanceWorld.clone());
    }
    return members;
  }

  private observe(mesh: THREE.Mesh, geometry: THREE.BufferGeometry, side: THREE.Side, initialScenery: boolean, actor?: ShadowActor): boolean {
    let record = this.casters.get(mesh);
    const position = geometry.getAttribute('position');
    const positionVersion = position instanceof THREE.InterleavedBufferAttribute ? position.data.version : position.version;
    const index = geometry.index, indexVersion = index?.version ?? -1;
    const { start: drawStart, count: drawCount } = geometry.drawRange;
    const changed = !record || record.geometry !== geometry || record.side !== side || !sameStaticMatrix(record.matrix, mesh.matrixWorld) ||
      record.position !== position || record.index !== index || record.positionVersion !== positionVersion ||
      record.indexVersion !== indexVersion ||
      record.drawStart !== drawStart || record.drawCount !== drawCount;
    let instances = record?.instances, membershipChanged = false;
    if (mesh instanceof THREE.InstancedMesh) {
      const { version } = mesh.instanceMatrix;
      // Versions are a hint to re-read the active range. Order and unused
      // capacity are irrelevant to depth. Only light-visible transforms count.
      if (changed || this.reason === 'projection' || instances?.version !== version || instances.count !== mesh.count) {
        let members = instances?.members;
        if (!members || !this.sameInstanceOrder(mesh, geometry, members)) {
          const current = this.instanceMembers(mesh, geometry);
          const aligned = members && alignInstanceMembers(members, current);
          membershipChanged = !aligned;
          members = aligned ?? current;
        }
        instances = { version, count: mesh.count, members };
      }
      if (!instances.members.length) return false;
    }
    if (changed || membershipChanged) {
      this.casterChanged = true;
      if (record?.bake === this.bake) this.reason ??= 'caster-changed';
      record = { mesh, actor, matrix: mesh.matrixWorld.clone(), geometry, position, index, positionVersion, indexVersion, side,
        drawStart, drawCount, quietSince: this.now - (initialScenery ? SETTLE_MS : 0),
        observations: initialScenery ? 2 : 1, bake: -1, seen: -1, instances };
      this.casters.set(mesh, record);
    } else {
      record!.instances = instances;
      record!.observations++;
    }
    const quietAt = record!.quietSince + SETTLE_MS;
    if (record!.observations < 2 || this.now < quietAt) {
      this.observeDue = Math.min(this.observeDue, quietAt);
      return false;
    }
    if (record!.seen !== this.observation) {
      record!.seen = this.observation;
      this.settled.push(record!);
      if (record!.bake === this.bake) {
        this.retained++;
        this.stationary.push(mesh);
      } else {
        this.newcomers.push(record!);
        if (this.pendingOwners.size < ADD_BATCH_SIZE) this.pendingOwners.add(actor ?? mesh);
      }
    }
    return true;
  }

  private scheduleBake(): void {
    if (this.reason) return;
    const removed = this.retained !== this.baked.length;
    if (removed) for (const caster of this.baked) {
      if (caster.seen === this.observation) continue;
      // A change of viewer or loss of vision must not leave hidden silhouettes in the atlas.
      if (caster.actor?.fog?.state !== undefined && caster.actor.fog.state !== FogState.VISIBLE) {
        this.reason = 'caster-removed';
        return;
      }
    }
    this.removeDue = removed ? Math.min(this.removeDue, this.now + REMOVE_BATCH_MS) : Infinity;
    if (removed && (!this.actorBatches || this.now >= this.removeDue)) {
      this.reason = 'caster-removed';
      return;
    }
    const added = this.pendingOwners.size;
    this.addDue = added ? Math.min(this.addDue, this.now + ADD_BATCH_MS) : Infinity;
    if (added && (!this.actorBatches || added >= ADD_BATCH_SIZE || this.now >= this.addDue)) {
      this.reason = 'caster-settled';
    }
  }

  private hasBakedStale(): boolean {
    for (const caster of this.baked) {
      const { mesh, actor } = caster;
      if (!mesh.castShadow || !mesh.parent ||
          (actor && (!actor.parent || actor.fog?.state !== FogState.VISIBLE)) ||
          !sameStaticMatrix(caster.matrix, mesh.matrixWorld)) return true;
    }
    return false;
  }

  private collect(object: THREE.Object3D, actor?: ShadowActor): void {
    if (this.actorBatches && hasActorFog(object)) {
      if (object.fog.state !== FogState.VISIBLE) {
        if (object.visible) this.fogHidden.push(object);
        return;
      }
      if (object.parent === this.scene && !this.sun.shadow.getFrustum().intersectsSphere(this.actorSphere.set(object.position, 14))) {
        return;
      }
      actor = object;
      if (object.fog.parts.length) {
        // EntityFrame disabled every tracked directional caster when it installed the contact stamp.
        // Independently attached effects remain in the native shadow traversal.
        if (object.contactShadowOnly) return;
        for (const part of object.fog.parts) {
          const mesh = part.mesh;
          if (!mesh.castShadow) continue;
          let hidden = !mesh.visible;
          for (let p = mesh.parent; !hidden && p && p !== object; p = p.parent) {
            if (!p.visible) hidden = true;
          }
          if (!hidden) this.collectMesh(mesh, object);
        }
        return;
      }
    } else if (!object.visible) return;

    if (object.castShadow && isModelMesh(object)) this.collectMesh(object, actor);
    for (const child of object.children) this.collect(child, actor);
  }

  private collectMesh(mesh: THREE.Mesh, actor?: ShadowActor): void {
    if (this.actorBatches && mesh instanceof THREE.InstancedMesh &&
        (mesh.name === 'Masonry' || mesh.name === 'Resource instances')) {
      this.aliases.push(mesh);
      return;
    }
    const known = isStaticSunCaster(mesh) || !!actor && this.masonry.has(mesh.geometry) && !isLiveOnlySunCaster(mesh);
    const canonical = !!actor && known;
    const masked = mesh.layers.mask === 0 && canonical;
    if (!masked && !mesh.layers.test(this.layers) || actor && !actor.visible && !canonical) return;
    if (actor && !actor.visible && actor !== this.updatedHiddenActor &&
        this.actorMatrices.get(actor) !== actor.matrixVersion) {
      // Only a branch whose transforms actually changed needs its culled poses restored.
      actor.updateWorldMatrix(true, true);
      this.actorMatrices.set(actor, actor.matrixVersion);
      this.updatedHiddenActor = actor;
    }
    const material = mesh.material;
    if (!Array.isArray(material) && !material.visible) return;
    const geometry = known ? shadowCasterGeometry(mesh) : mesh.geometry;
    const envelope = geometry !== mesh.geometry && isResourceSunCaster(mesh);
    // Compact scenery comes from a view-only stream without independent fog
    // ownership. Redraw it live rather than let absent slots leave cached depth.
    const compactScenery = mesh instanceof THREE.InstancedMesh && mesh.userData.fogState !== undefined;
    if (known && !compactScenery && !(mesh instanceof THREE.InstancedMesh) && !this.inLight(geometry, mesh.matrixWorld)) return;
    if (known && !compactScenery && geometry.hasAttribute('position') && !Array.isArray(material) && !mesh.customDepthMaterial &&
        !('isSkinnedMesh' in mesh) && !mesh.morphTargetInfluences?.length &&
        !(material.clipShadows && material.clippingPlanes?.length) &&
        (!material.alphaTest || envelope) && !material.alphaHash &&
        !('displacementMap' in material && material.displacementMap) && !('wireframe' in material && material.wireframe)) {
      const side = envelope ? THREE.DoubleSide : material.shadowSide ??
        (material.side === THREE.DoubleSide ? THREE.DoubleSide : material.side === THREE.FrontSide ? THREE.BackSide : THREE.FrontSide);
      // Authored scenery already present at the opening is settled. Actors and
      // later arrivals must prove their current pose has stopped changing.
      if (this.observe(mesh, geometry, side, !this.observed && !actor, actor)) return;
    }
    this.addMobile(mesh, actor, masked);
  }

  private addMobile(mesh: THREE.Mesh, actor: ShadowActor | undefined, masked: boolean): void {
    this.mobile.push(mesh);
    if (masked) this.unmask.push(mesh);
    if (actor && !actor.visible) this.reveal.add(actor);
  }

  private staticBatch(key: string, geometry: THREE.BufferGeometry, ink: THREE.MeshBasicMaterial, count: number): THREE.InstancedMesh {
    let mesh = this.staticBatches.get(key);
    if (!mesh || mesh.instanceMatrix.count < count) {
      const capacity = 2 ** Math.ceil(Math.log2(Math.max(4, count)));
      mesh = new THREE.InstancedMesh(geometry, ink, capacity);
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      const attribute = mesh.instanceMatrix;
      attribute.onUpload(() => attribute.clearUpdateRanges());
      mesh.castShadow = true;
      mesh.frustumCulled = false;
      this.staticBatches.set(key, mesh);
      this.uploadedAnchors.set(mesh, []);
      this.batchBuffers.add(mesh);
    }
    mesh.count = count;
    return mesh;
  }

  private stageBatch(key: string, caster: Caster, ink: THREE.MeshBasicMaterial, anchors: THREE.Matrix4[],
    mirrored: boolean, layers: number): void {
    if (!anchors.length) return;
    const mesh = this.staticBatch(key, caster.geometry, ink, anchors.length);
    if (mirrored) mesh.matrixWorld.copy(this.reflection);
    mesh.layers.mask = layers;
    const uploaded = this.uploadedAnchors.get(mesh)!;
    let first = anchors.length, last = -1;
    for (let i = 0; i < anchors.length; i++) {
      // Observations replace changed matrices; a baked anchor is never mutated in place.
      const anchor = anchors[i]!;
      if (uploaded[i] === anchor) continue;
      mesh.setMatrixAt(i, mirrored ? this.instanceWorld.multiplyMatrices(this.reflection, anchor) : anchor);
      uploaded[i] = anchor;
      first = Math.min(first, i);
      last = i;
    }
    uploaded.length = anchors.length;
    if (last >= first) {
      mesh.instanceMatrix.addUpdateRange(first * 16, (last - first + 1) * 16);
      mesh.instanceMatrix.needsUpdate = true;
    }
    this.staticScene.add(mesh);
  }

  private rebuildStatic(native: ShadowRender, lights: THREE.Light[], camera: THREE.Camera): void {
    const shadow = this.sun.shadow, live = shadow.map;
    if (!this.actorBatches) {
      shadow.map = this.target!;
      try { this.drawNative(native, lights, camera, this.mobile, this.stationary, false); }
      finally { shadow.map = live; }
      this.commitBake();
      return;
    }
    // If every baked caster survived, an opaque depth test against the existing atlas
    // gives precisely the same minimum at each texel as clearing and drawing everyone.
    const appendOnly = this.reason === 'caster-settled' && this.removeDue === Infinity && this.baked.length > 0;
    const clear = this.renderer.clear;
    const groups = new Map<string, { caster: Caster; matrices: THREE.Matrix4[] }>();
    for (const caster of appendOnly ? this.newcomers : this.settled) {
      const key = caster.geometry.id + '/' + caster.side;
      let group = groups.get(key);
      if (!group) groups.set(key, group = { caster, matrices: [] });
      if (caster.instances) {
        for (const matrix of caster.instances.members) group.matrices.push(matrix);
      } else group.matrices.push(caster.matrix);
    }
    try {
      for (const [key, { caster, matrices }] of groups) {
        let ink = this.depthInks.get(caster.side);
        if (!ink) {
          ink = new THREE.MeshBasicMaterial();
          ink.shadowSide = caster.side;
          this.depthInks.set(caster.side, ink);
        }
        // Three selects front-face winding per draw from the object's matrixWorld.
        // Factor the same reflection out of every mirrored instance: R * (R * M) = M.
        const ordinary: THREE.Matrix4[] = [], mirrored: THREE.Matrix4[] = [];
        for (const matrix of matrices) {
          if (matrix.determinant() < 0) mirrored.push(matrix);
          else ordinary.push(matrix);
        }
        this.stageBatch(key, caster, ink, ordinary, false, camera.layers.mask);
        this.stageBatch(key + '/mirrored', caster, ink, mirrored, true, camera.layers.mask);
      }
      shadow.map = this.target!;
      if (appendOnly) this.renderer.clear = keepDepth;
      this.renderer.shadowMap.needsUpdate = true;
      native(lights, this.staticScene, camera);
    } finally {
      this.renderer.clear = clear;
      shadow.map = live;
      this.staticScene.clear();
    }
    this.commitBake();
  }

  private commitBake(): void {
    this.bake++;
    this.baked.length = 0;
    for (const caster of this.settled) {
      caster.bake = this.bake;
      this.baked.push(caster);
    }
    this.addDue = this.removeDue = Infinity;
    this.rebuilds++;
  }

  /** Both targets are single-sample RGBA8 with matching depth renderbuffers. */
  private readonly copyStaticDepth = (): void => {
    const live = this.sun.shadow.map!;
    const gl = this.renderer.getContext() as WebGL2RenderingContext;
    const source = this.renderer.properties.get(this.target!) as { __webglFramebuffer?: WebGLFramebuffer } | undefined;
    const dest = this.renderer.properties.get(live) as { __webglFramebuffer?: WebGLFramebuffer } | undefined;
    if (!source?.__webglFramebuffer || !dest?.__webglFramebuffer) return;
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, source.__webglFramebuffer);
    try {
      gl.blitFramebuffer(0, 0, live.width, live.height, 0, 0, live.width, live.height,
        gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST);
    } finally { gl.bindFramebuffer(gl.READ_FRAMEBUFFER, dest.__webglFramebuffer); }
  };

  private drawNative(native: ShadowRender, lights: THREE.Light[], camera: THREE.Camera,
    hidden: readonly THREE.Mesh[], proxies: readonly THREE.Mesh[], useCache: boolean): void {
    const clear = this.renderer.clear;
    for (const mesh of this.aliases) mesh.castShadow = false;
    for (const mesh of hidden) mesh.castShadow = false;
    for (const actor of this.reveal) actor.visible = true;
    for (const actor of this.fogHidden) actor.visible = false;
    for (const mesh of this.unmask) mesh.layers.mask = this.layers.mask;
    for (const mesh of proxies) {
      const geometry = shadowCasterGeometry(mesh);
      if (geometry === mesh.geometry) continue;
      this.swapped.push(mesh);
      this.originalGeometry.push(mesh.geometry);
      this.originalMaterial.push(mesh.material);
      if (isResourceSunCaster(mesh)) mesh.material = this.resourceDepthSurface;
      mesh.geometry = geometry;
    }
    if (useCache) this.renderer.clear = this.copyStaticDepth;
    this.renderer.shadowMap.needsUpdate = true;
    try {
      if (this.actorBatches) for (const root of this.scene.children) {
        if (!root.visible || !hasActorFog(root)) continue;
        let branch = this.branches.get(root);
        if (!branch) {
          branch = new ShadowBranch(root, () => this.branches.delete(root));
          this.branches.set(root, branch);
        }
        this.compacted.push(branch);
        branch.compact(camera.layers);
      }
      native(lights, this.scene, camera);
    }
    finally {
      for (const branch of this.compacted) branch.restore();
      this.compacted.length = 0;
      this.renderer.clear = clear;
      for (let i = 0; i < this.swapped.length; i++) {
        this.swapped[i]!.geometry = this.originalGeometry[i]!;
        this.swapped[i]!.material = this.originalMaterial[i]!;
      }
      this.swapped.length = this.originalGeometry.length = this.originalMaterial.length = 0;
      for (const mesh of this.unmask) mesh.layers.mask = 0;
      for (const actor of this.fogHidden) actor.visible = true;
      for (const actor of this.reveal) actor.visible = false;
      for (const mesh of hidden) mesh.castShadow = true;
      for (const mesh of this.aliases) mesh.castShadow = true;
    }
  }

  readonly render = (native: ShadowRender, lights: THREE.Light[], scene: THREE.Scene, camera: THREE.Camera): void => {
    const map = this.renderer.shadowMap;
    if (!map.enabled) return;
    const requested = map.autoUpdate || map.needsUpdate;
    if (scene !== this.scene || lights.length !== 1 || lights[0] !== this.sun || map.type !== THREE.PCFSoftShadowMap) {
      if (requested) native(lights, scene, camera);
      return;
    }
    // Offscreen actors can lose fog visibility or be removed without the
    // beauty renderer requesting a pass. Audit at shadow cadence even at rest.
    const now = performance.now();
    if (!requested && (!this.actorBatches || (this.reason !== 'projection' && now - this.now < VALIDATE_MS))) return;
    const shadow = this.sun.shadow;
    const { x, y } = shadow.mapSize;
    shadow.updateMatrices(this.sun);
    if (!this.projected || !this.projection.equals(shadow.matrix)) {
      if (this.projected) this.invalidateProjection();
      this.projection.copy(shadow.matrix);
      this.projected = true;
    }
    if (shadow.map && (shadow.map.width !== x || shadow.map.height !== y)) {
      shadow.map.dispose();
      shadow.map = null;
    }
    if (!requested && !this.reason && now < Math.min(this.observeDue, this.addDue, this.removeDue) &&
        this.baked.length > 0 && shadow.map && !this.hasBakedStale()) {
      this.now = now;
      return;
    }
    this.now = now;
    this.casterChanged = false;
    this.observation++;
    this.retained = 0;
    this.observeDue = Infinity;
    this.layers = camera.layers;
    try {
      if (this.actorBatches) for (const mesh of scene.children) {
        if (mesh instanceof THREE.InstancedMesh && mesh.name === 'Masonry') this.masonry.add(mesh.geometry);
      }
      this.collect(scene);
      this.observed = true;
      this.scheduleBake();
      const useCache = this.settled.length > 0;
      if (useCache && (!this.target || this.target.width !== x || this.target.height !== y)) {
        if (this.target) this.invalidateProjection();
        this.target?.dispose();
        this.target = new THREE.WebGLRenderTarget(x, y, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
        this.target.texture.name = 'Stationary sunlight depth';
        this.reason ??= 'projection';
      }
      const needsBake = useCache && !!this.reason;
      const invalid = !useCache && this.baked.length > 0 || this.reason === 'projection';
      for (const caster of this.newcomers) {
        if (needsBake) this.stationary.push(caster.mesh);
        else this.addMobile(caster.mesh, caster.actor, !!caster.actor && caster.mesh.layers.mask === 0);
      }
      if (!requested && !this.casterChanged && !needsBake && !invalid && shadow.map &&
          this.mobile.length === this.renderedMobile.size && this.mobile.every(mesh => this.renderedMobile.has(mesh))) return;
      if (needsBake) {
        this.rebuildStatic(native, lights, camera);
        this.lastReason = this.reason!;
      } else if (useCache) this.hits++;
      else {
        this.lastReason = this.baked.length ? this.reason ?? 'caster-removed' : 'observing';
        this.baked.length = 0;
        this.bake++;
        this.addDue = this.removeDue = Infinity;
      }
      if (!useCache || this.reason || this.mobile.length || this.lastMobile || !shadow.map) {
        this.drawNative(native, lights, camera, this.stationary, this.mobile, useCache);
      }
      else map.needsUpdate = false;
      this.reason = useCache ? undefined : 'initial';
      this.lastMobile = this.mobile.length > 0;
      this.renderedMobile.clear();
      for (const mesh of this.mobile) this.renderedMobile.add(mesh);
    } finally {
      this.settled.length = this.newcomers.length = 0;
      this.pendingOwners.clear();
      this.reveal.clear();
      this.masonry.clear();
      this.updatedHiddenActor = undefined;
      this.stationary.length = this.aliases.length = this.mobile.length = this.unmask.length = this.fogHidden.length = 0;
    }
  };

  reset(): void {
    this.target?.dispose();
    this.target = undefined;
    this.baked.length = 0;
    this.bake++;
    this.renderedMobile.clear();
    this.reason = 'initial';
    this.lastReason = 'initial';
    this.projected = this.lastMobile = false;
    this.now = -Infinity;
    this.observeDue = this.addDue = this.removeDue = Infinity;
  }

  dispose(): void {
    this.reset();
    for (const branch of this.branches.values()) branch.dispose();
    for (const mesh of this.batchBuffers) mesh.dispose();
    this.batchBuffers.clear();
    this.staticBatches.clear();
    this.resourceDepthSurface.dispose();
    for (const ink of this.depthInks.values()) ink.dispose();
    this.depthInks.clear();
  }
}
