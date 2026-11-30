import * as THREE from 'three';
import { FogState, TEAM_COLOR_MATERIAL_NAME, type EntityRenderState } from '@empire/contracts';
import type { EntityGroup } from './render-budget.js';
import type { FogSubject } from './scenery-fog.js';
import { batchShaderKey, isStandardInk, sameSurface, visibleInModel } from './actor-batch-materials.js';
import { getPreparedCrowdSkinGeometry, prepareCrowdSkinGeometry } from './crowd-skin-geometry.js';
import { surfaceOrigins } from './entity-death-fx.js';
import { FallingSkinDetail } from './frozen-bone-branches.js';
import { swatchBases } from './entity-variety.js';

interface Actor {
  root: EntityGroup;
  model: THREE.Group;
  fog: FogSubject;
  entity: EntityRenderState;
  inView?: boolean;
  concealed?: boolean;
  selectionRing?: { visible: boolean };
  hoverRing?: { visible: boolean };
}
interface Member {
  node: Actor;
  skin: THREE.SkinnedMesh;
  ink: THREE.MeshStandardMaterial;
  surface: THREE.MeshStandardMaterial;
  pigment: BatchPigment;
  layers: number;
  signature: string;
  slot: number;
  matrixVersion: number;
  poseVersion: number;
  boneBytes?: Float32Array;
  paletteSlice?: Float32Array;
  group: SkinGroup;
  nativeLod?: THREE.BufferGeometry;
  paintVersion: number;
  active: boolean;
}
interface SkinGroup {
  key: string;
  source: THREE.BufferGeometry;
  members: Member[];
  active: Member[];
  dirtyMembers: boolean;
  pages: Page[];
}
interface Page {
  mesh?: THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  texture?: CrowdPalette;
}

interface SkinBatchStats {
  eligible: number;
  lodHits: number;
  batchedInstances: number;
  activePages: number;
}

// A compact page uploads once even if many actors change phase in the same frame.
const PAGE_SIZE = 64;
const ROWS_PER_LAYER = 8;
const identityBind = new THREE.Matrix4();
const neutral = new THREE.Color(1, 1, 1);
interface BatchPigment {
  key: string;
  tintEmissive: boolean;
  sample?: { frame: number; version: number; rgba: Float64Array };
}

const perMaterialFields = new Set([
  'id', 'uuid', 'version', 'color', '_listeners', 'onBeforeCompile', 'onBeforeRender', 'customProgramCacheKey',
]);

/** Only merge authored tint siblings. Match actual uniform values, textures and
 * raster state too, since a shared program key alone says nothing about them. */
function batchPigment(ink: THREE.MeshStandardMaterial): BatchPigment {
  const separate = { key: String(ink.id), tintEmissive: false };
  const team = ink.name === TEAM_COLOR_MATERIAL_NAME, base = swatchBases.get(ink);
  if ((!team && !base) || ink.constructor !== THREE.MeshStandardMaterial ||
      ink.onBeforeRender !== THREE.Material.prototype.onBeforeRender) return separate;
  const tintEmissive = team && ink.emissiveIntensity !== 0 && ink.emissive.equals(ink.color);
  const properties: unknown[] = [team ? TEAM_COLOR_MATERIAL_NAME : base!.id, ink.customProgramCacheKey(), tintEmissive];
  for (const key of Object.keys(ink).sort()) {
    if (perMaterialFields.has(key) || (key === 'emissive' && tintEmissive)) continue;
    const value: unknown = Reflect.get(ink, key);
    if (value == null || typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
      properties.push(key, value);
    } else if (value instanceof THREE.Texture) {
      properties.push(key, value.uuid);
    } else if (value instanceof THREE.Color || value instanceof THREE.Vector2 || value instanceof THREE.Euler) {
      properties.push(key, value.toArray());
    } else if (key === 'defines' && typeof value === 'object') {
      properties.push(key, Object.entries(value).sort(([a], [b]) => a.localeCompare(b)));
    } else if (key !== 'userData' || typeof value !== 'object' || Object.keys(value).length) {
      // Unknown state (for example private clipping planes) keeps its original material page.
      return separate;
    }
  }
  return { key: JSON.stringify(properties), tintEmissive };
}

