import * as THREE from 'three';
import type { MapDocument, TerrainType } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import type { Biome } from './cultural-scenery.js';
import { groundPigments } from './cultural-palette.js';
import { isModelMesh } from '../assets/model-nodes.js';
import type { SceneryFog } from './scenery-fog.js';

const UP = new THREE.Vector3(0, 1, 0);
const LEVEL = new THREE.Quaternion();
const SAMPLE_OFFSETS = [
  [1, 0], [-1, 0], [0, 1], [0, -1],
  [0.72, 0.72], [-0.72, 0.72], [0.72, -0.72], [-0.72, -0.72],
] as const;

export interface GroundPoseOptions {
  /** Extra vertical sink applied even on flat ground. */
  sink?: number;
  /** Minimum depth every base perimeter corner must penetrate below terrain. */
  embed?: number;
  /** Minimum terrain normal Y allowed at the prop center (rejects sheer cliff faces). */
  minNormalY?: number;
  /** Maximum height difference across the prop footprint before rejecting. */
  maxRelief?: number;
  /** Reject if grounding requires burying more than this fraction of scaled height. */
  maxSinkFraction?: number;
  /** 0 = stay strictly upright, 1 = match terrain slope normal fully. */
  conformSlope?: number;
  /** Optional non-uniform XYZ stretch multipliers to break silhouette repetition. */
  stretch?: readonly [number, number, number];
  /** Reject if any perimeter point touches a dirt road tile. */
  forbidDirt?: boolean;
  /** Require every perimeter point to remain on grass/meadow. */
  requireGrass?: boolean;
}

const isWet = (kind: TerrainType | undefined): boolean =>
  kind === 'shallow_water' || kind === 'deep_water';
const isGrass = (kind: TerrainType | undefined): boolean =>
  kind === 'grass' || kind === 'meadow';

const scratchNormal = new THREE.Vector3();
const scratchOffset = new THREE.Vector3();
const scratchQuat = new THREE.Quaternion();
const scratchYaw = new THREE.Quaternion();
const scratchScale = new THREE.Vector3();
const scratchPos = new THREE.Vector3();

/** Compute a physically grounded prop transform that conforms to gentle slopes and
 * mathematically guarantees zero hovering corners. Returns null on sheer cliffs or wet edges. */
export function groundPropPose(
  map: MapDocument,
  terrain: TerrainRig,
  size: THREE.Vector3,
  x: number,
  z: number,
  yaw: number,
  scale: number,
  opts: GroundPoseOptions = {},
): THREE.Matrix4 | null {
  const { width, height } = map;
  const sink = opts.sink ?? 0.04;
  const embed = opts.embed ?? 0.04;
  const minNormalY = opts.minNormalY ?? 0.84;
  const maxRelief = opts.maxRelief ?? 0.52;
  const maxSinkFraction = opts.maxSinkFraction ?? 0.42;
  const conformSlope = opts.conformSlope ?? 0;
  const [sx, sy, sz] = opts.stretch ?? [1, 1, 1];

  if (x < 1.5 || z < 1.5 || x >= width - 1.5 || z >= height - 1.5) return null;
  terrain.getNormalAtWorld(x, z, scratchNormal);
  if (scratchNormal.y < minNormalY) return null;

  if (conformSlope > 0) {
    scratchQuat.setFromUnitVectors(UP, scratchNormal).slerp(LEVEL, 1 - conformSlope);
    scratchYaw.setFromAxisAngle(UP, yaw);
    scratchQuat.multiply(scratchYaw);
  } else {
    scratchQuat.setFromAxisAngle(UP, yaw);
  }

  const centerY = terrain.getHeightAtWorld(x, z);
  let minY = centerY;
  let maxY = centerY;
  let seatY = centerY - sink;

  const rx = Math.max(0.14, size.x * scale * sx * 0.52);
  const rz = Math.max(0.14, size.z * scale * sz * 0.52);
  const edgeNormal = new THREE.Vector3();

  for (let idx = 0; idx < SAMPLE_OFFSETS.length; idx++) {
    const [ox, oz] = SAMPLE_OFFSETS[idx]!;
    scratchOffset.set(ox * rx, 0, oz * rz).applyQuaternion(scratchQuat);
    const wx = x + scratchOffset.x;
    const wz = z + scratchOffset.z;
    const tx = Math.floor(wx);
    const tz = Math.floor(wz);
    if (tx < 1 || tz < 1 || tx >= width - 1 || tz >= height - 1) return null;
    const cellKind = map.terrain[tz * width + tx];
    if (isWet(cellKind)) return null;
    if (opts.forbidDirt && cellKind === 'dirt') return null;
    if (opts.requireGrass && !isGrass(cellKind)) return null;
    // Reject spots where any outer cardinal edge hangs onto a steeper drop-off.
    if (idx < 4 && terrain.getNormalAtWorld(wx, wz, edgeNormal).y < minNormalY - 0.05) return null;

    const sampleY = terrain.getHeightAtWorld(wx, wz);
    if (sampleY < minY) minY = sampleY;
    if (sampleY > maxY) maxY = sampleY;
    const required = sampleY - scratchOffset.y - embed;
    if (required < seatY) seatY = required;
  }

  if (maxY - minY > maxRelief) return null;
  const scaledHeight = Math.max(0.25, size.y * scale * sy);
  if (centerY - seatY > scaledHeight * maxSinkFraction) return null;

  scratchPos.set(x, seatY, z);
  scratchScale.set(scale * sx, scale * sy, scale * sz);
  return new THREE.Matrix4().compose(scratchPos, scratchQuat, scratchScale);
}

