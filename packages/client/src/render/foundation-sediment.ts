import * as THREE from 'three';
import { swatchBases } from './entity-variety.js';
import type { FogSubject, SceneryFog } from './scenery-fog.js';
import { ScenerySurface } from './scenery-surface.js';
import type { TerrainRig } from './terrain-builder.js';

/** Store the terrain's painted corner colour and elevation in the terrain mesh's own grid. */
function makeBed(terrain: TerrainRig): THREE.DataTexture {
  const { width, height } = terrain.fogTexture.image;
  const geo = terrain.terrainMesh.geometry;
  const xyz = geo.getAttribute('position'), colors = geo.getAttribute('color');
  const splat = geo.getAttribute('aSplat'), cover = geo.getAttribute('aCover');
  const bed = new Float32Array(4 * xyz.count);
  const clay = new THREE.Color(0x99805d), local = new THREE.Color();
  for (let i = 0; i < xyz.count; i++) {
    // Exposed loam has less chlorophyll than live turf. Snow and native
    // rock retain the map palette, including its cultural colour variations.
    const wear = .43 * splat.getX(i) + .29 * splat.getY(i);
    local.fromBufferAttribute(colors, i).lerp(clay, wear * (1 - cover.getX(i)));
    local.toArray(bed, 4 * i);
    bed[4*i+3] = xyz.getY(i);
  }
  const texture = new THREE.DataTexture(bed, width + 1, height + 1, THREE.RGBAFormat, THREE.FloatType);
  texture.needsUpdate = true;
  return texture;
}

const paint = /* glsl */ `
  {
    vec2 p = clamp(vGround, vec2(0.), vec2(textureSize(uBed,0)-1)-.0001);
    ivec2 cell = ivec2(floor(p));
    vec2 f = fract(p);
    bool upper = f.x+f.y > 1.;
    vec4 a = texelFetch(uBed, cell+(upper ? ivec2(1) : ivec2(0)), 0);
    vec4 b = texelFetch(uBed, cell+ivec2(1,0), 0);
    vec4 c = texelFetch(uBed, cell+ivec2(0,1), 0);
    vec2 bc = upper ? 1.-f.yx : f;
    vec4 bed = a + bc.x*(b-a) + bc.y*(c-a);
    // Reconstruct world Y from the lit vertex position, including instance,
    // skin and gate transforms. This stays valid for a wall running downhill.
    float clearance = cameraPosition.y - dot(viewMatrix[1].xyz,vViewPosition) - bed.a;
    if (clearance < .34) {
      // A single broad field breaks up the waterline. Keep the original stone/wood
      // texture at every zoom without a second layer of shimmering fine grain.
      float pocket = fieldNoise(p*2.3);
      float splash = .12 + .21*pocket;
      float damp = 1.-smoothstep(.01,splash,clearance);
      float side = .7;
      #ifndef FLAT_SHADED
        side = 1.-smoothstep(.18,.92,dot(normalize(vNormal),viewMatrix[1].xyz));
      #endif
      float stoneLight = dot(diffuseColor.rgb, vec3(.2126,.7152,.0722));
      vec3 silt = bed.rgb*(.82+.20*pocket+.22*stoneLight);
      float moss = smoothstep(-.008,.045,bed.g-bed.r)*smoothstep(.35,.76,pocket);
      silt *= mix(vec3(1.), vec3(.78,.93,.73), moss*side);
      // Shallow horizontal plinths inherit the ground colour too. Contact shadow
      // remains strongest right under an upright wall and softens into the verge.
      diffuseColor.rgb = mix(diffuseColor.rgb,silt,damp*(.71+.17*side));
      float contact = 1.-smoothstep(-.045,.13+.04*pocket,clearance);
      diffuseColor.rgb *= 1.-contact*(.06+.17*side);
    }
  }`;

interface Coat {
  source: THREE.Material;
  material: THREE.MeshStandardMaterial;
  users: number;
}

/** Field-wide materials let adjoining wall segments keep the same instancing key. */
export class FoundationSediment {
  private bed?: THREE.DataTexture;
  private releaseProbes?: () => void;
  private readonly coats = new Map<THREE.Material, Coat>();
  private readonly subjects = new WeakMap<FogSubject, Set<Coat>>();
  private readonly swatches = new WeakMap<THREE.Material, THREE.MeshStandardMaterial>();

