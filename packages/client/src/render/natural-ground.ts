import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import type { SelectionRings } from './selection-rings.js';
import type { TerrainRig } from './terrain-builder.js';
import { isTreeResource } from './cultural-scenery.js';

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
    for (let y = 0; y < cell; y++) for (let x = 0; x < cell; x++) {
      const dx = (x+.5)/cell*2-1, dy = (y+.5)/cell*2-1;
      const a = Math.atan2(dy,dx), radius = Math.hypot(dx,dy);
      const boundary = .81 + .083*Math.sin(a*3+phases[0]!) + .045*Math.cos(a*5+phases[1]!) + .029*Math.sin(a*9+phases[2]!);
      const edge = 1-THREE.MathUtils.smoothstep(radius,boundary-.44,boundary);
      const core = Math.exp(-radius*radius/(gravel ? .16 : .055));
      const i = base+4*(y*size+x), crumb = .030*Math.sin(x*.17+y*.11+phases[2]!)*Math.sin(y*.21);
      // Keep multiplicative soil filters strictly achromatic/subtractive so rock and
      // snow beds never pick up magenta/purple channel amplification.
      const bedRed = gravel ? (kind === ORE ? .88 : .74) : .78;
      const bedGreen = gravel ? (kind === ORE ? .78 : .74) : .72;
      const bedBlue = gravel ? (kind === ORE ? .56 : .73) : .52;
      data[i] = 127 * (bedRed - .28*core + crumb);
      data[i+1] = 127 * (bedGreen - .28*core + crumb);
      data[i+2] = 127 * (bedBlue - .26*core + crumb);
      data[i+3] = 255 * edge * (.68+.22*core);
    }
    // Embed tapered fallen leaves or angular scree in the wash. The thin
    // directed highlights survive close zoom and mip into pigment at RTS scale.
    for (let k = 0; k < (gravel ? 90 : 140); k++) {
      const angle = noise()*Math.PI*2, radius = .81*Math.sqrt(noise());
      const cx = cell*(.5+.5*radius*Math.cos(angle)), cy = cell*(.5+.5*radius*Math.sin(angle));
      const phi = noise()*6.28, co = Math.cos(phi), si = Math.sin(phi);
      const len = (gravel ? 1.5 : 2.1)+noise()**2*(gravel ? 3.8 : 3.2), width = len*(gravel ? .64 : .31);
      const tone = noise(), fade = 1-THREE.MathUtils.smoothstep(radius,.68,.86);
      for (let y = Math.floor(cy-len); y <= cy+len; y++) for (let x = Math.floor(cx-len); x <= cx+len; x++) {
        const dx = x+.5-cx, dy = y+.5-cy, u = (dx*co+dy*si)/len, v = (-dx*si+dy*co)/width;
        const shape = gravel ? Math.max(Math.abs(u),Math.abs(v),.69*Math.abs(u+.8*v)) : Math.abs(u)**1.45 + Math.abs(v);
        const ink = 1-THREE.MathUtils.smoothstep(shape,.73,1.);
        if (!ink) continue;
        const i = base+4*(y*size+x), ridge = v < -.18*u ? 1 : .72;
        const red = gravel ? (kind === ORE ? .96+.16*tone : .82+.18*tone) : .84+.20*tone;
        const green = gravel ? (kind === ORE ? .84+.14*tone : .81+.18*tone) : .74+.18*tone;
        const blue = gravel ? (kind === ORE ? .54+.12*tone : .79+.17*tone) : .48+.14*tone;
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
}

/** One terrain-conforming draw for all visible mineral and organic contact beds. */
export class NaturalGround {
  private readonly marks = new Map<number, Mark>();
  private readonly order: Mark[] = [];
  private readonly matrix = new THREE.Matrix4();
  private readonly atlas = litterAtlas();
  private readonly material: THREE.ShaderMaterial;
  private mesh: THREE.InstancedMesh;
  private dirty = true;
  private propId = -1;

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig, rings: SelectionRings) {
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
          ivec2 p = clamp(ivec2(floor(centre)+position.xz),max(ivec2(floor(centre-radii)),ivec2(0)),
                          min(ivec2(ceil(centre+radii)),textureSize(heights,0)-1));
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
    this.mesh = new THREE.InstancedMesh(rings.terrainPatch(2.15),this.material,64);
    this.mount();
  }

  private mount(): void {
    this.mesh.name = 'Forest floor and mineral scree';
    this.mesh.visible = this.mesh.frustumCulled = this.mesh.matrixAutoUpdate = false;
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.renderOrder = 2;
    this.scene.add(this.mesh);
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
    mark.size = size; mark.changed = this.dirty = true;
  }

  remove(id: number): void { if (this.marks.delete(id)) this.dirty = true; }

  update(grid: Uint8Array, frustum: THREE.Frustum, viewChanged: boolean): void {
    if (!this.dirty && !viewChanged) return;
    this.dirty = false;
    let count = 0, changed = false;
    for (const mark of this.marks.values()) {
      const state = grid[mark.tile];
      if (!state || !frustum.intersectsSphere(mark.bounds)) continue;
      if (count === this.mesh.instanceMatrix.count) {
        const old = this.mesh;
        this.mesh = new THREE.InstancedMesh(old.geometry,this.material,count*2);
        (this.mesh.instanceMatrix.array as Float32Array).set(old.instanceMatrix.array);
        old.removeFromParent().dispose(); this.mount();
      }
      if (this.order[count] !== mark || mark.changed || mark.fog !== state) {
        const {x,y,z} = mark.bounds.center;
        this.matrix.set(mark.radiusX*mark.size,mark.variant,0,x, 0,mark.kind,0,y,
          0,state === FogState.VISIBLE ? 1 : .28,mark.radiusZ*mark.size,z, 0,0,0,1);
        this.mesh.setMatrixAt(count,this.matrix);
        this.order[count] = mark;
        mark.fog = state; mark.changed = false; changed = true;
      }
      count++;
    }
    this.mesh.count = this.order.length = count;
    this.mesh.visible = count > 0;
    if (changed) {
      this.mesh.instanceMatrix.clearUpdateRanges();
      this.mesh.instanceMatrix.addUpdateRange(0,count*16);
      this.mesh.instanceMatrix.needsUpdate = true;
    }
  }

  dispose(): void {
    this.mesh.removeFromParent().dispose(); this.material.dispose(); this.atlas.dispose();
  }
}