interface GroundingProfile {
  key: string;
  bedrockStrength: number;
  foliageVariety: number;
  snowCap: number;
  seamHeight: number;
  seamBlend: number;
  seamAO: number;
}

const PROFILES: Record<string, GroundingProfile> = {
  prop_cliff_outcrop: { key: 'cliff-rock', bedrockStrength: 0.88, foliageVariety: 0, snowCap: 0.92, seamHeight: 0.44, seamBlend: 0.86, seamAO: 0.25 },
  prop_rock_cluster: { key: 'boulder', bedrockStrength: 0.74, foliageVariety: 0, snowCap: 0.90, seamHeight: 0.38, seamBlend: 0.82, seamAO: 0.23 },
  prop_ancient_ruins: { key: 'masonry', bedrockStrength: 0.0, foliageVariety: 0, snowCap: 0.65, seamHeight: 0.32, seamBlend: 0.64, seamAO: 0.20 },
  prop_waystone_milestone: { key: 'masonry', bedrockStrength: 0.0, foliageVariety: 0, snowCap: 0.60, seamHeight: 0.25, seamBlend: 0.58, seamAO: 0.18 },
  prop_stone_lantern: { key: 'masonry', bedrockStrength: 0.0, foliageVariety: 0, snowCap: 0.60, seamHeight: 0.25, seamBlend: 0.58, seamAO: 0.18 },
  prop_nordic_runestone: { key: 'rune', bedrockStrength: 0.32, foliageVariety: 0, snowCap: 0.72, seamHeight: 0.30, seamBlend: 0.66, seamAO: 0.20 },
  prop_desert_obelisk: { key: 'obelisk', bedrockStrength: 0.24, foliageVariety: 0, snowCap: 0.0, seamHeight: 0.32, seamBlend: 0.62, seamAO: 0.18 },
  prop_hedgerow_bush: { key: 'shrub', bedrockStrength: 0.0, foliageVariety: 0.22, snowCap: 0.55, seamHeight: 0.24, seamBlend: 0.52, seamAO: 0.18 },
  prop_flowers_grass: { key: 'verge', bedrockStrength: 0.0, foliageVariety: 0.16, snowCap: 0.0, seamHeight: 0.16, seamBlend: 0.42, seamAO: 0.08 },
};