function batchSurface(material: THREE.Material | THREE.Material[], ink: THREE.MeshStandardMaterial,
                      concealed: boolean | undefined):
  THREE.MeshStandardMaterial | undefined {
  if (material === ink) return ink;
  if (!isStandardInk(material)) return;
  // Transfer private hit-flash colours and the woodland coverage mask. Other
  // alpha effects and clipping still rely on the ordinary native draw.
  if (surfaceOrigins.get(material) === ink && material.onBeforeCompile === ink.onBeforeCompile &&
      material.onBeforeRender === ink.onBeforeRender && material.clippingPlanes === ink.clippingPlanes &&
      material.clipShadows === ink.clipShadows &&
      (material.transparent === ink.transparent && material.depthWrite === ink.depthWrite && material.opacity === ink.opacity ||
       concealed && material.transparent && !material.depthWrite && material.opacity < ink.opacity)) return material;
  if (sameSurface(material, ink)) return material;
}

// r175 uploads an entire DataTexture on every edit. Keep the same rows in small
// array layers: a single changed cohort need not resend the other soldiers.
class CrowdPalette extends THREE.DataArrayTexture {
  private resident = false;
  override onUpdate = () => { this.resident = true; };

  constructor(joints: number, count: number) {
    const width = 4 * joints + 1; // Last texel carries emissive delta and opacity.
    super(new Float32Array(width * 4 * count), width, Math.min(count, ROWS_PER_LAYER), Math.ceil(count / ROWS_PER_LAYER));
    this.type = THREE.FloatType;
    this.needsUpdate = true;
  }

  invalidate(): void {
    this.layerUpdates.clear();
    this.resident = false;
    this.needsUpdate = true;
  }

  dirty(layers: number): void {
    if (this.resident) {
      while (layers) {
        const bit = layers & -layers;
        this.addLayerUpdate(31 - Math.clz32(bit));
        layers ^= bit;
      }
      // The renderer consumes the union at draw time. A dense page is cheaper
      // as one transfer; don't change it back to a partial upload before then.
      const n = this.layerUpdates.size, depth = this.image.depth;
      if (n === depth || n >= 3 && n * 2 >= depth) { this.invalidate(); return; }
    }
    this.needsUpdate = true;
  }
}

