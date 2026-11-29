import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { isModelMesh, isModelSkin } from '../assets/model-nodes.js';
import { forestPrimitiveLod } from '../assets/model-prototype.js';
import { getGamePreferences } from '../app/game-preferences.js';
import type { FogSubject } from './scenery-fog.js';
import { swatchBases } from './entity-variety.js';
import { surfaceOrigins } from './entity-death-fx.js';
import { EntityGroup } from './render-budget.js';
import { batchShaderKey, isStandardInk, poseMaterial, sameSurface, visibleInModel } from './actor-batch-materials.js';
import { InstancedSkinBatches } from './instanced-skin-batches.js';
import { isBatchableResource, type ResourceVisual } from './resource-visuals.js';
import { isTreeResource } from './cultural-scenery.js';
import { sameMatrixSlot, TimberPileBatch } from './timber-pile-batch.js';
import { createUnitGearProgramProbe } from './evolution-visuals.js';

interface ActorNode {
  root: EntityGroup;
  model: THREE.Group;
  fog: FogSubject;
  entity: EntityRenderState;
  motion: { mixer: THREE.AnimationMixer | null };
  resource?: ResourceVisual;
}
type FogPart = FogSubject['parts'][number];
interface ResourcePrimitive {
  fogPart: FogPart;
  lit: THREE.MeshStandardMaterial;
  memory: THREE.MeshStandardMaterial;
}
interface ResourceShape {
  anchor: THREE.Object3D;
  parts: readonly ResourcePrimitive[];
  geometry: THREE.BufferGeometry;
  forestLod?: THREE.BufferGeometry;
}
interface ActorPart {
  node: ActorNode;
  source: THREE.Mesh;
  ink: THREE.MeshStandardMaterial;
  layers: number;
  eligible: boolean;
  inFrame: boolean;
  masked: boolean;
  otherFogPart?: ActorPart;
  worldBounds?: THREE.Box3;
  boundsVersion: number;
  viewVersion: number;
  matrixVersion: number;
  slot: number;
  signVersion: number;
  viewMembership: number;
  positiveScale: boolean;
  shape?: ResourceShape;
  batch: Batch;
}
interface Batch {
  key: string;
  geometry: THREE.BufferGeometry;
  forestLod?: THREE.BufferGeometry;
  material: THREE.MeshStandardMaterial;
  dynamic: boolean;
  castsShadow: boolean;
  remembered: boolean;
  resource: boolean;
  forwardsBloom: boolean;
  coloured: boolean;
  minCount: number;
  parts: ActorPart[];
  viewParts: ActorPart[];
  nextViewParts: ActorPart[];
  slots: ActorPart[];
  mesh?: THREE.InstancedMesh;
  dirty: boolean;
}

interface SourceBranch {
  object: THREE.Object3D;
  start: number;
  end: number;
  next: number;
}

/** Cache subtree coverage independently of authored visibility. A hidden LOD
 * or a shadow-only proxy with live layers can still draw in a later pass. */
class SourceCompaction {
  private readonly watched: THREE.Object3D[] = [];
  private readonly meshes: (THREE.Mesh | undefined)[] = [];
  private readonly branches: SourceBranch[] = [];
  private readonly candidates: THREE.Object3D[] = [];
  private readonly hidden: THREE.Object3D[] = [];
  private blocked = new Uint32Array(0);
  private topologyDirty = true;
  private masksDirty = true;

  constructor(private readonly actor: ActorNode, private readonly skinned: boolean) {}

  private readonly topologyChanged = () => {
    this.topologyDirty = true;
    this.maskChanged(false);
    this.actor.root.invalidateMatrix();
  };

  maskChanged(masked: boolean): void {
    this.masksDirty = true;
    if (!masked) {
      this.restore();
      this.actor.root.setStaticBatchMatrices(false);
    }
  }

  private watch(object: THREE.Object3D): void {
    object.addEventListener('childadded', this.topologyChanged);
    object.addEventListener('childremoved', this.topologyChanged);
    this.watched.push(object);
  }

  private unwatch(): void {
    for (const object of this.watched) {
      object.removeEventListener('childadded', this.topologyChanged);
      object.removeEventListener('childremoved', this.topologyChanged);
    }
    this.watched.length = 0;
  }

