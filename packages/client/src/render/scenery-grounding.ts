import * as THREE from 'three';
import type { MapDocument, TerrainType } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import type { Biome } from './cultural-scenery.js';
import { groundPigments } from './cultural-palette.js';
import { isModelMesh } from '../assets/model-nodes.js';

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