const GROUNDING_GLSL = /* glsl */ `
  {
    vec2 gPt = clamp(vGround, vec2(0.0), vec2(textureSize(uSceneryBed, 0) - 1) - 0.0001);
    ivec2 gCell = ivec2(floor(gPt));
    vec2 gFrac = fract(gPt);
    bool gUpper = gFrac.x + gFrac.y > 1.0;
    ivec2 gOffA = gUpper ? ivec2(1) : ivec2(0);
    vec2 gBc = gUpper ? 1.0 - gFrac.yx : gFrac;

    vec4 gBedA = texelFetch(uSceneryBed, gCell + gOffA, 0);
    vec4 gBedB = texelFetch(uSceneryBed, gCell + ivec2(1, 0), 0);
    vec4 gBedC = texelFetch(uSceneryBed, gCell + ivec2(0, 1), 0);
    vec4 gBed = gBedA + gBc.x * (gBedB - gBedA) + gBc.y * (gBedC - gBedA);

    vec4 gCovA = texelFetch(uSceneryCover, gCell + gOffA, 0);
    vec4 gCovB = texelFetch(uSceneryCover, gCell + ivec2(1, 0), 0);
    vec4 gCovC = texelFetch(uSceneryCover, gCell + ivec2(0, 1), 0);
    vec4 gCov = gCovA + gBc.x * (gCovB - gCovA) + gBc.y * (gCovC - gCovA);

    float gClear = vWorldPos.y - gBed.a;
    float gGrit = fieldNoise(gPt * 6.4 + vWorldPos.y * 2.2);
    float gBroad = fieldNoise(gPt * 1.85);
    vec3 gWNorm = normalize(vWorldNormal);
    const vec3 gLumaW = vec3(0.2126, 0.7152, 0.0722);

    if (uBedrockStrength > 0.01) {
      float luma = dot(diffuseColor.rgb, gLumaW);
      float mossMask = smoothstep(0.010, 0.056, diffuseColor.g - max(diffuseColor.r, diffuseColor.b) * 0.90);
      float stoneMask = 1.0 - mossMask;

      // Imprint world-space terrain cliff_rock micro-grain so rocks share the exact geology of nearby cliffs.
      float cliffDetail = 1.0;
      if (uHasCliffTex > 0.5) {
        vec3 blendW = abs(gWNorm);
        blendW = pow(blendW, vec3(3.0));
        blendW /= max(0.001, blendW.x + blendW.y + blendW.z);
        vec3 sXZ = texture2D(uCliffTex, vWorldPos.xz * 0.34).rgb;
        vec3 sXY = texture2D(uCliffTex, vWorldPos.xy * vec2(0.30, 0.42)).rgb;
        vec3 sZY = texture2D(uCliffTex, vWorldPos.zy * vec2(0.30, 0.42)).rgb;
        vec3 triRock = sXZ * blendW.y + sXY * blendW.z + sZY * blendW.x;
        cliffDetail = clamp(dot(triRock, gLumaW) / 0.30, 0.68, 1.36);
      }

      float rockLuma = dot(uBedrockColor, gLumaW);
      vec3 rockHue = uBedrockColor / max(0.04, rockLuma);
      float matchedLuma = mix(luma, clamp(luma * (rockLuma / 0.31), 0.055, 0.54), 0.56) * mix(1.0, cliffDetail, 0.52);
      vec3 nativeRock = rockHue * matchedLuma * (0.91 + 0.16 * gGrit);

      float bedLuma = dot(gBed.rgb, gLumaW);
      float bedStone = 1.0 - smoothstep(0.025, 0.12, gBed.g - max(gBed.r, gBed.b) * 0.92);
      vec3 localRock = (gBed.rgb / max(0.04, bedLuma)) * matchedLuma * (0.93 + 0.15 * gGrit);
      nativeRock = mix(nativeRock, localRock, bedStone * 0.58);
      diffuseColor.rgb = mix(diffuseColor.rgb, nativeRock, uBedrockStrength * stoneMask);

      // Subtle weathered turf-matched moss patina on upward rock shelves in grassy biomes.
      float topMoss = smoothstep(0.58, 0.88, gWNorm.y + (gBroad - 0.5) * 0.28) * gCov.y * (1.0 - gCov.x);
      vec3 naturalMoss = gBed.rgb * (0.84 + 0.26 * gGrit);
      diffuseColor.rgb = mix(diffuseColor.rgb, naturalMoss, topMoss * 0.40 * stoneMask);
      diffuseColor.rgb = mix(diffuseColor.rgb, naturalMoss * 1.06, mossMask * uBedrockStrength * 0.72);
    }

    // Break up repetitive foliage props (hedgerows, wildflower clumps) with per-cluster hue variation.
    if (uFoliageVariety > 0.01) {
      float gPatch = fieldHash(floor(vGround * 0.55));
      float warm = (gPatch - 0.5) * 2.0 * uFoliageVariety;
      float isLeaf = smoothstep(0.005, 0.045, diffuseColor.g - diffuseColor.b * 0.92);
      vec3 varied = diffuseColor.rgb * vec3(1.0 + warm * 0.95, 1.0 + warm * 0.35, 1.0 - warm * 0.55);
      // Harmonize shrub greens slightly toward the local biome grass bed.
      varied = mix(varied, gBed.rgb * (1.05 + 0.30 * gGrit), 0.22 * gCov.y);
      diffuseColor.rgb = mix(diffuseColor.rgb, varied, isLeaf);
    }

    // Automatic drifted snow caps on upward-facing surfaces in snowy terrain.
    if (uSnowCap > 0.01 && gCov.x > 0.08) {
      float cap = smoothstep(0.46, 0.84, gWNorm.y + (gGrit - 0.5) * 0.24) * smoothstep(0.08, 0.55, gCov.x);
      vec3 snowRgb = vec3(0.76, 0.81, 0.88) * (0.94 + 0.12 * gGrit);
      diffuseColor.rgb = mix(diffuseColor.rgb, snowRgb, cap * uSnowCap);
    }

    // Seamless terrain-contact skirt & crevice AO at the base.
    float seamReach = uSeamHeight * (0.68 + 0.52 * gBroad + 0.24 * gGrit);
    if (gClear < seamReach) {
      float seam = 1.0 - smoothstep(-0.04, seamReach, gClear);
      float tight = 1.0 - smoothstep(-0.02, seamReach * 0.42, gClear);
      vec3 skirt = gBed.rgb * (0.86 + 0.22 * gGrit);
      diffuseColor.rgb = mix(diffuseColor.rgb, skirt, seam * uSeamBlend);
      diffuseColor.rgb *= 1.0 - uSeamAO * tight;
    }
  }
`;