  private rebuild(): void {
    this.unwatch();
    this.branches.length = this.meshes.length = 0;
    const collect = (object: THREE.Object3D): void => {
      this.watch(object);
      const slot = this.branches.length;
      const branch = { object, start: this.meshes.length, end: 0, next: 0 };
      this.branches.push(branch);
      if (isModelMesh(object)) this.meshes.push(object);
      else if ('isLight' in object || 'isLOD' in object || 'isSprite' in object ||
          'isLine' in object || 'isPoints' in object) this.meshes.push(undefined);
      // Three's LOD can change its children's visibility during projection.
      if (!('isLOD' in object)) for (const child of object.children) collect(child);
      branch.end = this.meshes.length;
      branch.next = this.branches.length;
      if (branch.start === branch.end) this.branches.length = slot;
    };
    this.watch(this.actor.root);
    collect(this.actor.model);
    this.blocked = new Uint32Array(this.meshes.length + 1);
    this.topologyDirty = false;
    this.masksDirty = true;
  }

  private refreshCandidates(): void {
    let blocked = 0;
    for (let i = 0; i < this.meshes.length; i++) {
      if (this.meshes[i]?.layers.mask !== 0) blocked++;
      this.blocked[i + 1] = blocked;
    }
    this.candidates.length = 0;
    for (let i = 0; i < this.branches.length;) {
      const branch = this.branches[i]!;
      if (this.blocked[branch.end] === this.blocked[branch.start]) {
        this.candidates.push(branch.object);
        i = branch.next;
      } else i++;
    }
    this.masksDirty = false;
  }

  prune(): boolean {
    const { root, model, fog, entity, motion } = this.actor;
    if (!root.visible || !model.visible || !fog.root.visible) return false;
    if (this.topologyDirty) this.rebuild();
    // The skin batch owns its layer mask and can change eligibility every frame.
    if (this.skinned || this.masksDirty) this.refreshCandidates();
    for (const object of this.candidates) {
      if (!object.visible) continue;
      object.visible = false;
      this.hidden.push(object);
    }
    root.setStaticBatchMatrices(this.hidden[0] === model && entity.kind !== 'unit' && !motion.mixer);
    return this.hidden.length > 0;
  }

  restore(): void {
    for (const object of this.hidden) object.visible = true;
    this.hidden.length = 0;
  }

  dispose(): void {
    this.maskChanged(false);
    this.unwatch();
  }
}

/** Instance repeated masonry and rigid equipment while the source objects keep their poses and reflections. */
export class WallBatches {
  private readonly byRoot = new Map<THREE.Group, { live: ActorPart[]; remembered: ActorPart[] }>();
  private readonly batches = new Map<string, Batch>();
  private readonly active = new Set<Batch>();
  private readonly sourceCompaction = new Map<THREE.Group, SourceCompaction>();
  private readonly prunedSources: SourceCompaction[] = [];
  private readonly poseMaterials = new Map<string, THREE.MeshStandardMaterial>();
  private readonly resourceGeometries = new Map<string, Pick<ResourceShape, 'geometry' | 'forestLod'>>();
  private readonly forestPrimitives = new WeakMap<THREE.BufferGeometry, { solid?: THREE.BufferGeometry; cutout?: THREE.BufferGeometry }>();
  private readonly forestGeometries = new Set<THREE.BufferGeometry>();
  private readonly geometryLayouts = new WeakMap<THREE.BufferGeometry, string>();
  private readonly skins: InstancedSkinBatches;
  private evolutionWarmup?: ReturnType<typeof createUnitGearProgramProbe>;
  private readonly warmed = new Set<string>();
  private readonly unbatched = new THREE.Group();
  private beautyFrustum: THREE.Frustum | null = null;
  private readonly previousFrustum = new THREE.Frustum();
  private viewVersion = 0;
  private viewMembership = 0;
  private staticViewDirty = true;
  private forestTriangles = 0;
  private compactForest = false;

