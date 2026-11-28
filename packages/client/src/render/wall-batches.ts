import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import type { FogSubject } from './scenery-fog.js';
import { swatchBases } from './entity-variety.js';
import { surfaceOrigins } from './entity-death-fx.js';
import type { EntityGroup } from './render-budget.js';

interface ActorNode {
  root: EntityGroup;
  model: THREE.Group;
  fog: FogSubject;
  entity: EntityRenderState;
  motion: { mixer: THREE.AnimationMixer | null };
}
interface ActorPart {
  node: ActorNode;
  source: THREE.Mesh;
  ink: THREE.MeshStandardMaterial;
  layers: number;
  eligible: boolean;
  inFrame: boolean;
  worldBounds?: THREE.Box3;
  boundsVersion: number;
  viewVersion: number;
  matrixVersion: number;
  batch: Batch;
}
interface Batch {
  key: string;
  geometry: THREE.BufferGeometry;
  material: THREE.MeshStandardMaterial;
  dynamic: boolean;
  castsShadow: boolean;
  coloured: boolean;
  parts: ActorPart[];
  mesh?: THREE.InstancedMesh;
  dirty: boolean;
}

// After a hit or construction, EntitySurface can retain a private copy of the
// intact material. Rejoin only after its tint, clipping and fade have all cleared.
function sameSurface(mat: THREE.Material | THREE.Material[], base: THREE.MeshStandardMaterial): boolean {
  return mat === base || (mat instanceof THREE.MeshStandardMaterial && mat.map === base.map &&
    mat.onBeforeCompile === base.onBeforeCompile && mat.clippingPlanes === base.clippingPlanes &&
    mat.transparent === base.transparent && mat.depthWrite === base.depthWrite && mat.opacity === base.opacity &&
    mat.alphaTest === base.alphaTest && mat.alphaMap === base.alphaMap &&
    mat.color.equals(base.color) && mat.emissive.equals(base.emissive) && mat.emissiveIntensity === base.emissiveIntensity);
}

function visibleInModel(source: THREE.Object3D, model: THREE.Object3D): boolean {
  for (let part: THREE.Object3D | null = source; part; part = part.parent) {
    if (!part.visible) return false;
    if (part === model) return true;
  }
  return false;
}

// A scaled chest and rotated arm can shear a rigid mesh. The cofactor gives the
// exact normal direction for positive determinants, preserving Three's tangent transform.
function poseMaterial(source: THREE.MeshStandardMaterial): THREE.MeshStandardMaterial {
  const material = source.clone();
  material.customProgramCacheKey = () => source.customProgramCacheKey() + '/rigid-pose';
  material.onBeforeCompile = (shader, renderer) => {
    source.onBeforeCompile(shader, renderer);
    shader.vertexShader = shader.vertexShader.replace('#include <defaultnormal_vertex>', `#include <defaultnormal_vertex>
      mat3 pose = mat3(instanceMatrix);
      transformedNormal = normalMatrix * (cross(pose[1],pose[2])*objectNormal.x +
        cross(pose[2],pose[0])*objectNormal.y + cross(pose[0],pose[1])*objectNormal.z);
      #ifdef FLIP_SIDED
        transformedNormal = -transformedNormal;
      #endif`);
  };
  return material;
}

/** Instance repeated masonry and rigid equipment while the source objects keep their poses and reflections. */
export class WallBatches {
  private readonly byRoot = new Map<THREE.Group, ActorPart[]>();
  private readonly batches = new Map<string, Batch>();
  private readonly repeated = new Set<Batch>();
  private readonly poseMaterials = new Map<THREE.MeshStandardMaterial, THREE.MeshStandardMaterial>();
  private readonly unbatched = new THREE.Group();
  private beautyFrustum: THREE.Frustum | null = null;
  private viewVersion = 0;

  constructor(private readonly scene: THREE.Scene, private readonly compileBeauty?: (root: THREE.Object3D) => void) {}

