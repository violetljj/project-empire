import * as THREE from 'three';
import { MILLI_TILE, type EntityId, type EntityRenderState, type MapDocument } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';

// Read the actual cell before feathering inwards. A neighbouring visible texel cannot reveal this cell.
const field = /* glsl */ `
  uniform sampler2D uFog;
  uniform vec2 uInvSize;
  float sight(vec2 p) {
    if (any(lessThan(p, vec2(0.))) || any(greaterThanEqual(p * uInvSize, vec2(1.)))) return 0.;
    vec4 cell = texture2D(uFog, (floor(p) + .5) * uInvSize);
    vec4 edge = texture2D(uFog, p * uInvSize);
    return cell.b * smoothstep(.32, .93, edge.b) * smoothstep(.30, .74, edge.a);
  }`;
const output = /* glsl */ `
  #include <tonemapping_fragment>
  #include <colorspace_fragment>`;

function fieldRandom(seed: number) {
  let n = seed | 0;
  return () => {
    n = (Math.imul(1664525, n) + 1013904223) | 0;
    return (n >>> 0) / 4294967296;
  };
}

function grassField(map: MapDocument, terrain: TerrainRig, uniforms: Record<string, THREE.IUniform>) {
  const geometry = new THREE.BufferGeometry();
  // Four tapered leaves, two in each crossing plane; the dark root disappears into the turf.
  geometry.setAttribute('position', new THREE.Float32BufferAttribute([
    -.09,0,0, -.013,0,0, -.11,.17,0,  -.04,0,0, .045,0,0, .064,.26,0,
    0,0,-.073, 0,0,-.008, 0,.23,-.09,  0,0,-.018, 0,0,.08, 0,.15,.13,
  ], 3));
  const material = new THREE.ShaderMaterial({
    name: 'Meadow blades', uniforms, side: THREE.DoubleSide,
    vertexShader: `${field}
      uniform sampler2D uLand; uniform float uTime;
      varying vec2 vGround; varying float vTip, vHue;
      void main() {
        vec3 root = instanceMatrix[3].xyz;
        float clear = 1. - texture2D(uLand, (floor(root.xz)+.5)*uInvSize).r;
        float reveal = clear * sight(root.xz);
        if (reveal < .01) { gl_Position = vec4(2.,2.,2.,1.); return; }
        vec3 p = (instanceMatrix * vec4(position, 1.)).xyz;
        vTip = position.y / .26;
        vHue = fract(root.x * .674 + root.z * .438);
        float gust = sin(dot(root.xz,vec2(.72,.39))-uTime*1.16)
                   + .36*sin(root.z*1.82 + root.x*.28 - uTime*1.79);
        p.xz += vec2(.055,.025) * gust * vTip*vTip;
        p.y = mix(root.y, p.y, reveal);
        vGround = p.xz;
        gl_Position = projectionMatrix * viewMatrix * vec4(p,1.);
      }`,
    fragmentShader: `${field}
      varying vec2 vGround; varying float vTip, vHue;
      void main() {
        if (sight(vGround) < .06) discard;
        vec3 straw = mix(vec3(.207,.247,.073), vec3(.365,.353,.117), vHue);
        gl_FragColor = vec4(straw * (.75 + .53 * vTip), 1.);
        ${output}
      }`,
  });
  const tiles: number[] = [];
  const normal = new THREE.Vector3();
  for (let i = 0; i < map.terrain.length; i++) {
    if (map.terrain[i] !== 'grass' && map.terrain[i] !== 'meadow') continue;
    const x = i % map.width, z = Math.floor(i / map.width);
    if (terrain.getNormalAtWorld(x + .25, z + .25, normal).y < .89 ||
        terrain.getNormalAtWorld(x + .75, z + .75, normal).y < .89) continue;
    tiles.push(i);
  }
  const count = tiles.length ? THREE.MathUtils.clamp(map.width * map.height, 3000, 4500) : 0;
  const grass = new THREE.InstancedMesh(geometry, material, count);
  const random = fieldRandom(map.seed ^ 0x174cff);
  const transform = new THREE.Object3D();
  for (let i = 0; i < count; i++) {
    const tile = tiles[Math.floor(random() * tiles.length)]!;
    const x = tile % map.width + .22 + random() * .56;
    const z = Math.floor(tile / map.width) + .22 + random() * .56;
    transform.position.set(x, terrain.getHeightAtWorld(x, z) - .014, z);
    transform.rotation.y = random() * Math.PI * 2;
    transform.scale.setScalar(.62 + random() * .58);
    transform.updateMatrix();
    grass.setMatrixAt(i, transform.matrix);
  }
  grass.instanceMatrix.needsUpdate = true;
  if (count) grass.computeBoundingSphere();
  grass.visible = count > 0;
  grass.name = 'Wind over meadow';
  return grass;
}

