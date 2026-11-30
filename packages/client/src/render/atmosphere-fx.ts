import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FogState, type BuildingAuraDef, type EntityId, type MapDocument } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { BuildingBase } from './building-lifecycle-fx.js';
import { isTreeResource } from './cultural-scenery.js';
import { createSoilGrain, createTownWearAtlas, groundWearGLSL } from './ground-wear.js';
import { createMeadowGrass, createTuftGeometry } from './meadow-grass.js';
import { MeadowDrawList } from './meadow-draw-list.js';
import { setAmbientParticles, SunlightMotes, visibleGroundGLSL as field } from './sunlight-atmosphere.js';
import type { TerrainRig } from './terrain-builder.js';
import { updateWallBastionView } from './wall-bastions.js';

interface FoundationApron {
  geometry: THREE.BufferGeometry;
  vertexOffset: number;
  vertexCount: number;
  scorch: number;
  tufts: number[];
  base: BuildingBase;
}

/** A single resident flight above the treeline. The ellipse stays fixed when the camera pans. */
class HighFlock extends THREE.InstancedMesh<THREE.BufferGeometry, THREE.MeshBasicMaterial> {
  private readonly roost = new THREE.Vector3();
  private readonly bird = new THREE.Object3D();
  private readonly seedAngle: number;
  private readonly hasRoost: boolean;

  constructor(private readonly map: MapDocument, private readonly terrain: TerrainRig) {
    const shape = new THREE.BufferGeometry();
    shape.setAttribute('position', new THREE.Float32BufferAttribute([
      0,.024,.24, -.055,0,.06, .055,0,.06, 0,-.012,-.22,
      -.28,.09,.085, -.52,.075,-.07, -.24,.045,-.07,
      .28,.09,.085, .52,.075,-.07, .24,.045,-.07,
    ], 3));
    shape.setIndex([0,1,2, 1,3,2, 1,4,6, 4,5,6, 2,9,7, 7,9,8]);
    super(shape, new THREE.MeshBasicMaterial({ color: 0x62615c, side: THREE.DoubleSide }), 3);
    this.name = 'High gliding birds';
    this.frustumCulled = false;
    this.raycast = () => {};
    this.count = 0;
    this.visible = false;
    this.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.seedAngle = (map.seed % 1024) * (2 * Math.PI / 1024);
    const town = map.placements.find(p => p.defId === 'town_center') ?? map.playerStarts[0];
    const x = (town?.tileX ?? map.width / 2) + .5, z = (town?.tileY ?? map.height / 2) + .5;
    let nearest = Infinity;
    this.roost.set(x, 0, z);
    for (const p of map.placements) {
      if (!isTreeResource(p.defId)) continue;
      const dx = p.tileX + .5 - x, dz = p.tileY + .5 - z, distance = dx*dx + dz*dz;
      if (distance >= nearest) continue;
      nearest = distance;
      this.roost.set(town ? x + dx*.32 : p.tileX+.5, 0, town ? z + dz*.32 : p.tileY+.5);
    }
    this.hasRoost = !!town || Number.isFinite(nearest);
    if (!this.hasRoost) return;
    for (let dz = -3; dz <= 3; dz += 2) for (let dx = -5; dx <= 5; dx += 2) {
      this.roost.y = Math.max(this.roost.y, terrain.getHeightAtWorld(this.roost.x+dx, this.roost.z+dz) + 5.1);
    }
  }

  private seen(fog: Uint8Array, x: number, z: number): boolean {
    // Cover both wingtips as well as the centre so a silhouette never straddles black terrain.
    for (let row = Math.floor(z-.48); row <= Math.floor(z+.48); row++) {
      for (let col = Math.floor(x-.48); col <= Math.floor(x+.48); col++) {
        if (row < 0 || col < 0 || row >= this.map.height || col >= this.map.width ||
            fog[row*this.map.width + col] !== FogState.VISIBLE) return false;
      }
    }
    return true;
  }

  update(time: number, frustum: THREE.Frustum, fog: Uint8Array | null): void {
    this.count = 0;
    this.visible = false;
    if (!this.hasRoost || !fog) return;
    const bird = this.bird, ray = frustum.planes[5]!.normal;
    for (let i = 0; i < 3; i++) {
      const a = this.seedAngle + time*.15 + i*.94, rx = 3.45+i*.27;
      const x = this.roost.x + rx*Math.sin(a), z = this.roost.z + 2.45*Math.cos(a);
      const y = this.roost.y + i*.17 + .13*Math.sin(a*2);
      bird.position.set(x, y, z);
      if (!frustum.containsPoint(bird.position) || !this.seen(fog, x, z)) continue;
      if (!this.terrain.fullyVisible.value && Math.abs(ray.y) > .01) {
        const dx = -ray.x/ray.y, dz = -ray.z/ray.y;
        let drop = y-this.terrain.getHeightAtWorld(x,z);
        drop = y-this.terrain.getHeightAtWorld(x+dx*drop,z+dz*drop);
        if (!this.seen(fog,x+dx*drop,z+dz*drop)) continue;
      }
      bird.rotation.set(0, Math.atan2(rx*Math.cos(a), -2.45*Math.sin(a)), .15+.10*Math.sin(a), 'YXZ');
      bird.scale.setScalar(.72+i*.036);
      bird.updateMatrix();
      this.setMatrixAt(this.count++, bird.matrix);
    }
    this.visible = this.count > 0;
    if (this.visible) this.instanceMatrix.needsUpdate = true;
  }
}

