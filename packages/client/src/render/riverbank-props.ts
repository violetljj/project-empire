import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import { fogPaletteUniforms } from './scene-palette.js';
import { FOG_GLSL, type TerrainRig } from './terrain-builder.js';

const neighbours = [[1, 0], [0, 1], [-1, 0], [0, -1]] as const;
const REED_RING_SIDES = 5;
const PEBBLE_COLUMNS = 8;
const PEBBLE_ROWS = 5;
const LOD_ENTER_PX = .72;
const LOD_LEAVE_PX = .86;
const CLOSE_PIXELS_PER_TILE = 60;

interface RiverbankDetail {
  full: THREE.BufferGeometry;
  coarse: THREE.BufferGeometry;
  error: number;
}
type RiverbankTerrain = Pick<TerrainRig, 'fogTexture' | 'waterMesh' | 'getWaterHeightAtWorld' | 'getHeightAtWorld' | 'getNormalAtWorld'>;

function reedClump(): RiverbankDetail {
  const vertices: number[] = [], colors: number[] = [], indices: number[] = [];
  const root = new THREE.Color('#52643e'), leaf = new THREE.Color('#849747'), tip = new THREE.Color('#abb668');
  const stalk = new THREE.Color('#a8985b'), husk = new THREE.Color('#886343');
  function vertex(x: number, y: number, z: number, c: THREE.Color) {
    vertices.push(x, y, z); colors.push(c.r, c.g, c.b);
  }
  // Gracefully arching sedge blades with warm sunlit tips and upward-blended normals.
  for (let i = 0; i < 12; i++) {
    const angle = i * 2.4, dx = Math.cos(angle), dz = Math.sin(angle);
    const reach = .17 + (i % 5) * .043, height = .24 + ((i * 3) % 7) * .043;
    const width = .024 + (i % 3) * .006, x = dx * .058, z = dz * .058;
    const k = vertices.length / 3, midX = x + dx * reach * .42, midZ = z + dz * reach * .42;
    vertex(x - dz * width, -.018, z + dx * width, root);
    vertex(x + dz * width, -.018, z - dx * width, root);
    vertex(midX - dz * width * .85, height * .64, midZ + dx * width * .85, leaf);
    vertex(midX + dx * .016, height * .67, midZ + dz * .016, tip);
    vertex(midX + dz * width * .85, height * .64, midZ - dx * width * .85, leaf);
    vertex(x + dx * reach, height * .94, z + dz * reach, tip);
    indices.push(k,k+1,k+3, k,k+3,k+2, k+3,k+1,k+4, k+2,k+3,k+5, k+3,k+4,k+5);
  }
  const coarseIndices = indices.slice();
  const projectedSides = [0, 2, 4] as const;
  const rings = [[0,.010,root], [.42,.008,stalk], [.43,.021,husk], [.53,.018,husk],
    [.545,.006,stalk], [.58,.001,tip]] as const;
  for (let i = 0; i < 2; i++) {
    const a = i * 2.9 + .57, scale = .78 + .14 * i;
    for (let j = 0; j < rings.length; j++) {
      const [y, radius, c] = rings[j]!;
      const k = vertices.length / 3;
      for (let s = 0; s < REED_RING_SIDES; s++) {
        const az = s * Math.PI * .4;
        vertex(Math.cos(a) * (.072 + y * .11) + radius * Math.cos(az), y * scale,
          Math.sin(a) * (.072 + y * .11) + radius * Math.sin(az), c);
        if (j) {
          const next = (s + 1) % REED_RING_SIDES;
          const prev = k - REED_RING_SIDES;
          indices.push(prev+s, k+s, k+next, prev+s, k+next, prev+next);
        }
      }
      if (!j) continue;
      const prev = k - REED_RING_SIDES;
      for (const [side, start] of projectedSides.entries()) {
        const next = projectedSides[(side + 1) % projectedSides.length]!;
        coarseIndices.push(prev+start, k+start, k+next, prev+start, k+next, prev+next);
      }
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  // Bias blade normals strongly skyward so thin double-sided sedge never turns dark on backfaces.
  const norm = geometry.getAttribute('normal');
  const tmp = new THREE.Vector3(), skyUp = new THREE.Vector3(0, 1, 0);
  for (let i = 0; i < norm.count; i++) {
    tmp.fromBufferAttribute(norm, i).lerp(skyUp, 0.74).normalize();
    norm.setXYZ(i, tmp.x, tmp.y, tmp.z);
  }
  // The whole blade silhouette and its normals remain identical. A skipped
  // side along a cattail ring can move by at most the largest ring's sagitta.
  const error = .021 * (1 - Math.cos(2 * Math.PI / REED_RING_SIDES));
  return { full: geometry, coarse: geometry.clone().setIndex(coarseIndices), error };
}

function pebble(): RiverbankDetail {
  const g = new THREE.SphereGeometry(1, PEBBLE_COLUMNS, PEBBLE_ROWS);
  const p = g.getAttribute('position'), colors = new Float32Array(p.count * 3);
  const silt = new THREE.Color('#6f5d49'), quartz = new THREE.Color('#b8ab8f'), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const round = 1 + .08 * Math.sin(3*x + 2*z) + .04 * Math.cos(4*z - y);
    p.setXYZ(i, x * round + .08 * y, y * (1 - .10 * Math.abs(z)), z * round);
    c.copy(silt).lerp(quartz, THREE.MathUtils.clamp(.44 + y*.43 + .07*Math.sin(5*x+3*y), 0, 1)).toArray(colors, i*3);
  }
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  g.computeVertexNormals();
  const columns = [0, 1, 2, 4, 5, 6, 8] as const;
  const stride = PEBBLE_COLUMNS + 1, indices: number[] = [];
  const coarse = g.clone(), reduced = coarse.getAttribute('position');
  const original = new THREE.Vector3(), lo = new THREE.Vector3(), hi = new THREE.Vector3(), tip = new THREE.Vector3();
  const plane = new THREE.Plane();
  let chordError = 0, patchError = 0;
  // Compensate the silhouette area lost to the longer chords. Measure the
  // resulting displacement against the full geometry, including retained corners.
  for (let i = 0; i < p.count; i++) {
    original.fromBufferAttribute(p, i);
    const lean = original.y * .08;
    lo.set(lean + (original.x - lean) * 1.14, original.y, original.z * 1.14);
    reduced.setXYZ(i, lo.x, lo.y, lo.z);
    chordError = Math.max(chordError, original.distanceTo(lo));
  }
  for (let row = 0; row <= PEBBLE_ROWS; row++) {
    for (let i = 1; i < columns.length; i++) {
      const left = row * stride + columns[i - 1]!, right = row * stride + columns[i]!;
      if (right - left > 1) {
        lo.fromBufferAttribute(reduced, left);
        hi.fromBufferAttribute(reduced, right);
        original.fromBufferAttribute(p, left + 1);
        chordError = Math.max(chordError, original.distanceTo(lo.lerp(hi, .5)));
      }
      if (row === PEBBLE_ROWS) continue;
      const below = left + stride, across = right + stride;
      if (row > 0) indices.push(right, left, across);
      if (row < PEBBLE_ROWS - 1) indices.push(left, below, across);
      if (right - left > 1 && row > 0 && row < PEBBLE_ROWS - 1) {
        // The strips are nearly planar. Include the deviation of the far
        // corner so the changed diagonal is covered by the same pixel budget.
        plane.setFromCoplanarPoints(lo.fromBufferAttribute(reduced, left),
          hi.fromBufferAttribute(reduced, right), tip.fromBufferAttribute(reduced, across));
        patchError = Math.max(patchError, Math.abs(plane.distanceToPoint(original.fromBufferAttribute(reduced, below))));
      }
    }
  }
  return { full: g, coarse: coarse.setIndex(indices), error: chordError + patchError };
}

function bankMaterial(terrain: RiverbankTerrain, reeds: boolean, tiny = false) {
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: reeds ? .94 : .85,
    side: reeds ? THREE.DoubleSide : THREE.FrontSide });
  mat.name = reeds ? 'Cattails and rushes' : 'Waterworn shingle';
  mat.customProgramCacheKey = () => reeds ? 'river-reed' : tiny ? 'river-stone-tiny' : 'river-stone';
  mat.onBeforeCompile = shader => {
    const { uTime, uFogTex, uTileSize } = terrain.waterMesh.material.uniforms;
    Object.assign(shader.uniforms, { uTime, uFogTex, uTileSize }, fogPaletteUniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>
      uniform sampler2D uFogTex; uniform vec2 uTileSize; uniform float uTime;
      varying vec2 vGround; varying float vBankLit, vPigment;${reeds ? ' varying vec3 vReedNormal;' : ''}`)
      .replace('#include <defaultnormal_vertex>', `#include <defaultnormal_vertex>
        ${reeds ? 'vReedNormal = normalize(transformedNormal);' : ''}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vec2 foot = instanceMatrix[3].xz;
        vBankLit = texture2D(uFogTex, (floor(foot)+.5)*uTileSize).b;
        vPigment = fract(dot(foot,vec2(.847,.691)));
        ${reeds ? `float time = uTime * vBankLit;
          float wave = sin(dot(foot,vec2(.78,.38)) - time*1.32) + .31*sin(foot.y*1.73-time*2.11);
          vec2 bend = position.y * position.y * wave * vec2(.16,.065);
          transformed.xz += vec2(dot(instanceMatrix[0].xz,bend),dot(instanceMatrix[2].xz,bend));` : ''}
        vGround = (instanceMatrix * vec4(transformed,1.)).xz;`);
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
      ${FOG_GLSL}
      varying float vBankLit, vPigment;${reeds ? ' varying vec3 vReedNormal;' : ''}`)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
        ${reeds ? 'normal = normalize(vReedNormal);' : ''}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec4 tile = texture2D(uFogTex,(floor(vGround)+.5)*uTileSize);
        if (tile.g < .5) discard;
        vec4 vision = fieldVisibility(vGround,tile.r);
        if (vision.x < .035) discard;
        diffuseColor.rgb *= mix(vec3(.81,.87,.88),vec3(1.10,1.02,.92),vPigment);`)
      .replace('#include <fog_fragment>', `#include <fog_fragment>
        gl_FragColor.rgb = fieldFog(gl_FragColor.rgb,vision,vBankLit);`);
    if (tiny) {
      // Rough, few-pixel pebbles use the existing diffuse IBL sample for their
      // broad reflected fill. Direct light, shadows and the full fog remain.
      shader.fragmentShader = shader.fragmentShader.replace('#include <lights_fragment_maps>',
        THREE.ShaderChunk.lights_fragment_maps.replace(
          'radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );',
          'radiance += iblIrradiance * RECIPROCAL_PI;',
        ));
    }
  };
  return mat;
}

function makeBatch(matrices: number[], detail: RiverbankDetail, terrain: RiverbankTerrain, reeds: boolean, width: number) {
  const source = Float32Array.from(matrices);
  const count = source.length / 16, pose = new THREE.Matrix4();
  const material = bankMaterial(terrain, reeds);
  const coarseMaterial = reeds ? material : bankMaterial(terrain, false, true);
  const meshes = [new THREE.InstancedMesh(detail.full, material, count),
    new THREE.InstancedMesh(detail.coarse, coarseMaterial, count)];
  for (const mesh of meshes) {
    mesh.name = material.name;
    mesh.instanceMatrix.array.set(source);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    mesh.computeBoundingSphere();
    mesh.boundingSphere!.radius += .12; // Keep the existing margin for swaying reed tips.
    mesh.count = 0;
    mesh.visible = false;
  }
  const tiles = Uint32Array.from({length: count}, (_, i) =>
    Math.floor(source[16*i+12]!) + width * Math.floor(source[16*i+14]!));
  const errors = Float32Array.from(tiles, (_, i) => pose.fromArray(source, i * 16).getMaxScaleOnAxis() * detail.error);
  // Zero means hidden, one means full detail, two means coarse detail.
  const shown = new Uint8Array(count);
  return { meshes, update(grid: Uint8Array, pixelsPerTile: number) {
    let changed = false;
    for (let i = 0; i < tiles.length; i++) {
      const threshold = shown[i] === 2 ? LOD_LEAVE_PX : LOD_ENTER_PX;
      const coarse = pixelsPerTile < CLOSE_PIXELS_PER_TILE && errors[i]! * pixelsPerTile <= threshold;
      const next = grid[tiles[i]!] ? (coarse ? 2 : 1) : 0;
      if (shown[i] !== next) { shown[i] = next; changed = true; }
    }
    if (!changed) return;
    for (const mesh of meshes) mesh.count = 0;
    for (let i = 0; i < tiles.length; i++) {
      const mesh = meshes[shown[i]! - 1];
      if (mesh) mesh.setMatrixAt(mesh.count++, pose.fromArray(source, i * 16));
    }
    for (const mesh of meshes) {
      mesh.visible = mesh.count > 0;
      if (!mesh.visible) continue;
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceMatrix.addUpdateRange(0, mesh.count * 16);
      mesh.instanceMatrix.needsUpdate = true;
    }
  }, dispose() {
    material.dispose();
    if (coarseMaterial !== material) coarseMaterial.dispose();
    for (const mesh of meshes) { mesh.geometry.dispose(); mesh.dispose(); }
  }};
}

export function buildRiverbankProps(map: MapDocument, terrain: RiverbankTerrain, occupied: ReadonlySet<number>) {
  const reeds: number[] = [], stones: number[] = [];
  const normal = new THREE.Vector3(), up = new THREE.Vector3(0,1,0), pose = new THREE.Object3D();
  const tileAt = (x: number, z: number) => Math.floor(x) + map.width * Math.floor(z);
  let seed = map.seed | 0;
  const random = () => ((seed = Math.imul(seed,1664525) + 1013904223 | 0) >>> 0) / 4294967296;
  for (let z = 1; z < map.height-1; z++) for (let x = 1; x < map.width-1; x++) {
    const tile = tileAt(x,z), land = map.terrain[tile];
    if (occupied.has(tile) || land === 'shallow_water' || land === 'deep_water') continue;
    for (const [dx,dz] of neighbours) {
      const adjacent = tile + dx + dz * map.width, wet = map.terrain[adjacent];
      if ((wet !== 'shallow_water' && wet !== 'deep_water') || occupied.has(adjacent)) continue;
      // Broken patches of sedge alternate with small gravel bars. Stay clear of reserved ford approaches.
      seed = Math.imul(x * 73856093 ^ z * 19349663 ^ map.seed, 0x27d4eb2d);
      const drift = (random()-.5)*.45, bx = x+.5+.5*dx-dz*drift, bz = z+.5+.5*dz+dx*drift;
      const surface = terrain.getWaterHeightAtWorld(bx+.09*dx,bz+.09*dz);
      // Adjacent bank tiles share a sedge bed or gravel bar. The individual
      // clumps still follow the irregular waterline and leave gaps in each bed.
      const patch = .50 + .26*Math.sin(.48*bx+.35*bz+(map.seed % 107))
                        + .24*Math.sin(.72*bz-.29*bx+(map.seed % 53));
      const reedChance = land === 'rock' || land === 'snow' ? .08 : .08 + .65*patch;
      const n = random() < reedChance ? 2 + Math.floor(random()*2) : 0;
      for (let j = 0; j < n; j++) {
        const along = (random()-.5)*.91, across = random()*.53-.39;
        const wx = bx - dz*along + dx*across, wz = bz + dx*along + dz*across;
        const floor = terrain.getHeightAtWorld(wx,wz);
        if (occupied.has(tileAt(wx,wz)) || Math.abs(floor-surface) > .38 || terrain.getNormalAtWorld(wx,wz,normal).y < .82) continue;
        pose.position.set(wx, floor-.015,wz);
        pose.rotation.set(0,random()*2*Math.PI,0);
        pose.scale.setScalar(.76 + .45*random());
        pose.updateMatrix(); reeds.push(...pose.matrix.elements);
      }
      const count = random() < .76-.56*patch ? 3 + Math.floor(random()*4) : 0;
      for (let j = 0; j < count; j++) {
        // Grade a gravel bar from larger rounded cobbles in the wash to small,
        // half-buried grains scattered over the dry shoulder toward the grass.
        const along = (random()-.5)*1.24, across = random()*1.29-.89;
        const wx = bx - dz*along + dx*across, wz = bz + dx*along + dz*across;
        if (occupied.has(tileAt(wx,wz)) || terrain.getNormalAtWorld(wx,wz,normal).y < .73) continue;
        const wash = THREE.MathUtils.smoothstep(across, -.86, .12);
        const radius = .062 + random()**2*(.085 + .073*wash);
        pose.scale.set(radius, radius*(.40+.24*random()), radius*(.69+.36*random()));
        pose.position.set(wx,terrain.getHeightAtWorld(wx,wz)+pose.scale.y*(.1+.28*wash),wz);
        pose.quaternion.setFromUnitVectors(up,normal);
        pose.rotateY(random()*2*Math.PI);
        pose.updateMatrix(); stones.push(...pose.matrix.elements);
      }
      break;
    }
  }
  const group = new THREE.Group(), batches: ReturnType<typeof makeBatch>[] = [];
  if (reeds.length) batches.push(makeBatch(reeds, reedClump(), terrain, true, map.width));
  if (stones.length) batches.push(makeBatch(stones, pebble(), terrain, false, map.width));
  group.name = 'Riverbank ecology';
  for (const batch of batches) group.add(...batch.meshes);
  let fogVersion = -1, previousPixelsPerTile = Infinity;
  return { group, updateFog(grid: Uint8Array, pixelsPerTile = Infinity) {
    const sameScale = previousPixelsPerTile === pixelsPerTile || Math.abs(previousPixelsPerTile - pixelsPerTile) < .001;
    if (fogVersion === terrain.fogTexture.version && sameScale) return;
    fogVersion = terrain.fogTexture.version;
    previousPixelsPerTile = pixelsPerTile;
    for (const batch of batches) batch.update(grid, pixelsPerTile);
  }, dispose() {
    group.removeFromParent();
    for (const batch of batches) batch.dispose();
  }};
}
