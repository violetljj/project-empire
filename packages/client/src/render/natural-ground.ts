import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import type { SelectionRings } from './selection-rings.js';
import type { TerrainRig } from './terrain-builder.js';
import { isTreeResource } from './cultural-scenery.js';
import { sceneryPixelsPerTile } from './scenery-instances.js';

const LEAVES = 0, BRUSH = 1, GRAVEL = 2, ORE = 3;
function soilKind(id: string): number {
  if (isTreeResource(id)) return LEAVES;
  if (id === 'berry_bush' || id === 'prop_hedgerow_bush') return BRUSH;
  if (id === 'prop_rock_cluster' || id === 'prop_cliff_outcrop' || id.endsWith('stone_mine')) return GRAVEL;
  return id.endsWith('gold_mine') ? ORE : -1;
}

// RGB stores a linear multiplier (0..2), alpha the mix weight. This lets moss,
// snow, moving cloud shade and the actual cast shadow show through the soil.
function litterAtlas(): THREE.DataTexture {
  const cell = 128, size = 4 * cell, data = new Uint8Array(size * size * 4);
  for (let kind = 0; kind < 4; kind++) for (let variant = 0; variant < 4; variant++) {
    let seed = 937 + kind * 97 + variant * 47;
    const noise = () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; };
    const base = 4 * (kind * cell * size + variant * cell);
    const phases = [noise()*6.28, noise()*6.28, noise()*6.28];
    const gravel = kind >= GRAVEL;
    // Linear filters for weathered rock, iron-stained ore spoil and leaf litter.
    const bed: [number, number, number] = kind === ORE ? [.92,.80,.69] : gravel ? [.86,.83,.81] : [.78,.72,.52];
    const dipX = Math.cos(phases[1]!), dipY = Math.sin(phases[1]!);
    for (let y = 0; y < cell; y++) for (let x = 0; x < cell; x++) {
      const dx = (x+.5)/cell*2-1, dy = (y+.5)/cell*2-1;
      const a = Math.atan2(dy,dx), radius = Math.hypot(dx,dy);
      const drift = dx*dipX + dy*dipY, cross = dy*dipX - dx*dipY;
      const tongue = Math.sin(8*cross+2.7*drift+phases[2]!);
      const boundary = .77 + .13*Math.sin(a*3+phases[0]!) + .09*Math.cos(a*5+phases[1]!) + .055*tongue;
      const extent = gravel ? Math.min(.99,boundary+.075) : boundary;
      const edge = 1-THREE.MathUtils.smoothstep(radius,extent-.52,extent);
      const core = Math.exp(-radius*radius/(gravel ? .16 : .055));
      const i = base+4*(y*size+x), crumb = .019*Math.sin(x*.17+y*.11+phases[2]!)*Math.sin(y*.21);
      // Broken shale ledges feather into powdered stone and rusty earth at the toe.
      // Bake this into the mineral cells so distant mips keep the broad strata.
      let relief = crumb;
      if (!gravel) {
        // Parted leaf litter exposes the moss bed in windward streaks instead of a round brown pad.
        relief += .13 * (.55*tongue+.45*Math.sin(4*drift-cross+phases[0]!));
      }
      if (gravel) {
        const along = dx*dipX + dy*dipY, across = dy*dipX - dx*dipY;
        const fold = Math.sin(across*6 + phases[0]!) + .45*Math.sin(across*13 + along*4);
        const strata = Math.sin(along*13 + fold + phases[2]!);
        relief += .10*strata*(.65+.35*Math.sin(across*7 + phases[2]!)) - .06*(1-edge);
      }
      data[i] = 127 * (bed[0] - .28*core + relief);
      data[i+1] = 127 * (bed[1] - .28*core + relief);
      data[i+2] = 127 * (bed[2] - .26*core + relief);
      data[i+3] = 255 * edge * ((gravel ? .76 : .68)+.22*core);
    }
    // Embed tapered fallen leaves or angular scree in the wash. The thin
    // directed highlights survive close zoom and mip into pigment at RTS scale.
    for (let k = 0; k < (gravel ? 90 : 140); k++) {
      const angle = noise()*Math.PI*2, radius = (gravel ? .89 : .81)*Math.sqrt(noise());
      // Scree gathers below the ledge; keep a quiet crescent of fine soil above it.
      const drift = gravel ? .17*(1.-radius) : 0;
      const cx = cell*(.5+.5*(radius*Math.cos(angle)+drift*dipX));
      const cy = cell*(.5+.5*(radius*Math.sin(angle)+drift*dipY));
      const phi = noise()*6.28, co = Math.cos(phi), si = Math.sin(phi);
      const len = (gravel ? 1.5 : 2.1)+noise()**2*(gravel ? 3.8 : 3.2), width = len*(gravel ? .64 : .31);
      const tone = noise(), fade = 1-THREE.MathUtils.smoothstep(radius,.68,gravel ? .91 : .86);
      for (let y = Math.floor(cy-len); y <= cy+len; y++) for (let x = Math.floor(cx-len); x <= cx+len; x++) {
        const dx = x+.5-cx, dy = y+.5-cy, u = (dx*co+dy*si)/len, v = (-dx*si+dy*co)/width;
        const shape = gravel ? Math.max(Math.abs(u),Math.abs(v+.24*u),.86*Math.abs(u-.8*v)) : Math.abs(u)**1.45 + Math.abs(v);
        const ink = 1-THREE.MathUtils.smoothstep(shape,.73,1.);
        if (!ink) continue;
        const i = base+4*(y*size+x), ridge = v < -.18*u ? 1 : .82;
        const red = gravel ? (kind === ORE ? .92 : .86)+.33*tone : .84+.20*tone;
        const green = gravel ? (kind === ORE ? .77 : .83)+.29*tone : .74+.18*tone;
        const blue = gravel ? (kind === ORE ? .60 : .78)+.27*tone : .48+.14*tone;
        const m = ink*fade;
        data[i] = THREE.MathUtils.lerp(data[i]!,127*ridge*red,m);
        data[i+1] = THREE.MathUtils.lerp(data[i+1]!,127*ridge*green,m);
        data[i+2] = THREE.MathUtils.lerp(data[i+2]!,127*ridge*blue,m);
        data[i+3] = Math.max(data[i+3]!,225*m);
      }
    }
  }
  const texture = new THREE.DataTexture(data,size,size);
  texture.magFilter = THREE.LinearFilter; texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = texture.needsUpdate = true;
  return texture;
}