// Flat, terrain-hugging compacted-earth apron around every building (zero raised bulges / zero Z-fighting).
export class AtmosphereFx {
  private readonly time = { value: 0 };
  private readonly focus = { value: new THREE.Vector3() };
  private readonly land: THREE.DataTexture;
  private readonly grass: ReturnType<typeof createMeadowGrass>;
  private readonly dust: SunlightMotes;
  private readonly flock: HighFlock;
  private readonly aprons: THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private readonly townAtlas = createTownWearAtlas();
  private readonly soilGrain = createSoilGrain();
  private readonly townDetail = { value: 1 };
  private readonly foundations = new Map<EntityId, FoundationApron>();
  private apronsDirty = false;
  private readonly tuftsByTile = new Map<number, number[]>();
  private readonly pressures = new Map<number, Map<EntityId, number>>();
  private readonly bladeHeight: THREE.InstancedBufferAttribute;
  private readonly woodland: THREE.InstancedBufferAttribute;
  private readonly meadow: MeadowDrawList;
  private motesEnabled = true;

  constructor(private readonly scene: THREE.Scene, private readonly map: MapDocument, private readonly terrain: TerrainRig) {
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
    this.grass = createMeadowGrass(map, terrain, this.time);
    this.bladeHeight = new THREE.InstancedBufferAttribute(new Float32Array(this.grass.count).fill(1), 1);
    this.woodland = new THREE.InstancedBufferAttribute(new Float32Array(this.grass.count), 1);
    // A building changes only nearby tufts. The wind shader keeps its single draw call.
    const matrices = this.grass.instanceMatrix.array;
    for (let i = 0; i < this.grass.count; i++) {
      const tile = Math.floor(matrices[16*i+12]!) + width*Math.floor(matrices[16*i+14]!);
      const tufts = this.tuftsByTile.get(tile);
      if (tufts) tufts.push(i);
      else this.tuftsByTile.set(tile, [i]);
    }
    this.dust = new SunlightMotes(map, uniforms);
    this.flock = new HighFlock(map, terrain);
    this.meadow = new MeadowDrawList(this.grass, width, this.bladeHeight, this.woodland, createTuftGeometry(true));
    scene.add(this.grass, this.dust, this.flock);
    const decal = new THREE.ShaderMaterial({
      name: 'Compacted earth', uniforms: { ...uniforms, uTownAtlas: { value: this.townAtlas }, uTownDetail: this.townDetail,
        uSoilGrain: { value: this.soilGrain } },
      transparent: true, depthWrite: false,
      // Blend this soil filter into the lit terrain. Its paint, cast shadows and
      // cloudlight remain visible through the yard and along a wall's toes.
      blending: THREE.CustomBlending, blendSrc: THREE.DstColorFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1,
      vertexShader: `attribute vec3 substrate; attribute vec4 footprint; attribute float groundScorch;
        varying vec2 vMark, vGround; varying vec4 vBiome, vFoot;
        void main() { vec4 p = modelMatrix * vec4(position,1.); vMark = uv; vGround = p.xz;
          vBiome = vec4(substrate,groundScorch); vFoot = footprint;
          p.y += .015;
          gl_Position = projectionMatrix * viewMatrix * p; }`,
      fragmentShader: `${field}
        ${groundWearGLSL}
        varying vec2 vMark, vGround; varying vec4 vBiome, vFoot;
        uniform sampler2D uSoilGrain;
        void main() {
          float light = sight(vGround);
          if (light < .01) discard;
          float corner = min(.32, .35*min(vFoot.x,vFoot.y));
          vec2 q = abs(vMark) - vFoot.xy + corner;
          float d = length(max(q,0.)) + min(max(q.x,q.y),0.) - corner;
          vec2 grain = texture2D(uSoilGrain, vGround*.09).rg;
          float broad = grain.r, fine = grain.g;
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
          vec4 apron = vec4(shade*ao + earth*worn*(1.-ao), alpha);
          if (vFoot.w > .5 && uTownDetail > .0) {
            vec4 stamp = townWear(vMark, vFoot.xy, vFoot.w);
            float scale = uTownDetail*(1.-.46*vBiome.x);
            apron = apron*(1.-stamp.a*scale) + vec4(stamp.rgb*2.,stamp.a)*scale;
          }
          if (vBiome.w > .01) {
            // Wind-drifted soot collects against the wall. Burnt ochre gives way to charcoal at the core.
            float plume = smoothstep(.28,.68,soil);
            float radius = (.28+.97*plume)*vBiome.w;
            float charred = (1.-smoothstep(-.12,radius,d))*(.32+.64*plume)*vBiome.w;
            vec3 ash = mix(vec3(.64,.48,.38), vec3(.20,.20,.19), smoothstep(.18,.74,charred));
            apron = mix(apron,vec4(ash,1.),charred);
          }
          if (apron.a*light < .009) discard;
          gl_FragColor = apron*light;
        }`,
    });
    this.aprons = new THREE.Mesh(new THREE.BufferGeometry(), decal);
    this.aprons.name = 'Compacted earth';
    this.aprons.renderOrder = 1;
    this.aprons.frustumCulled = false;
    this.aprons.matrixAutoUpdate = false;
    this.aprons.visible = false;
    scene.add(this.aprons);
  }

