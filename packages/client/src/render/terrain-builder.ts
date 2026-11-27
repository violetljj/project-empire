import * as THREE from 'three';
import { buildMapSection, sectionPigment, sectionNormal, sectionUniforms } from './map-section.js';
import { culturalPalette, groundPigments } from './cultural-palette.js';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';
import { createTerrainFog } from './terrain-fog.js';
import { createRiverMaterial } from './river-water.js';
import { fogPaletteUniforms } from './scene-palette.js';
import type { MapDocument, MapTemplateDef, TerrainType } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';

const ELEVATION_STEP = 0.75;
const WATER_DEPTH = 0.29;

// The surface, cut earth and water all sample the same atlas after lighting.
// Ink on an unknown tile is independent of its terrain, height, shadows and time.
const NOISE_GLSL = /* glsl */ `
  float fieldHash(vec2 p) {
    vec3 q = fract(p.xyx * vec3(.1031, .11369, .13787));
    q += dot(q, q.yzx + 19.19);
    return fract((q.x + q.y) * q.z);
  }
  float fieldNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3. - 2. * f);
    return mix(mix(fieldHash(i), fieldHash(i + vec2(1,0)), f.x),
               mix(fieldHash(i + vec2(0,1)), fieldHash(i + 1.), f.x), f.y);
  }`;

export const FOG_GLSL = /* glsl */ `
  uniform sampler2D uFogTex;
  uniform vec2 uTileSize;
  uniform vec3 uFogInkA, uFogInkB, uFogDuskA, uFogDuskB;
  varying vec2 vGround;
  ${NOISE_GLSL}
  float fieldCloud(vec2 p) { return .67 * fieldNoise(p * .18) + .33 * fieldNoise(p * .46 + 3.7); }
  vec3 fieldInk(float cloud) {
    vec3 ink = mix(uFogInkA, uFogInkB, cloud);
    #ifndef TONE_MAPPING
      ink *= .17 + .37 * ink;
    #endif
    return ink;
  }
  vec4 fieldVisibility(vec2 p, float safeInterior) {
    if (safeInterior > .99) return vec4(1., 1., 0., 1.);
    vec2 uv = p * uTileSize;
    float cloud = fieldCloud(p);
    vec2 drift = vec2(cloud - .5, fieldNoise(p * .31 + 5.) - .5) * .34;
    vec2 inkUV = uv + drift * uTileSize;
    vec2 edge = texture2D(uFogTex, inkUV).gb * .52;
    vec2 d = uTileSize * .74;
    edge += .12 * (texture2D(uFogTex, inkUV + vec2(d.x,0)).gb
                 + texture2D(uFogTex, inkUV - vec2(d.x,0)).gb
                 + texture2D(uFogTex, inkUV + vec2(0,d.y)).gb
                 + texture2D(uFogTex, inkUV - vec2(0,d.y)).gb);
    // In an unknown tile the bilinear Chebyshev distance never exceeds 0.75:
    // its own centre is zero and its three adjacent samples are at most one.
    // Feathering inwards stays continuous across the grid without revealing terrain.
    float interior = texture2D(uFogTex, uv).a * 3.;
    float known = smoothstep(.76, 1.9 + (cloud-.5)*.43, interior);
    float lit = smoothstep(.18, .93, edge.y);
    return vec4(known, lit, cloud, 1.);
  }
  vec4 fieldVisibility(vec2 p) {
    return fieldVisibility(p, texture2D(uFogTex, (floor(p)+.5)*uTileSize).r);
  }
  vec3 fieldFog(vec3 pigment, vec4 f, float litCap) {
    float luma = clamp(dot(pigment, vec3(.299,.587,.114)), 0., 1.);
    #ifndef TONE_MAPPING
      luma = sqrt(luma);
    #endif
    vec3 dusk = mix(uFogDuskA, uFogDuskB, luma);
    // These theme swatches are painted in display RGB. In a linear HDR target
    // use the low-light inverse of our ACES curve before the final OutputPass.
    #ifndef TONE_MAPPING
      dusk *= .17 + .37 * dusk;
    #endif
    vec3 memory = mix(dusk, clamp(pigment, 0., 1.), .10);
    return mix(fieldInk(f.z), mix(memory, pigment, min(f.y,litCap)), f.x);
  }
  vec3 fieldFog(vec3 pigment, vec2 p, float litCap) { return fieldFog(pigment, fieldVisibility(p), litCap); }
  vec3 fieldFog(vec3 pigment, vec2 p) { return fieldFog(pigment, p, 1.); }`;

function isWater(t: TerrainType | undefined): boolean {
  return t === 'shallow_water' || t === 'deep_water';
}