const groundGrit = 'float gGrit = fieldNoise(gPt * 6.4 + vWorldPos.y * 2.2);';
const PLANT_GROUNDING_GLSL = GROUNDING_GLSL.replace(groundGrit,
  'float gGrit = detailWeight > 0. ? mix(0.5, fieldNoise(gPt * 6.4 + vWorldPos.y * 2.2), detailWeight) : 0.5;');

function buildBedTextures(terrain: TerrainRig, biome?: Biome): {
  bed: THREE.DataTexture;
  cover: THREE.DataTexture;
} {
  const { width, height } = terrain.fogTexture.image;
  const geo = terrain.terrainMesh.geometry;
  const xyz = geo.getAttribute('position');
  const colors = geo.getAttribute('color');
  const splat = geo.getAttribute('aSplat');
  const coverAttr = geo.getAttribute('aCover');
  const bed = new Float32Array(4 * xyz.count);
  const coverData = new Uint8Array(4 * xyz.count);
  const basalt = biome === 'mineral_crater';

  for (let i = 0; i < xyz.count; i++) {
    const snow = coverAttr.getX(i);
    const keep = 1 - snow;
    const g = splat.getX(i) * keep;
    const d = splat.getY(i) * keep;
    const r = splat.getZ(i) * keep;
    const s = splat.getW(i) * keep;
    const sum = g + d + r + s + snow;
    const inv = sum > 0.0001 ? 1 / sum : 1;

    const stoneR = basalt ? 0.34 * 0.65 : 0.34;
    const stoneG = basalt ? 0.31 * 0.55 : 0.31;
    const stoneB = basalt ? 0.27 * 0.52 : 0.27;
    const texR = (g * 0.12 + d * 0.24 + r * stoneR + s * 0.50 + snow * 0.74) * inv;
    const texG = (g * 0.20 + d * 0.17 + r * stoneG + s * 0.43 + snow * 0.78) * inv;
    const texB = (g * 0.03 + d * 0.10 + r * stoneB + s * 0.28 + snow * 0.84) * inv;

    const vr = colors.getX(i);
    const vg = colors.getY(i);
    const vb = colors.getZ(i);
    bed[4 * i] = THREE.MathUtils.lerp(vr, texR, 0.62);
    bed[4 * i + 1] = THREE.MathUtils.lerp(vg, texG, 0.62);
    bed[4 * i + 2] = THREE.MathUtils.lerp(vb, texB, 0.62);
    bed[4 * i + 3] = xyz.getY(i);

    coverData[4 * i] = Math.round(THREE.MathUtils.clamp(snow, 0, 1) * 255);
    coverData[4 * i + 1] = Math.round(THREE.MathUtils.clamp(g, 0, 1) * 255);
    coverData[4 * i + 2] = Math.round(THREE.MathUtils.clamp(r, 0, 1) * 255);
    coverData[4 * i + 3] = Math.round(THREE.MathUtils.clamp(coverAttr.getW(i), 0, 1) * 255);
  }
  const bedTex = new THREE.DataTexture(bed, width + 1, height + 1, THREE.RGBAFormat, THREE.FloatType);
  bedTex.needsUpdate = true;
  const coverTex = new THREE.DataTexture(coverData, width + 1, height + 1, THREE.RGBAFormat);
  coverTex.needsUpdate = true;
  return { bed: bedTex, cover: coverTex };
}

function biomeBedrockColor(templateId: string, biome?: Biome): THREE.Color {
  const rock = groundPigments(templateId, biome).rock.clone();
  const luma = rock.r * 0.2126 + rock.g * 0.7152 + rock.b * 0.0722;
  const baseR = THREE.MathUtils.lerp(rock.r, luma * 1.02, 0.36);
  const baseG = THREE.MathUtils.lerp(rock.g, luma * 1.00, 0.36);
  const baseB = THREE.MathUtils.lerp(rock.b, luma * 0.96, 0.36);
  const out = new THREE.Color(
    THREE.MathUtils.lerp(baseR, 0.31, 0.40),
    THREE.MathUtils.lerp(baseG, 0.30, 0.40),
    THREE.MathUtils.lerp(baseB, 0.28, 0.40),
  );
  if (biome === 'mineral_crater') {
    out.r *= 0.65;
    out.g *= 0.55;
    out.b *= 0.52;
  }
  return out;
}

