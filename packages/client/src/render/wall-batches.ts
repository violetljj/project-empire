import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { isModelMesh, isModelSkin } from '../assets/model-nodes.js';
import type { FogSubject } from './scenery-fog.js';
import { swatchBases } from './entity-variety.js';
import { surfaceOrigins } from './entity-death-fx.js';
import { EntityGroup } from './render-budget.js';
import { batchShaderKey, isStandardInk, poseMaterial, sameSurface, visibleInModel } from './actor-batch-materials.js';
import { InstancedSkinBatches } from './instanced-skin-batches.js';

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
  signVersion: number;
  positiveScale: boolean;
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

/** Instance repeated masonry and rigid equipment while the source objects keep their poses and reflections. */
export class WallBatches {
  private readonly byRoot = new Map<THREE.Group, ActorPart[]>();
  private readonly batches = new Map<string, Batch>();
  private readonly repeated = new Set<Batch>();
  private readonly poseMaterials = new Map<string, THREE.MeshStandardMaterial>();
  private readonly skins: InstancedSkinBatches;
  private readonly warmed = new Set<string>();
  private readonly unbatched = new THREE.Group();
  private beautyFrustum: THREE.Frustum | null = null;
  private viewVersion = 0;

  constructor(private readonly scene: THREE.Scene, private readonly compileBeauty?: (root: THREE.Object3D) => void) {
    this.skins = new InstancedSkinBatches(scene);
  }

  private batchMaterial(ink: THREE.MeshStandardMaterial, dynamic: boolean, coloured: boolean) {
    if (!dynamic && !coloured) return ink;
    const key = ink.id + '/' + coloured;
    let pose = this.poseMaterials.get(key);
    if (!pose) {
      pose = poseMaterial(ink);
      if (coloured) pose.color.setRGB(1, 1, 1);
      this.poseMaterials.set(key, pose);
    }
    return pose;
  }

  private rigidProbe(mesh: THREE.Mesh, ink: THREE.MeshStandardMaterial, dynamic: boolean, coloured: boolean, stage: THREE.Group) {
    const key = batchShaderKey(mesh, ink, [dynamic || coloured, coloured].join('/'));
    if (this.warmed.has(key)) return;
    this.warmed.add(key);
    const probe = new THREE.InstancedMesh(mesh.geometry, this.batchMaterial(ink, dynamic, coloured), 1);
    if (coloured) probe.setColorAt(0, ink.color);
    probe.receiveShadow = mesh.receiveShadow;
    stage.add(probe);
  }

  private standaloneProbe(mesh: THREE.Mesh, ink: THREE.MeshStandardMaterial, stage: THREE.Group) {
    const key = batchShaderKey(mesh, ink, 'standalone');
    if (this.warmed.has(key)) return;
    this.warmed.add(key);
    const probe = new THREE.Mesh(mesh.geometry, ink);
    probe.receiveShadow = mesh.receiveShadow;
    stage.add(probe);
  }

  private compileStage(stage: THREE.Group): void {
    if (!stage.children.length) return;
    try { this.compileBeauty?.(stage); }
    finally {
      for (const probe of stage.children) if (probe instanceof THREE.InstancedMesh) probe.dispose();
      stage.clear();
    }
  }

  /** Cover future models while the curtain is still opaque, including coloured foliage variants. */
  prewarmModel(root: THREE.Object3D, animated: boolean): void {
    if (!this.compileBeauty) return;
    const stage = new THREE.Group();
    root.traverse(mesh => {
      if (!isModelMesh(mesh) || !isStandardInk(mesh.material) ||
          mesh.material.transparent || mesh.morphTargetInfluences?.length) return;
      if (isModelSkin(mesh)) this.skins.prewarmModel(mesh, mesh.material, stage);
      else {
        this.standaloneProbe(mesh, mesh.material, stage);
        this.rigidProbe(mesh, mesh.material, animated, false, stage);
        this.rigidProbe(mesh, mesh.material, animated, true, stage);
      }
    });
    this.compileStage(stage);
  }