  groundBed(terrain: TerrainRig): THREE.DataTexture {
    return this.bed ??= makeBed(terrain);
  }

  /** Prime the library's masonry, vertex paint and normal-mapped team pigments while loading.
   * Holding these tiny real materials keeps Three's program references alive between buildings. */
  prewarm(fog: SceneryFog, terrain: TerrainRig, compile: (model: THREE.Object3D, clipped: boolean) => void): void {
    if (this.releaseProbes) return;
    const geo = new THREE.PlaneGeometry(.1,.1);
    const count = geo.getAttribute('position').count;
    geo.setAttribute('color',new THREE.Float32BufferAttribute(new Float32Array(count*4).fill(1),4));
    geo.computeTangents();
    const tex = new THREE.DataTexture(new Uint8Array([255,255,255,255]),1,1);
    tex.needsUpdate = true;
    const painted = new THREE.MeshPhysicalMaterial({ vertexColors: true, side: THREE.DoubleSide });
    const stone = painted.clone();
    stone.map = stone.roughnessMap = stone.metalnessMap = stone.normalMap = stone.aoMap = tex;
    const team = new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, normalMap: tex });
    const probes = new THREE.Group();
    probes.add(new THREE.Mesh(geo,painted),new THREE.Mesh(geo,stone),new THREE.Mesh(geo,team));
    const subject = fog.track(probes,0);
    this.apply(subject,0,terrain);
    probes.visible = true;
    for (const mesh of probes.children) mesh.frustumCulled = false;
    const construction = new ScenerySurface(subject);
    this.releaseProbes = () => {
      construction.dispose();
      this.release(subject);
      geo.dispose(); tex.dispose(); stone.dispose(); painted.dispose(); team.dispose();
    };
    compile(probes,false);
    construction.setClipPlane(new THREE.Plane(new THREE.Vector3(0,-1,0)));
    compile(probes,true);
  }

  apply(fog: FogSubject, floor: number, terrain: TerrainRig): void {
    const bed = this.groundBed(terrain);
    const used = new Set<Coat>(), bounds = new THREE.Box3();
    const coat = (source: THREE.Material) => {
      if (!(source instanceof THREE.MeshStandardMaterial)) return source;
      let entry = this.coats.get(source);
      if (!entry) {
        const material = source.clone();
        material.customProgramCacheKey = () => source.customProgramCacheKey() + '/ground-silt';
        material.onBeforeCompile = (shader, renderer) => {
          source.onBeforeCompile(shader, renderer);
          shader.uniforms.uBed = { value: bed };
          shader.fragmentShader = 'uniform sampler2D uBed;\n' + shader.fragmentShader.replace(
            '#include <color_fragment>', '#include <color_fragment>\n' + paint);
        };
        const swatch = swatchBases.get(source);
        if (swatch) {
          const family = this.swatches.get(swatch) ?? material;
          this.swatches.set(swatch, family);
          swatchBases.set(material, family);
        }
        entry = { source, material, users: 0 };
        this.coats.set(source, entry);
      }
      used.add(entry);
      return entry.material;
    };
    fog.root.updateWorldMatrix(true,true);
    for (const part of fog.parts) {
      const geo = part.mesh.geometry;
      if (!geo.boundingBox) geo.computeBoundingBox();
      if (bounds.copy(geo.boundingBox!).applyMatrix4(part.mesh.matrixWorld).min.y > floor+.36) continue;
      part.lit = Array.isArray(part.lit) ? part.lit.map(coat) : coat(part.lit);
      part.remembered = Array.isArray(part.remembered) ? part.remembered.map(coat) : coat(part.remembered);
      part.mesh.material = part.lit;
    }
    for (const entry of used) entry.users++;
    this.subjects.set(fog, used);
  }

  release(fog: FogSubject): void {
    const used = this.subjects.get(fog);
    if (!used) return;
    for (const entry of used) {
      if (--entry.users) continue;
      entry.material.dispose();
      this.coats.delete(entry.source);
    }
    this.subjects.delete(fog);
  }

  dispose(): void {
    this.releaseProbes?.();
    this.releaseProbes = undefined;
    for (const entry of this.coats.values()) entry.material.dispose();
    this.coats.clear();
    this.bed?.dispose();
  }
}