/** Harmonizes geological rock props with the terrain cliff texture & biome bedrock,
 * adds snow/moss top weathering, foliage variety, and blends prop bases seamlessly into the ground. */
export class SceneryGrounding {
  private readonly bed: THREE.DataTexture;
  private readonly cover: THREE.DataTexture;
  private readonly dummyTex: THREE.DataTexture;
  private readonly cliffTex: THREE.Texture | null;
  private readonly bedrockColor: THREE.Color;
  private readonly wrapped = new Map<string, THREE.Material>();

  constructor(terrain: TerrainRig, map: MapDocument, biome?: Biome, cliffTex?: THREE.Texture) {
    const built = buildBedTextures(terrain, biome);
    this.bed = built.bed;
    this.cover = built.cover;
    this.cliffTex = cliffTex ?? null;
    this.dummyTex = new THREE.DataTexture(new Uint8Array([128, 128, 128, 255]), 1, 1, THREE.RGBAFormat);
    this.dummyTex.needsUpdate = true;
    this.bedrockColor = biomeBedrockColor(map.templateId, biome);
  }

  apply(propId: string, mesh: THREE.Object3D): void {
    const profile = PROFILES[propId];
    if (!profile) return;
    mesh.traverse((node) => {
      if (!isModelMesh(node)) return;
      node.material = Array.isArray(node.material)
        ? node.material.map((m) => this.wrap(m, profile))
        : this.wrap(node.material, profile);
    });
  }

  private wrap(source: THREE.Material, profile: GroundingProfile): THREE.Material {
    if (!(source instanceof THREE.MeshStandardMaterial)) return source;
    const cacheKey = `${source.uuid}/${profile.key}`;
    const cached = this.wrapped.get(cacheKey);
    if (cached) return cached;

    const material = source.clone();
    material.onBeforeRender = source.onBeforeRender;
    const programKey = `${source.customProgramCacheKey()}/scenery-ground-v2-${profile.key}`;
    material.customProgramCacheKey = () => programKey;
    material.onBeforeCompile = (shader, renderer) => {
      source.onBeforeCompile(shader, renderer);
      const plant = profile.key === 'verge' || profile.key === 'shrub';
      if (plant) {
        const fogSample = 'vec4 tileFog = fullyVisible ? vec4(1.) : texture2D(uFogTex, (floor(vGround) + .5) * uTileSize);';
        if (shader.fragmentShader.includes(fogSample)) {
          // Reject wholly unknown tiles before sampling plant textures or evaluating lighting.
          shader.fragmentShader = shader.fragmentShader.replace(fogSample, '')
            .replace('if (tileFog.g < .1) discard;', '')
            .replace('#include <map_fragment>', `${fogSample}\nif (tileFog.g < .1) discard;\n#include <map_fragment>`);
        }
        // A smooth pixel footprint filter removes aliased micro-grit while retaining
        // the broad pigment, contact AO, textures, and direct/indirect lighting.
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <map_fragment>', `#include <map_fragment>
            float footprint = max(length(dFdx(vWorldPos)), length(dFdy(vWorldPos)));
            float detailWeight = 1. - smoothstep(.065, .145, footprint);`)
          .replace('float patFine = fieldNoise(vWorldPos.xz * 6.8 - vWorldPos.y * 4.7);',
            'float patFine = detailWeight > 0. ? mix(0.5, fieldNoise(vWorldPos.xz * 6.8 - vWorldPos.y * 4.7), detailWeight) : 0.5;')
          .replace('float gritR = fieldNoise(vWorldPos.xz * 5.4 + vWorldPos.y * 3.8);',
            'float gritR = detailWeight > 0. ? mix(0.5, fieldNoise(vWorldPos.xz * 5.4 + vWorldPos.y * 3.8), detailWeight) : 0.5;');
      }
      shader.uniforms.uSceneryBed = { value: this.bed };
      shader.uniforms.uSceneryCover = { value: this.cover };
      shader.uniforms.uCliffTex = { value: this.cliffTex ?? this.dummyTex };
      shader.uniforms.uHasCliffTex = { value: this.cliffTex ? 1.0 : 0.0 };
      shader.uniforms.uBedrockColor = { value: this.bedrockColor };
      shader.uniforms.uBedrockStrength = { value: profile.bedrockStrength };
      shader.uniforms.uFoliageVariety = { value: profile.foliageVariety };
      shader.uniforms.uSnowCap = { value: profile.snowCap };
      shader.uniforms.uSeamHeight = { value: profile.seamHeight };
      shader.uniforms.uSeamBlend = { value: profile.seamBlend };
      shader.uniforms.uSeamAO = { value: profile.seamAO };

      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vWorldNormal;')
        .replace(
          '#include <defaultnormal_vertex>',
          `#include <defaultnormal_vertex>
          vec3 gLocalNorm = objectNormal;
          #ifdef USE_INSTANCING
            gLocalNorm = mat3(instanceMatrix) * gLocalNorm;
          #endif
          vWorldNormal = normalize(mat3(modelMatrix) * gLocalNorm);`,
        );

      shader.fragmentShader =
        `uniform sampler2D uSceneryBed, uSceneryCover, uCliffTex;
         uniform vec3 uBedrockColor;
         uniform float uHasCliffTex, uBedrockStrength, uFoliageVariety, uSnowCap, uSeamHeight, uSeamBlend, uSeamAO;
         varying vec3 vWorldNormal;\n` +
        shader.fragmentShader.replace(
          '#include <color_fragment>',
          `#include <color_fragment>\n${plant ? PLANT_GROUNDING_GLSL : GROUNDING_GLSL}`,
        );
    };
    this.wrapped.set(cacheKey, material);
    return material;
  }

