import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import type { EntityGroup } from './render-budget.js';
import type { FogSubject } from './scenery-fog.js';
import { batchShaderKey, sameSurface, visibleInModel } from './actor-batch-materials.js';
import { getPreparedCrowdSkinGeometry, prepareCrowdSkinGeometry } from './crowd-skin-geometry.js';

interface Actor {
  root: EntityGroup;
  model: THREE.Group;
  fog: FogSubject;
  entity: EntityRenderState;
  inView?: boolean;
}
interface Member {
  node: Actor;
  skin: THREE.SkinnedMesh;
  ink: THREE.MeshStandardMaterial;
  layers: number;
  signature: string;
  slot: number;
  matrixVersion: number;
  poseVersion: number;
  boneBytes?: Float32Array;
  paletteSlice?: Float32Array;
  page: Page;
}
interface Page {
  key: string;
  source: THREE.BufferGeometry;
  members: Member[];
  active: Member[];
  mesh?: THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  texture?: THREE.DataTexture;
}

interface SkinBatchStats {
  eligible: number;
  lodHits: number;
  batchedInstances: number;
  activePages: number;
}

// A compact page uploads once even if many actors change phase in the same frame.
const PAGE_SIZE = 64;
const identityBind = new THREE.Matrix4();

function palette(joints: number, count: number): THREE.DataTexture {
  const texture = new THREE.DataTexture(new Float32Array(16 * joints * count), 4 * joints, count,
    THREE.RGBAFormat, THREE.FloatType);
  texture.needsUpdate = true;
  return texture;
}

function skinMaterial(source: THREE.MeshStandardMaterial, bones: THREE.DataTexture, bind: THREE.Matrix4) {
  const material = source.clone();
  // GLTFLoader binds its primitives with identity; avoid a full 4x4 product at every vertex.
  const needsBind = !identityBind.equals(bind);
  // Only the small silhouette tier uses this shader. Keep the PBR pigment, metal, roughness and team mask.
  material.normalMap = null;
  material.aoMap = null;
  material.customProgramCacheKey = () => source.customProgramCacheKey() + '/crowd-local-skin/' + needsBind;
  material.onBeforeCompile = (shader, renderer) => {
    source.onBeforeCompile(shader, renderer);
    shader.uniforms.crowdBones = { value: bones };
    shader.uniforms.crowdBind = { value: bind };
    shader.vertexShader = shader.vertexShader
      .replace('#include <skinning_pars_vertex>', `
        attribute vec4 skinIndex;
        attribute vec4 skinWeight;
        uniform highp sampler2D crowdBones;
        uniform mat4 crowdBind;
        mat4 crowdJoint(float joint) {
          ivec2 loc = ivec2(int(joint) * 4, gl_InstanceID);
          return mat4(texelFetch(crowdBones, loc, 0), texelFetch(crowdBones, loc+ivec2(1,0), 0),
            texelFetch(crowdBones, loc+ivec2(2,0), 0), texelFetch(crowdBones, loc+ivec2(3,0), 0));
        }`)
      .replace('#include <skinbase_vertex>', `
        mat4 crowdPose = crowdJoint(skinIndex.x) * skinWeight.x;
        if (skinWeight.y > 0.) crowdPose += crowdJoint(skinIndex.y) * skinWeight.y;
        if (skinWeight.z > 0.) crowdPose += crowdJoint(skinIndex.z) * skinWeight.z;
        if (skinWeight.w > 0.) crowdPose += crowdJoint(skinIndex.w) * skinWeight.w;
        ${needsBind ? 'crowdPose *= crowdBind;' : ''}`)
      .replace('#include <skinnormal_vertex>', `
        objectNormal = mat3(crowdPose) * objectNormal;
        #ifdef USE_TANGENT
          objectTangent = mat3(crowdPose) * objectTangent;
        #endif`)
      .replace('#include <skinning_vertex>', 'transformed = (crowdPose * vec4(transformed, 1.)).xyz;');
  };
  return material;
}

function releasePage(page: Page): void {
  if (page.mesh) {
    page.mesh.material.dispose();
    page.mesh.removeFromParent().dispose();
    page.texture!.dispose();
  }
}

