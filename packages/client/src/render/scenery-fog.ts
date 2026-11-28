import * as THREE from 'three';
import { isModelMesh } from '../assets/model-nodes.js';
import { FogState } from '@empire/contracts';
import { FOG_GLSL } from './fog-shader.js';
import { fogPaletteUniforms } from './scene-palette.js';
import { swatchBases } from './entity-variety.js';

type Slot = THREE.Material | THREE.Material[];

interface FogMaterials {
  lit: Slot;
  remembered: Slot;
}

// Separate GLBs often export the exact same lamp or metal. Compare their real linear
// parameters, keeping texture references, custom shaders and team pigments distinct.
function sameMaterial(a: THREE.MeshStandardMaterial, b: THREE.MeshStandardMaterial): boolean {
  if (a.constructor !== b.constructor) return false;
  for (const key of Object.keys(a)) {
    if (key === 'uuid' || key === 'version' || key === '_listeners') continue;
    const x: unknown = Reflect.get(a, key), y: unknown = Reflect.get(b, key);
    if (x === y) continue;
    if (x instanceof THREE.Color && y instanceof THREE.Color && x.equals(y)) continue;
    if (x instanceof THREE.Vector2 && y instanceof THREE.Vector2 && x.equals(y)) continue;
    if (x instanceof THREE.Euler && y instanceof THREE.Euler && x.equals(y)) continue;
    if (Array.isArray(x) && Array.isArray(y) && x.length === y.length && x.every((n, i) => n === y[i])) continue;
    if ((key === 'userData' || key === 'defines') && x && y && typeof x === 'object' && typeof y === 'object') {
      const keys = Object.keys(x);
      if (keys.length === Object.keys(y).length && keys.every(k => Reflect.get(x, k) === Reflect.get(y, k))) continue;
    }
    return false;
  }
  return true;
}

// Most actors spend their entire lifetime in sight. Foundation blending and damage
// can still replace either slot on one part without changing any other subject.
class FogPart implements FogMaterials {
  readonly castsShadow: boolean;
  readonly authoredRenderHook: THREE.Mesh['onBeforeRender'];
  lit: Slot;
  private memoryOverride?: Slot;

  constructor(readonly mesh: THREE.Mesh, private readonly shared: FogMaterials) {
    this.castsShadow = mesh.castShadow;
    this.authoredRenderHook = mesh.onBeforeRender;
    this.lit = mesh.material = shared.lit;
  }

  get remembered(): Slot { return this.memoryOverride ?? this.shared.remembered; }
  set remembered(slot: Slot) { this.memoryOverride = slot; }
}

export interface FogSubject {
  root: THREE.Object3D;
  tileIndex: number;
  state: number;
  parts: FogPart[];
}

/** Read-only variants are scoped to the battlefield's fog texture and shared by all its models. */
export class SceneryFog {
  private readonly slots = new WeakMap<Slot, FogMaterials>();
  private readonly lit = new Map<THREE.Material, THREE.Material>();
  private readonly memory = new Map<THREE.Material, THREE.Material>();
  private readonly catalog = new Map<string, THREE.MeshStandardMaterial[]>();
  private readonly originals = new WeakMap<THREE.Material, THREE.Material>();
  private readonly tileSize: THREE.Vector2;

  constructor(private readonly texture: THREE.DataTexture, width: number, height: number,
    private readonly fullyVisible: THREE.IUniform<boolean>) {
    this.tileSize = new THREE.Vector2(1 / width, 1 / height);
  }

  track(root: THREE.Object3D, tileIndex: number): FogSubject {
    const parts: FogPart[] = [];
    root.traverse(mesh => {
      if (isModelMesh(mesh)) parts.push(new FogPart(mesh, this.forSlot(mesh.material)));
    });
    root.visible = false;
    return { root, tileIndex, state: FogState.UNEXPLORED, parts };
  }

  update(subject: FogSubject, grid: Uint8Array): void {
    const state = grid[subject.tileIndex] ?? FogState.UNEXPLORED;
    if (subject.state === state) return;
    subject.state = state;
    subject.root.visible = state !== FogState.UNEXPLORED;
    for (const p of subject.parts) {
      p.mesh.castShadow = state === FogState.VISIBLE && p.castsShadow;
      if (subject.root.visible) p.mesh.material = state === FogState.VISIBLE ? p.lit : p.remembered;
    }
  }

  dispose(): void {
    for (const cache of [this.lit, this.memory]) {
      for (const material of cache.values()) material.dispose();
      cache.clear();
    }
    this.catalog.clear();
  }