function dustField(seed: number, uniforms: Record<string, THREE.IUniform>) {
  const random = fieldRandom(seed ^ 0x76ba3);
  const positions = new Float32Array(60 * 3);
  for (let i = 0; i < positions.length; i++) positions[i] = random();
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const material = new THREE.ShaderMaterial({
    name: 'Sunlit pollen', uniforms, transparent: true, depthWrite: false,
    vertexShader: `${field}
      uniform float uTime; uniform vec3 uFocus; uniform sampler2D uLand;
      varying float vLight;
      void main() {
        vec2 drift = vec2(uTime * .062 + .17 * sin(uTime*.48 + position.z*17.), uTime*.025);
        vec2 offset = mod(position.xz*26. + drift - uFocus.xz + 13., 26.) - 13.;
        vec2 p = uFocus.xz + offset;
        float y = texture2D(uLand, (floor(p)+.5)*uInvSize).g * 6.;
        y += .28 + position.y*1.05 + .15 * sin(uTime*.55 + position.z*28.);
        vLight = sight(p) * (1.-smoothstep(9.,12.8,max(abs(offset.x),abs(offset.y))))
               * (.14+.23*pow(.5+.5*sin(position.x*42. + uTime*.65),2.));
        gl_Position = projectionMatrix * viewMatrix * vec4(p.x,y,p.y,1.);
        gl_PointSize = 1.7 + 1.4*position.y;
      }`,
    fragmentShader: `varying float vLight;
      void main() {
        float a = (1.-smoothstep(.03,.5,length(gl_PointCoord-.5))) * vLight;
        if (a < .016) discard;
        gl_FragColor = vec4(.98,.74,.32,a);
        ${output}
      }`,
  });
  const dust = new THREE.Points(geometry, material);
  dust.frustumCulled = false;
  dust.name = 'Sunlit pollen';
  return dust;
}

export class AtmosphereFx {
  private readonly time = { value: 0 };
  private readonly focus = { value: new THREE.Vector3() };
  private readonly landData: Uint8Array;
  private readonly land: THREE.DataTexture;
  private readonly grass: ReturnType<typeof grassField>;
  private readonly dust: ReturnType<typeof dustField>;
  private readonly decal: THREE.ShaderMaterial;
  private readonly foundations = new Map<EntityId, { mesh: THREE.Mesh; cells: number[] }>();
  private readonly cover: Uint16Array;

  constructor(scene: THREE.Scene, private readonly map: MapDocument, private readonly terrain: TerrainRig) {
    const { width, height } = map;
    this.landData = new Uint8Array(width * height * 2);
    this.cover = new Uint16Array(width * height);
    for (let i = 0; i < this.cover.length; i++) {
      const y = terrain.getHeightAtWorld(i % width + .5, Math.floor(i / width) + .5);
      this.landData[i*2+1] = Math.round(Math.max(0,y) * 255 / 6);
    }
    this.land = new THREE.DataTexture(this.landData, width, height, THREE.RGFormat);
    this.land.needsUpdate = true;
    const uniforms = { uTime: this.time, uFocus: this.focus, uInvSize: { value: new THREE.Vector2(1/width, 1/height) },
      uLand: { value: this.land }, uFog: { value: terrain.fogTexture } };
    this.grass = grassField(map, terrain, uniforms);
    this.dust = dustField(map.seed, uniforms);
    scene.add(this.grass, this.dust);
    this.decal = new THREE.ShaderMaterial({
      name: 'Compacted earth', uniforms, transparent: true, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1,
      vertexShader: `varying vec2 vMark, vGround;
        void main() { vec4 p = modelMatrix * vec4(position,1.); vMark = uv; vGround = p.xz;
          gl_Position = projectionMatrix * viewMatrix * p; }`,
      fragmentShader: `${field}
        varying vec2 vMark, vGround;
        float grain(vec2 p) { vec3 q = fract(p.xyx*vec3(.1031,.1030,.0973));
          q += dot(q, q.yzx+33.33); return fract((q.x+q.y)*q.z); }
        void main() {
          float light = sight(vGround);
          float grit = grain(floor(vGround*10.));
          float r = length(vMark*vMark);
          float a = light*(1.-smoothstep(.49,1.,r+.08*(grit-.5)));
          if (a < .01) discard;
          vec3 earth = mix(vec3(.23,.153,.084),vec3(.36,.295,.185),smoothstep(.72,.96,grit));
          gl_FragColor = vec4(earth,a*.57);
          ${output}
        }`,
    });
  }