  dispose(): void {
    for (const mat of this.wrapped.values()) mat.dispose();
    this.wrapped.clear();
    this.bed.dispose();
    this.cover.dispose();
    this.dummyTex.dispose();
  }
}

function groundingGeometry(skirt: boolean): THREE.BufferGeometry {
  const positions: number[] = [], colors: number[] = [];
  const ink = new THREE.Color();
  function vertex(x: number, y: number, z: number, tint: number) {
    positions.push(x,y,z);
    ink.setHex(tint).toArray(colors,colors.length);
  }
  if (skirt) {
    // The pattern runs across adjacent triangles in world space. An identical
    // base pigment at the three vertices prevents a conspicuous diagonal seam.
    vertex(0,0,0,0x625e50); vertex(1,0,0,0x625e50); vertex(0,0,1,0x625e50);
  } else {
    // Two shallow, open-bottom caps: damp ochre soil and lichen on a loose stone.
    for (const [cx,cz,rx,rz,h,base,top] of [
      [-.044,.014,.115,.063,.049,0x645339,0x8e7957],
      [.077,-.017,.059,.043,.059,0x5e6045,0x89896a],
    ] as const) {
      for (let i=0; i<4; i++) {
        const a=i*Math.PI/2, b=a+Math.PI/2;
        vertex(cx+rx*Math.cos(b),0,cz+rz*Math.sin(b),base);
        vertex(cx+rx*Math.cos(a),0,cz+rz*Math.sin(a),base);
        vertex(cx-.13*rx,h,cz+.12*rz,top);
      }
    }
    // Five leaning, tapered blades sharing the rubble's vertex-painted draw.
    for (let i=0; i<5; i++) {
      const a=i*2.40, c=Math.cos(a), s=Math.sin(a);
      const x=-.014+.043*c, z=.012+.040*s;
      vertex(x-.015*s,.018,z+.015*c,0x4b5033);
      vertex(x+.015*s,.018,z-.015*c,0x57583a);
      vertex(x+.041*c,.092+.016*(i%3),z+.041*s,0x919357);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions,3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors,3));
  geometry.setAttribute('retaining', new THREE.Float32BufferAttribute(new Float32Array(positions.length/3).fill(skirt ? 1 : 0),1));
  geometry.computeVertexNormals();
  return geometry;
}

interface GroundSlot { index: number; matrix: THREE.Matrix4; owner: THREE.Object3D }

/** Dense static instances. Demolition only rewrites the slot filled by the last survivor. */
class GroundInstances {
  private readonly slots: GroundSlot[] = [];
  mesh: THREE.InstancedMesh;

  constructor(private readonly name: string, geometry: THREE.BufferGeometry, material: THREE.Material) {
    this.mesh = this.allocate(geometry,material,32);
  }

  private allocate(geometry: THREE.BufferGeometry, material: THREE.Material, count: number) {
    geometry.setAttribute('footingCell',new THREE.InstancedBufferAttribute(new Float32Array(2*count),2).setUsage(THREE.DynamicDrawUsage));
    const mesh = new THREE.InstancedMesh(geometry,material,count);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.name = this.name;
    mesh.count = 0;
    mesh.visible = false;
    mesh.matrixAutoUpdate = mesh.frustumCulled = false;
    mesh.receiveShadow = true;
    return mesh;
  }