function skinMaterial(source: THREE.MeshStandardMaterial, bones: CrowdPalette, bind: THREE.Matrix4, pigment: BatchPigment) {
  const material = source.clone();
  // GLTFLoader binds its primitives with identity; avoid a full 4x4 product at every vertex.
  const needsBind = !identityBind.equals(bind);
  // Only the small silhouette tier uses this shader. Keep the PBR pigment, metal, roughness and team mask.
  material.normalMap = null;
  material.aoMap = null;
  material.defines = { ...source.defines };
  material.color.copy(neutral);
  if (pigment.tintEmissive) material.emissive.copy(neutral);
  material.customProgramCacheKey = () => source.customProgramCacheKey() + '/crowd-local-skin-array/' + needsBind
    + (pigment.tintEmissive ? '/emissive-tint' : '');
  material.onBeforeCompile = (shader, renderer) => {
    source.onBeforeCompile(shader, renderer);
    shader.uniforms.crowdBones = { value: bones };
    shader.uniforms.crowdBind = { value: bind };
    shader.vertexShader = shader.vertexShader
      .replace('#include <skinning_pars_vertex>', `
        attribute vec4 skinIndex;
        attribute vec4 skinWeight;
        uniform highp sampler2DArray crowdBones;
        uniform mat4 crowdBind;
        varying vec4 vCrowdSurface;
        mat4 crowdJoint(float joint) {
          ivec3 loc = ivec3(int(joint) * 4, gl_InstanceID % ${ROWS_PER_LAYER}, gl_InstanceID / ${ROWS_PER_LAYER});
          return mat4(texelFetch(crowdBones, loc, 0), texelFetch(crowdBones, loc+ivec3(1,0,0), 0),
            texelFetch(crowdBones, loc+ivec3(2,0,0), 0), texelFetch(crowdBones, loc+ivec3(3,0,0), 0));
        }`)
      .replace('#include <skinbase_vertex>', `
        vCrowdSurface = texelFetch(crowdBones, ivec3(textureSize(crowdBones, 0).x - 1, gl_InstanceID % ${ROWS_PER_LAYER}, gl_InstanceID / ${ROWS_PER_LAYER}), 0);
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
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec4 vCrowdSurface;')
      .replace('#include <alphatest_fragment>', `#include <alphatest_fragment>
        if (vCrowdSurface.a < 1.) {
          float coverage = fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715))));
          if (coverage >= vCrowdSurface.a) discard;
        }`)
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += vCrowdSurface.rgb;\n#include <emissivemap_fragment>');
    if (pigment.tintEmissive) {
      // The authored vertex colours multiply diffuse only, never the cloth's emissive ink.
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vCrowdPigment;')
        .replace('#include <color_vertex>', '#include <color_vertex>\nvCrowdPigment = instanceColor;');
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vCrowdPigment;')
        .replace('totalEmissiveRadiance += vCrowdSurface.rgb;', `
          totalEmissiveRadiance *= vCrowdPigment;
          totalEmissiveRadiance += vCrowdSurface.rgb;`);
    }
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

// matrixVersion covers the entire articulated hierarchy. A pose or ground mark can
// change on its own; compare in the precision actually consumed by the instance attribute.
function sameInstanceMatrix(array: Float32Array, offset: number, matrix: THREE.Matrix4): boolean {
  const values = matrix.elements;
  if (array[offset + 12] !== Math.fround(values[12]) || array[offset + 14] !== Math.fround(values[14])) return false;
  for (let i = 0; i < 16; i++) if (array[offset + i] !== Math.fround(values[i]!)) return false;
  return true;
}

// Many soldiers wear the same ink. Inspect its mutable properties once per
// frame, then skip all per-slot colour and flash work until the ink changes.
function inkVersion(ink: THREE.MeshStandardMaterial, pigment: BatchPigment, frame: number): number {
  const sample = pigment.sample ??= { frame: -1, version: 0, rgba: new Float64Array(8) };
  if (sample.frame !== frame) {
    sample.frame = frame;
    const v = sample.rgba, c = ink.color, e = ink.emissive;
    if (v[0] !== c.r || v[1] !== c.g || v[2] !== c.b || v[3] !== e.r || v[4] !== e.g || v[5] !== e.b ||
        v[6] !== ink.opacity || v[7] !== ink.emissiveIntensity) {
      v[0] = c.r; v[1] = c.g; v[2] = c.b; v[3] = e.r; v[4] = e.g; v[5] = e.b;
      v[6] = ink.opacity; v[7] = ink.emissiveIntensity;
      sample.version++;
    }
  }
  return sample.version;
}

/** Far actors share a draw, never a pose. Each instance reads its own actor-local palette layer. */
export class InstancedSkinBatches {
  private readonly groups = new Map<string, SkinGroup>();
  private readonly byRoot = new Map<EntityGroup, Member[]>();
  private readonly probes = new Map<string, THREE.MeshStandardMaterial>();
  private readonly probeTexture = new CrowdPalette(1, 1);
  private canvas?: HTMLCanvasElement;
  private frameNumber = 0;
  private readonly restore = () => {
    this.probeTexture.invalidate();
    for (const group of this.groups.values()) for (const page of group.pages) page.texture?.invalidate();
  };
  private readonly geometry = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry>();
  private readonly pigments = new WeakMap<THREE.MeshStandardMaterial, BatchPigment>();
  private readonly stats: SkinBatchStats = { eligible: 0, lodHits: 0, batchedInstances: 0, activePages: 0 };

  private readonly falling: FallingSkinDetail;
  constructor(private readonly scene: THREE.Scene) { this.falling = new FallingSkinDetail(scene); }

  track(node: Actor, skin: THREE.SkinnedMesh, ink: THREE.MeshStandardMaterial): void {
    if (node.entity.kind !== 'unit' || skin.bindMode !== THREE.AttachedBindMode ||
        !skin.skeleton.bones.length || skin.skeleton.bones.length > 512) return;
    const pigment = this.pigment(ink);
    const signature = [pigment.key, skin.skeleton.bones.length, skin.bindMatrix.elements.join(','),
      skin.layers.mask, skin.receiveShadow, skin.renderOrder].join('/');
    const group = this.groupFor(skin.geometry, signature);
    let parts = this.byRoot.get(node.root);
    if (!parts) this.byRoot.set(node.root, parts = []);
    const member: Member = { node, ink, surface: ink, pigment, skin, signature, layers: skin.layers.mask, group,
      slot: -1, poseVersion: -1, matrixVersion: -1, active: false, paintVersion: -1 };
    group.members.push(member);
    parts.push(member);
  }

  private pigment(ink: THREE.MeshStandardMaterial): BatchPigment {
    let pigment = this.pigments.get(ink);
    if (!pigment) this.pigments.set(ink, pigment = batchPigment(ink));
    return pigment;
  }

  private groupFor(source: THREE.BufferGeometry, signature: string): SkinGroup {
    const key = source.id + '/' + signature;
    let group = this.groups.get(key);
    if (!group) {
      group = { key, source, members: [], active: [], dirtyMembers: false, pages: [] };
      this.groups.set(key, group);
      if (!this.readGeometry(source)) void prepareCrowdSkinGeometry(source);
    }
    return group;
  }

  private detach(part: Member): void {
    const { group } = part;
    if (part.skin.geometry === part.nativeLod) part.skin.geometry = group.source;
    part.nativeLod = undefined;
    part.skin.layers.mask = part.layers;
    part.slot = -1;
    if (part.active) group.dirtyMembers = true;
    part.active = false;
    group.members.splice(group.members.indexOf(part), 1);
    if (group.members.length < 2) {
      for (const page of group.pages) if (page.mesh) page.mesh.visible = false;
      const last = group.members[0];
      if (last) { last.skin.layers.mask = last.layers; last.slot = -1; }
      else {
        for (const page of group.pages) releasePage(page);
        this.groups.delete(group.key);
      }
    }
  }

  untrack(root: EntityGroup): void {
    this.falling.release(root);
    for (const part of this.byRoot.get(root) ?? []) {
      this.detach(part);
      if (root.retiring && (root.farGeometryAllowed || root.tacticalSkinAllowed) &&
          !part.node.selectionRing?.visible && !part.node.hoverRing?.visible && !part.skin.morphTargetInfluences?.length) {
        const source = part.group.source, lod = this.readGeometry(source);
        if (lod) this.falling.track(root, part.skin, source, lod);
      }
    }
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
    const pigment = this.pigment(ink);
    const key = batchShaderKey(skin, ink, ['crowd-skin-flash', !identityBind.equals(skin.bindMatrix),
      pigment.tintEmissive].join('/'));
    if (this.probes.has(key)) return;
    const material = skinMaterial(ink, this.probeTexture, skin.bindMatrix, pigment);
    this.probes.set(key, material);
    const probe = new THREE.InstancedMesh(lod, material, 1);
    probe.setColorAt(0, neutral);
    probe.receiveShadow = skin.receiveShadow;
    stage.add(probe);
  }

  prewarm(stage: THREE.Group, renderer?: THREE.WebGLRenderer): void {
    if (renderer) this.watchContext(renderer);
    renderer?.initTexture(this.probeTexture);
    for (const group of this.groups.values()) {
      const { skin, ink } = group.members[0]!;
      this.prewarmModel(skin, ink, stage);
    }
  }

  private watchContext(renderer: THREE.WebGLRenderer): void {
    if (this.canvas === renderer.domElement) return;
    this.canvas?.removeEventListener('webglcontextrestored', this.restore);
    this.canvas = renderer.domElement;
    this.canvas?.addEventListener('webglcontextrestored', this.restore);
    this.restore();
  }

  frame(): void {
    const stats = this.stats;
    stats.eligible = stats.lodHits = stats.batchedInstances = stats.activePages = 0;
    this.frameNumber++;
    for (const parts of this.byRoot.values()) {
      const { node } = parts[0]!, { root } = node;
      const useLod = root.visible && node.inView !== false && node.fog.state === FogState.VISIBLE &&
        (root.tacticalSkinAllowed || root.farGeometryAllowed && !root.fullUnitDetail) &&
        !node.selectionRing?.visible && !node.hoverRing?.visible &&
        node.entity.mountedOnWallId === undefined && node.entity.action !== 'dead';
      const eligible = useLod && root.contactShadowOnly && root.poseThrottled;
      let lastParent: THREE.Object3D | null = null, parentVisible = false;
      for (const member of parts) {
        const { skin, ink } = member;
        if (skin.geometry !== member.group.source && skin.geometry !== member.nativeLod) {
          this.detach(member);
          member.group = this.groupFor(skin.geometry, member.signature);
          member.group.members.push(member);
        }
        // A lone coat/weapon or an independent shadow/effect may need a native
        // draw. Use the same skin LOD even when no other actor shares its page.
        const native = useLod && !skin.morphTargetInfluences?.length ?
          member.nativeLod ?? this.readGeometry(member.group.source) : undefined;
        member.nativeLod = native;
        skin.geometry = native ?? member.group.source;
        let surface: THREE.MeshStandardMaterial | undefined;
        if (eligible && !skin.castShadow && !skin.morphTargetInfluences?.length && skin.visible) {
          const parent = skin.parent, model = node.fog.root;
          if (parent !== lastParent) {
            lastParent = parent;
            parentVisible = !!parent && visibleInModel(parent, model);
          }
          if (skin === model || parentVisible) surface = batchSurface(skin.material, ink, node.concealed);
        }
        if (!!surface !== member.active) {
          member.active = !!surface;
          member.group.dirtyMembers = true;
        }
        if (surface) member.surface = surface;
        else if (member.slot >= 0) {
          skin.layers.mask = member.layers;
          member.slot = -1;
        }
      }
    }
    for (const group of this.groups.values()) {
      const { active, pages } = group;
      if (group.dirtyMembers) {
        let n = 0;
        for (const part of group.members) if (part.active) active[n++] = part;
        active.length = n;
        // Surviving actors keep their previous GPU slot; only compact holes
        // on actual membership changes, never on a made-identical 4x snapshot.
        for (let i = 0; i < n; i++) {
          let member = active[i]!;
          while (member.slot >= 0 && member.slot < n && member.slot !== i) {
            const home = member.slot, displaced = active[home]!;
            active[home] = member;
            active[i] = member = displaced;
          }
        }
        group.dirtyMembers = false;
      }
      stats.eligible += active.length;
      const lod = active.length ? this.readGeometry(group.source) : undefined;
      if (lod) stats.lodHits += active.length;
      const pageCount = lod && active.length >= 2 ? Math.ceil(active.length / PAGE_SIZE) : 0;
      for (let index = pageCount; index < pages.length; index++) pages[index]!.mesh!.visible = false;
      if (!lod || pageCount === 0) {
        for (const part of active) { part.skin.layers.mask = part.layers; part.slot = -1; }
        continue;
      }
      stats.batchedInstances += active.length;
      stats.activePages += pageCount;
      // Allocate rows for visible actors. Off-screen/focused members do not leave holes between draw calls.
      for (let index = 0; index < pageCount; index++) {
        const start = index * PAGE_SIZE;
        this.writePage(pages[index] ??= {}, lod, active, start, Math.min(PAGE_SIZE, active.length - start));
      }
    }
  }

  private writePage(page: Page, lod: THREE.BufferGeometry, active: Member[], start: number, count: number): void {
    const first = active[start]!, joints = first.skin.skeleton.bones.length, floats = joints * 16, row = floats + 4;
    const resized = !page.mesh || page.mesh.instanceMatrix.count < count;
    if (resized) {
      releasePage(page);
      const capacity = THREE.MathUtils.ceilPowerOfTwo(count);
      const tex = page.texture = new CrowdPalette(joints, capacity);
      const mat = skinMaterial(first.ink, tex, first.skin.bindMatrix, first.pigment);
      const mesh = page.mesh = new THREE.InstancedMesh(lod, mat, capacity);
      mesh.name = 'Distant animated actors';
      mesh.frustumCulled = false;
      mesh.receiveShadow = first.skin.receiveShadow;
      mesh.renderOrder = first.skin.renderOrder;
      mesh.layers.mask = first.layers;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage).onUpload(() => mesh.instanceMatrix.clearUpdateRanges());
      mesh.setColorAt(0, neutral);
      const colors = mesh.instanceColor!;
      colors.setUsage(THREE.DynamicDrawUsage).onUpload(() => colors.clearUpdateRanges());
      if (!this.canvas) mesh.onBeforeRender = renderer => {
        this.watchContext(renderer);
        mesh.onBeforeRender = THREE.Object3D.prototype.onBeforeRender;
      };
      this.scene.add(mesh);
    }
    const mesh = page.mesh!, texture = page.texture!, data = texture.image.data as Float32Array;
    const colors = mesh.instanceColor!;
    let firstDirty = -1, lastDirty = -1;
    let dirtyLayers = 0, recolored = false;
    for (let slot = 0; slot < count; slot++) {
      const part = active[start + slot]!, root = part.node.root;
      const assigned = resized || start + slot !== part.slot;
      if (assigned || part.matrixVersion !== root.matrixVersion) {
        const matrix = part.node.model.matrixWorld;
        if (assigned || !sameInstanceMatrix(mesh.instanceMatrix.array as Float32Array, slot * 16, matrix)) {
          mesh.setMatrixAt(slot, matrix);
          // A few unchanged neighbours cost less than another bufferSubData.
          if (lastDirty < slot - 3 && firstDirty >= 0) {
            mesh.instanceMatrix.addUpdateRange(firstDirty * 16, (lastDirty - firstDirty + 1) * 16);
            firstDirty = -1;
          }
          if (firstDirty < 0) firstDirty = slot;
          lastDirty = slot;
        }
        part.matrixVersion = root.matrixVersion;
      }
      const version = part.surface === part.ink ? inkVersion(part.ink, part.pigment, this.frameNumber) : -1;
      if (assigned || version < 0 || part.paintVersion !== version) {
        part.paintVersion = version;
        const color = part.surface.color, offset = slot * 3;
        if (assigned || colors.array[offset] !== Math.fround(color.r) ||
            colors.array[offset + 1] !== Math.fround(color.g) || colors.array[offset + 2] !== Math.fround(color.b)) {
          mesh.setColorAt(slot, color);
          colors.addUpdateRange(offset, 3);
          recolored = true;
        }
        const base = part.pigment.tintEmissive ? color : part.ink.emissive;
        const light = part.surface.emissive, factor = part.surface.emissiveIntensity;
        const baseFactor = part.ink.emissiveIntensity, pixel = slot * row + floats;
        const r = Math.fround(light.r * factor - base.r * baseFactor);
        const g = Math.fround(light.g * factor - base.g * baseFactor);
        const b = Math.fround(light.b * factor - base.b * baseFactor);
        const alpha = Math.fround(part.surface.opacity);
        if (data[pixel] !== r || data[pixel + 1] !== g || data[pixel + 2] !== b || data[pixel + 3] !== alpha) {
          data[pixel] = r; data[pixel + 1] = g; data[pixel + 2] = b; data[pixel + 3] = alpha;
          dirtyLayers |= 1 << Math.floor(slot / ROWS_PER_LAYER);
        }
      }
      if (assigned || part.poseVersion !== root.poseVersion) {
        const skeleton = part.skin.skeleton;
        skeleton.update(); // ActorSkin caches this by poseVersion, including shared body/team primitives.
        if (part.boneBytes !== skeleton.boneMatrices) {
          part.boneBytes = skeleton.boneMatrices;
          part.paletteSlice = part.boneBytes.subarray(0, floats); // Three may pad the individual bone texture.
        }
        data.set(part.paletteSlice!, slot * row);
        part.poseVersion = root.poseVersion;
        dirtyLayers |= 1 << Math.floor(slot / ROWS_PER_LAYER);
      }
      part.slot = start + slot;
      part.skin.layers.mask = 0;
    }
    mesh.count = count;
    mesh.visible = true;
    if (firstDirty >= 0) {
      mesh.instanceMatrix.addUpdateRange(firstDirty * 16, (lastDirty - firstDirty + 1) * 16);
      mesh.instanceMatrix.needsUpdate = true;
    }
    if (recolored && colors) colors.needsUpdate = true;
    if (dirtyLayers) texture.dirty(dirtyLayers);
  }

  getStats(): Readonly<SkinBatchStats> { return { ...this.stats }; }

  dispose(): void {
    this.canvas?.removeEventListener('webglcontextrestored', this.restore);
    this.falling.dispose();
    for (const group of this.groups.values()) {
      for (const part of group.members) {
        part.skin.layers.mask = part.layers;
        if (part.skin.geometry === part.nativeLod) part.skin.geometry = group.source;
      }
      for (const page of group.pages) releasePage(page);
    }
    for (const material of this.probes.values()) material.dispose();
    this.probes.clear();
    this.probeTexture.dispose();
    this.byRoot.clear();
    this.groups.clear();
    this.stats.eligible = this.stats.lodHits = this.stats.batchedInstances = this.stats.activePages = 0;
  }
}