  /** Low woodland groundcover persists in the clearing after a tree is felled. */
  shadeWoodland(x: number, z: number, radius: number): void {
    const matrices = this.meadow.sourceMatrices;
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

  addBuilding(id: EntityId, _groundMarks: THREE.Group, base: BuildingBase, lightWear: boolean): void {
    this.removeBuilding(id);
    const { width, height } = this.map;
    const { x: cx, z: cz, halfX, halfZ } = base;
    const rx = halfX + 1.35, rz = halfZ + 1.35;
    const x0 = Math.max(0,Math.floor(cx-rx)), x1 = Math.min(width,Math.ceil(cx+rx));
    const z0 = Math.max(0,Math.floor(cz-rz)), z1 = Math.min(height,Math.ceil(cz+rz));
    const coords: number[] = [], uvs: number[] = [], indices: number[] = [], tufts: number[] = [];
    const footprint: number[] = [], substrate: number[] = [];
    const ground = this.terrain.terrainMesh.geometry;
    const cover = ground.getAttribute('aCover'), splat = ground.getAttribute('aSplat');
    const matrices = this.meadow.sourceMatrices;
    const columns = x1-x0, rows = z1-z0;
    for (let j=0; j<=rows; j++) {
      for (let i=0; i<=columns; i++) {
        const x = x0+i, z = z0+j;
        coords.push(x, this.terrain.getHeightAtWorld(x,z), z);
        uvs.push(x-cx,z-cz);
        footprint.push(halfX, halfZ, lightWear ? .56 : 1, base.yardStyle ?? 0);
        const corner = z*(width+1)+x;
        substrate.push(cover.getX(corner), cover.getZ(corner), splat.getZ(corner));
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
    patch.setAttribute('footprint', new THREE.Float32BufferAttribute(footprint,4));
    patch.setAttribute('substrate', new THREE.Float32BufferAttribute(substrate,3));
    patch.setIndex(indices);
    const apron: FoundationApron = { geometry: patch, vertexOffset: -1, vertexCount: coords.length / 3,
      scorch: Math.fround(base.groundScorch ?? 0), tufts, base };
    base.onGroundScorch = intensity => {
      const scorch = Math.fround(intensity);
      if (apron.scorch === scorch) return;
      apron.scorch = scorch;
      if (apron.vertexOffset < 0) return;
      const burn = this.aprons.geometry.getAttribute('groundScorch') as THREE.BufferAttribute;
      burn.array.fill(scorch, apron.vertexOffset, apron.vertexOffset + apron.vertexCount);
      burn.addUpdateRange(apron.vertexOffset, apron.vertexCount);
      burn.needsUpdate = true;
    };
    this.foundations.set(id, apron);
    this.apronsDirty = true;
    if (!lightWear) this.dust.addYard(id, base);
    if (tufts.length) this.bladeHeight.needsUpdate = true;
  }

  removeBuilding(id: EntityId): void {
    const patch = this.foundations.get(id);
    if (!patch) return;
    this.dust.removeYard(id);
    delete patch.base.onGroundScorch;
    patch.vertexOffset = -1;
    patch.geometry.dispose();
    // Where yards overlap, each surviving building still presses the same blades.
    for (const tuft of patch.tufts) {
      const weights = this.pressures.get(tuft)!;
      weights.delete(id);
      if (!weights.size) this.pressures.delete(tuft);
      this.bladeHeight.setX(tuft, Math.min(1, ...weights.values()));
    }
    if (patch.tufts.length) this.bladeHeight.needsUpdate = true;
    this.foundations.delete(id);
    this.apronsDirty = true;
  }

  private rebuildAprons(): void {
    const pieces: THREE.BufferGeometry[] = [];
    let vertexCount = 0;
    for (const apron of this.foundations.values()) {
      apron.vertexOffset = vertexCount;
      vertexCount += apron.vertexCount;
      pieces.push(apron.geometry);
    }
    const geometry = pieces.length ? mergeGeometries(pieces)! : new THREE.BufferGeometry();
    const scorch = new Float32Array(vertexCount);
    for (const apron of this.foundations.values()) {
      scorch.fill(apron.scorch, apron.vertexOffset, apron.vertexOffset + apron.vertexCount);
    }
    geometry.setAttribute('groundScorch', new THREE.BufferAttribute(scorch, 1).setUsage(THREE.DynamicDrawUsage));
    this.aprons.geometry.dispose();
    this.aprons.geometry = geometry;
    this.aprons.visible = vertexCount > 0;
    this.apronsDirty = false;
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

  applyQuality(grassScale: number, motesEnabled: boolean): void {
    this.meadow.setDensity(grassScale);
    this.townDetail.value = Math.min(1, Math.max(0, grassScale * 1.5));
    this.motesEnabled = motesEnabled;
    setAmbientParticles(this.scene, motesEnabled);
    if (!motesEnabled) { this.dust.visible = false; this.flock.visible = false; }
  }

  frame(elapsed: number, cameraTarget: THREE.Vector3, frustum: THREE.Frustum,
    viewChanged: boolean, fog: Uint8Array | null, fogRevision: number): void {
    if (this.apronsDirty) this.rebuildAprons();
    updateWallBastionView(this.scene, frustum, viewChanged);
    this.meadow.update(frustum, viewChanged, fog, fogRevision);
    this.time.value = elapsed;
    this.focus.value.copy(cameraTarget);
    if (this.motesEnabled) {
      this.dust.update(fog, fogRevision);
      this.flock.update(elapsed, frustum, fog);
    }
  }

  dispose(): void {
    for (const id of this.foundations.keys()) this.removeBuilding(id);
    this.meadow.dispose();
    for (const obj of [this.grass, this.dust, this.flock]) {
      obj.removeFromParent();
      obj.geometry.dispose();
      obj.material.dispose();
    }
    this.grass.dispose();
    this.flock.dispose();
    this.land.dispose();
    this.townAtlas.dispose();
    this.soilGrain.dispose();
    this.aprons.removeFromParent();
    this.aprons.geometry.dispose();
    this.aprons.material.dispose();
  }
}

const defense = { radius: 7, ink: '#8caaad' };
const industry = { radius: 4.5, ink: '#cbbd95' };
const harvestInk = '#93aa8a', tradeInk = '#bd996c';
const influenceFields: Readonly<Partial<Record<string, typeof defense>>> = {
  mill: { radius: 4.5, ink: harvestInk }, blacksmith: industry, university: industry,
  market: { radius: 5, ink: tradeInk }, castle: defense, watch_tower: defense, town_center: defense,
};

function auraInk(aura: BuildingAuraDef): string {
  if (aura.networkScalePerCopyPct) return defense.ink;
  if (aura.farmGoldPerDeposit || aura.goldPerNearbyHouse || aura.goldPerNearbyDistinctBuilding ||
      aura.passiveGoldPer40Ticks || aura.isDomesticTradeHub) return tradeInk;
  if (aura.farmBonusPct || aura.miningGatherPct || aura.buildSpeedPct || aura.spawnEntityDefId) return harvestInk;
  if (aura.unitAttackPct || aura.militaryTrainPct || aura.infantryHealPerInterval) return '#b58c7d';
  return harvestInk;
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

  sacred(id: EntityId, x: number, z: number, ink = '#c7ad81'): void {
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
          float core = 1. - smoothstep(.007, .014 + aa, edge);
          float halo = 1. - smoothstep(.014, .065 + aa, edge);
          float turn = atan(local.y,local.x) / 6.2831853;
          float segment = cos(turn * 6.2831853 * floor(radius * 7.));
          float dash = smoothstep(-.43 - fwidth(segment), -.38 + fwidth(segment), segment);
          float alpha = (.30 * core + .06 * halo) * (sacred ? 1. : dash);
          if (sacred) {
            float arc = smoothstep(.62,.90,cos(turn*50.26548));
            alpha += .38 * arc * (1. - smoothstep(.010,.018+aa,abs(d+.13)));
          }
          if (alpha < .01) discard;
          gl_FragColor = vec4(mix(ink, vec3(.66,.53,.34), .055*core), alpha);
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