  get needsViewRefresh(): boolean { return this.staticViewDirty; }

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
    TimberPileBatch.acquire(this.scene)?.prewarm(stage);
    const { mesh } = this.evolutionWarmup ??= createUnitGearProgramProbe();
    this.standaloneProbe(mesh, mesh.material, stage);
    this.rigidProbe(mesh, mesh.material, true, false, stage);
    this.skins.prewarm(stage, renderer);
    this.compileStage(stage);
  }

  track(node: ActorNode): void {
    this.untrack(node.root);
    const staticResource = node.entity.kind === 'resource' && isBatchableResource(node.entity.defId);
    if (staticResource && node.resource && !node.resource.batchReady) return;
    const dynamic = node.entity.kind === 'resource' || node.entity.kind === 'unit' && !!node.motion.mixer;
    // Doors swing and crops change shape. Keep their bodies independent from their fixed trim.
    const masonry = node.entity.kind === 'building' && !node.motion.mixer &&
      !node.entity.defId.endsWith('_gate') && node.entity.defId !== 'farm';
    const batchBase = dynamic || masonry;
    if (!batchBase && node.entity.ownerId < 0) return;
    if (node.entity.kind === 'building') node.fog.root.updateWorldMatrix(true, true);
    const live: ActorPart[] = [], remembered: ActorPart[] = [];
    const primitives: ResourcePrimitive[] = [];
    let skinned = false;
    for (const fogPart of node.fog.parts) {
      const { mesh: source, lit: slot, castsShadow } = fogPart;
      if (Array.isArray(slot)) continue;
      const lit = surfaceOrigins.get(slot) ?? slot;
      const gear = source.parent?.name.startsWith('Evolution_') === true;
      const lamp = gear && lit.name === 'Evolution lamp';
      const unitGear = gear && node.entity.kind === 'unit' && (lit.name === 'Evolution steel' || lit.name === 'Evolution leather');
      if (!gear && !batchBase) continue;
      if (node.entity.kind === 'building' && source.matrixWorld.determinant() <= 0) continue;
      if (!isStandardInk(lit) || lit.transparent || lit.opacity !== 1 || lit.alphaHash ||
          'transmission' in lit && typeof lit.transmission === 'number' && lit.transmission > 0 ||
          source instanceof THREE.InstancedMesh || source.morphTargetInfluences?.length ||
          source.customDepthMaterial || source.customDistanceMaterial ||
          (staticResource || lamp ? fogPart.authoredRenderHook : source.onBeforeRender) !== Object.getPrototypeOf(source).onBeforeRender ||
          source.onBeforeShadow !== Object.getPrototypeOf(source).onBeforeShadow ||
          lit.onBeforeRender !== Object.getPrototypeOf(lit).onBeforeRender) continue;
      let parent: THREE.Object3D | null = source;
      let visible = true;
      while (parent && parent !== node.fog.root) {
        visible &&= parent.visible;
        parent = parent.parent;
      }
      if (parent !== node.fog.root) continue;
      if (isModelSkin(source)) {
        this.skins.track(node, source, lit);
        skinned = true;
        continue;
      }
      if (staticResource) {
        const memorySlot = fogPart.remembered;
        const memory = Array.isArray(memorySlot) ? memorySlot : surfaceOrigins.get(memorySlot) ?? memorySlot;
        if (visible && isStandardInk(memory)) primitives.push({ fogPart, lit, memory });
        continue;
      }
      const moving = dynamic || gear && node.entity.kind === 'unit';
      const base = swatchBases.get(lit);
      const key = [source.geometry.id, base?.id ?? lit.id, !!base, moving, castsShadow, source.receiveShadow, source.layers.mask, source.renderOrder, lamp, unitGear].join('/');
      const part = this.registerPart(node, source, lit, key, moving, !!base, castsShadow, false, undefined, lamp, unitGear);
      live.push(part);
    }
    if (primitives.length) {
      node.resource?.useStaticPose();
      this.trackResources(node, primitives, live, remembered);
    }
    if (live.length) this.byRoot.set(node.root, { live, remembered });
    if (live.length || skinned) this.sourceCompaction.set(node.root, new SourceCompaction(node, skinned));
  }

  private trackResources(node: ActorNode, primitives: readonly ResourcePrimitive[], live: ActorPart[], remembered: ActorPart[]): void {
    const groups = new Map<string, ResourcePrimitive[]>();
    const silhouette = node.model.children.find(child => child.name === 'Resource silhouette') ?? node.model;
    const tree = isTreeResource(node.entity.defId);
    for (const primitive of primitives) {
      const { fogPart: { mesh, castsShadow }, lit, memory } = primitive;
      const key = [lit.id, memory.id, castsShadow, mesh.receiveShadow, mesh.layers.mask, mesh.renderOrder,
        this.geometryLayout(mesh.geometry)].join('/');
      const group = groups.get(key);
      if (group) group.push(primitive);
      else groups.set(key, [primitive]);
    }
    for (const group of groups.values()) {
      const shape = group.length > 1 ? this.mergeResourceShape(silhouette, group, tree) : undefined;
      if (shape) this.registerResource(node, shape, live, remembered);
      else for (const primitive of group) {
        const mesh = primitive.fogPart.mesh;
        const lod = tree ? this.forestPrimitive(primitive) : mesh.geometry;
        this.registerResource(node, { anchor: mesh, parts: [primitive], geometry: mesh.geometry,
          forestLod: lod === mesh.geometry ? undefined : lod }, live, remembered);
      }
    }
  }

  private forestPrimitive({ fogPart: { mesh }, lit }: ResourcePrimitive): THREE.BufferGeometry {
    const source = mesh.geometry, kind = lit.alphaTest > 0 ? 'cutout' : 'solid';
    let variants = this.forestPrimitives.get(source);
    if (!variants) this.forestPrimitives.set(source, variants = {});
    let result = variants[kind];
    if (!result) {
      variants[kind] = result = forestPrimitiveLod(source, kind === 'cutout');
      if (result !== source) this.forestGeometries.add(result);
    }
    return result;
  }

  private geometryLayout(geometry: THREE.BufferGeometry): string {
    let layout = this.geometryLayouts.get(geometry);
    if (!layout) {
      layout = [!!geometry.index, ...Object.keys(geometry.attributes).sort().map(name => {
        const attr = geometry.getAttribute(name);
        return `${name}:${attr.itemSize}:${attr.normalized}:${attr.array.constructor.name}`;
      })].join('/');
      this.geometryLayouts.set(geometry, layout);
    }
    return layout;
  }

  /** Bake authored branch/tier transforms once. The silhouette still varies per instance. */
  private mergeResourceShape(anchor: THREE.Object3D, parts: readonly ResourcePrimitive[], tree: boolean): ResourceShape | undefined {
    const transforms: THREE.Matrix4[] = [];
    for (const { fogPart: { mesh } } of parts) {
      if (mesh.geometry.drawRange.start !== 0 || mesh.geometry.drawRange.count !== Infinity) return;
      const relative = new THREE.Matrix4();
      let part: THREE.Object3D | null = mesh;
      for (; part && part !== anchor; part = part.parent) {
        if (part.matrixAutoUpdate) part.updateMatrix();
        relative.premultiply(part.matrix);
      }
      if (part !== anchor || relative.determinant() <= 0) return;
      transforms.push(relative);
    }
    const key = (tree ? 'tree/' : '') + parts.map(({ fogPart }, i) =>
      fogPart.mesh.geometry.id + ':' + transforms[i]!.elements.join(',')).join('/');
    let shape = this.resourceGeometries.get(key);
    if (!shape) {
      const originals = parts.map(({ fogPart }) => fogPart.mesh.geometry);
      const geometry = this.mergeResourceGeometries(originals, transforms);
      if (!geometry) return;
      const variants = tree ? parts.map(part => this.forestPrimitive(part)) : originals;
      const forestLod = variants.some((part, i) => part !== originals[i]) ?
        this.mergeResourceGeometries(variants, transforms) : undefined;
      if (forestLod) {
        geometry.computeBoundingBox();
        forestLod.boundingBox = geometry.boundingBox!.clone();
        forestLod.boundingSphere = forestLod.boundingBox.getBoundingSphere(new THREE.Sphere());
        this.forestGeometries.add(forestLod);
      }
      shape = { geometry, forestLod };
      this.resourceGeometries.set(key, shape);
    }
    return { anchor, parts, ...shape };
  }

  private mergeResourceGeometries(sources: readonly THREE.BufferGeometry[], transforms: readonly THREE.Matrix4[]) {
    const copies = sources.map((geometry, i) => geometry.clone().applyMatrix4(transforms[i]!));
    try { return mergeGeometries(copies) ?? undefined; }
    finally { for (const copy of copies) copy.dispose(); }
  }

  private registerResource(node: ActorNode, shape: ResourceShape, live: ActorPart[], remembered: ActorPart[]): void {
    const { fogPart: { mesh, castsShadow }, lit, memory } = shape.parts[0]!;
    const base = swatchBases.get(lit);
    const key = ['resource', shape.geometry.id, base?.id ?? lit.id, !!base,
      castsShadow, mesh.receiveShadow, mesh.layers.mask, mesh.renderOrder, node.entity.defId.endsWith('gold_mine'), shape.forestLod?.id].join('/');
    const visiblePart = this.registerPart(node, mesh, lit, key, true, !!base, castsShadow, false, shape);
    const memoryPart = this.registerPart(node, mesh, memory, key + '/memory', true, !!base, false, true, shape);
    visiblePart.otherFogPart = memoryPart;
    memoryPart.otherFogPart = visiblePart;
    live.push(visiblePart);
    remembered.push(memoryPart);
  }

  private registerPart(node: ActorNode, source: THREE.Mesh, ink: THREE.MeshStandardMaterial, key: string,
    dynamic: boolean, coloured: boolean, castsShadow: boolean, remembered: boolean, shape?: ResourceShape,
    lamp = false, unitGear = false): ActorPart {
    let batch = this.batches.get(key);
    if (!batch) {
      batch = { key, geometry: shape?.geometry ?? source.geometry, forestLod: shape?.forestLod,
        material: ink, dynamic, coloured, castsShadow, remembered, resource: !!shape, minCount: shape || unitGear ? 1 : 2,
        forwardsBloom: lamp || (!!shape && !remembered && node.entity.defId.endsWith('gold_mine')),
        parts: [], viewParts: [], nextViewParts: [], slots: [], dirty: true };
      this.batches.set(key, batch);
    }
    const part: ActorPart = { node, source, ink, layers: source.layers.mask, eligible: false, inFrame: false, masked: false,
      matrixVersion: -1, slot: -1, boundsVersion: -1, viewVersion: -1, signVersion: -1, viewMembership: -1,
      positiveScale: true, shape, batch };
    batch.parts.push(part);
    if (batch.parts.length === batch.minCount) this.active.add(batch);
    batch.dirty = true;
    if (batch.resource || !batch.dynamic) this.staticViewDirty = true;
    return part;
  }

  private maskPart(part: ActorPart, masked: boolean): void {
    if (part.masked === masked) return;
    part.masked = masked;
    const layers = masked || part.otherFogPart?.masked ? 0 : part.layers;
    if (part.shape) {
      for (const { fogPart } of part.shape.parts) fogPart.mesh.layers.mask = layers;
    } else {
      part.source.layers.mask = layers;
    }
    this.sourceCompaction.get(part.node.root)?.maskChanged(masked);
  }

  untrack(root: THREE.Group): void {
    this.sourceCompaction.get(root)?.dispose();
    this.sourceCompaction.delete(root);
    if (root instanceof EntityGroup) this.skins.untrack(root);
    const tracked = this.byRoot.get(root);
    if (!tracked) return;
    this.removeParts(tracked.live);
    this.removeParts(tracked.remembered);
    this.byRoot.delete(root);
  }

  private removeParts(parts: readonly ActorPart[]): void {
    for (const part of parts) {
      const batch = part.batch;
      this.maskPart(part, false);
      this.releaseSlot(part);
      batch.parts.splice(batch.parts.indexOf(part), 1);
      const viewIndex = batch.viewParts.indexOf(part);
      if (viewIndex >= 0) batch.viewParts.splice(viewIndex, 1);
      if (batch.forestLod) this.staticViewDirty = true;
      batch.dirty = true;
      if (batch.parts.length === 1 && batch.minCount === 2) {
        this.active.delete(batch);
        const last = batch.parts[0]!;
        this.maskPart(last, false);
        last.eligible = false;
        this.releaseSlot(last);
        if (batch.mesh) batch.mesh.visible = false;
      }
      if (!batch.parts.length) {
        this.active.delete(batch);
        batch.mesh?.removeFromParent().dispose();
        this.batches.delete(batch.key);
      }
    }
  }

  private releaseSlot(part: ActorPart): void {
    if (part.slot < 0) return;
    const slots = part.batch.slots;
    const tail = slots.pop()!;
    if (tail !== part) {
      slots[part.slot] = tail;
      tail.slot = part.slot;
      tail.matrixVersion = -1;
    }
    part.slot = -1;
  }

  /** The scene's world matrices have already been updated for this frame. */
  frame(beautyFrustum: THREE.Frustum | null, viewChanged: boolean, actorsInView?: readonly ActorNode[]): void {
    if (this.beautyFrustum !== beautyFrustum || (viewChanged && beautyFrustum &&
        beautyFrustum.planes.some((plane, i) => !plane.equals(this.previousFrustum.planes[i]!)))) {
      this.viewVersion++;
      if (beautyFrustum) this.previousFrustum.copy(beautyFrustum);
    }
    this.beautyFrustum = beautyFrustum;
    if (actorsInView) this.refreshViewParts(actorsInView);
    if (beautyFrustum) {
      const quality = getGamePreferences().graphicsQuality;
      const height = beautyFrustum.planes[2]!.constant + beautyFrustum.planes[3]!.constant;
      // Dense forests stay compact during governor relief and recovery, using
      // the screen's own geometry load even when the rest of the field is quiet.
      this.compactForest = quality === 'medium' || quality === 'low' ||
        height >= (quality === 'ultra' ? 20 : 15) - (this.compactForest ? 2 : 0) ||
        this.forestTriangles >= (this.compactForest ? 240_000 : 350_000);
    } else this.compactForest = false;
    TimberPileBatch.forScene(this.scene)?.frame();
    this.skins.frame();
    this.active.forEach(this.updateBatch, this);
    if (this.unbatched.children.length) {
      try { this.compileBeauty!(this.unbatched); }
      finally { this.unbatched.clear(); }
    }
  }

  private restoreSources(): void {
    for (const source of this.prunedSources) source.restore();
    this.prunedSources.length = 0;
  }

  /** Prune for beauty projection. The shadow cache can reuse masked sources
   * as canonical casters, so restore them before Three calls the shadow pass. */
  renderCompacted(actors: readonly ActorNode[], draw: () => void, shadowMap?: Pick<THREE.WebGLShadowMap, 'render'>): void {
    const shadowRender = shadowMap?.render;
    let renderWithSources: typeof shadowRender;
    try {
      for (const actor of actors) {
        const source = this.sourceCompaction.get(actor.root);
        if (source?.prune()) this.prunedSources.push(source);
      }
      if (this.prunedSources.length && shadowMap && shadowRender) {
        renderWithSources = (lights, scene, camera) => {
          // The static shadow cache can redraw stale casters even when neither
          // of Three's shadow update flags is set.
          if (scene === this.scene) this.restoreSources();
          shadowRender.call(shadowMap, lights, scene, camera);
        };
        shadowMap.render = renderWithSources;
      }
      draw();
    } finally {
      if (shadowMap && shadowRender && shadowMap.render === renderWithSources) shadowMap.render = shadowRender;
      this.restoreSources();
    }
  }

  /** Reuse broad-phase actor culling, including actors that only cast a shadow into view. */
  private refreshViewParts(actors: readonly ActorNode[]): void {
    this.staticViewDirty = false;
    const firstCull = this.viewMembership === 0;
    const membership = ++this.viewMembership;
    for (const actor of actors) {
      const tracked = this.byRoot.get(actor.root);
      if (!tracked) continue;
      if (actor.fog.state === FogState.VISIBLE) this.appendViewParts(tracked.live, membership);
      else if (actor.fog.state === FogState.EXPLORED) this.appendViewParts(tracked.remembered, membership);
    }
    this.forestTriangles = 0;
    for (const batch of this.active) {
      if (batch.dynamic && !batch.resource) continue;
      const previous = batch.viewParts, current = batch.nextViewParts;
      if (batch.forestLod) this.forestTriangles += current.length * batch.geometry.index!.count / 3;
      for (const part of firstCull ? batch.parts : previous) {
        if (part.viewMembership === membership) continue;
        this.maskPart(part, false);
        part.eligible = part.inFrame = false;
        if (part.slot >= 0) batch.dirty = true;
      }
      batch.viewParts = current;
      batch.nextViewParts = previous;
      previous.length = 0;
    }
  }

  private appendViewParts(parts: readonly ActorPart[], membership: number): void {
    for (const part of parts) {
      if (part.batch.dynamic && !part.batch.resource) continue;
      if (part.batch.parts.length < part.batch.minCount) continue;
      part.viewMembership = membership;
      part.batch.nextViewParts.push(part);
    }
  }

  private updateBatch(batch: Batch): void {
    const geometry = this.compactForest ? batch.forestLod ?? batch.geometry : batch.geometry;
    if (batch.mesh && batch.mesh.geometry !== geometry) batch.mesh.geometry = geometry;
    // Rigid gear follows its actor's visibility each frame. The cached view list
    // is for stationary masonry and resource shapes.
    const stationary = batch.resource || !batch.dynamic;
    const parts = stationary && this.viewMembership ? batch.viewParts : batch.parts;
    const fogState = batch.remembered ? FogState.EXPLORED : FogState.VISIBLE;
    const { minCount } = batch;
    let count = 0, moved = false;
    for (const part of parts) {
      const { node, source } = part;
      const matrix = (part.shape?.anchor ?? source).matrixWorld;
      // Walking/translating a unit cannot reverse a bone's handedness between poses.
      const signVersion = node.entity.kind === 'unit' ? node.root.poseVersion : node.root.matrixVersion;
      if (batch.dynamic && node.root.visible && part.signVersion !== signVersion) {
        // Affine object transforms only need the 3x3 basis determinant. Translation
        // and the last homogeneous row do not contribute to handedness.
        const m = matrix.elements;
        const yz = m[5] * m[10] - m[6] * m[9], xz = m[1] * m[10] - m[2] * m[9];
        part.positiveScale = m[0] * yz - m[4] * xz + m[8] * (m[1] * m[6] - m[2] * m[5]) > 0;
        part.signVersion = signVersion;
      }
      const eligible = node.root.visible && node.fog.root.visible && node.fog.state === fogState &&
        (!batch.resource || (node.resource?.batchReady ?? !node.entity.resourceFelled)) &&
        (batch.dynamic ? node.entity.action !== 'dead' && part.positiveScale :
          (node.entity.constructionProgress ?? 1) >= 1 && node.entity.action !== 'dead') &&
        (part.shape || source.geometry === batch.geometry) && source.castShadow === batch.castsShadow &&
        sameSurface(source.material, part.ink) && visibleInModel(source, node.fog.root);
      let inFrame = eligible;
      if (eligible && this.beautyFrustum && (batch.remembered || !batch.dynamic || batch.resource && !batch.castsShadow) && source.frustumCulled) {
        // The actor bounds include its projected shadow and all its attached details.
        // A shadowless beauty pass only needs geometry that actually reaches the camera.
        if (!part.eligible || part.viewVersion !== this.viewVersion || part.boundsVersion !== node.root.matrixVersion) {
          const bounds = part.worldBounds ??= new THREE.Box3();
          if (part.boundsVersion !== node.root.matrixVersion) {
            if (!batch.geometry.boundingBox) batch.geometry.computeBoundingBox();
            bounds.copy(batch.geometry.boundingBox!).applyMatrix4(matrix);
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
    if (!batch.dirty && (!moved || count < minCount)) return;
    const { slots } = batch;
    if (batch.dirty) for (let i = 0; i < slots.length;) {
      const part = slots[i]!;
      if (count >= minCount && part.inFrame) i++;
      else this.releaseSlot(part);
    }
    batch.dirty = false;
    if (count >= minCount && (!batch.mesh || count > batch.mesh.instanceMatrix.count)) {
      // A first hit makes an actor leave this batch. Keep the standalone shader
      // on its actual shared source before the first damage flash needs a clone of it.
      if (!batch.mesh && this.compileBeauty && batch.parts[0]!.node.entity.kind !== 'resource') {
        this.standaloneProbe(batch.parts[0]!.source, batch.material, this.unbatched);
      }
      batch.mesh?.removeFromParent().dispose();
      const source = batch.parts[0]!.source;
      const capacity = THREE.MathUtils.ceilPowerOfTwo(count);
      const material = this.batchMaterial(batch.material, batch.dynamic, batch.coloured);
      const mesh = new THREE.InstancedMesh(geometry, material, capacity);
      mesh.name = batch.remembered ? 'Remembered resources' : batch.resource ? 'Resource instances' : batch.dynamic ? 'Rigid model parts' : 'Masonry';
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage).onUpload(() => mesh.instanceMatrix.clearUpdateRanges());
      mesh.frustumCulled = false; // WorldRenderer already culls each segment and its projected shadow.
      mesh.castShadow = batch.castsShadow;
      mesh.receiveShadow = source.receiveShadow;
      mesh.layers.mask = batch.parts[0]!.layers;
      mesh.renderOrder = source.renderOrder;
      if (batch.forwardsBloom) this.captureBloom(mesh, batch);
      batch.mesh = mesh;
      for (const part of slots) part.matrixVersion = -1;
      this.scene.add(mesh);
    }
    let matrixChanged = false, colourChanged = false;
    for (const part of parts) {
      const batched = count >= minCount && part.eligible;
      // Layers exclude only this draw, so child effects and the reflection system can still follow the source.
      this.maskPart(part, batched);
      if (!batched || !part.inFrame) continue;
      if (part.slot < 0) {
        part.slot = slots.push(part) - 1;
        part.matrixVersion = -1;
      }
      const mesh = batch.mesh!;
      if (batch.coloured && part.matrixVersion < 0) {
        mesh.setColorAt(part.slot, part.ink.color);
        const colour = mesh.instanceColor!;
        if (!colourChanged && colour.version === 0) colour.onUpload(() => colour.clearUpdateRanges());
        colour.addUpdateRange(part.slot * 3, 3);
        colourChanged = true;
      }
      if (part.matrixVersion === part.node.root.matrixVersion) continue;
      part.matrixVersion = part.node.root.matrixVersion;
      const matrix = (part.shape?.anchor ?? part.source).matrixWorld;
      const offset = part.slot * 16, attribute = mesh.instanceMatrix;
      if (stationary && sameMatrixSlot(attribute.array, offset, matrix)) continue;
      mesh.setMatrixAt(part.slot, matrix);
      attribute.addUpdateRange(offset, 16);
      matrixChanged = true;
    }
    if (batch.mesh) {
      batch.mesh.count = slots.length;
      batch.mesh.visible = slots.length > 0;
      if (matrixChanged) batch.mesh.instanceMatrix.needsUpdate = true;
      if (colourChanged) batch.mesh.instanceColor!.needsUpdate = true;
    }
  }

  /** The selective bloom pass follows the original ore and lamp meshes for its seeds. */
  private captureBloom(mesh: THREE.InstancedMesh, batch: Batch): void {
    mesh.onBeforeRender = (renderer, scene, camera, _geometry, _material, group) => {
      for (const part of batch.slots) {
        if (!part.shape) {
          const { source } = part;
          if (!Array.isArray(source.material)) source.onBeforeRender(renderer, scene, camera, source.geometry, source.material, group);
          continue;
        }
        for (const { fogPart } of part.shape.parts) {
          const source = fogPart.mesh;
          if (source.onBeforeRender !== fogPart.authoredRenderHook && !Array.isArray(source.material)) {
            source.onBeforeRender(renderer, scene, camera, source.geometry, source.material, group);
          }
        }
      }
    };
  }

  dispose(): void {
    for (const source of this.sourceCompaction.values()) source.dispose();
    this.sourceCompaction.clear();
    this.skins.dispose();
    TimberPileBatch.forScene(this.scene)?.dispose();
    this.evolutionWarmup?.dispose();
    for (const batch of this.batches.values()) {
      for (const part of batch.parts) this.maskPart(part, false);
      batch.mesh?.removeFromParent().dispose();
    }
    this.byRoot.clear();
    this.batches.clear();
    this.active.clear();
    for (const { geometry } of this.resourceGeometries.values()) geometry.dispose();
    this.resourceGeometries.clear();
    for (const geometry of this.forestGeometries) geometry.dispose();
    this.forestGeometries.clear();
    for (const material of this.poseMaterials.values()) material.dispose();
    this.poseMaterials.clear();
    this.warmed.clear();
  }
}