interface Mark {
  bounds: THREE.Sphere;
  tile: number;
  radiusX: number;
  radiusZ: number;
  variant: number;
  kind: number;
  size: number;
  changed: boolean;
  fog: number;
  patch?: number;
}

interface GroundBatch {
  mesh: THREE.InstancedMesh;
  order: Mark[];
  count: number;
  changed: boolean;
}

function compactPatch(span: number, step = 1): THREE.BufferGeometry {
  const positions: number[] = [], indices: number[] = [];
  const stride = span + 1;
  for (let z = 0; z <= span; z++) for (let x = 0; x <= span; x++) {
    const i = positions.length / 3;
    positions.push(x * step, 1, z * step);
    if (x < span && z < span) indices.push(i, i + stride, i + 1, i + 1, i + stride, i + stride + 1);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
}

/** Contact beds keep the same atlas and terrain projection, with fewer vertices at tactical zoom. */
export class NaturalGround {
  private readonly marks = new Map<number, Mark>();
  private readonly matrix = new THREE.Matrix4();
  private readonly atlas = litterAtlas();
  private readonly material: THREE.ShaderMaterial;
  private readonly batches: GroundBatch[];
  private readonly compactGeometries = [compactPatch(1, 6), compactPatch(3), compactPatch(6)];
  private compact = false;
  private dirty = true;
  private propId = -1;

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig,
              private readonly rings: SelectionRings) {
    this.material = new THREE.ShaderMaterial({
      uniforms: { heights: { value: rings.heights }, fogField: { value: terrain.fogTexture }, litter: { value: this.atlas } },
      transparent: true, depthWrite: false, toneMapped: false,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1,
      blending: THREE.CustomBlending, blendSrc: THREE.DstColorFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      vertexShader: `uniform highp sampler2D heights;
        varying vec2 mark, cell, ground; varying float sight;
        void main() {
          vec2 centre = instanceMatrix[3].xz, radii = vec2(instanceMatrix[0].x,instanceMatrix[2].z);
          ivec2 low = max(ivec2(floor(centre-radii)),ivec2(0));
          ivec2 high = min(ivec2(ceil(centre+radii)),textureSize(heights,0)-1);
          ivec2 p = position.y == 0. ? clamp(ivec2(floor(centre)+position.xz),low,high)
                                   : min(low+ivec2(position.xz),high);
          ground = vec2(p);
          mark = (ground-centre)/radii;
          cell = instanceMatrix[1].xy;
          sight = instanceMatrix[1].z;
          gl_Position = projectionMatrix*viewMatrix*vec4(ground.x,texelFetch(heights,p,0).r+.009,ground.y,1.);
        }`,
      fragmentShader: `uniform sampler2D litter, fogField;
        varying vec2 mark, cell, ground; varying float sight;
        void main() {
          if (max(abs(mark.x),abs(mark.y)) >= 1.) discard;
          vec4 paint = texture2D(litter,(cell+.5+.5*mark)*.25);
          ivec2 size = textureSize(fogField,0);
          vec4 fog = texelFetch(fogField,clamp(ivec2(floor(ground)),ivec2(0),size-1),0);
          float knownFade = smoothstep(.16, .52, texture2D(fogField, ground / vec2(size)).a);
          float a = paint.a*min(sight,.28+.72*fog.b)*fog.g*knownFade;
          if (a < .004) discard;
          gl_FragColor = vec4(paint.rgb*(255./127.)*a,a);
        }`,
    });
    this.batches = [rings.terrainPatch(2.15), ...this.compactGeometries].map(geometry =>
      ({ mesh: this.mount(geometry, 64), order: [], count: 0, changed: false }));
  }

  private mount(geometry: THREE.BufferGeometry, capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(geometry, this.material, capacity);
    mesh.name = 'Forest floor and mineral scree';
    mesh.visible = mesh.frustumCulled = mesh.matrixAutoUpdate = false;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.renderOrder = 2;
    this.scene.add(mesh);
    return mesh;
  }

  add(id: number, name: string, x: number, z: number, width: number, depth: number): boolean {
    const kind = soilKind(name);
    if (kind < 0) return false;
    const reach = (span: number) => THREE.MathUtils.clamp(span*(kind === LEAVES ? .52 : .73)+.26,.63,2.15);
    const radiusX = reach(width), radiusZ = reach(depth);
    const tile = Math.floor(x)+Math.floor(z)*this.terrain.fogTexture.image.width;
    const bounds = new THREE.Sphere(new THREE.Vector3(x,this.terrain.getHeightAtWorld(x,z),z),Math.max(radiusX,radiusZ)*1.5);
    this.marks.set(id,{ bounds,tile,radiusX,radiusZ,variant: (Math.imul(tile^id,0x6c8e9cf5)>>>20)&3,
      kind,size:1,changed:true,fog:0 });
    this.dirty = true;
    return true;
  }

  prop(name: string, pose: THREE.Matrix4, size: THREE.Vector3): void {
    if (soilKind(name) < 0) return;
    const scale = pose.getMaxScaleOnAxis();
    this.add(this.propId--,name,pose.elements[12],pose.elements[14],size.x*scale,size.z*scale);
  }

  harvest(entity: EntityRenderState): void {
    const mark = this.marks.get(entity.id);
    if (!mark) return;
    const remaining = (entity.resourceRemaining ?? 1) / Math.max(1,entity.resourceInitial ?? entity.resourceRemaining ?? 1);
    const size = entity.resourceFelled ? .67 : .78+.22*Math.ceil(4*remaining)/4;
    if (mark.size === size) return;
    mark.size = size; mark.patch = undefined; mark.changed = this.dirty = true;
  }

  remove(id: number): void { if (this.marks.delete(id)) this.dirty = true; }

  private patch(mark: Mark): number {
    const { x, z } = mark.bounds.center;
    const { data, width, height } = this.rings.heights.image;
    // Match the packed instance floats before choosing which grid vertices the shader needs.
    const rx = Math.fround(mark.radiusX * mark.size), rz = Math.fround(mark.radiusZ * mark.size);
    const minX = Math.max(0, Math.floor(Math.fround(Math.fround(x) - rx)));
    const minZ = Math.max(0, Math.floor(Math.fround(Math.fround(z) - rz)));
    const maxX = Math.min(width - 1, Math.ceil(Math.fround(Math.fround(x) + rx)));
    const maxZ = Math.min(height - 1, Math.ceil(Math.fround(Math.fround(z) + rz)));
    const spans = Math.max(maxX - minX, maxZ - minZ);
    const heights = data as Float32Array;
    const level = heights[minZ * width + minX];
    for (let z = minZ; z <= maxZ; z++) for (let x = minX; x <= maxX; x++) {
      if (level !== heights[z * width + x]) return spans <= 3 ? 2 : 3;
    }
    // The textured quad and the terrain grid interpolate identically on a flat bed.
    return 1;
  }

  update(grid: Uint8Array, frustum: THREE.Frustum, viewChanged: boolean,
         pixelsPerTile = sceneryPixelsPerTile(frustum)): void {
    const compact = pixelsPerTile < (this.compact ? 74 : 71);
    if (!this.dirty && !viewChanged && this.compact === compact) return;
    this.compact = compact;
    this.dirty = false;
    for (const batch of this.batches) { batch.count = 0; batch.changed = false; }
    for (const mark of this.marks.values()) {
      const state = grid[mark.tile];
      if (!state || !frustum.intersectsSphere(mark.bounds)) continue;
      const batch = this.batches[this.compact ? (mark.patch ??= this.patch(mark)) : 0]!;
      const slot = batch.count++;
      if (slot === batch.mesh.instanceMatrix.count) {
        const old = batch.mesh;
        batch.mesh = this.mount(old.geometry, slot * 2);
        (batch.mesh.instanceMatrix.array as Float32Array).set(old.instanceMatrix.array);
        old.removeFromParent().dispose();
        batch.changed = true;
      }
      if (batch.order[slot] !== mark || mark.changed || mark.fog !== state) {
        const {x,y,z} = mark.bounds.center;
        this.matrix.set(mark.radiusX*mark.size,mark.variant,0,x, 0,mark.kind,0,y,
          0,state === FogState.VISIBLE ? 1 : .28,mark.radiusZ*mark.size,z, 0,0,0,1);
        batch.mesh.setMatrixAt(slot,this.matrix);
        batch.order[slot] = mark;
        mark.fog = state; mark.changed = false; batch.changed = true;
      }
    }
    for (const { mesh, order, count, changed } of this.batches) {
      mesh.count = order.length = count;
      mesh.visible = count > 0;
      if (!changed) continue;
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceMatrix.addUpdateRange(0,count*16);
      mesh.instanceMatrix.needsUpdate = true;
    }
  }

  dispose(): void {
    for (const { mesh } of this.batches) mesh.removeFromParent().dispose();
    for (const geometry of this.compactGeometries) geometry.dispose();
    this.material.dispose(); this.atlas.dispose();
  }
}