  addBuilding(entity: EntityRenderState, groundMarks: THREE.Group): void {
    const { width, height } = this.map;
    const cx = entity.x / MILLI_TILE, cz = entity.y / MILLI_TILE;
    const rx = ((entity.footprintTilesX ?? 2) + .55) * .5, rz = ((entity.footprintTilesY ?? 2) + .55) * .5;
    const x0 = Math.max(0,Math.floor(cx-rx)), x1 = Math.min(width,Math.ceil(cx+rx));
    const z0 = Math.max(0,Math.floor(cz-rz)), z1 = Math.min(height,Math.ceil(cz+rz));
    const coords: number[] = [], uvs: number[] = [], indices: number[] = [], cells: number[] = [];
    groundMarks.updateWorldMatrix(true, false);
    const inv = groundMarks.matrixWorld.clone().invert();
    const p = new THREE.Vector3(), stride = x1-x0+1;
    for (let z=z0; z<=z1; z++) {
      for (let x=x0; x<=x1; x++) {
        p.set(x, this.terrain.getHeightAtWorld(x,z)+.011, z).applyMatrix4(inv);
        coords.push(p.x,p.y,p.z);
        uvs.push((x-cx)/rx,(z-cz)/rz);
        if (x===x1 || z===z1) continue;
        const a = (z-z0)*stride+x-x0;
        indices.push(a,a+stride,a+1, a+1,a+stride,a+stride+1);
        if (Math.abs(x+.5-cx) <= rx && Math.abs(z+.5-cz) <= rz) cells.push(z*width+x);
      }
    }
    const patch = new THREE.BufferGeometry();
    patch.setAttribute('position', new THREE.Float32BufferAttribute(coords,3));
    patch.setAttribute('uv', new THREE.Float32BufferAttribute(uvs,2));
    patch.setIndex(indices);
    const mesh = new THREE.Mesh(patch,this.decal);
    mesh.renderOrder = -1;
    groundMarks.add(mesh);
    this.foundations.set(entity.id, { mesh, cells });
    this.mark(cells, 1);
  }

  private mark(cells: number[], delta: number): void {
    for (const i of cells) {
      this.cover[i] = this.cover[i]! + delta;
      this.landData[i*2] = this.cover[i] ? 255 : 0;
    }
    this.land.needsUpdate = true;
  }

  removeBuilding(id: EntityId): void {
    const patch = this.foundations.get(id);
    if (!patch) return;
    patch.mesh.removeFromParent();
    patch.mesh.geometry.dispose();
    this.mark(patch.cells,-1);
    this.foundations.delete(id);
  }

  /** This material belongs to the rally marker. Its left edge is pinned to the pole at x=-0.24. */
  bindPennant(mesh: THREE.Mesh<THREE.BoxGeometry, THREE.MeshStandardMaterial>): void {
    mesh.material.onBeforeCompile = shader => {
      shader.uniforms.uPennantTime = this.time;
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>
          uniform float uPennantTime;`)
        .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
          float freeEdge = clamp((position.x + .24) / .48, 0., 1.);
          float wave = freeEdge * 5.6 - uPennantTime * 2.8 + position.y * 1.7;
          objectNormal.x -= normal.z * freeEdge * (.14 * sin(wave) + .32 * cos(wave));`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          transformed.z += freeEdge * (.026 + .051 * sin(wave));
          transformed.y += freeEdge * freeEdge * (.012 * cos(wave) - .016);`);
    };
    mesh.material.customProgramCacheKey = () => 'empire-rally-pennant';
  }

  frame(elapsed: number, cameraTarget: THREE.Vector3): void {
    this.time.value = elapsed;
    this.focus.value.copy(cameraTarget);
  }

  dispose(): void {
    for (const id of this.foundations.keys()) this.removeBuilding(id);
    for (const obj of [this.grass, this.dust]) {
      obj.removeFromParent();
      obj.geometry.dispose();
      obj.material.dispose();
    }
    this.grass.dispose();
    this.land.dispose();
    this.decal.dispose();
  }
}