// Distances live on the fan's half-tile lattice, including its centre vertices.
// Seeding every dry cell's footprint gives exactly zero at the geometric shore.
function buildWaterField(map: MapDocument) {
  const { width: w, height: h } = map;
  const cols = w * 2 + 1,
    rows = h * 2 + 1;
  const bank = new Float32Array(cols * rows).fill(Math.hypot(w, h));
  const wet = Uint8Array.from(map.terrain, (t) => Number(isWater(t)));
  const flow = new Float32Array(w * h * 2);
  let crossX = 0,
    crossZ = 0;
  for (let z = 0; z < h; z++)
    for (let x = 0; x < w; x++) {
      const i = z * w + x;
      if (x && wet[i] !== wet[i - 1]) crossX++;
      if (z && wet[i] !== wet[i - w]) crossZ++;
      if (wet[i]) continue;
      for (let j = 0; j < 3; j++) {
        const start = (2 * z + j) * cols + 2 * x;
        bank.fill(0, start, start + 3);
      }
    }
  const diagonal = Math.SQRT1_2;
  for (const dir of [1, -1]) {
    for (let z = dir > 0 ? 0 : rows - 1; z >= 0 && z < rows; z += dir) {
      for (let x = dir > 0 ? 0 : cols - 1; x >= 0 && x < cols; x += dir) {
        const i = z * cols + x;
        if (!bank[i]) continue;
        const prevX = x - dir,
          prevZ = z - dir;
        let d = bank[i]!;
        if (prevX >= 0 && prevX < cols) d = Math.min(d, bank[i - dir]! + 0.5);
        if (prevZ >= 0 && prevZ < rows) {
          const j = i - dir * cols;
          d = Math.min(d, bank[j]! + 0.5);
          if (x) d = Math.min(d, bank[j - 1]! + diagonal);
          if (x + 1 < cols) d = Math.min(d, bank[j + 1]! + diagonal);
        }
        bank[i] = d;
      }
    }
  }
  // The local covariance of wet tiles follows bends and the dominant map axis
  // resolves the sign. Round pools and wide still reaches inherit a steady drift.
  const baseX = crossZ > crossX ? 1 : 0,
    baseZ = 1 - baseX;
  for (let z = 0; z < h; z++)
    for (let x = 0; x < w; x++) {
      const i = z * w + x;
      if (!wet[i]) continue;
      let sx = 0,
        sz = 0,
        xx = 0,
        zz = 0,
        xz = 0,
        n = 0;
      for (let dz = -5; dz <= 5; dz++)
        for (let dx = -5; dx <= 5; dx++) {
          if (dx * dx + dz * dz > 26) continue;
          const sample =
            THREE.MathUtils.clamp(z + dz, 0, h - 1) * w + THREE.MathUtils.clamp(x + dx, 0, w - 1);
          if (!wet[sample]) continue;
          n++;
          sx += dx;
          sz += dz;
          xx += dx * dx;
          zz += dz * dz;
          xz += dx * dz;
        }
      xx -= (sx * sx) / n;
      zz -= (sz * sz) / n;
      xz -= (sx * sz) / n;
      const angle = 0.5 * Math.atan2(2 * xz, xx - zz);
      let ux = Math.cos(angle),
        uz = Math.sin(angle);
      if (ux * baseX + uz * baseZ < 0) {
        ux = -ux;
        uz = -uz;
      }
      const directional = THREE.MathUtils.smoothstep(
        Math.hypot(xx - zz, 2 * xz) / Math.max(1, xx + zz),
        0.09,
        0.65,
      );
      ux = THREE.MathUtils.lerp(baseX, ux, directional);
      uz = THREE.MathUtils.lerp(baseZ, uz, directional);
      const len = Math.hypot(ux, uz) || 1;
      flow[2 * i] = ux / len;
      flow[2 * i + 1] = uz / len;
    }
  return { flow, distanceAt: (x: number, z: number) => bank[2 * z * cols + 2 * x]! };
}

