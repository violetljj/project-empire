import * as THREE from 'three';
import { isFoliageMaterialName } from '../assets/foliage-material.js';
import { isModelMesh } from '../assets/model-nodes.js';
import { FogState } from '@empire/contracts';
import { FOG_GLSL } from './fog-shader.js';
import { fogPaletteUniforms } from './scene-palette.js';
import { swatchBases } from './entity-variety.js';

type Slot = THREE.Material | THREE.Material[];

// Includes the authored agricultural and bridge atlases ("Wheat awns", "Iron-bound oak trestle").
const architecturalAtlas = /wall|gate|stone|slate|roof|tile|masonry|thatch|house|town_center|market|mill|farm|wheat|bridge|trestle/i;

// Keep the Three chunks in place for downstream fog/ground wrappers. Change only
// their hardware mip lookup, preserving sRGB decode, alpha, tangent space and UVs.
function filterAtlasChunk(chunk: string): string {
  return `#undef texture2D
    #define texture2D(s, uv) texture(s, uv, vSceneryMipBias)
    #include <${chunk}>
    #undef texture2D
    #define texture2D texture`;
}

// Buildings and soldiers often use one painted atlas for several substrates.
// The packed metal channel decides which individual pixels can retain a forged highlight.
function fieldFinish(material: THREE.MeshStandardMaterial, foliage: boolean): number {
  const name = material.name;
  const glass = /window|glass/i.test(name);
  if (glass) return 0;
  const wood = /wood|timber|palisade|bark|oak_tree|pine_tree|palm_tree/i.test(name);
  const stone = /stone|granite|limestone|masonry|slate|roof.?tile/i.test(name);
  const floor = foliage ? .93 : stone ? .88 : wood ? .85 : .90;
  if (material.normalMap) {
    const cap = foliage ? .26 : architecturalAtlas.test(name) ? (wood ? .38 : .33) : wood ? .60 : .52;
    const scale = material.normalScale;
    const peak = Math.max(Math.abs(scale.x), Math.abs(scale.y));
    if (peak > cap) scale.multiplyScalar(cap / peak);
  }
  // Unmapped factors reach the GPU directly. A packed atlas needs the same
  // floor applied after the green roughness and blue metalness samples instead.
  if (!material.metalnessMap) {
    const metal = THREE.MathUtils.smoothstep(material.metalness, .22, .72);
    material.roughness = Math.max(material.roughness, THREE.MathUtils.lerp(floor, .42, metal));
  }
  return floor;
}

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
    const foliage = source instanceof THREE.MeshStandardMaterial && isFoliageMaterialName(source.name);
    const roughnessFloor = material instanceof THREE.MeshStandardMaterial ? fieldFinish(material, foliage) : 0;
    // The farm's fine wheat awns share albedo and alpha. Preserve their cutout coverage.
    const mipBias = !foliage && architecturalAtlas.test(source.name) ? (source.alphaTest > 0 ? .15 : .75) : 0;
    const berryLeaves = foliage && /berry_bush/i.test(source.name);
    const surfaceKey = berryLeaves ? '/berry-leaves' : foliage ? '/foliage' : '';
    const key = source.customProgramCacheKey() + '/empire-scenery-fog' + surfaceKey;
    material.customProgramCacheKey = () => key;
    material.onBeforeCompile = (shader, renderer) => {
      source.onBeforeCompile(shader, renderer);
      shader.uniforms.uFogTex = { value: this.texture };
      shader.uniforms.uTileSize = { value: this.tileSize };
      shader.uniforms.uVisibilityLimit = { value: remembered ? 0 : 1 };
      shader.uniforms.uFieldRoughnessFloor = { value: roughnessFloor };
      shader.uniforms.uSceneryMipBias = { value: mipBias };
      shader.uniforms.fullyVisible = this.fullyVisible;
      Object.assign(shader.uniforms, fogPaletteUniforms);
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>
          varying vec2 vGround; varying vec3 vWorldPos;
          uniform float uSceneryMipBias; varying float vSceneryMipBias;`)
        .replace('#include <project_vertex>', `#include <project_vertex>
          // RTS zoom changes orthographic projection height (9–24 tiles), not eye distance.
          vSceneryMipBias = uSceneryMipBias * (1. - smoothstep(2./24., 2./9., projectionMatrix[1][1]));
          vec4 fogPosition = vec4(transformed, 1.);
          #ifdef USE_INSTANCING
            fogPosition = instanceMatrix * fogPosition;
          #endif
          vec3 worldPt = (modelMatrix * fogPosition).xyz;
          vGround = worldPt.xz;
          vWorldPos = worldPt;`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\n${FOG_GLSL}\nvarying vec3 vWorldPos; varying float vSceneryMipBias;\nuniform float uVisibilityLimit, uFieldRoughnessFloor; uniform bool fullyVisible;`)
        .replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
          float metalFinish = smoothstep(.22, .72, metalnessFactor);
          roughnessFactor = max(roughnessFactor, mix(uFieldRoughnessFloor, min(.42, uFieldRoughnessFloor), metalFinish));`)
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

      shader.fragmentShader = foliage ? shader.fragmentShader
        .replace('#include <color_fragment>', `#include <color_fragment>
          // Temper the baked paper highlights and dark flecks without fading the pigment or mask.
          float leafLuma = dot(diffuseColor.rgb, vec3(.2126, .7152, .0722));
          float leafMidtone = mix(leafLuma, .18, .44);
          diffuseColor.rgb *= clamp(leafMidtone / max(leafLuma, .01), .65, 1.55);
          ${berryLeaves ? 'diffuseColor.rgb *= vec3(.92, 1., .93);' : ''}`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          normal = normalize(mix(normal, viewMatrix[1].xyz, .15));`)
        .replace('#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>
          // Thin leaves scatter some backlight. The light colour already includes field shadows.
          void RE_Direct_Foliage(const in IncidentLight light, const in vec3 position,
              const in vec3 normal, const in vec3 viewDir, const in vec3 coatNormal,
              const in PhysicalMaterial surface, inout ReflectedLight reflected) {
            float incidence = dot(normal, light.direction);
            float diffuse = .70 * max(incidence, 0.) + .17 * (1. + incidence);
            vec3 transmitted = vec3(.88, 1., .72) * (.18 * max(-incidence, 0.));
            reflected.directDiffuse += light.color * BRDF_Lambert(surface.diffuseColor) * (vec3(diffuse) + transmitted);
          }
          #undef RE_Direct
          #define RE_Direct RE_Direct_Foliage`)
        .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
          reflectedLight.indirectSpecular *= .28;`) : shader.fragmentShader
        .replace('#include <map_fragment>', filterAtlasChunk('map_fragment'))
        .replace('#include <normal_fragment_maps>', filterAtlasChunk('normal_fragment_maps'));
    };
    cache.set(source, material);
    return material;
  }
}
