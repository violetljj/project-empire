import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import { meadowMaterial } from './meadow-material.js';
import { plainWarmth } from './terrain-pigments.js';
import { isTreeResource } from './cultural-scenery.js';

function fieldRandom(seed: number) {
  let n = seed | 0;
  return () => {
    n = (Math.imul(1664525, n) + 1013904223) | 0;
    return (n >>> 0) / 4294967296;
  };
}

// At the shoulder, opacity reaches .86 and the half-width changes by .223 of
// the root width. The tapered root's opacity-weighted error peaks below .24.
export const MEADOW_LOD_EDGE_ERROR = .034 * .24;

/** The compact blade keeps the bend and tip, closing the low-opacity root into one triangle. */
export function createTuftGeometry(compact = false): THREE.BufferGeometry {
  const positions: number[] = [];
  const normals: number[] = [];
  const tips: number[] = [];
  const bladeVars: number[] = [];
  const blooms: number[] = [];
  const indices: number[] = [];

  const blades = [
    { angle: 0.22, radius: 0.020, width: 0.032, height: 0.215, arch: 0.132, shade: 0.10, bloom: 1 },
    { angle: 3.34, radius: 0.018, width: 0.030, height: 0.228, arch: 0.140, shade: 0.14, bloom: 0 },
    { angle: 1.38, radius: 0.036, width: 0.032, height: 0.144, arch: 0.135, shade: -0.10, bloom: 0 },
    { angle: 4.37, radius: 0.034, width: 0.034, height: 0.132, arch: 0.142, shade: -0.06, bloom: 0 },
    { angle: 5.84, radius: 0.035, width: 0.030, height: 0.122, arch: 0.136, shade: 0.04, bloom: 0 },
  ] as const;

  const levels = [
    { t: 0.0, y: -0.014, w: 1.0, bend: 0.0 },
    { t: 0.55, y: 0.61, w: 0.64, bend: 0.37 },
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
      // Widen the shoulder slightly to restore the opacity-weighted area of the tapered root.
      const hw = b.width * (compact ? (lv.t === 0 ? 0 : .863) : lv.w);
      tmpNormal.set(dx * (0.08 + 0.14 * lv.t), 1, dz * (0.08 + 0.14 * lv.t)).normalize();

      positions.push(cx - sx * hw, cy, cz - sz * hw);
      normals.push(tmpNormal.x, tmpNormal.y, tmpNormal.z);
      tips.push(lv.t);
      bladeVars.push(b.shade);
      blooms.push(0);

      if (compact && lv.t === 0) continue;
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

    if (compact) indices.push(baseVertex, baseVertex + 2, baseVertex + 1, baseVertex + 1, baseVertex + 2, baseVertex + 3);
    else {
      indices.push(
        baseVertex, baseVertex + 1, baseVertex + 3,
        baseVertex, baseVertex + 3, baseVertex + 2,
        baseVertex + 2, baseVertex + 3, baseVertex + 4,
      );
    }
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
): THREE.InstancedMesh<THREE.BufferGeometry, THREE.ShaderMaterial> {
  const geometry = createTuftGeometry();
  const material = meadowMaterial(terrain, timeUniform, map.width, map.height);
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
  const maxCount = totalCandidates ? THREE.MathUtils.clamp(Math.round(totalCandidates * 0.98), 1500, 6400) : 0;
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
