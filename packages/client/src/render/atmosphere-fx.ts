import * as THREE from 'three';
import type { BuildingAuraDef, EntityId, MapDocument } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { BuildingBase } from './building-lifecycle-fx.js';
import { BATTLE_SUN_OFFSET } from './battle-lighting.js';
import { SunlightMotes, visibleGroundGLSL as field } from './sunlight-atmosphere.js';
import type { TerrainRig } from './terrain-builder.js';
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
    name: 'Meadow blades', lights: true, side: THREE.DoubleSide,
    uniforms: { ...THREE.UniformsUtils.clone(THREE.UniformsLib.lights), ...uniforms,
      uSun: { value: new THREE.Vector2(BATTLE_SUN_OFFSET.x, BATTLE_SUN_OFFSET.z).normalize() } },
    vertexShader: `${field}
      #include <common>
      #include <shadowmap_pars_vertex>
      attribute float bladeHeight, woodland;
      uniform float uTime; uniform vec2 uSun;
      varying vec2 vGround; varying vec3 vBlade; varying float vTip, vFacing;
      void main() {
        vec3 root = instanceMatrix[3].xyz;
        float reveal = bladeHeight * sight(root.xz);
        if (reveal < .01) { gl_Position = vec4(2.,2.,2.,1.); return; }
        vec3 p = (instanceMatrix * vec4(position, 1.)).xyz;
        vTip = position.y / .26;
        float hue = fract(root.x * .674 + root.z * .438);
        vBlade = mix(mix(vec3(.125,.183,.054), vec3(.217,.242,.078), hue),
                     mix(vec3(.078,.147,.062), vec3(.142,.211,.088), hue), woodland);
        vec2 leafNormal = abs(position.x) > 0. ? instanceMatrix[2].xz : instanceMatrix[0].xz;
        vFacing = abs(dot(normalize(leafNormal), uSun));
        float gust = sin(dot(root.xz,vec2(.72,.39))-uTime*1.16)
                   + .36*sin(root.z*1.82 + root.x*.28 - uTime*1.79);
        p.xz += vTip*vTip * (vec2(.055,.025) * gust * reveal + vec2(.08,.03) * (1.-bladeHeight));
        p.y = mix(root.y, p.y, reveal * (1.-.43*woodland));
        vGround = p.xz;
        vec4 worldPosition = vec4(p,1.);
        vec3 transformedNormal = viewMatrix[1].xyz;
        #include <shadowmap_vertex>
        gl_Position = projectionMatrix * viewMatrix * worldPosition;
      }`,
    fragmentShader: `${field}
      #include <common>
      #include <packing>
      #include <shadowmap_pars_fragment>
      uniform bool receiveShadow;
      #include <shadowmask_pars_fragment>
      varying vec2 vGround; varying vec3 vBlade; varying float vTip, vFacing;
      void main() {
        if (sight(vGround) < .06) discard;
        vec3 skylight = vBlade * vec3(.21,.31,.43) * (.72+.24*vTip);
        vec3 sunlight = vBlade * (.76+.25*vFacing+.23*vTip);
        sunlight += vec3(.047,.040,.013) * vFacing*vTip*vTip;
        gl_FragColor = vec4(mix(skylight, sunlight, getShadowMask()), 1.);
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
  grass.receiveShadow = true;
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

// Flat, terrain-hugging compacted-earth apron around every building (zero raised bulges / zero Z-fighting).
export class AtmosphereFx {
  private readonly time = { value: 0 };
  private readonly focus = { value: new THREE.Vector3() };
  private readonly land: THREE.DataTexture;
  private readonly grass: ReturnType<typeof grassField>;
  private readonly dust: SunlightMotes;
  private readonly decal: THREE.ShaderMaterial;
  private readonly foundations = new Map<EntityId, { mesh: THREE.Mesh; tufts: number[] }>();
  private readonly tuftsByTile = new Map<number, number[]>();
  private readonly pressures = new Map<number, Map<EntityId, number>>();
  private readonly bladeHeight: THREE.InstancedBufferAttribute;
  private readonly woodland: THREE.InstancedBufferAttribute;

  constructor(scene: THREE.Scene, private readonly map: MapDocument, private readonly terrain: TerrainRig) {
    const { width, height } = map;
    const heights = new Uint8Array(width * height);
    for (let i = 0; i < heights.length; i++) {
      const y = terrain.getHeightAtWorld(i % width + .5, Math.floor(i / width) + .5);
      heights[i] = Math.round(Math.max(0,y) * 255 / 6);
    }
    this.land = new THREE.DataTexture(heights, width, height, THREE.RedFormat);
    this.land.needsUpdate = true;
    const uniforms = { uTime: this.time, uFocus: this.focus, uInvSize: { value: new THREE.Vector2(1/width, 1/height) },
      uLand: { value: this.land }, uFog: { value: terrain.fogTexture } };
    this.grass = grassField(map, terrain, uniforms);
    this.bladeHeight = new THREE.InstancedBufferAttribute(new Float32Array(this.grass.count).fill(1), 1);
    this.bladeHeight.setUsage(THREE.DynamicDrawUsage);
    this.grass.geometry.setAttribute('bladeHeight', this.bladeHeight);
    this.woodland = new THREE.InstancedBufferAttribute(new Float32Array(this.grass.count), 1);
    this.grass.geometry.setAttribute('woodland', this.woodland);
    // A building changes only nearby tufts. The wind shader keeps its single draw call.
    const matrices = this.grass.instanceMatrix.array;
    for (let i = 0; i < this.grass.count; i++) {
      const tile = Math.floor(matrices[16*i+12]!) + width*Math.floor(matrices[16*i+14]!);
      const tufts = this.tuftsByTile.get(tile);
      if (tufts) tufts.push(i);
      else this.tuftsByTile.set(tile, [i]);
    }
    this.dust = new SunlightMotes(map, uniforms);
    scene.add(this.grass, this.dust);
    this.decal = new THREE.ShaderMaterial({
      name: 'Compacted earth', uniforms, transparent: true, depthWrite: false,
      // Blend this soil filter into the lit terrain. Its paint, cast shadows and
      // cloudlight remain visible through the yard and along a wall's toes.
      blending: THREE.CustomBlending, blendSrc: THREE.DstColorFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1,
      vertexShader: `attribute vec3 substrate, footprint;
        varying vec2 vMark, vGround; varying vec3 vBiome, vFoot;
        void main() { vec4 p = modelMatrix * vec4(position,1.); vMark = uv; vGround = p.xz;
          vBiome = substrate; vFoot = footprint;
          p.y += .015;
          gl_Position = projectionMatrix * viewMatrix * p; }`,
      fragmentShader: `${field}
        varying vec2 vMark, vGround; varying vec3 vBiome, vFoot;
        float hash(vec2 p) {
          vec3 q = fract(p.xyx*vec3(.1031,.1030,.0973));
          q += dot(q, q.yzx+33.33); return fract((q.x+q.y)*q.z);
        }
        float noise(vec2 p) {
          vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
          return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
                     mix(hash(i+vec2(0,1)),hash(i+1.),f.x), f.y);
        }
        void main() {
          float light = sight(vGround);
          if (light < .01) discard;
          float corner = min(.32, .35*min(vFoot.x,vFoot.y));
          vec2 q = abs(vMark) - vFoot.xy + corner;
          float d = length(max(q,0.)) + min(max(q.x,q.y),0.) - corner;
          float broad = noise(vGround*1.43);
          float fine = noise(mat2(.81,.59,-.59,.81)*vGround*5.57);
          float soil = .72*broad + .28*fine;
          float reach = mix(.48,1.28,smoothstep(.18,.85,soil))*vFoot.z;
          float toe = d + (soil-.5)*.23*vFoot.z;
          float worn = (1.-smoothstep(-.14,reach,toe))*(.34+.52*soil)*vFoot.z;
          float ao = (1.-smoothstep(-.04,.29*vFoot.z,toe))*smoothstep(-.4,-.055,d)*(.42+.19*broad);
          // Warm compacted turf, damp sand, and cool compressed snow all inherit
          // the exact texture already on screen. Pebbles interrupt the soft margin.
          vec3 earth = mix(vec3(.80,.62,.54),vec3(1.22,.93,.65),smoothstep(.25,.78,fine));
          earth = mix(earth,vec3(.86,.81,.75),vBiome.z);
          earth = mix(earth,mix(vec3(.77,.68,.61),vec3(1.06,.96,.84),fine),vBiome.y);
          earth = mix(earth,mix(vec3(.62,.77,.95),vec3(.86,.92,1.),fine),vBiome.x);
          vec3 shade = mix(vec3(.29,.25,.22),vec3(.40,.51,.64),vBiome.x);
          float alpha = ao + worn*(1.-ao);
          if (alpha*light < .009) discard;
          gl_FragColor = vec4((shade*ao + earth*worn*(1.-ao))*light,alpha*light);
        }`,
    });
  }

  /** Low woodland groundcover persists in the clearing after a tree is felled. */
  shadeWoodland(x: number, z: number, radius: number): void {
    const matrices = this.grass.instanceMatrix.array;
    for (let iz = Math.max(0, Math.floor(z-radius)); iz <= Math.min(this.map.height-1, Math.floor(z+radius)); iz++) {
      for (let ix = Math.max(0, Math.floor(x-radius)); ix <= Math.min(this.map.width-1, Math.floor(x+radius)); ix++) {
        const tufts = this.tuftsByTile.get(iz*this.map.width+ix);
        if (!tufts) continue;
        for (const tuft of tufts) {
          const dx = matrices[16*tuft+12]! - x, dz = matrices[16*tuft+14]! - z;
          const shade = 1 - THREE.MathUtils.smoothstep(dx*dx+dz*dz, 0, radius*radius);
          if (shade > this.woodland.getX(tuft)) {
            this.woodland.setX(tuft, shade);
            this.woodland.needsUpdate = true;
          }
        }
      }
    }
  }

  addBuilding(id: EntityId, groundMarks: THREE.Group, base: BuildingBase, lightWear: boolean): void {
    const { width, height } = this.map;
    const { x: cx, z: cz, halfX, halfZ } = base;
    const rx = halfX + 1.35, rz = halfZ + 1.35;
    const x0 = Math.max(0,Math.floor(cx-rx)), x1 = Math.min(width,Math.ceil(cx+rx));
    const z0 = Math.max(0,Math.floor(cz-rz)), z1 = Math.min(height,Math.ceil(cz+rz));
    const coords: number[] = [], uvs: number[] = [], indices: number[] = [], tufts: number[] = [];
    const footprint: number[] = [], substrate: number[] = [];
    const ground = this.terrain.terrainMesh.geometry;
    const cover = ground.getAttribute('aCover'), splat = ground.getAttribute('aSplat');
    const matrices = this.grass.instanceMatrix.array;
    groundMarks.updateWorldMatrix(true, false);
    const inv = groundMarks.matrixWorld.clone().invert();
    const p = new THREE.Vector3();
    const subdivisions = lightWear ? 1 : 4;
    const columns = (x1-x0)*subdivisions, rows = (z1-z0)*subdivisions;
    for (let j=0; j<=rows; j++) {
      for (let i=0; i<=columns; i++) {
        const x = x0+i/subdivisions, z = z0+j/subdivisions;
        p.set(x, this.terrain.getHeightAtWorld(x,z), z).applyMatrix4(inv);
        coords.push(p.x,p.y,p.z);
        uvs.push(x-cx,z-cz);
        footprint.push(halfX, halfZ, lightWear ? .56 : 1);
        const ix = Math.min(width-1,Math.floor(x)), iz = Math.min(height-1,Math.floor(z));
        const fx = x-ix, fz = z-iz, corner = iz*(width+1)+ix;
        const upper = fx+fz > 1, a = upper ? corner+width+2 : corner, b = corner+1, c = corner+width+1;
        const wb = upper ? 1-fz : fx, wc = upper ? 1-fx : fz, wa = 1-wb-wc;
        substrate.push(wa*cover.getX(a)+wb*cover.getX(b)+wc*cover.getX(c),
          wa*cover.getZ(a)+wb*cover.getZ(b)+wc*cover.getZ(c), wa*splat.getZ(a)+wb*splat.getZ(b)+wc*splat.getZ(c));
        if (i===columns || j===rows) continue;
        const v = j*(columns+1)+i, below = v+columns+1;
        indices.push(v,below,v+1, v+1,below,below+1);
      }
    }
    for (let z=z0; z<z1; z++) {
      for (let x=x0; x<x1; x++) {
        const grass = this.tuftsByTile.get(z*width+x);
        if (!grass) continue;
        for (const tuft of grass) {
          const dx = Math.abs(matrices[16*tuft+12]!-cx) - halfX;
          const dz = Math.abs(matrices[16*tuft+14]!-cz) - halfZ;
          const distance = Math.hypot(Math.max(0,dx), Math.max(0,dz));
          if (distance >= .6) continue;
          const stand = THREE.MathUtils.smoothstep(distance, .02, .6);
          let weights = this.pressures.get(tuft);
          if (!weights) {
            weights = new Map();
            this.pressures.set(tuft, weights);
          }
          weights.set(id, stand);
          this.bladeHeight.setX(tuft, Math.min(this.bladeHeight.getX(tuft), stand));
          tufts.push(tuft);
        }
      }
    }
    const patch = new THREE.BufferGeometry();
    patch.setAttribute('position', new THREE.Float32BufferAttribute(coords,3));
    patch.setAttribute('uv', new THREE.Float32BufferAttribute(uvs,2));
    patch.setAttribute('footprint', new THREE.Float32BufferAttribute(footprint,3));
    patch.setAttribute('substrate', new THREE.Float32BufferAttribute(substrate,3));
    patch.setIndex(indices);
    const mesh = new THREE.Mesh(patch,this.decal);
    mesh.renderOrder = 1;
    groundMarks.add(mesh);
    this.foundations.set(id, { mesh, tufts });
    if (!lightWear) this.dust.addYard(id, base);
    if (tufts.length) this.bladeHeight.needsUpdate = true;
  }

  removeBuilding(id: EntityId): void {
    const patch = this.foundations.get(id);
    if (!patch) return;
    this.dust.removeYard(id);
    patch.mesh.removeFromParent();
    patch.mesh.geometry.dispose();
    // Where yards overlap, each surviving building still presses the same blades.
    for (const tuft of patch.tufts) {
      const weights = this.pressures.get(tuft)!;
      weights.delete(id);
      if (!weights.size) this.pressures.delete(tuft);
      this.bladeHeight.setX(tuft, Math.min(1, ...weights.values()));
    }
    if (patch.tufts.length) this.bladeHeight.needsUpdate = true;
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
    this.dust.update();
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

const defense = { radius: 7, ink: '#94bce0' };
const industry = { radius: 4.5, ink: '#ebca81' };
const influenceFields: Readonly<Partial<Record<string, typeof defense>>> = {
  mill: { radius: 4.5, ink: '#82d7a0' }, blacksmith: industry, university: industry,
  market: { radius: 5, ink: '#e7ac60' }, castle: defense, watch_tower: defense, town_center: defense,
};

function auraInk(aura: BuildingAuraDef): string {
  if (aura.networkScalePerCopyPct) return '#80c7e9';
  if (aura.farmGoldPerDeposit || aura.goldPerNearbyHouse || aura.goldPerNearbyDistinctBuilding ||
      aura.passiveGoldPer40Ticks || aura.isDomesticTradeHub) return '#edc46b';
  if (aura.farmBonusPct || aura.miningGatherPct || aura.buildSpeedPct || aura.spawnEntityDefId) return '#82d7a0';
  if (aura.unitAttackPct || aura.militaryTrainPct || aura.infantryHealPerInterval) return '#e58e82';
  return '#82d7a0';
}
type FieldKey = EntityId | 'preview';

/** Ground decals exist only for the current selection, placement ghost and visible sacred sites. */
export class FieldRings {
  private readonly active = new Map<FieldKey, { mesh: THREE.Mesh; radius: number; ink: string }>();
  private readonly paints = new Map<string, THREE.ShaderMaterial>();

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig, private readonly registry: ContentRegistry) {}

  influence(key: FieldKey, defId: string, x: number, z: number): void {
    const aura = this.registry.entities.get(defId)?.buildingAura;
    if (aura) return this.show(key, x, z, aura.radiusTiles, auraInk(aura), false);
    const field = influenceFields[defId];
    if (field) this.show(key, x, z, field.radius, field.ink, false);
    else this.remove(key);
  }

  sacred(id: EntityId, x: number, z: number, ink = '#e3b675'): void {
    this.show(id, x, z, 2.2, ink, true);
  }

  private show(key: FieldKey, x: number, z: number, radius: number, ink: string, sacred: boolean): void {
    const prev = this.active.get(key);
    if (prev && prev.radius === radius && prev.mesh.position.x === x && prev.mesh.position.z === z) {
      if (prev.ink !== ink) {
        prev.mesh.material = this.paint(radius, ink, sacred);
        prev.ink = ink;
      }
      return;
    }
    this.remove(key);
    const mesh = new THREE.Mesh(this.patch(x, z, radius), this.paint(radius, ink, sacred));
    mesh.position.set(x, 0, z);
    mesh.renderOrder = 3;
    this.active.set(key, { mesh, radius, ink });
    this.scene.add(mesh);
  }

  // Match the ground mesh's split at each tile. Only triangles bordering the annulus are drawn.
  private patch(cx: number, cz: number, radius: number): THREE.BufferGeometry {
    const { width, height } = this.terrain.fogTexture.image;
    const x0 = Math.max(0, Math.floor(cx-radius-.25)), x1 = Math.min(width, Math.ceil(cx+radius+.25));
    const z0 = Math.max(0, Math.floor(cz-radius-.25)), z1 = Math.min(height, Math.ceil(cz+radius+.25));
    const vertices: number[] = [], indices: number[] = [];
    const stride = x1 - x0 + 1;
    for (let z = z0; z <= z1; z++) {
      for (let x = x0; x <= x1; x++) {
        vertices.push(x-cx, this.terrain.getHeightAtWorld(x,z)+.040, z-cz);
        if (x === x1 || z === z1 || Math.abs(Math.hypot(x+.5-cx,z+.5-cz)-radius) > .96) continue;
        const i = (z-z0)*stride + x-x0;
        indices.push(i,i+stride,i+1, i+1,i+stride,i+stride+1);
      }
    }
    const patch = new THREE.BufferGeometry();
    patch.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
    patch.setIndex(indices);
    return patch;
  }

  private paint(radius: number, ink: string, sacred: boolean): THREE.ShaderMaterial {
    const key = radius + ink;
    let paint = this.paints.get(key);
    if (paint) return paint;
    paint = new THREE.ShaderMaterial({
      uniforms: { vision: { value: this.terrain.fogTexture }, ink: { value: new THREE.Color(ink) },
        radius: { value: radius }, sacred: { value: sacred } },
      transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3,
      vertexShader: `varying vec2 local, ground;
        void main() {
          local = position.xz;
          vec4 p = modelMatrix * vec4(position,1.0);
          ground = p.xz;
          gl_Position = projectionMatrix * viewMatrix * p;
        }`,
      fragmentShader: `uniform sampler2D vision; uniform vec3 ink; uniform float radius; uniform bool sacred;
        varying vec2 local, ground;
        void main() {
          if (texelFetch(vision, ivec2(floor(ground)), 0).b < .5) discard;
          float d = length(local) - radius, aa = max(.008, fwidth(d));
          float edge = abs(d);
          float core = 1. - smoothstep(.014, .019 + aa, edge);
          float halo = 1. - smoothstep(.018, .10 + aa, edge);
          float turn = atan(local.y,local.x) / 6.2831853;
          float segment = cos(turn * 6.2831853 * floor(radius * 7.));
          float dash = smoothstep(-.43 - fwidth(segment), -.38 + fwidth(segment), segment);
          float alpha = (.74 * core + .17 * halo) * (sacred ? 1. : dash);
          if (sacred) {
            float arc = smoothstep(.62,.90,cos(turn*50.26548));
            alpha += .57 * arc * (1. - smoothstep(.014,.022+aa,abs(d+.13)));
          }
          if (alpha < .01) discard;
          gl_FragColor = vec4(mix(ink, vec3(1.,.93,.74), .13*core), alpha);
          #include <colorspace_fragment>
        }`,
    });
    this.paints.set(key, paint);
    return paint;
  }

  remove(key: FieldKey): void {
    const ring = this.active.get(key);
    if (!ring) return;
    ring.mesh.removeFromParent();
    ring.mesh.geometry.dispose();
    this.active.delete(key);
  }

  dispose(): void {
    for (const key of this.active.keys()) this.remove(key);
    this.paints.forEach(paint => paint.dispose());
    this.paints.clear();
  }
}