/** Far actors share a draw, never a pose. Each instance reads its own actor-local palette layer. */
export class InstancedSkinBatches {
  private readonly pages = new Map<string, Page[]>();
  private readonly byRoot = new Map<EntityGroup, Member[]>();
  private readonly probes = new Map<string, THREE.MeshStandardMaterial>();
  private readonly probeTexture = palette(1, 1);
  private readonly geometry = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();
  private readonly stats: SkinBatchStats = { eligible: 0, lodHits: 0, batchedInstances: 0, activePages: 0 };

  constructor(private readonly scene: THREE.Scene) {}

  track(node: Actor, skin: THREE.SkinnedMesh, ink: THREE.MeshStandardMaterial): void {
    if (node.entity.kind !== 'unit' || skin.bindMode !== THREE.AttachedBindMode ||
        !skin.skeleton.bones.length || skin.skeleton.bones.length > 512) return;
    const signature = [ink.id, skin.skeleton.bones.length, skin.bindMatrix.elements.join(','),
      skin.layers.mask, skin.receiveShadow, skin.renderOrder].join('/');
    const page = this.pageFor(skin.geometry, signature);
    let parts = this.byRoot.get(node.root);
    if (!parts) this.byRoot.set(node.root, parts = []);
    const member: Member = { node, ink, skin, signature, layers: skin.layers.mask, page,
      slot: -1, poseVersion: -1, matrixVersion: -1 };
    page.members.push(member);
    parts.push(member);
  }

  private pageFor(source: THREE.BufferGeometry, signature: string): Page {
    const key = source.id + '/' + signature;
    let pages = this.pages.get(key);
    if (!pages) {
      this.pages.set(key, pages = []);
      if (!this.readGeometry(source)) void prepareCrowdSkinGeometry(source);
    }
    let page = pages.find(p => p.members.length < PAGE_SIZE);
    if (!page) pages.push(page = { key, source, members: [], active: [] });
    return page;
  }

  private detach(part: Member): void {
    const { page } = part;
    part.skin.layers.mask = part.layers;
    part.slot = -1;
    page.members.splice(page.members.indexOf(part), 1);
    if (page.members.length < 2) {
      if (page.mesh) page.mesh.visible = false;
      const last = page.members[0];
      if (last) { last.skin.layers.mask = last.layers; last.slot = -1; }
      else {
        releasePage(page);
        const siblings = this.pages.get(page.key)!;
        siblings.splice(siblings.indexOf(page), 1);
        if (!siblings.length) this.pages.delete(page.key);
      }
    }
  }

  untrack(root: EntityGroup): void {
    for (const part of this.byRoot.get(root) ?? []) this.detach(part);
    this.byRoot.delete(root);
  }

  private readGeometry(source: THREE.BufferGeometry): THREE.BufferGeometry | undefined {
    let lod = this.geometry.get(source);
    if (!lod) {
      lod = getPreparedCrowdSkinGeometry(source);
      if (lod) this.geometry.set(source, lod);
    }
    return lod;
  }

  prewarmModel(skin: THREE.SkinnedMesh, ink: THREE.MeshStandardMaterial, stage: THREE.Group): void {
    const lod = this.readGeometry(skin.geometry);
    if (!lod) { void prepareCrowdSkinGeometry(skin.geometry); return; }
    const key = batchShaderKey(skin, ink, 'crowd-skin/' + !identityBind.equals(skin.bindMatrix));
    if (this.probes.has(key)) return;
    const material = skinMaterial(ink, this.probeTexture, skin.bindMatrix);
    this.probes.set(key, material);
    const probe = new THREE.InstancedMesh(lod, material, 1);
    probe.receiveShadow = skin.receiveShadow;
    stage.add(probe);
  }

  prewarm(stage: THREE.Group, renderer?: THREE.WebGLRenderer): void {
    renderer?.initTexture(this.probeTexture);
    for (const pages of this.pages.values()) {
      const { skin, ink } = pages[0]!.members[0]!;
      this.prewarmModel(skin, ink, stage);
    }
  }