  private forSlot(source: Slot): FogMaterials {
    let slots = this.slots.get(source);
    if (!slots) {
      const map = (remembered: boolean): Slot => Array.isArray(source)
        ? source.map(mat => this.forMaterial(mat, remembered)) : this.forMaterial(source, remembered);
      let memory: Slot | undefined;
      slots = { lit: map(false), get remembered() { return memory ??= map(true); } };
      this.slots.set(source, slots);
    }
    return slots;
  }

  private sharedSource(mat: THREE.Material): THREE.Material {
    if (!(mat instanceof THREE.MeshStandardMaterial) || !mat.name || mat.onBeforeCompile !== THREE.Material.prototype.onBeforeCompile ||
        mat.onBeforeRender !== THREE.Material.prototype.onBeforeRender ||
        mat.customProgramCacheKey !== THREE.Material.prototype.customProgramCacheKey) return mat;
    const prior = this.originals.get(mat);
    if (prior) return prior;
    let peers = this.catalog.get(mat.name);
    if (!peers) this.catalog.set(mat.name, peers = []);
    let source = peers.find(other => sameMaterial(mat, other));
    if (!source) { peers.push(mat); source = mat; }
    this.originals.set(mat, source);
    return source;
  }

  private forMaterial(mat: THREE.Material, remembered: boolean): THREE.Material {
    const source = this.sharedSource(mat);
    const cache = remembered ? this.memory : this.lit;
    const prior = cache.get(source);
    if (prior) return prior;
    const material = source.clone();
    const swatch = swatchBases.get(mat);
    if (swatch) swatchBases.set(material, swatch);
    material.onBeforeRender = source.onBeforeRender;
    const key = source.customProgramCacheKey() + '/empire-scenery-fog';
    material.customProgramCacheKey = () => key;
    material.onBeforeCompile = (shader, renderer) => {
      source.onBeforeCompile(shader, renderer);
      shader.uniforms.uFogTex = { value: this.texture };
      shader.uniforms.uTileSize = { value: this.tileSize };
      shader.uniforms.uVisibilityLimit = { value: remembered ? 0 : 1 };
      shader.uniforms.fullyVisible = this.fullyVisible;
      Object.assign(shader.uniforms, fogPaletteUniforms);
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vGround;\nvarying vec3 vWorldPos;')
        .replace('#include <project_vertex>', `#include <project_vertex>
          vec4 fogPosition = vec4(transformed, 1.);
          #ifdef USE_INSTANCING
            fogPosition = instanceMatrix * fogPosition;
          #endif
          vec3 worldPt = (modelMatrix * fogPosition).xyz;
          vGround = worldPt.xz;
          vWorldPos = worldPt;`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\n${FOG_GLSL}\nvarying vec3 vWorldPos;\nuniform float uVisibilityLimit; uniform bool fullyVisible;`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          // Subtle world-space patina & micro-grit breakup eliminates uniform "dry clay CG" flat surfaces.
          float patBroad = fieldNoise(vWorldPos.xz * 1.35 + vWorldPos.y * .9);
          float patFine = fieldNoise(vWorldPos.xz * 6.8 - vWorldPos.y * 4.7);
          float patina = (patBroad - .5) * .09 + (patFine - .5) * .055;
          diffuseColor.rgb *= 1. + patina;`)
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
          // Realistic micro-roughness breakup + lifting over-chalky 0.88+ stone/wood into tactile specular range.
          float gritR = fieldNoise(vWorldPos.xz * 5.4 + vWorldPos.y * 3.8);
          float dielectricLift = smoothstep(.62, .94, roughnessFactor) * .11;
          roughnessFactor = clamp(roughnessFactor - dielectricLift + (gritR - .5) * .13, .14, .92);`)
        .replace('#include <fog_fragment>', `#include <fog_fragment>
          vec4 tileFog = fullyVisible ? vec4(1.) : texture2D(uFogTex, (floor(vGround) + .5) * uTileSize);
          if (tileFog.g < .1) discard;
          if (tileFog.r < .99 || uVisibilityLimit < .5) {
            // The 13 taps can lower the Euclidean distance by at most
            // 1.36 tiles (RMS offset with bilinear interpolation).
            // At .95 * 5 tiles the feather stays above 3.26 tiles after
            // quantization, so only the fully explored memory colour remains.
            vec4 vis = uVisibilityLimit < .5 && tileFog.a >= .95
              ? vec4(1., 0., 0., 1.) : fieldVisibility(vGround, tileFog.r);
            if (vis.x < .04) discard;
            gl_FragColor.rgb = fieldFog(gl_FragColor.rgb, vis, uVisibilityLimit);
          }`);
    };
    cache.set(source, material);
    return material;
  }
}
