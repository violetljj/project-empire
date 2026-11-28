import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import { FOG_GLSL, type TerrainRig } from './terrain-builder.js';
import { fogPaletteUniforms } from './scene-palette.js';
import { plainWarmth } from './terrain-pigments.js';
import { isTreeResource } from './cultural-scenery.js';

function fieldRandom(seed: number) {
  let n = seed | 0;
  return () => {
    n = (Math.imul(1664525, n) + 1013904223) | 0;
    return (n >>> 0) / 4294967296;
  };
}

/** Build a rich 9-blade botanical tuft: 4 taller arching core blades surrounded by
 * 5 low outward-leaning skirt blades so clumps look full at both RTS and close-up zoom. */
function createTuftGeometry(): THREE.BufferGeometry {
  const positions: number[] = [];
  const normals: number[] = [];
  const tips: number[] = [];
  const bladeVars: number[] = [];
  const blooms: number[] = [];
  const indices: number[] = [];

  const blades = [
    // Tall gracefully arching core blades
    { angle: 0.22, radius: 0.020, width: 0.025, height: 0.215, arch: 0.132, shade: 0.10, bloom: 1 },
    { angle: 1.78, radius: 0.024, width: 0.024, height: 0.188, arch: 0.118, shade: -0.05, bloom: 0 },
    { angle: 3.34, radius: 0.018, width: 0.026, height: 0.228, arch: 0.140, shade: 0.14, bloom: 0 },
    { angle: 4.91, radius: 0.026, width: 0.023, height: 0.175, arch: 0.112, shade: -0.08, bloom: 0 },
    // Lower basal rosette blades that cushion the root transition
    { angle: 0.94, radius: 0.036, width: 0.027, height: 0.125, arch: 0.135, shade: -0.10, bloom: 0 },
    { angle: 2.24, radius: 0.040, width: 0.026, height: 0.112, arch: 0.128, shade: 0.04, bloom: 0 },
    { angle: 3.55, radius: 0.034, width: 0.028, height: 0.132, arch: 0.142, shade: -0.06, bloom: 0 },
    { angle: 4.78, radius: 0.038, width: 0.025, height: 0.108, arch: 0.122, shade: 0.08, bloom: 0 },
    { angle: 5.84, radius: 0.035, width: 0.026, height: 0.122, arch: 0.136, shade: -0.04, bloom: 0 },
  ] as const;

  const levels = [
    { t: 0.0, y: -0.014, w: 1.0, bend: 0.0 },
    { t: 0.36, y: 0.40, w: 0.80, bend: 0.18 },
    { t: 0.72, y: 0.77, w: 0.44, bend: 0.58 },
  ] as const;

  const tmpNormal = new THREE.Vector3();
  for (const b of blades) {
    const dx = Math.cos(b.angle);
    const dz = Math.sin(b.angle);
    const sx = -dz;
    const sz = dx;
    const ox = dx * b.radius;
    const oz = dz * b.radius;
    const baseVertex = positions.length / 3;

    for (const lv of levels) {
      const reach = b.arch * lv.bend;
      const cx = ox + dx * reach;
      const cz = oz + dz * reach;
      const cy = lv.t === 0 ? lv.y : b.height * lv.y;
      const hw = b.width * lv.w;
      tmpNormal.set(dx * (0.08 + 0.14 * lv.t), 1, dz * (0.08 + 0.14 * lv.t)).normalize();

      positions.push(cx - sx * hw, cy, cz - sz * hw);
      normals.push(tmpNormal.x, tmpNormal.y, tmpNormal.z);
      tips.push(lv.t);
      bladeVars.push(b.shade);
      blooms.push(0);

      positions.push(cx + sx * hw, cy, cz + sz * hw);
      normals.push(tmpNormal.x, tmpNormal.y, tmpNormal.z);
      tips.push(lv.t);
      bladeVars.push(b.shade);
      blooms.push(0);
    }

    tmpNormal.set(dx * 0.22, 1, dz * 0.22).normalize();
    positions.push(ox + dx * b.arch, b.height * 0.96, oz + dz * b.arch);
    normals.push(tmpNormal.x, tmpNormal.y, tmpNormal.z);
    tips.push(1.0);
    bladeVars.push(b.shade);
    blooms.push(b.bloom);

    indices.push(
      baseVertex, baseVertex + 1, baseVertex + 3,
      baseVertex, baseVertex + 3, baseVertex + 2,
      baseVertex + 2, baseVertex + 3, baseVertex + 5,
      baseVertex + 2, baseVertex + 5, baseVertex + 4,
      baseVertex + 4, baseVertex + 5, baseVertex + 6,
    );
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('aTip', new THREE.Float32BufferAttribute(tips, 1));
  geometry.setAttribute('aBladeVar', new THREE.Float32BufferAttribute(bladeVars, 1));
  geometry.setAttribute('aBloom', new THREE.Float32BufferAttribute(blooms, 1));
  geometry.setIndex(indices);
  return geometry;
}

/** Sample a terrain mesh attribute with the exact same triangle split as TerrainRig. */
function sampleTerrainAttr(
  attr: THREE.BufferAttribute | THREE.InterleavedBufferAttribute,
  width: number,
  height: number,
  wx: number,
  wz: number,
  out: [number, number, number, number],
): void {
  const stride = width + 1;
  const x = THREE.MathUtils.clamp(wx, 0, width);
  const z = THREE.MathUtils.clamp(wz, 0, height);
  const ix = Math.min(Math.floor(x), width - 1);
  const iz = Math.min(Math.floor(z), height - 1);
  const u = x - ix;
  const v = z - iz;
  const b = iz * stride + (ix + 1);
  const c = (iz + 1) * stride + ix;
  let a: number;
  let wb: number;
  let wc: number;
  if (u + v <= 1) {
    a = iz * stride + ix;
    wb = u;
    wc = v;
  } else {
    a = (iz + 1) * stride + (ix + 1);
    wb = 1 - v;
    wc = 1 - u;
  }
  const wa = 1 - wb - wc;
  out[0] = wa * attr.getX(a) + wb * attr.getX(b) + wc * attr.getX(c);
  out[1] = wa * attr.getY(a) + wb * attr.getY(b) + wc * attr.getY(c);
  out[2] = wa * attr.getZ(a) + wb * attr.getZ(b) + wc * attr.getZ(c);
  out[3] = attr.itemSize >= 4 ? wa * attr.getW(a) + wb * attr.getW(b) + wc * attr.getW(c) : 0;
}

export function createMeadowGrass(
  map: MapDocument,
  terrain: TerrainRig,
  timeUniform: THREE.IUniform<number>,
): THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial> {
  const geometry = createTuftGeometry();
  const tileSize = new THREE.Vector2(1 / map.width, 1 / map.height);

  // MeshStandardMaterial keeps HDR sky IBL, sun, season tint, hemisphere fill, and shadow
  // depth 100% locked to the terrain while adding sunlit wind-wave translucency on tips.
  const material = new THREE.MeshStandardMaterial({
    name: 'Meadow blades',
    roughness: 0.90,
    metalness: 0.0,
    side: THREE.DoubleSide,
    transparent: true,
    depthWrite: false,
  });
  material.customProgramCacheKey = () => 'empire-meadow-blades-v3';
  material.onBeforeCompile = (shader) => {
    Object.assign(
      shader.uniforms,
      {
        uTime: timeUniform,
        uFogTex: { value: terrain.fogTexture },
        uTileSize: { value: tileSize },
        fullyVisible: terrain.fullyVisible,
      },
      fogPaletteUniforms,
    );
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform sampler2D uFogTex;
        uniform vec2 uTileSize;
        uniform float uTime;
        uniform bool fullyVisible;
        attribute float aTip, aBladeVar, aBloom, bladeHeight, woodland;
        attribute vec4 aTint;
        varying vec2 vGround;
        varying vec3 vTint, vBladeNormal;
        varying float vTip, vGrassAlpha, vWoodland, vGust, vBladeVar, vSeedHead;`,
      )
      .replace(
        '#include <defaultnormal_vertex>',
        `#include <defaultnormal_vertex>
        vBladeNormal = normalize(transformedNormal);`,
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vec3 root = instanceMatrix[3].xyz;
        vec4 rootFog = fullyVisible ? vec4(1.0) : texture2D(uFogTex, (floor(root.xz) + 0.5) * uTileSize);
        float stand = bladeHeight;
        float visibleRoot = smoothstep(0.15, 0.85, rootFog.g);
        float tuftLive = smoothstep(0.05, 0.34, stand) * visibleRoot;
        vGrassAlpha = smoothstep(0.0, 0.25, aTip) * (1.0 - smoothstep(0.92, 1.0, aTip) * 0.16) * tuftLive;
        vTip = aTip;
        vWoodland = woodland;
        vTint = aTint.rgb;
        vBladeVar = aBladeVar;
        vSeedHead = aBloom * aTint.a;
        if (tuftLive < 0.01) {
          vGust = 0.0;
          transformed = vec3(0.0);
        } else {
          float waveA = sin(dot(root.xz, vec2(0.58, 0.34)) - uTime * 1.18);
          float waveB = sin(root.z * 1.48 - root.x * 0.36 - uTime * 1.84);
          float gust = waveA + 0.38 * waveB;
          vGust = 0.5 + 0.5 * clamp(gust * 0.65, -1.0, 1.0);
          float bend = aTip * aTip;
          vec2 windWorld = vec2(0.056, 0.026) * gust * stand + vec2(0.062, 0.025) * (1.0 - stand);
          vec2 axisX = instanceMatrix[0].xz;
          vec2 axisZ = instanceMatrix[2].xz;
          vec2 localWind = vec2(
            dot(axisX, windWorld) / max(0.0001, dot(axisX, axisX)),
            dot(axisZ, windWorld) / max(0.0001, dot(axisZ, axisZ))
          );
          transformed.xz += bend * localWind;
          transformed.y *= stand * (1.0 - 0.24 * woodland);
        }`,
      )
      .replace(
        '#include <project_vertex>',
        `#include <project_vertex>
        vec3 worldPt = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;
        vGround = worldPt.xz;
        if (tuftLive < 0.01) {
          gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        }`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        ${FOG_GLSL}
        uniform bool fullyVisible;
        varying vec3 vTint, vBladeNormal;
        varying float vTip, vGrassAlpha, vWoodland, vGust, vBladeVar, vSeedHead;`,
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        if (vGrassAlpha < 0.015) discard;
        vec4 fogCell = fullyVisible ? vec4(1.0) : texture2D(uFogTex, (floor(vGround) + 0.5) * uTileSize);
        if (fogCell.g < 0.2) discard;
        // Root locks tightly to terrain pigment; tips warm delicately into sunlit meadow oat tones.
        vec3 rootTone = vTint * mix(vec3(0.95, 0.97, 0.94), vec3(0.84, 0.90, 0.86), vWoodland * 0.65);
        vec3 tipTone = vTint * vec3(1.24, 1.21, 0.93) + vec3(0.016, 0.019, 0.004);
        vec3 bladeRgb = mix(rootTone, tipTone, smoothstep(0.06, 0.92, vTip)) * (1.0 + vBladeVar);
        // Subtle sunlit golden oat-heads / meadow cream tips on selected meadow blades.
        float headMask = smoothstep(0.68, 0.96, vTip) * vSeedHead;
        vec3 oatGold = vec3(0.46, 0.42, 0.18);
        diffuseColor.rgb = mix(bladeRgb, oatGold, headMask * 0.62);
        diffuseColor.a = vGrassAlpha * 0.94;`,
      )
      .replace(
        '#include <normal_fragment_begin>',
        `#include <normal_fragment_begin>
        normal = normalize(vBladeNormal);`,
      )
      .replace(
        '#include <opaque_fragment>',
        `// Soft backlit chlorophyll translucency ripples across sunlit meadows in the wind,
        // while naturally vanishing inside cast shadows so shaded grass never glows or turns black.
        float directLuma = dot(reflectedLight.directDiffuse, vec3(0.2126, 0.7152, 0.0722));
        float sunPresence = smoothstep(0.018, 0.13, directLuma);
        float tipGlow = smoothstep(0.26, 1.0, vTip) * (0.58 + 0.42 * vGust);
        outgoingLight += vTint * vec3(0.58, 0.66, 0.22) * sunPresence * tipGlow * (1.0 - 0.50 * vWoodland);
        #include <opaque_fragment>`,
      )
      .replace(
        '#include <fog_fragment>',
        `#include <fog_fragment>
        if (fogCell.r < 0.99) {
          vec4 visFog = fieldVisibility(vGround, fogCell.r);
          gl_FragColor.rgb = fieldFog(gl_FragColor.rgb, visFog, fogCell.b);
          gl_FragColor.a *= visFog.x * mix(0.45, 1.0, fogCell.b);
        }`,
      );
  };

  const geo = terrain.terrainMesh.geometry;
  const colorAttr = geo.getAttribute('color');
  const splatAttr = geo.getAttribute('aSplat');
  const coverAttr = geo.getAttribute('aCover');
  const landAttr = geo.getAttribute('aLandform');
  const splat: [number, number, number, number] = [0, 0, 0, 0];
  const cover: [number, number, number, number] = [0, 0, 0, 0];
  const vcol: [number, number, number, number] = [0, 0, 0, 0];
  const land: [number, number, number, number] = [0, 0, 0, 0];

  const treeTiles = new Set<number>();
  for (const p of map.placements) {
    if (isTreeResource(p.defId)) treeTiles.add(p.tileY * map.width + p.tileX);
  }

  const openTiles: number[] = [];
  const vergeTiles: number[] = [];
  const groveTiles: number[] = [];
  const normal = new THREE.Vector3();
  const up = new THREE.Vector3(0, 1, 0);
  const level = new THREE.Quaternion();

  for (let i = 0; i < map.terrain.length; i++) {
    const kind = map.terrain[i];
    if (kind !== 'grass' && kind !== 'meadow') continue;
    const x = i % map.width;
    const z = Math.floor(i / map.width);
    if (x < 1 || z < 1 || x >= map.width - 1 || z >= map.height - 1) continue;
    if (
      terrain.getNormalAtWorld(x + 0.25, z + 0.25, normal).y < 0.91 ||
      terrain.getNormalAtWorld(x + 0.75, z + 0.75, normal).y < 0.91
    ) {
      continue;
    }
    sampleTerrainAttr(splatAttr, map.width, map.height, x + 0.5, z + 0.5, splat);
    sampleTerrainAttr(coverAttr, map.width, map.height, x + 0.5, z + 0.5, cover);
    if (cover[0] > 0.08 || cover[3] > 0.08) continue;

    // Road/courtyard shoulders get delicate edge grass to break up the dirt-to-turf seam.
    if (splat[0] >= 0.52 && splat[1] >= 0.14 && splat[1] <= 0.44) {
      vergeTiles.push(i);
      continue;
    }
    if (splat[0] < 0.74) continue;
    let nearTree = false;
    for (const d of [-1, 1, -map.width, map.width]) {
      if (treeTiles.has(i + d)) { nearTree = true; break; }
    }
    if (nearTree) groveTiles.push(i);
    openTiles.push(i);
  }

  const totalCandidates = openTiles.length + vergeTiles.length;
  const maxCount = totalCandidates ? THREE.MathUtils.clamp(Math.round(totalCandidates * 1.15), 2400, 8800) : 0;
  const random = fieldRandom(map.seed ^ 0x174cff);
  const matrices: number[] = [];
  const tints: number[] = [];
  const transform = new THREE.Object3D();

  const tryAddTuft = (
    wx: number,
    wz: number,
    sizeMul: number,
    heightMul: number,
    minGrassSplat: number,
    seedHeadChance: number,
  ): boolean => {
    if (tints.length / 4 >= maxCount) return false;
    const tx = Math.floor(wx);
    const tz = Math.floor(wz);
    if (tx < 1 || tz < 1 || tx >= map.width - 1 || tz >= map.height - 1) return false;
    const cellKind = map.terrain[tz * map.width + tx];
    if (cellKind !== 'grass' && cellKind !== 'meadow') return false;

    terrain.getNormalAtWorld(wx, wz, normal);
    if (normal.y < 0.90) return false;
    sampleTerrainAttr(splatAttr, map.width, map.height, wx, wz, splat);
    sampleTerrainAttr(coverAttr, map.width, map.height, wx, wz, cover);
    if (splat[0] < minGrassSplat || cover[0] > 0.08 || cover[3] > 0.08) return false;

    sampleTerrainAttr(colorAttr, map.width, map.height, wx, wz, vcol);
    sampleTerrainAttr(landAttr, map.width, map.height, wx, wz, land);

    const meadowWeight = THREE.MathUtils.smoothstep(cover[1], 0.035, 0.85);
    const turfR = THREE.MathUtils.lerp(0.114, 0.144, meadowWeight) * 0.96;
    const turfG = THREE.MathUtils.lerp(0.204, 0.222, meadowWeight) * 0.95;
    const turfB = THREE.MathUtils.lerp(0.028, 0.044, meadowWeight) * 0.89;
    let tr = THREE.MathUtils.lerp(vcol[0], turfR, 0.62);
    let tg = THREE.MathUtils.lerp(vcol[1], turfG, 0.62);
    let tb = THREE.MathUtils.lerp(vcol[2], turfB, 0.62);

    const sunSlope = land[2];
    const shelter = Math.max(land[0], land[3]);
    const warmR = THREE.MathUtils.lerp(0.80, 1.16, sunSlope);
    const warmG = THREE.MathUtils.lerp(0.90, 1.06, sunSlope);
    const warmB = THREE.MathUtils.lerp(0.82, 0.83, sunSlope);
    tr *= THREE.MathUtils.lerp(warmR, 0.65, shelter * 0.80);
    tg *= THREE.MathUtils.lerp(warmG, 0.78, shelter * 0.80);
    tb *= THREE.MathUtils.lerp(warmB, 0.69, shelter * 0.80);

    const hueShift = (random() - 0.5) * 0.14;
    tr *= 1 + hueShift * 1.05;
    tg *= 1 + hueShift * 0.55;
    tb *= 1 - hueShift * 0.35;

    transform.position.set(wx, terrain.getHeightAtWorld(wx, wz) - 0.010, wz);
    transform.quaternion.setFromUnitVectors(up, normal).slerp(level, 0.22);
    transform.rotateY(random() * Math.PI * 2);
    const sx = sizeMul * (0.86 + random() * 0.32);
    const sy = sizeMul * heightMul * (0.82 + random() * 0.36);
    const sz = sizeMul * (0.86 + random() * 0.32);
    transform.scale.set(sx, sy, sz);
    transform.updateMatrix();
    matrices.push(...transform.matrix.elements);
    const seedHead = random() < seedHeadChance ? 1 : 0;
    tints.push(tr, tg, tb, seedHead);
    return true;
  };

  // 1) Verge grass along dirt road & TC courtyard edges (~14% of budget).
  const vergeBudget = Math.min(Math.round(maxCount * 0.14), vergeTiles.length * 3);
  for (let v = 0; v < vergeBudget && vergeTiles.length; v++) {
    const tile = vergeTiles[Math.floor(random() * vergeTiles.length)]!;
    const cx = (tile % map.width) + 0.18 + random() * 0.64;
    const cz = Math.floor(tile / map.width) + 0.18 + random() * 0.64;
    tryAddTuft(cx, cz, 0.84, 0.82, 0.52, 0.18);
  }

  // 2) Woodland skirt undergrowth around forest edges (~22% of budget).
  const groveDrifts = Math.min(Math.round(maxCount * 0.05), groveTiles.length * 2);
  for (let g = 0; g < groveDrifts && groveTiles.length; g++) {
    const tile = groveTiles[Math.floor(random() * groveTiles.length)]!;
    const cx = (tile % map.width) + 0.22 + random() * 0.56;
    const cz = Math.floor(tile / map.width) + 0.22 + random() * 0.56;
    const count = 4 + Math.floor(random() * 3);
    for (let k = 0; k < count; k++) {
      const a = random() * Math.PI * 2;
      const r = k === 0 ? 0 : 0.15 + random() * 0.50;
      const taper = 1 - r * 0.42;
      tryAddTuft(cx + Math.cos(a) * r, cz + Math.sin(a) * r, 0.96 * taper, 1.05 * taper, 0.72, 0.12);
    }
  }

  // 3) Lush rolling meadow drifts: cohesive 6-9 tuft swaths tapering smoothly at edges.
  const driftCount = openTiles.length ? Math.ceil((maxCount - tints.length / 4) / 6) + 80 : 0;
  for (let d = 0; d < driftCount && tints.length / 4 < maxCount; d++) {
    const tile = openTiles[Math.floor(random() * openTiles.length)]!;
    const cx = (tile % map.width) + 0.25 + random() * 0.50;
    const cz = Math.floor(tile / map.width) + 0.25 + random() * 0.50;
    const pocket = plainWarmth(cx * 1.05, cz * 1.05);
    const isMeadow = map.terrain[tile] === 'meadow';
    if (!isMeadow && pocket < 0.36 && random() > 0.30) continue;

    const driftAngle = random() * Math.PI;
    const cosD = Math.cos(driftAngle);
    const sinD = Math.sin(driftAngle);
    const clusterSize = (isMeadow ? 7 : 5) + Math.floor(random() * 4);
    for (let k = 0; k < clusterSize && tints.length / 4 < maxCount; k++) {
      // Elongated natural swath rather than a rigid circle.
      const along = (random() - 0.5) * 1.15;
      const across = (random() - 0.5) * 0.68;
      const dist = Math.hypot(along / 0.65, across / 0.40);
      const wx = cx + cosD * along - sinD * across;
      const wz = cz + sinD * along + cosD * across;
      const taper = THREE.MathUtils.clamp(1.14 - dist * 0.28, 0.64, 1.14);
      tryAddTuft(wx, wz, taper, isMeadow ? 1.06 : 0.94, 0.75, isMeadow ? 0.32 : 0.14);
    }
  }

  const count = tints.length / 4;
  // Deterministically shuffle tuft order so dynamically reducing grass.count thins evenly across the map.
  const order = new Uint32Array(count);
  for (let i = 0; i < count; i++) order[i] = i;
  for (let i = count - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    const tmp = order[i]!;
    order[i] = order[j]!;
    order[j] = tmp;
  }
  const shuffledMatrices = new Float32Array(count * 16);
  const shuffledTints = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    const src = order[i]!;
    const mOff = src * 16;
    const dOff = i * 16;
    for (let k = 0; k < 16; k++) shuffledMatrices[dOff + k] = matrices[mOff + k]!;
    const tOff = src * 4;
    const dtOff = i * 4;
    shuffledTints[dtOff] = tints[tOff]!;
    shuffledTints[dtOff + 1] = tints[tOff + 1]!;
    shuffledTints[dtOff + 2] = tints[tOff + 2]!;
    shuffledTints[dtOff + 3] = tints[tOff + 3]!;
  }
  const grass = new THREE.InstancedMesh(geometry, material, count);
  geometry.setAttribute('aTint', new THREE.InstancedBufferAttribute(shuffledTints, 4));
  if (count > 0) {
    (grass.instanceMatrix.array as Float32Array).set(shuffledMatrices);
    grass.instanceMatrix.needsUpdate = true;
    grass.computeBoundingSphere();
  }
  grass.castShadow = false;
  grass.receiveShadow = true;
  grass.renderOrder = 2;
  grass.visible = count > 0;
  grass.name = 'Wind over meadow';
  return grass;
}