  track(node: ActorNode): void {
    this.untrack(node.root);
    // Trees and deposits also have moving rigid parts (wind, felling, depletion).
    const dynamic = node.entity.kind === 'resource' || node.entity.kind === 'unit' && !!node.motion.mixer;
    // Doors swing and crops change shape. Keep their bodies independent from their fixed trim.
    const masonry = node.entity.kind === 'building' && !node.motion.mixer &&
      !node.entity.defId.endsWith('_gate') && node.entity.defId !== 'farm';
    const batchBase = dynamic || masonry;
    if (!batchBase && node.entity.ownerId < 0) return;
    if (node.entity.kind === 'building') node.fog.root.updateWorldMatrix(true, true);
    const members: ActorPart[] = [];
    for (const { mesh: source, lit: slot, castsShadow } of node.fog.parts) {
      if (Array.isArray(slot)) continue;
      const lit = surfaceOrigins.get(slot) ?? slot;
      const gear = source.parent?.name.startsWith('Evolution_') === true;
      if (!gear && !batchBase) continue;
      if (node.entity.kind === 'building' && source.matrixWorld.determinant() <= 0) continue;
      if (!(lit instanceof THREE.MeshStandardMaterial) || lit.transparent || lit.opacity !== 1 || lit.alphaHash ||
          lit instanceof THREE.MeshPhysicalMaterial && lit.transmission > 0 ||
          source instanceof THREE.InstancedMesh || source instanceof THREE.SkinnedMesh || source.morphTargetInfluences?.length ||
          source.customDepthMaterial || source.customDistanceMaterial ||
          source.onBeforeRender !== THREE.Object3D.prototype.onBeforeRender || source.onBeforeShadow !== THREE.Object3D.prototype.onBeforeShadow ||
          lit.onBeforeRender !== THREE.Material.prototype.onBeforeRender || (!gear && !castsShadow)) continue;
      let parent = source.parent;
      while (parent && parent !== node.fog.root) parent = parent.parent;
      if (parent !== node.fog.root) continue;
      const moving = dynamic || gear && node.entity.kind === 'unit';
      const base = swatchBases.get(lit);
      const key = [source.geometry.id, base?.id ?? lit.id, !!base, moving, castsShadow, source.receiveShadow, source.layers.mask, source.renderOrder].join('/');
      let batch = this.batches.get(key);
      if (!batch) {
        batch = { key, geometry: source.geometry, material: lit, dynamic: moving, coloured: !!base, castsShadow, parts: [], dirty: true };
        this.batches.set(key, batch);
      }
      const part = { node, source, ink: lit, layers: source.layers.mask, eligible: false, inFrame: false,
        matrixVersion: -1, boundsVersion: -1, viewVersion: -1, batch };
      members.push(part);
      batch.parts.push(part);
      if (batch.parts.length === 2) this.repeated.add(batch);
      batch.dirty = true;
    }
    if (members.length) this.byRoot.set(node.root, members);
  }

  untrack(root: THREE.Group): void {
    const parts = this.byRoot.get(root);
    if (!parts) return;
    for (const part of parts) {
      const batch = part.batch;
      part.source.layers.mask = part.layers;
      batch.parts.splice(batch.parts.indexOf(part), 1);
      batch.dirty = true;
      if (batch.parts.length === 1) {
        this.repeated.delete(batch);
        const last = batch.parts[0]!;
        last.source.layers.mask = last.layers;
        last.eligible = false;
        if (batch.mesh) batch.mesh.visible = false;
      }
      if (!batch.parts.length) {
        batch.mesh?.removeFromParent().dispose();
        this.batches.delete(batch.key);
      }
    }
    this.byRoot.delete(root);
  }

  /** The scene's world matrices have already been updated for this frame. */
  frame(beautyFrustum: THREE.Frustum | null, viewChanged: boolean): void {
    if (viewChanged || this.beautyFrustum !== beautyFrustum) this.viewVersion++;
    this.beautyFrustum = beautyFrustum;
    this.repeated.forEach(this.updateBatch, this);
    if (this.unbatched.children.length) {
      try { this.compileBeauty!(this.unbatched); }
      finally { this.unbatched.clear(); }
    }
  }