  prewarm(renderer?: THREE.WebGLRenderer): void {
    if (!this.compileBeauty) return;
    const stage = new THREE.Group();
    for (const batch of this.batches.values()) {
      this.standaloneProbe(batch.parts[0]!.source, batch.material, stage);
      this.rigidProbe(batch.parts[0]!.source, batch.material, batch.dynamic, batch.coloured, stage);
    }
    this.skins.prewarm(stage, renderer);
    this.compileStage(stage);
  }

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
      if (!isStandardInk(lit) || lit.transparent || lit.opacity !== 1 || lit.alphaHash ||
          'transmission' in lit && typeof lit.transmission === 'number' && lit.transmission > 0 ||
          source instanceof THREE.InstancedMesh || source.morphTargetInfluences?.length ||
          source.customDepthMaterial || source.customDistanceMaterial ||
          source.onBeforeRender !== Object.getPrototypeOf(source).onBeforeRender ||
          source.onBeforeShadow !== Object.getPrototypeOf(source).onBeforeShadow ||
          lit.onBeforeRender !== Object.getPrototypeOf(lit).onBeforeRender) continue;
      let parent = source.parent;
      while (parent && parent !== node.fog.root) parent = parent.parent;
      if (parent !== node.fog.root) continue;
      if (isModelSkin(source)) {
        this.skins.track(node, source, lit);
        continue;
      }
      const moving = dynamic || gear && node.entity.kind === 'unit';
      const base = swatchBases.get(lit);
      const key = [source.geometry.id, base?.id ?? lit.id, !!base, moving, castsShadow, source.receiveShadow, source.layers.mask, source.renderOrder].join('/');
      let batch = this.batches.get(key);
      if (!batch) {
        batch = { key, geometry: source.geometry, material: lit, dynamic: moving, coloured: !!base, castsShadow, parts: [], dirty: true };
        this.batches.set(key, batch);
      }
      const part = { node, source, ink: lit, layers: source.layers.mask, eligible: false, inFrame: false,
        matrixVersion: -1, boundsVersion: -1, viewVersion: -1, signVersion: -1, positiveScale: true, batch };
      members.push(part);
      batch.parts.push(part);
      if (batch.parts.length === 2) this.repeated.add(batch);
      batch.dirty = true;
    }
    if (members.length) this.byRoot.set(node.root, members);
  }

  untrack(root: THREE.Group): void {
    if (root instanceof EntityGroup) this.skins.untrack(root);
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
    this.skins.frame();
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
      // Walking/translating a unit cannot reverse a bone's handedness between poses.
      const signVersion = node.entity.kind === 'unit' ? node.root.poseVersion : node.root.matrixVersion;
      if (batch.dynamic && node.root.visible && part.signVersion !== signVersion) {
        // Affine object transforms only need the 3x3 basis determinant. Translation
        // and the last homogeneous row do not contribute to handedness.
        const m = source.matrixWorld.elements;
        const yz = m[5] * m[10] - m[6] * m[9], xz = m[1] * m[10] - m[2] * m[9];
        part.positiveScale = m[0] * yz - m[4] * xz + m[8] * (m[1] * m[6] - m[2] * m[5]) > 0;
        part.signVersion = signVersion;
      }
      const eligible = node.root.visible && node.fog.root.visible && node.fog.state === FogState.VISIBLE &&
        (batch.dynamic ? node.entity.action !== 'dead' && part.positiveScale :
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
        this.standaloneProbe(batch.parts[0]!.source, batch.material, this.unbatched);
      }
      batch.mesh?.removeFromParent().dispose();
      const source = batch.parts[0]!.source;
      const capacity = THREE.MathUtils.ceilPowerOfTwo(count);
      const material = this.batchMaterial(batch.material, batch.dynamic, batch.coloured);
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
    this.skins.dispose();
    for (const batch of this.batches.values()) {
      for (const part of batch.parts) part.source.layers.mask = part.layers;
      batch.mesh?.removeFromParent().dispose();
    }
    this.byRoot.clear();
    this.batches.clear();
    this.repeated.clear();
    for (const material of this.poseMaterials.values()) material.dispose();
    this.poseMaterials.clear();
    this.warmed.clear();
  }
}