  private write(slot: GroundSlot) {
    const { index, owner } = slot, mesh = this.mesh;
    mesh.setMatrixAt(index,slot.matrix);
    mesh.instanceMatrix.addUpdateRange(index*16,16);
    mesh.instanceMatrix.needsUpdate = true;
    const cell = mesh.geometry.getAttribute('footingCell') as THREE.InstancedBufferAttribute;
    cell.setXY(index,Math.floor(owner.position.x),Math.floor(owner.position.z));
    cell.addUpdateRange(index*2,2);
    cell.needsUpdate = true;
  }

  insert(owner: THREE.Object3D, matrix: THREE.Matrix4): GroundSlot {
    const prior = this.mesh;
    if (prior.count === prior.instanceMatrix.count) {
      this.mesh = this.allocate(prior.geometry.clone(),prior.material as THREE.Material,prior.count*2);
      prior.parent?.add(this.mesh);
      prior.removeFromParent();
      prior.dispose(); prior.geometry.dispose();
      for (const slot of this.slots) this.write(slot);
    }
    const slot = { index: this.slots.length, matrix, owner };
    this.slots.push(slot);
    this.write(slot);
    this.mesh.count = this.slots.length;
    this.mesh.visible = true;
    return slot;
  }

  remove(slot: GroundSlot) {
    const last = this.slots.pop()!;
    if (slot !== last) {
      last.index = slot.index;
      this.slots[last.index] = last;
      this.write(last);
    }
    this.mesh.count = this.slots.length;
    this.mesh.visible = this.mesh.count > 0;
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.dispose(); this.mesh.geometry.dispose();
    this.slots.length = 0;
  }
}

type GroundBase = { x: number; z: number; halfX: number; halfZ: number };

/** One verge draw for the settlement and one optional draw on exposed slopes. */
export class FoundationGroundBatch {
  private readonly material = new THREE.MeshStandardMaterial({ vertexColors:true, side:THREE.DoubleSide, roughness:1 });
  private readonly verge = new GroundInstances('Foundation verge clusters',groundingGeometry(false),this.material);
  private readonly toe = new GroundInstances('Foundation slope toes',groundingGeometry(true),this.material);
  private readonly removals = new Map<THREE.Object3D, () => void>();