// Bake valley shelter and convex ridges from the original terrain elevations.
function bakeLandform(map: MapDocument, groundAt: (x: number, z: number) => number): THREE.DataTexture {
  const { width: w, height: h } = map;
  const values = new Uint8Array((w + 1) * (h + 1) * 4);
  const sun = BATTLE_SUN_OFFSET.clone().setY(0).normalize();
  const rays = [[1,0], [0,1], [-1,0], [0,-1], [1,1], [-1,1], [-1,-1], [1,-1]] as const;
  const height = (x: number, z: number) => groundAt(Math.min(w, Math.max(0, x)), Math.min(h, Math.max(0, z)));
  for (let z = 0; z <= h; z++) {
    for (let x = 0; x <= w; x++) {
      const ground = groundAt(x, z);
      let shelter = 0, convexity = 0, sunSlope = 0;
      for (const [dx, dz] of rays) {
        const near = (height(x + 2*dx, z + 2*dz) - ground) * .5;
        const far = (height(x + 6*dx, z + 6*dz) - ground) / 6;
        const inverseLength = dx && dz ? Math.SQRT1_2 : 1;
        shelter += Math.max(0, near, far) * inverseLength;
        const rise = (.45*near + .55*far) * inverseLength;
        convexity -= rise;
        sunSlope -= rise * (sun.x*dx + sun.z*dz) * inverseLength;
      }
      const i = 4 * (z * (w + 1) + x);
      values[i] = Math.round(255 * THREE.MathUtils.smoothstep(shelter / 8, 0, .48));
      values[i+1] = Math.round(255 * THREE.MathUtils.smoothstep(convexity / 8, .015, .36));
      // Low-frequency warmth across open plains; the facing slope dominates on ridgelines.
      const plain = .075*Math.sin(x*.092 + z*.047) + .045*Math.sin(z*.123 - x*.041);
      values[i+2] = Math.round(255 * THREE.MathUtils.smoothstep(sunSlope / 4 + plain, -.21, .21));
    }
  }
  // Woodland pigment stays in the soil after harvesting. Overlapping crowns darken the forest interior.
  for (const { defId, tileX, tileY } of map.placements) {
    if (!defId.endsWith('_tree') && defId !== 'bamboo_grove') continue;
    for (let z = Math.max(0, tileY-3); z <= Math.min(h, tileY+4); z++) {
      for (let x = Math.max(0, tileX-3); x <= Math.min(w, tileX+4); x++) {
        const dx = x-tileX-.5, dz = z-tileY-.5;
        const canopy = Math.max(0, 1-(dx*dx + dz*dz)/12.25);
        const a = 4*(z*(w+1)+x)+3;
        values[a] = Math.min(255, values[a]! + Math.round(125*canopy*canopy));
      }
    }
  }
  const texture = new THREE.DataTexture(values, w + 1, h + 1, THREE.RGBAFormat);
  texture.minFilter = texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export interface TerrainRig {
  group: THREE.Group;
  terrainMesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  waterMesh: THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
  fogTexture: THREE.DataTexture;
  fullyVisible: THREE.IUniform<boolean>;
  updateFog: (fogGrid: Uint8Array) => void;
  updateWater: (elapsedSec: number) => void;
  updateView: (camera: THREE.OrthographicCamera) => void;
  getHeightAtWorld: (wx: number, wz: number) => number;
  getWaterHeightAtWorld: (wx: number, wz: number) => number;
  getNormalAtWorld: (wx: number, wz: number, target?: THREE.Vector3) => THREE.Vector3;
  dispose: () => void;
}

export function buildTerrainRig(map: MapDocument, assets?: AssetManager, environment?: THREE.Texture | null,
  maxAnisotropy = 1, biome?: MapTemplateDef['biome']): TerrainRig {
  const { width: w, height: h } = map;
  // Staged scenarios use their own template ID instead of a registered RMS template.
  if (map.templateId === 'naval_clash') biome = 'archipelago';
  const culture = culturalPalette(biome);
  const palette = groundPigments(map.templateId, biome);
  const group = new THREE.Group();
  const tileAt = (x: number, z: number) =>
    THREE.MathUtils.clamp(z, 0, h - 1) * w + THREE.MathUtils.clamp(x, 0, w - 1);
  const stride = w + 1;
  const count = stride * (h + 1);
  const positions = new Float32Array(count * 3),
    colors = new Float32Array(count * 3);
  const weights = new Float32Array(count * 4),
    cover = new Float32Array(count * 4);
  const waterLevels = new Float32Array(count);
  const indices: number[] = [];

  for (let z = 0; z <= h; z++) {
    for (let x = 0; x <= w; x++) {
      const i = z * stride + x;
      let low = Infinity,
        high = -Infinity,
        height = 0,
        wet = 0,
        surface = 0;
      let grass = 0,
        dirt = 0,
        rock = 0,
        sand = 0,
        snow = 0,
        meadow = 0;
      let r = 0,
        g = 0,
        b = 0;
      for (let dz = -1; dz <= 0; dz++) {
        for (let dx = -1; dx <= 0; dx++) {
          const tile = tileAt(x + dx, z + dz);
          const t = map.terrain[tile] ?? 'grass';
          const e = (map.elevation[tile] ?? 1) * ELEVATION_STEP;
          height += (e - (t === 'deep_water' ? 0.19 : 0)) * 0.25;
          low = Math.min(low, e);
          high = Math.max(high, e);
          if (isWater(t)) {
            wet++;
            surface += e + WATER_DEPTH;
          }
          if (t === 'dirt') dirt++;
          else if (t === 'rock') rock++;
          else if (t === 'sand' || isWater(t)) sand++;
          else grass++;
          if (t === 'snow') snow++;
          if (t === 'meadow') meadow++;
          const c = palette[t];
          r += c.r * 0.25;
          g += c.g * 0.25;
          b += c.b * 0.25;
        }
      }

      // A worn apron with a short tapered footpath at each starting hall.
      // It only stains turf. Shorelines, cliffs and the simulated terrain stay intact.
      let wear = 0;
      for (const s of map.playerStarts) {
        const dx = x - s.tileX - 0.5,
          dz = z - s.tileY - 0.5;
        if (Math.abs(dx) > 6 || Math.abs(dz) > 7) continue;
        const wobble = Math.sin(x * 1.7 + z * 0.7) * 0.24;
        const court = 1 - THREE.MathUtils.smoothstep(Math.hypot(dx * 0.87, dz), 1.7, 3.35 + wobble);
        const laneEdge = Math.abs(dx - 0.65 * Math.sin(dz * 0.8) - dz * 0.27);
        const lane =
          (1 - THREE.MathUtils.smoothstep(laneEdge, 0.12, 1.15)) *
          (1 - THREE.MathUtils.smoothstep(dz, 3, 6.5)) *
          THREE.MathUtils.smoothstep(dz, 0, 2);
        wear = Math.max(wear, court * 0.8, lane * 0.71);
      }
      const worn = wear * (grass - snow);
      grass -= worn;
      dirt += worn;
      const cliff = THREE.MathUtils.smoothstep(high - low, 0.55, 1.7) * 0.78;
      const keep = 1 - cliff;
      positions.set([x, height, z], i * 3);
      const pigment = 0.25 * worn;
      colors.set(
        [
          THREE.MathUtils.lerp(r, palette.dirt.r, pigment),
          THREE.MathUtils.lerp(g, palette.dirt.g, pigment),
          THREE.MathUtils.lerp(b, palette.dirt.b, pigment),
        ],
        i * 3,
      );
      weights.set(
        [grass * 0.25 * keep, dirt * 0.25 * keep, rock * 0.25 * keep + cliff, sand * 0.25 * keep],
        i * 4,
      );
      // The sand texture also covers the riverbed. Only dry sand carries wind ripples.
      cover.set([snow * 0.25 * keep, meadow * 0.25, (sand - wet) * 0.25 * keep, wet * 0.25], i * 4);
      waterLevels[i] = wet ? surface / wet : height;
      if (x < w && z < h) indices.push(i, i + stride, i + 1, i + 1, i + stride, i + stride + 1);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.setAttribute('aSplat', new THREE.BufferAttribute(weights, 4));
  geo.setAttribute('aCover', new THREE.BufferAttribute(cover, 4));
  geo.setIndex(indices);
  geo.computeVertexNormals();

  const { fogTexture, fullyVisible, updateFog } = createTerrainFog(w, h);
  const fogUniforms = {
    uFogTex: { value: fogTexture },
    uTileSize: { value: new THREE.Vector2(1 / w, 1 / h) },
    ...fogPaletteUniforms,
  };
  const fieldTime = { value: 0 };
  const groundAt = (x: number, z: number) => positions[3 * (z * stride + x) + 1]!;
  const landform = bakeLandform(map, groundAt);
  const waterAt = (x: number, z: number) => waterLevels[z * stride + x]!;
  function sampleSurface(wx: number, wz: number, normal?: THREE.Vector3): number {
    const x = THREE.MathUtils.clamp(wx, 0, w);
    const z = THREE.MathUtils.clamp(wz, 0, h);
    const ix = Math.min(Math.floor(x), w - 1),
      iz = Math.min(Math.floor(z), h - 1);
    const u = x - ix,
      v = z - iz;
    const b = groundAt(ix + 1, iz),
      c = groundAt(ix, iz + 1);
    // The index buffer splits the unit square along b–c. On each half the
    // height is affine and (-dy/dx, 1, -dy/dz) is its exact upward face normal.
    if (u + v <= 1) {
      const a = groundAt(ix, iz);
      normal?.set(a - b, 1, a - c).normalize();
      return a + u * (b - a) + v * (c - a);
    }
    const d = groundAt(ix + 1, iz + 1);
    normal?.set(c - d, 1, b - d).normalize();
    return d + (u - 1) * (d - c) + (v - 1) * (d - b);
  }
  const groundMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.97, depthFunc: THREE.LessDepth });
  // Inspect baked weights: a hall can add dirt, a slope stone, and a river sand.
  for (const [channel, define] of ['EMPIRE_TURF','EMPIRE_EARTH','EMPIRE_STONE','EMPIRE_SAND'].entries()) {
    for (let i = channel; i < weights.length; i += 4) {
      if (weights[i]! > 0) { groundMat.defines[define] = 1; break; }
    }
  }
  if (map.terrain.includes('snow')) groundMat.defines.EMPIRE_SNOW = 1;
  const dunes = culture ? biome === 'desert_oasis' : biome !== 'archipelago' && biome !== 'mineral_crater';
  if (dunes && map.terrain.includes('sand')) groundMat.defines.EMPIRE_DUNES = 1;
  if (biome === 'east_asia_jiangnan') groundMat.defines.EMPIRE_JIANGNAN = 1;
  if (biome === 'japanese_sakura') groundMat.defines.EMPIRE_SAKURA = 1;
  if (biome === 'mineral_crater') groundMat.defines.EMPIRE_BASALT = 1;
  const skirtMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.98 });
  const textures = {
    uGrass: assets?.getTexture('grass'),
    uMeadow: assets?.getTexture('meadow_flowers'),
    uEarth: assets?.getTexture('dirt_path'),
    uStone: assets?.getTexture('cliff_rock'),
    uSand: assets?.getTexture('shallow_sand'),
    uSnow: assets?.getTexture('snow'),
  };
  const textured = Object.values(textures).every(Boolean);
  const anisotropy = Math.max(1, Math.min(16, maxAnisotropy));
  for (const texture of Object.values(textures)) {
    if (!texture || texture.anisotropy === anisotropy) continue;
    texture.anisotropy = anisotropy;
    texture.needsUpdate = true;
  }
  const groundBlend = /* glsl */ `
    vec2 p = vGround;
    float broad = fieldNoise(p * .172 + 4.1);
    float chips = fieldNoise(p * 3.2);
    // Break up just the interface: all four weights stay positive and sum to one.
    float breakup = vSplat.z * (1.17*(chips-.5) + .64*(broad-.5));
    vec4 soils = vSplat * (1.-breakup);
    soils.z += breakup;
    float roadLip = 4. * soils.y * (1.-soils.y);
  `;
  const groundTexture = /* glsl */ `
    vec2 uv = p * .32 + vec2(broad, fieldNoise(p*.14 + 2.1)) * .21;
    vec2 crossed = mat2(.82, .57, -.57, .82) * p * .185 + 2.3;
    // Open water has a pure sand bed. Sample only contributing paints, keeping
    // explicit gradients and a quad-wide margin for relief at material boundaries.
    vec4 contributing = abs(vSplat) + fwidth(vSplat);
    vec2 ux = dFdx(uv), uy = dFdy(uv), cx = dFdx(crossed), cy = dFdy(crossed);
    vec3 turf = vec3(0.), earth = vec3(0.), stone = vec3(0.), sand = vec3(0.);
    #ifdef EMPIRE_TURF
      if (contributing.x > 0.) {
        turf = mix(textureGrad(uGrass, uv, ux, uy).rgb, textureGrad(uGrass, crossed, cx, cy).rgb, .31);
        turf = mix(turf, textureGrad(uMeadow, crossed*1.94, cx*1.94, cy*1.94).rgb, .20 + vCover.y * .77) * vec3(.97,1.02,.90);
      }
    #endif
    #ifdef EMPIRE_EARTH
      if (contributing.y > 0.) earth = textureGrad(uEarth, crossed*1.43, cx*1.43, cy*1.43).rgb;
    #endif
    #ifdef EMPIRE_STONE
      if (contributing.z > 0.) stone = textureGrad(uStone, uv*.82, ux*.82, uy*.82).rgb;
    #endif
    #ifdef EMPIRE_SAND
      if (contributing.w > 0.) sand = textureGrad(uSand, crossed*1.14, cx*1.14, cy*1.14).rgb;
    #endif
    // Reveal fracture bands where the slope already exposes stone. Preserve the snowcap on level ground.
    float outcrop = (.10 + .24*broad)*soils.z;
    vec3 pigment = turf*soils.x + earth*soils.y + stone*soils.z + sand*soils.w;
    #ifdef EMPIRE_SNOW
      vec3 snow = texture2D(uSnow,uv*.91).rgb;
      pigment = mix(pigment, snow, vCover.x);
    #endif
    pigment = mix(pigment, stone, outcrop);
    // Differentiate each paint sample before blending. A biome colour change alone cannot form a raised seam.
    const vec3 lightness = vec3(.2126,.7152,.0722);
    vec4 paint = vec4(dot(turf,lightness), dot(earth,lightness), dot(stone,lightness), dot(sand,lightness));
    vec4 depthBySoil = (1.-vCover.x)*(1.-outcrop)*soils*vec4(.026,.095+.074*roadLip,.215,.049);
    depthBySoil.z += .185*outcrop;
    vec2 paintStep = vec2(dot(depthBySoil,dFdx(paint)), dot(depthBySoil,dFdy(paint)));
    #ifdef EMPIRE_SNOW
      float icePaint = dot(snow,lightness);
      paintStep += .082*vCover.x*(1.-outcrop)*vec2(dFdx(icePaint),dFdy(icePaint));
    #endif
    diffuseColor.rgb = mix(vColor.rgb, pigment, .62);
    float cover = soils.x * (1.-vCover.x);
    float grove = smoothstep(.25,.76,.68*broad + .32*fieldNoise(p*.41));
    vec3 herbs = mix(vec3(.78,.94,1.12),vec3(1.12,1.08,.94),grove);
    diffuseColor.rgb *= mix(vec3(1.), herbs, cover);
    // Broken paired brush marks in the turf. Their direction follows the swath
    // while the seed, spacing and hue vary locally, including at low zoom.
    vec2 g = mat2(.93,.37,-.37,.93)*p*3.2 + broad*.92;
    float seed = fieldHash(floor(g));
    vec2 blade = fract(g)-.5 - (vec2(seed,fieldHash(floor(g)+3.7))-.5)*.43;
    blade.x += blade.y*(1.6*seed-.78);
    float stem = abs(blade.x - clamp(blade.y,.0,.22)*.60);
    float pair = abs(blade.x + clamp(blade.y,.0,.16)*.48);
    float grain = (1.-smoothstep(.018,.042+fwidth(blade.x)*.44,min(stem,pair)))
                * smoothstep(-.035,.012,blade.y) * (1.-smoothstep(.12,.24,blade.y));
    diffuseColor.rgb += vec3(.080,.075,.028) * grain * cover * smoothstep(.49,.84,seed);
    #ifdef EMPIRE_SAKURA
      // A few pale petal flecks settle in the sheltered turf under the canopy.
      diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.78,.51,.54),
        grain*cover*vBiome.y*smoothstep(.83,.96,seed)*.7);
    #endif
  `;

  const biomePigment = /* glsl */ `
    float turfCover = soils.x*(1.-vCover.x);
    vec3 warmTurf = mix(vec3(.90,1.01,.98), vec3(1.13,1.075,.87), vBiome.x);
    vec3 groveInk = mix(warmTurf, vec3(.72,.88,.76), vBiome.y*.82);
    diffuseColor.rgb *= mix(vec3(1.), groveInk, turfCover);
    diffuseColor.rgb *= mix(vec3(1.), vec3(.95,.89,.83), roadLip*turfCover);
    float patina = vBiome.z * (.24+.46*soils.z) * (1.-vCover.x) * (1.-soils.w);
    vec3 warmGrey = dot(diffuseColor.rgb, vec3(.2126,.7152,.0722)) * vec3(1.13,1.02,.88);
    diffuseColor.rgb = mix(diffuseColor.rgb, warmGrey, patina);
    #ifdef EMPIRE_JIANGNAN
      // Celadon river mist pools on sheltered low slopes, leaving ridges legible.
      float mist = (1.-vBiome.z)*(.10+.26*vLandform.x)*(.45+.55*broad);
      diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.24,.37,.32),mist);
    #endif
    #ifdef EMPIRE_BASALT
      // Cut faces expose dark basalt; weathered soil collects ochre on the terraces.
      diffuseColor.rgb *= mix(vec3(1.), vec3(.65,.55,.52), soils.z);
      diffuseColor.rgb *= mix(vec3(1.), vec3(1.12,.94,.74), soils.y);
    #endif
  `;

  for (const mat of [groundMat, skirtMat]) {
    const isGround = mat === groundMat;
    mat.customProgramCacheKey = () =>
      `empire-field-${isGround ? (textured ? 'painted' : 'plain') : 'edge'}`;
    mat.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, fogUniforms, { fullyVisible });
      shader.vertexShader = shader.vertexShader
        .replace(
          '#include <common>',
          `#include <common>
        varying vec2 vGround;
        ${isGround ? 'attribute vec4 aSplat, aCover; varying vec4 vSplat, vCover; uniform sampler2D uLandform; varying vec2 vLandform; varying vec3 vBiome;' : 'attribute float aSoilDepth; varying vec2 vSection;'}`,
        )
        .replace(
          '#include <begin_vertex>',
          `#include <begin_vertex>
          vGround = (modelMatrix * vec4(transformed, 1.)).xz;
          ${isGround ? `vSplat = aSplat; vCover = aCover;
          vec4 land = texture2D(uLandform, (vGround+.5)/vec2(textureSize(uLandform,0)));
          vLandform = land.rg;
          vBiome = vec3(land.b, max(land.r, land.a), smoothstep(1.3, 3.25, position.y));` : 'vSection = vec2(position.y, aSoilDepth);'}`,
        );
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\n${FOG_GLSL}\nuniform bool fullyVisible;`)
        .replace('#include <logdepthbuf_fragment>', `#include <logdepthbuf_fragment>
          vec4 fogCell = fullyVisible ? vec4(1.) : texture2D(uFogTex, (floor(vGround)+.5)*uTileSize);`)
        .replace(
          '#include <fog_fragment>',
          `#include <fog_fragment>
          if (fogCell.r < .99) gl_FragColor.rgb = fieldFog(gl_FragColor.rgb, fieldVisibility(vGround, fogCell.r), 1.);`,
        );
      if (isGround) {
        shader.uniforms.uTime = fieldTime;
        shader.uniforms.uLandform = { value: landform };
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', `#include <common>
            uniform float uTime;
            varying vec4 vSplat, vCover; varying vec2 vLandform; varying vec3 vBiome;`)
          .replace('#include <color_fragment>', groundBlend + (textured ? groundTexture : `#include <color_fragment>
            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.205,.183,.147), .37*soils.z);`) + biomePigment)
          .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
            vec3 surfaceX = dFdx(-vViewPosition), surfaceY = dFdy(-vViewPosition);
            vec3 facet = normalize(cross(surfaceX, surfaceY));
            float rockFace = smoothstep(.10,.76,soils.z) * (1. - vCover.x);
            float grassSlope = smoothstep(.012,.18, 1. - dot(facet, viewMatrix[1].xyz))
                            * vSplat.x * (1. - vCover.x);
            // Three height fields in tile units: embedded gravel, incised seams and turf hummocks.
            float ribs = sin(dot(vGround,vec2(.84,-.54))*9. + chips*2.1 + broad*4.8);
            vec3 relief = vec3(smoothstep(.38,.78,chips), smoothstep(.20,.92,ribs)*(.4+.6*chips),
                               fieldNoise(vGround * 1.2 + 9.1));
            // Fade each frequency before its features shrink below a few screen pixels.
            float pixelSpan = length(fwidth(vGround));
            vec3 band = 1. - smoothstep(vec3(.18), vec3(.50), pixelSpan * vec3(5.,4.,1.2));
            vec3 depth = band * vec3(.047*roadLip*(1.-vCover.x), -.052*rockFace, .055*grassSlope);
            normal = normalize(mix(normal, facet, .38*rockFace));
            vec3 acrossX = cross(surfaceY, normal), acrossY = cross(normal, surfaceX);
            float area = dot(surfaceX, acrossX);
            vec3 gradient = acrossX*dot(depth,dFdx(relief)) + acrossY*dot(depth,dFdy(relief));
            ${textured ? `vec2 limit = .24*vec2(length(surfaceX), length(surfaceY));
            vec2 fine = clamp(paintStep, -limit, limit);
            gradient += (acrossX*fine.x + acrossY*fine.y)*(1.-smoothstep(.07,.25,pixelSpan));` : ''}
            // The interpolated wet neighbour count extends damp, smoother soil just above the waterline.
            float damp = smoothstep(.018,.64, vCover.w*(.82+.35*chips));
            diffuseColor.rgb *= mix(vec3(1.), vec3(.69,.76,.74), damp);
            roughnessFactor -= .28*damp;
            #ifdef EMPIRE_DUNES
              // Narrow crests and broad troughs catch the scene light across the prevailing wind.
              float phase = dot(vGround, vec2(12.6,-5.1)) + 1.7*relief.z + 1.15*sin(vGround.y*.79);
              float crest = .5 + .5*sin(phase);
              float dune = crest * crest;
              float rippleDepth = .025*vCover.z*(1. - smoothstep(.12,.32,pixelSpan*2.2));
              gradient += rippleDepth * (acrossX*dFdx(dune) + acrossY*dFdy(dune));
              diffuseColor.rgb *= mix(vec3(1.), vec3(1.12,1.015,.85), vCover.z);
              roughnessFactor -= vCover.z*.12;
            #endif
            normal = normalize(abs(area)*normal - sign(area)*gradient);
            diffuseColor.rgb *= 1. + band.x*roadLip*(.16*chips-.095) + band.y*.042*rockFace*ribs;`)
          .replace('#include <lights_fragment_begin>', `
            float inSight = fogCell.b;
            vec2 cloudUV = vGround * .064 + uTime * vec2(-.008,.004);
            float cloudBody = .74*fieldNoise(cloudUV + 5.) + .26*fieldNoise(cloudUV*2.37);
            float cloudCover = smoothstep(.30,.80,cloudBody) * inSight;
            ${THREE.ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );', `
              getDirectionalLightInfo( directionalLight, directLight );
              // Three orders shadow casters first. Modulate sunlight before its normal PCF/BRDF evaluation.
              #if UNROLLED_LOOP_INDEX == 0
                float facingSun = smoothstep(.13,.84,dot(geometryNormal,directLight.direction));
                float grazing = 1. - saturate(dot(geometryNormal,geometryViewDir));
                float liveTurf = soils.x*(1.-vCover.x)*(1.-damp);
                float nap = liveTurf*(.18 + .82*smoothstep(.05,.68,grazing))*(.65 + .35*relief.z);
                vec3 highlights = vec3(.17,.20,.075)*nap + vec3(.22,.12,.024)*vLandform.y;
                directLight.color *= 1. + highlights*facingSun*inSight*(1.-cloudCover);
                directLight.color *= mix(vec3(1.), vec3(.72,.79,.91), cloudCover);
              #endif`)}`)
          .replace('#include <opaque_fragment>', `
            // Cloud cover removes direct sun; open sky still fills overcast grass and sheltered valleys.
            vec3 skyFill = (1.-.38*vLandform.x) * mix(vec3(1.), vec3(.97,1.035,1.16), cloudCover);
            outgoingLight += (skyFill-1.) * reflectedLight.indirectDiffuse;
            #ifdef EMPIRE_SNOW
              if (vCover.x > .001) {
                // Direct diffuse already includes cast shadows. Skylight colours the shaded side of a snowbank.
                const vec3 luma = vec3(.2126,.7152,.0722);
                float sunlit = smoothstep(.13,.45, dot(reflectedLight.directDiffuse,luma) / max(.04,dot(diffuseColor.rgb,luma)));
                outgoingLight += reflectedLight.indirectDiffuse * vec3(-.30,-.09,.24) * vCover.x * (1.-.72*sunlit);
                vec2 ice = vGround*2.7;
                float seed = fieldHash(floor(ice));
                vec2 flake = fract(ice) - (.24 + .52*fract(seed*vec2(17.1,29.7)));
                float grain = (1.-smoothstep(.035,.14+.6*pixelSpan,length(flake))) * smoothstep(.62,.89,seed);
                float glint = .35 + .65*smoothstep(.25,.96,sin(37.*seed + uTime*.85));
                outgoingLight += vec3(.35,.39,.42)*grain*glint*sunlit*vCover.x*inSight*(1.-cloudCover)
                               * (1.-smoothstep(.06,.14,pixelSpan));
              }
            #endif
            #include <opaque_fragment>`);
        if (textured) {
          for (const [name, value] of Object.entries(textures)) shader.uniforms[name] = { value };
          shader.fragmentShader = shader.fragmentShader
            .replace('#include <common>', `#include <common>
              uniform sampler2D uGrass, uMeadow, uEarth, uStone, uSand, uSnow;`);
        }
      } else {
        Object.assign(shader.uniforms, sectionUniforms(culture?.ground));
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', '#include <common>\nvarying vec2 vSection; uniform vec3 uStrata[5];')
          .replace('#include <color_fragment>', sectionPigment)
          .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + sectionNormal);
      }
    };
  }

  const terrainMesh = new THREE.Mesh(geo, groundMat);
  // Opaque roofs and walls populate depth before the multi-texture ground pass.
  // LessDepth keeps equal-depth floor pixels; transparent decals and rings draw afterwards.
  terrainMesh.renderOrder = 1;
  terrainMesh.receiveShadow = true;
  const skirt = new THREE.Mesh(buildMapSection(map, groundAt, waterAt, colors), skirtMat);
  skirt.name = 'Map geological section';
  skirt.receiveShadow = true;
  group.add(terrainMesh, skirt);

  // A fan per wet tile retains a soft transparent margin even for one-tile-wide fords.
  const waterVerts: number[] = [],
    waterInfo: number[] = [],
    waterFlow: number[] = [],
    waterIndices: number[] = [];
  const waterField = map.terrain.some(isWater) ? buildWaterField(map) : null;
  const waterRows = new Uint32Array(h + 1);
  for (let z = 0; z < h; z++) {
    waterRows[z] = waterIndices.length;
    for (let x = 0; x < w; x++) {
      const tile = z * w + x;
      const kind = map.terrain[tile];
      if (!waterField || !isWater(kind)) continue;
      const first = waterVerts.length / 3;
      const deep = kind === 'deep_water' ? 1 : 0;
      waterVerts.push(x + 0.5, (map.elevation[tile] ?? 0) * ELEVATION_STEP + WATER_DEPTH, z + 0.5);
      const bed = 0.5 * (groundAt(x + 1, z) + groundAt(x, z + 1));
      waterInfo.push(
        waterField.distanceAt(x + 0.5, z + 0.5),
        deep,
        (map.elevation[tile] ?? 0) * ELEVATION_STEP + WATER_DEPTH - bed,
      );
      waterFlow.push(waterField.flow[tile * 2]!, waterField.flow[tile * 2 + 1]!);
      for (const [dx, dz] of [
        [0, 0],
        [0, 1],
        [1, 1],
        [1, 0],
      ] as const) {
        const cx = x + dx,
          cz = z + dz;
        waterVerts.push(cx, waterAt(cx, cz), cz);
        let deepNeighbours = 0,
          flowX = 0,
          flowZ = 0;
        for (let iz = -1; iz <= 0; iz++)
          for (let ix = -1; ix <= 0; ix++) {
            const neighbour = tileAt(cx + ix, cz + iz);
            if (map.terrain[neighbour] === 'deep_water') deepNeighbours++;
            flowX += waterField.flow[neighbour * 2]!;
            flowZ += waterField.flow[neighbour * 2 + 1]!;
          }
        waterInfo.push(
          waterField.distanceAt(cx, cz),
          deepNeighbours * 0.25,
          waterAt(cx, cz) - groundAt(cx, cz),
        );
        const len = Math.hypot(flowX, flowZ) || 1;
        waterFlow.push(flowX / len, flowZ / len);
      }
      waterIndices.push(
        first,
        first + 1,
        first + 2,
        first,
        first + 2,
        first + 3,
        first,
        first + 3,
        first + 4,
        first,
        first + 4,
        first + 1,
      );
    }
  }

  const waterGeo = new THREE.BufferGeometry();
  waterGeo.setAttribute('position', new THREE.Float32BufferAttribute(waterVerts, 3));
  waterGeo.setAttribute('aWater', new THREE.Float32BufferAttribute(waterInfo, 3));
  waterGeo.setAttribute('aFlow', new THREE.Float32BufferAttribute(waterFlow, 2));
  waterGeo.setIndex(waterIndices);
  waterRows[h] = waterIndices.length;
  const waterMat = createRiverMaterial({ ...fogUniforms, fullyVisible }, FOG_GLSL, environment, biome);
  const waterMesh = new THREE.Mesh(waterGeo, waterMat);
  waterMesh.visible = waterIndices.length > 0;
  group.add(waterMesh);
  geo.computeBoundingBox();
  if (waterIndices.length) waterGeo.computeBoundingBox();
  const minY = Math.min(geo.boundingBox!.min.y, waterGeo.boundingBox?.min.y ?? Infinity);
  const maxY = Math.max(geo.boundingBox!.max.y, waterGeo.boundingBox?.max.y ?? -Infinity);

  return {
    group,
    terrainMesh,
    waterMesh,
    fogTexture,
    fullyVisible,
    updateFog,
    updateView(camera) {
      // Both index buffers are sorted by map row. Intersect the four parallel
      // corner rays with the entire elevation range; only these rows can reach the screen.
      const m = camera.matrixWorld.elements, p = camera.projectionMatrixInverse.elements;
      const slope = m[10]! / m[9]!;
      const right = m[2]! - slope * m[1]!, up = m[6]! - slope * m[5]!;
      const centre = m[14]! - slope * m[13]! + p[12]! * right + p[13]! * up;
      const reach = Math.abs(p[0]! * right) + Math.abs(p[5]! * up);
      const low = Math.min(slope * minY, slope * maxY), high = Math.max(slope * minY, slope * maxY);
      const start = THREE.MathUtils.clamp(Math.floor(centre + low - reach) - 1, 0, h);
      const end = THREE.MathUtils.clamp(Math.ceil(centre + high + reach) + 1, 0, h);
      geo.setDrawRange(start * w * 6, (end - start) * w * 6);
      waterGeo.setDrawRange(waterRows[start]!, waterRows[end]! - waterRows[start]!);
    },
    updateWater(elapsedSec) {
      fieldTime.value = elapsedSec;
      waterMat.uniforms.uTime!.value = elapsedSec;
    },
    getHeightAtWorld: sampleSurface,
    getWaterHeightAtWorld(wx, wz) {
      const x = THREE.MathUtils.clamp(wx, 0, w),
        z = THREE.MathUtils.clamp(wz, 0, h);
      const ix = Math.min(Math.floor(x), w - 1),
        iz = Math.min(Math.floor(z), h - 1);
      const tile = iz * w + ix;
      if (!isWater(map.terrain[tile])) return sampleSurface(x, z);
      const centre = (map.elevation[tile] ?? 0) * ELEVATION_STEP + WATER_DEPTH;
      const dx = x - ix - 0.5,
        dz = z - iz - 0.5;
      const radial = Math.max(Math.abs(dx), Math.abs(dz)) * 2;
      if (!radial) return centre;
      // On a fan triangle, continue the radius to its edge and interpolate
      // between that edge's two corner heights before returning to the sample.
      if (Math.abs(dx) > Math.abs(dz)) {
        const bx = dx < 0 ? ix : ix + 1;
        const edge = THREE.MathUtils.lerp(waterAt(bx, iz), waterAt(bx, iz + 1), 0.5 + dz / radial);
        return THREE.MathUtils.lerp(centre, edge, radial);
      }
      const bz = dz < 0 ? iz : iz + 1;
      const edge = THREE.MathUtils.lerp(waterAt(ix, bz), waterAt(ix + 1, bz), 0.5 + dx / radial);
      return THREE.MathUtils.lerp(centre, edge, radial);
    },
    getNormalAtWorld(wx, wz, target = new THREE.Vector3()) {
      sampleSurface(wx, wz, target);
      return target;
    },
    dispose() {
      geo.dispose();
      groundMat.dispose();
      skirt.geometry.dispose();
      skirtMat.dispose();
      waterGeo.dispose();
      waterMat.dispose();
      landform.dispose();
      fogTexture.dispose();
    },
  };
}