  frame(): void {
    const stats = this.stats;
    stats.eligible = stats.lodHits = stats.batchedInstances = stats.activePages = 0;
    for (const pages of this.pages.values()) for (const page of pages) page.active.length = 0;
    for (const parts of this.byRoot.values()) for (const member of parts) {
      const { node, skin, ink } = member;
      if (skin.geometry !== member.page.source) {
        this.detach(member);
        member.page = this.pageFor(skin.geometry, member.signature);
        member.page.members.push(member);
      }
      if (node.root.visible && node.inView !== false && node.fog.state === FogState.VISIBLE &&
          node.root.contactShadowOnly && node.root.poseThrottled && node.root.farGeometryAllowed && !node.root.fullUnitDetail &&
          !skin.castShadow && !skin.morphTargetInfluences?.length && node.entity.mountedOnWallId === undefined &&
          node.entity.action !== 'dead' && sameSurface(skin.material, ink) && visibleInModel(skin, node.fog.root)) {
        member.page.active.push(member);
        stats.eligible++;
      } else if (member.slot >= 0) {
        skin.layers.mask = member.layers;
        member.slot = -1;
      }
    }
    for (const pages of this.pages.values()) for (const page of pages) {
      const active = page.active;
      const lod = active.length ? this.readGeometry(page.source) : undefined;
      if (lod) stats.lodHits += active.length;
      if (!lod || active.length < 2) {
        if (page.mesh) page.mesh.visible = false;
        for (const part of active) { part.skin.layers.mask = part.layers; part.slot = -1; }
        continue;
      }
      stats.batchedInstances += active.length;
      stats.activePages++;
      // Preserve surviving slots. A hit in the middle of a formation should only move
      // the actor filling that hole, not re-upload every subsequent soldier's palette.
      for (let i = 0; i < active.length; i++) {
        let member = active[i]!;
        while (member.slot >= 0 && member.slot < active.length && member.slot !== i) {
          const home = member.slot, displaced = active[home]!;
          active[home] = member;
          active[i] = member = displaced;
        }
      }
      const first = active[0]!, joints = first.skin.skeleton.bones.length, floats = joints * 16;
      const resized = !page.mesh || page.mesh.instanceMatrix.count < active.length;
      if (resized) {
        releasePage(page);
        const capacity = THREE.MathUtils.ceilPowerOfTwo(active.length);
        const tex = page.texture = palette(joints, capacity);
        const mat = skinMaterial(first.ink, tex, first.skin.bindMatrix);
        const mesh = page.mesh = new THREE.InstancedMesh(lod, mat, capacity);
        mesh.name = 'Distant animated actors';
        mesh.frustumCulled = false;
        mesh.receiveShadow = first.skin.receiveShadow;
        mesh.renderOrder = first.skin.renderOrder;
        mesh.layers.mask = first.layers;
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        this.scene.add(mesh);
      }
      const mesh = page.mesh!, texture = page.texture!, data = texture.image.data as Float32Array;
      let changedPoses = 0, moved = false;
      for (let slot = 0; slot < active.length; slot++) {
        const part = active[slot]!, root = part.node.root;
        const assigned = resized || slot !== part.slot;
        if (assigned || part.matrixVersion !== root.matrixVersion) {
          mesh.setMatrixAt(slot, part.node.model.matrixWorld);
          part.matrixVersion = root.matrixVersion;
          moved = true;
        }
        if (assigned || part.poseVersion !== root.poseVersion) {
          const skeleton = part.skin.skeleton;
          skeleton.update(); // ActorSkin caches this by poseVersion, including shared body/team primitives.
          if (part.boneBytes !== skeleton.boneMatrices) {
            part.boneBytes = skeleton.boneMatrices;
            part.paletteSlice = part.boneBytes.subarray(0, floats); // Three may pad the individual bone texture.
          }
          data.set(part.paletteSlice!, slot * floats);
          part.poseVersion = root.poseVersion;
          changedPoses++;
        }
        part.slot = slot;
        part.skin.layers.mask = 0;
      }
      mesh.count = active.length;
      mesh.visible = true;
      if (moved) mesh.instanceMatrix.needsUpdate = true;
      if (changedPoses) texture.needsUpdate = true;
    }
  }

  getStats(): Readonly<SkinBatchStats> { return { ...this.stats }; }

  dispose(): void {
    for (const pages of this.pages.values()) for (const page of pages) {
      for (const part of page.members) part.skin.layers.mask = part.layers;
      releasePage(page);
    }
    for (const material of this.probes.values()) material.dispose();
    this.probes.clear();
    this.probeTexture.dispose();
    this.byRoot.clear();
    this.pages.clear();
    this.stats.eligible = this.stats.lodHits = this.stats.batchedInstances = this.stats.activePages = 0;
  }
}