  private updateBatch(batch: Batch): void {
    let count = 0, moved = false;
    for (const part of batch.parts) {
      const { node, source } = part;
      const eligible = node.root.visible && node.fog.root.visible && node.fog.state === FogState.VISIBLE &&
        (batch.dynamic ? node.entity.action !== 'dead' && source.matrixWorld.determinant() > 0 :
          (node.entity.constructionProgress ?? 1) >= 1 && node.entity.action !== 'dead') &&
        source.geometry === batch.geometry && source.castShadow === batch.castsShadow &&
        sameSurface(source.material, part.ink) && visibleInModel(source, node.fog.root);
      let inFrame = eligible;
      if (eligible && this.beautyFrustum && !batch.dynamic && source.frustumCulled) {
        // The actor bounds include its projected shadow and all its attached details.
        // A shadowless beauty pass only needs geometry that actually reaches the camera.
        if (!part.eligible || part.viewVersion !== this.viewVersion || part.boundsVersion !== node.root.matrixVersion) {
          const bounds = part.worldBounds ??= new THREE.Box3();
          if (part.boundsVersion !== node.root.matrixVersion) {
            if (!source.geometry.boundingBox) source.geometry.computeBoundingBox();
            bounds.copy(source.geometry.boundingBox!).applyMatrix4(source.matrixWorld);
            part.boundsVersion = node.root.matrixVersion;
          }
          inFrame = this.beautyFrustum.intersectsBox(bounds);
          part.viewVersion = this.viewVersion;
        } else {
          inFrame = part.inFrame;
        }
      }
      if (eligible !== part.eligible || inFrame !== part.inFrame) {
        part.eligible = eligible;
        part.inFrame = inFrame;
        batch.dirty = true;
      }
      if (eligible) {
        count++;
        moved ||= inFrame && node.root.matrixVersion !== part.matrixVersion;
      }
    }
    if (!batch.dirty && (!moved || count < 2)) return;
    const membershipChanged = batch.dirty;
    batch.dirty = false;
    if (count > 1 && (!batch.mesh || count > batch.mesh.instanceMatrix.count)) {
      // A first hit makes an actor leave this batch. Keep the standalone shader
      // on its actual shared source before the first damage flash needs a clone of it.
      if (!batch.mesh && this.compileBeauty && batch.parts[0]!.node.entity.kind !== 'resource') {
        this.unbatched.add(new THREE.Mesh(batch.geometry, batch.material));
      }
      batch.mesh?.removeFromParent().dispose();
      const source = batch.parts[0]!.source;
      const capacity = THREE.MathUtils.ceilPowerOfTwo(count);
      let material = batch.material;
      if (batch.dynamic || batch.coloured) {
        let pose = this.poseMaterials.get(material);
        if (!pose) {
          pose = poseMaterial(material);
          if (batch.coloured) pose.color.setRGB(1, 1, 1);
          this.poseMaterials.set(material, pose);
        }
        material = pose;
      }
      const mesh = new THREE.InstancedMesh(batch.geometry, material, capacity);
      mesh.name = batch.dynamic ? 'Rigid model parts' : 'Masonry';
      if (batch.dynamic) mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      mesh.frustumCulled = false; // WorldRenderer already culls each segment and its projected shadow.
      mesh.castShadow = batch.castsShadow;
      mesh.receiveShadow = source.receiveShadow;
      mesh.layers.mask = batch.parts[0]!.layers;
      mesh.renderOrder = source.renderOrder;
      batch.mesh = mesh;
      this.scene.add(mesh);
    }
    let instance = 0;
    for (const part of batch.parts) {
      const batched = count > 1 && part.eligible;
      // Layers exclude only this draw, so child effects and the reflection system can still follow the source.
      part.source.layers.mask = batched ? 0 : part.layers;
      if (batched && part.inFrame) {
        if (batch.coloured && membershipChanged) batch.mesh!.setColorAt(instance, part.ink.color);
        if (membershipChanged || part.matrixVersion !== part.node.root.matrixVersion) {
          batch.mesh!.setMatrixAt(instance, part.source.matrixWorld);
          part.matrixVersion = part.node.root.matrixVersion;
        }
        instance++;
      }
    }
    if (batch.mesh) {
      batch.mesh.count = instance;
      batch.mesh.visible = instance > 0;
      if (instance) batch.mesh.instanceMatrix.needsUpdate = true;
      if (membershipChanged && batch.mesh.instanceColor) batch.mesh.instanceColor.needsUpdate = true;
    }
  }

  dispose(): void {
    for (const batch of this.batches.values()) {
      for (const part of batch.parts) part.source.layers.mask = part.layers;
      batch.mesh?.removeFromParent().dispose();
    }
    this.byRoot.clear();
    this.batches.clear();
    this.repeated.clear();
    for (const material of this.poseMaterials.values()) material.dispose();
    this.poseMaterials.clear();
  }
}
