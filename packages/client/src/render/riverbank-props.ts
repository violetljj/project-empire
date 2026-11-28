import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import { fogPaletteUniforms } from './scene-palette.js';
import { FOG_GLSL, type TerrainRig } from './terrain-builder.js';

const neighbours = [[1, 0], [0, 1], [-1, 0], [0, -1]] as const;

function reedClump(): THREE.BufferGeometry {
  const vertices: number[] = [], colors: number[] = [], indices: number[] = [];
  const root = new THREE.Color('#667b4d'), leaf = new THREE.Color('#95a85f'), tip = new THREE.Color('#cad082');
  const stalk = new THREE.Color('#b4aa68'), husk = new THREE.Color('#8e6e4a');
  function vertex(x: number, y: number, z: number, c: THREE.Color) {
    vertices.push(x, y, z); colors.push(c.r, c.g, c.b);
  }
  // Gracefully arching sedge blades with warm sunlit tips and upward-blended normals.
  for (let i = 0; i < 12; i++) {
    const angle = i * 2.4, dx = Math.cos(angle), dz = Math.sin(angle);
    const reach = .14 + (i % 5) * .036, height = .24 + ((i * 3) % 7) * .040;
    const width = .021 + (i % 3) * .005, x = dx * .058, z = dz * .058;
    const k = vertices.length / 3, midX = x + dx * reach * .42, midZ = z + dz * reach * .42;
    vertex(x - dz * width, -.018, z + dx * width, root);
    vertex(x + dz * width, -.018, z - dx * width, root);
    vertex(midX - dz * width * .85, height * .64, midZ + dx * width * .85, leaf);
    vertex(midX + dx * .016, height * .67, midZ + dz * .016, tip);
    vertex(midX + dz * width * .85, height * .64, midZ - dx * width * .85, leaf);
    vertex(x + dx * reach, height * .94, z + dz * reach, tip);
    indices.push(k,k+1,k+3, k,k+3,k+2, k+3,k+1,k+4, k+2,k+3,k+5, k+3,k+4,k+5);
  }
  for (let i = 0; i < 2; i++) {
    const a = i * 2.9 + .57, scale = .78 + .14 * i;
    const rings = [[0,.010,root], [.42,.008,stalk], [.43,.021,husk], [.53,.018,husk],
      [.545,.006,stalk], [.58,.001,tip]] as const;
    for (let j = 0; j < rings.length; j++) {
      const [y, radius, c] = rings[j]!;
      const k = vertices.length / 3;
      for (let s = 0; s < 5; s++) {
        const az = s * Math.PI * .4;
        vertex(Math.cos(a) * (.072 + y * .11) + radius * Math.cos(az), y * scale,
          Math.sin(a) * (.072 + y * .11) + radius * Math.sin(az), c);
        if (j) {
          const next = (s + 1) % 5;
          indices.push(k-5+s, k+s, k+next, k-5+s, k+next, k-5+next);
        }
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
  return geometry;
}

function pebble(): THREE.BufferGeometry {
  const g = new THREE.SphereGeometry(1, 8, 5);
  const p = g.getAttribute('position'), colors = new Float32Array(p.count * 3);
  const silt = new THREE.Color('#6d6758'), quartz = new THREE.Color('#b5b1a0'), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const round = 1 + .08 * Math.sin(3*x + 2*z) + .04 * Math.cos(4*z - y);
    p.setXYZ(i, x * round + .08 * y, y * (1 - .10 * Math.abs(z)), z * round);
    c.copy(silt).lerp(quartz, THREE.MathUtils.clamp(.44 + y*.43 + .07*Math.sin(5*x+3*y), 0, 1)).toArray(colors, i*3);
  }
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  g.computeVertexNormals();
  return g;
}

function bankMaterial(terrain: TerrainRig, reeds: boolean) {
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: reeds ? .94 : .71,
    side: reeds ? THREE.DoubleSide : THREE.FrontSide });
  mat.name = reeds ? 'Cattails and rushes' : 'Waterworn shingle';
  mat.customProgramCacheKey = () => reeds ? 'river-reed' : 'river-stone';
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
  };
  return mat;
}