  prewarm(fog: SceneryFog, bed: THREE.DataTexture, compile: (node: THREE.Object3D, clipped: boolean) => void): void {
    if (this.verge.mesh.material !== this.material) return;
    const mesh = this.verge.mesh;
    const wrapped = fog.track(mesh,0).parts[0]!.lit as THREE.Material;
    // A verge may straddle explored ground while its owner is still in the shroud.
    // Sample its owner's tile once per vertex in addition to the shared fragment fog.
    const patch = wrapped.onBeforeCompile;
    wrapped.onBeforeCompile = (shader, renderer) => {
      patch.call(wrapped,shader,renderer);
      shader.uniforms.uFootingBed = { value: bed };
      shader.vertexShader = 'attribute float retaining; attribute vec2 footingCell; uniform sampler2D uFogTex, uFootingBed; uniform bool fullyVisible; varying float vFootingLive, vRetaining;\n' +
        shader.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
          vec3 footingPos = (modelMatrix * instanceMatrix * vec4(transformed, 1.)).xyz;
          ivec2 corner = clamp(ivec2(floor(footingPos.xz + .5)), ivec2(0), textureSize(uFootingBed,0)-1);
          vec4 soil = texelFetch(uFootingBed, corner, 0);
          float rise = smoothstep(.02,.36,footingPos.y-soil.a);
          vRetaining = retaining;
          float soilMix = mix(.76-.49*rise, .48-.40*rise, retaining);
          vColor.rgb = mix(vColor.rgb, soil.rgb * (1.-.18*retaining), soilMix);
          vec4 ownerFog = fullyVisible ? vec4(1.) : texelFetch(uFogTex, ivec2(footingCell), 0);
          vFootingLive = ownerFog.b;
          if (ownerFog.g < .1) gl_Position = vec4(2.,2.,2.,1.);`);
      shader.fragmentShader = 'varying float vFootingLive, vRetaining;\n' + shader.fragmentShader
        .replace('#include <color_fragment>', `#include <color_fragment>
          if (vRetaining > .5) {
            // Interrupted, staggered courses survive a change of triangle, module or LOD.
            vec3 p = vWorldPos;
            float course = p.y*7. + .14*fieldNoise(p.xz*4.);
            float joint = (p.x+p.z)*3.2 + .5*mod(floor(course),2.);
            vec2 grid = vec2(joint,course);
            vec2 aa = max(fwidth(grid),vec2(.014));
            vec2 seam = 1.-smoothstep(vec2(0.),aa+.045,.5-abs(fract(grid)-.5));
            float detail = 1.-smoothstep(.18,.52,max(aa.x,aa.y));
            float mottling = fieldNoise(floor(grid)+vec2(9.,17.));
            diffuseColor.rgb *= 1.+detail*((mottling-.5)*.24-.32*max(seam.x,seam.y));
            diffuseColor.rgb *= mix(vec3(1.),vec3(.81,.92,.74),smoothstep(.42,.78,fieldNoise(p.xz*2.+p.y)));
          }`)
        .replace('tileFog.r < .99 || uVisibilityLimit < .5','tileFog.r < .99 || vFootingLive < .99 || uVisibilityLimit < .5')
        .replace('fieldFog(gl_FragColor.rgb, vis, uVisibilityLimit)','fieldFog(gl_FragColor.rgb, vis, min(vFootingLive,uVisibilityLimit))');
    };
    const key = wrapped.customProgramCacheKey();
    wrapped.customProgramCacheKey = () => key + '/footing-cell';
    mesh.material = this.toe.mesh.material = wrapped;
    mesh.visible = true;
    compile(mesh,false);
    mesh.visible = mesh.count > 0;
  }

  add(root: THREE.Object3D, base: GroundBase, terrain: TerrainRig, wall: boolean, skirt: readonly THREE.Matrix4[] = [], details = true): void {
    if (!skirt.length && !details) return;
    const vergeSlots: GroundSlot[] = [], toeSlots: GroundSlot[] = [];
    const attach = () => {
      const parent = root.parent!;
      const cell = Math.imul(Math.round(base.x*32),73856093) ^ Math.imul(Math.round(base.z*32),19349663);
      const seed = (cell ^ (cell >>> 16)) >>> 0;
      // One interruption every few wall segments. Keep house doors and wall joins clear.
      if (details && (!wall || seed%3===0)) for (let i=0; i<(wall ? 1 : 2); i++) {
        const sx = ((seed&1)===i ? -1 : 1), sz = ((seed>>1&1)===i ? -1 : 1);
        const alongX = wall ? base.halfX >= base.halfZ : Boolean(i);
        const fraction = wall ? .32 : .66+.19*((seed>>4&15)/15);
        const x = base.x + sx*(alongX ? base.halfX*fraction : base.halfX+.052);
        const z = base.z + sz*(alongX ? base.halfZ+.052 : base.halfZ*fraction);
        const y = terrain.getHeightAtWorld(x,z);
        const cover = terrain.terrainMesh?.geometry.getAttribute('aCover');
        if (cover) {
          const {width,height} = terrain.fogTexture.image;
          const corner = THREE.MathUtils.clamp(Math.round(z),0,height)*(width+1)+THREE.MathUtils.clamp(Math.round(x),0,width);
          if (cover.getW(corner) > .49 || cover.getX(corner) > .55) continue;
        }
        const normal = terrain.getNormalAtWorld?.(x,z,scratchNormal) ?? UP;
        if (normal.y < .73) continue;
        scratchQuat.setFromUnitVectors(UP,normal);
        scratchYaw.setFromAxisAngle(UP,(seed%97)*.17+i*2.4);
        scratchScale.setScalar(.78+(seed>>8&31)*.013);
        const matrix = new THREE.Matrix4().compose(scratchPos.set(x,y-.013,z),scratchQuat.multiply(scratchYaw),scratchScale);
        vergeSlots.push(this.verge.insert(root,matrix));
      }
      for (const face of skirt) toeSlots.push(this.toe.insert(root,face));
      if (vergeSlots.length && !this.verge.mesh.parent) parent.add(this.verge.mesh);
      if (toeSlots.length && !this.toe.mesh.parent) parent.add(this.toe.mesh);
    };
    const detach = () => {
      for (const slot of vergeSlots) this.verge.remove(slot);
      for (const slot of toeSlots) this.toe.remove(slot);
      vergeSlots.length = toeSlots.length = 0;
    };
    this.remove(root);
    // Streamed replacements can spend several frames staged outside the scene.
    root.addEventListener('added',attach);
    root.addEventListener('removed',detach);
    this.removals.set(root, () => {
      root.removeEventListener('added',attach); root.removeEventListener('removed',detach);
      detach();
    });
    if (root.parent) attach();
  }

  remove(root: THREE.Object3D): void {
    this.removals.get(root)?.();
    this.removals.delete(root);
  }

  dispose(): void {
    for (const remove of this.removals.values()) remove();
    this.removals.clear();
    this.verge.dispose(); this.toe.dispose();
    this.material.dispose();
  }
}