function makeBatch(matrices: number[], geometry: THREE.BufferGeometry, material: THREE.Material, width: number) {
  const source = Float32Array.from(matrices);
  const mesh = new THREE.InstancedMesh(geometry, material, matrices.length / 16);
  mesh.name = material.name;
  mesh.instanceMatrix.array.set(source);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.receiveShadow = true;
  mesh.matrixAutoUpdate = false;
  mesh.computeBoundingSphere();
  mesh.boundingSphere!.radius += .12; // Allow for the reed tips at the edge of the camera.
  const tiles = Uint32Array.from({length: mesh.count}, (_, i) =>
    Math.floor(source[16*i+12]!) + width * Math.floor(source[16*i+14]!));
  const shown = new Uint8Array(mesh.count);
  mesh.count = 0;
  mesh.visible = false;
  return { mesh, updateFog(grid: Uint8Array) {
    let changed = false;
    for (let i = 0; i < tiles.length; i++) {
      const known = Number(grid[tiles[i]!] !== 0);
      if (shown[i] !== known) { shown[i] = known; changed = true; }
    }
    if (!changed) return;
    // One compact draw for explored roots; foliage crossing a tile edge is clipped in the shader.
    let n = 0;
    for (let i = 0; i < tiles.length; i++) if (shown[i]) {
      for (let j = 0; j < 16; j++) mesh.instanceMatrix.array[16*n+j] = source[16*i+j]!;
      n++;
    }
    mesh.count = n;
    mesh.visible = n > 0;
    mesh.instanceMatrix.needsUpdate = true;
  }};
}

export function buildRiverbankProps(map: MapDocument, terrain: TerrainRig, occupied: ReadonlySet<number>) {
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
      const n = random() < (land === 'rock' || land === 'snow' ? .08 : .39) ? 1 + Math.floor(random()*3) : 0;
      for (let j = 0; j < n; j++) {
        const along = (random()-.5)*.76, across = random()*.29-.17;
        const wx = bx - dz*along + dx*across, wz = bz + dx*along + dz*across;
        const floor = terrain.getHeightAtWorld(wx,wz);
        if (occupied.has(tileAt(wx,wz)) || Math.abs(floor-surface) > .38 || terrain.getNormalAtWorld(wx,wz,normal).y < .82) continue;
        pose.position.set(wx, floor-.015,wz);
        pose.rotation.set(0,random()*2*Math.PI,0);
        pose.scale.setScalar(.74 + .40*random());
        pose.updateMatrix(); reeds.push(...pose.matrix.elements);
      }
      const count = random() < .46 ? 2 + Math.floor(random()*5) : 0;
      for (let j = 0; j < count; j++) {
        const along = (random()-.5)*1.17, across = (random()-.40)*.77;
        const wx = bx - dz*along + dx*across, wz = bz + dx*along + dz*across;
        if (occupied.has(tileAt(wx,wz)) || terrain.getNormalAtWorld(wx,wz,normal).y < .73) continue;
        const radius = .058 + random()**2*.115;
        pose.scale.set(radius, radius*(.36+.27*random()), radius*(.61+.44*random()));
        pose.position.set(wx,terrain.getHeightAtWorld(wx,wz)+pose.scale.y*.33,wz);
        pose.quaternion.setFromUnitVectors(up,normal);
        pose.rotateY(random()*2*Math.PI);
        pose.updateMatrix(); stones.push(...pose.matrix.elements);
      }
      break;
    }
  }
  const group = new THREE.Group(), batches: ReturnType<typeof makeBatch>[] = [];
  if (reeds.length) batches.push(makeBatch(reeds, reedClump(), bankMaterial(terrain,true), map.width));
  if (stones.length) batches.push(makeBatch(stones, pebble(), bankMaterial(terrain,false), map.width));
  group.name = 'Riverbank ecology';
  for (const batch of batches) group.add(batch.mesh);
  let fogVersion = -1;
  return { group, updateFog(grid: Uint8Array) {
    if (fogVersion === terrain.fogTexture.version) return;
    fogVersion = terrain.fogTexture.version;
    for (const batch of batches) batch.updateFog(grid);
  }, dispose() {
    group.removeFromParent();
    for (const {mesh} of batches) { mesh.geometry.dispose(); mesh.material.dispose(); mesh.dispose(); }
  }};
}
