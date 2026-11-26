import * as THREE from 'three';
import { FogState, MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import type { VfxSystem } from './vfx-system.js';

const styles = new Map([['shield_wall', 1], ['forced_march', 2], ['volley_salvo', 3]]);
const RIPPLE = 4, EDICT = 5;
interface Actor {
  entity: EntityRenderState;
  root: THREE.Group;
  fog: { state: number };
  currentYaw: number;
  isTranslating: boolean;
}
interface Pulse { x: number; z: number; style: number; age: number; life: number }

// Project the patch onto precisely the same corners and diagonal as the terrain mesh.
const vertexShader = `
  uniform highp sampler2D heights;
  varying vec2 mark, worldXZ;
  varying float style, strength;
  void main() {
    vec2 centre = instanceMatrix[3].xz;
    ivec2 corner = clamp(ivec2(floor(centre) + position.xz), ivec2(0), textureSize(heights, 0)-1);
    worldXZ = vec2(corner);
    mark = (worldXZ - centre) / instanceMatrix[0].x;
    style = instanceMatrix[1].y;
    strength = instanceMatrix[2].z;
    float y = texelFetch(heights, corner, 0).r + .055;
    gl_Position = projectionMatrix * viewMatrix * vec4(worldXZ.x, y, worldXZ.y, 1.);
  }`;
const fragmentShader = `
  uniform sampler2D vision;
  uniform float clock;
  varying vec2 mark, worldXZ;
  varying float style, strength;
  float stroke(float d, float width, float aa) { return 1. - smoothstep(width, width+aa, abs(d)); }
  void main() {
    if (texelFetch(vision, ivec2(floor(worldXZ)), 0).b < .5) discard;
    float r = length(mark), aa = max(.005, fwidth(r)), a = atan(mark.y, mark.x);
    float rim = stroke(r - .93, .015, aa);
    float halo = stroke(r - .92, .025, .12 + aa);
    float alpha = .72 * rim + .16 * halo;
    vec3 gold = vec3(1., .69, .24), ink = gold;
    if (style < 1.5) {
      float studs = smoothstep(.84, .97, cos(8.*a));
      float inner = stroke(r - .76, .018, aa);
      ink = mix(vec3(.23,.52,.90), gold, max(studs * rim, inner));
      alpha += .32*inner + .16*halo*(.5+.5*sin(clock*3.5));
    } else if (style < 2.5) {
      float wind = fract(a*3./6.283185 - clock*.62 + r*.9);
      alpha *= .34 + .66*wind;
      alpha += .62*stroke(r-.70-.13*wind, .021, aa)*wind;
    } else if (style < 3.5) {
      float chevron = .70 + .14*abs(sin(a*5.));
      float fire = stroke(r-chevron, .035, aa) * (.68+.22*sin(5.*clock));
      ink = mix(vec3(1.,.22,.035), gold, rim);
      alpha += fire;
    } else if (style > 4.5) {
      float seal = stroke(r-.86, .007, aa);
      float rays = smoothstep(.80,.98,cos(24.*a)) * stroke(r-.89,.030,aa);
      ink = mix(gold, vec3(1.,.91,.65), rim+rays);
      alpha += .56*seal + .62*rays;
    }
    alpha *= strength;
    if (alpha < .015) discard;
    gl_FragColor = vec4(ink, min(alpha,1.));
    #include <colorspace_fragment>
  }`;

export class AbilityFx {
  private readonly heights: THREE.DataTexture;
  private readonly ink: THREE.ShaderMaterial;
  private readonly matrix = new THREE.Matrix4();
  private units: THREE.InstancedMesh;
  private royal: THREE.InstancedMesh;
  private readonly active: Actor[] = [];
  private readonly pulses: Pulse[] = [];

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig,
    private readonly vfx: Pick<VfxSystem, 'spawnGoldDust'>, private readonly markEdict: (x: number, z: number) => void) {
    const { width, height } = terrain.fogTexture.image;
    const vertices = terrain.terrainMesh.geometry.getAttribute('position');
    const values = new Float32Array(vertices.count);
    for (let i = 0; i < values.length; i++) values[i] = vertices.getY(i);
    this.heights = new THREE.DataTexture(values, width + 1, height + 1, THREE.RedFormat, THREE.FloatType);
    this.heights.needsUpdate = true;
    this.ink = new THREE.ShaderMaterial({ vertexShader, fragmentShader, transparent: true, depthWrite: false,
      uniforms: { heights: { value: this.heights }, vision: { value: terrain.fogTexture }, clock: { value: 0 } } });
    this.units = this.batch(new THREE.PlaneGeometry(6, 6, 6, 6).rotateX(-Math.PI / 2), 32);
    this.royal = this.batch(new THREE.PlaneGeometry(14, 14, 14, 14).rotateX(-Math.PI / 2), 2);
  }

  private batch(geometry: THREE.BufferGeometry, capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(geometry, this.ink, capacity);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.renderOrder = 2;
    this.scene.add(mesh);
    return mesh;
  }

  private reserve(mesh: THREE.InstancedMesh, count: number): THREE.InstancedMesh {
    if (mesh.instanceMatrix.count >= count) return mesh;
    mesh.removeFromParent();
    mesh.dispose();
    return this.batch(mesh.geometry, THREE.MathUtils.ceilPowerOfTwo(count));
  }

  sync(snapshot: RenderSnapshot, nodes: ReadonlyMap<EntityId, Actor>): void {
    const visible = (x: number, z: number) => snapshot.fogGrid[Math.floor(z)*snapshot.mapWidth + Math.floor(x)] === FogState.VISIBLE;
    this.active.length = 0;
    for (const actor of nodes.values()) {
      const ability = actor.entity.activeAbility;
      if (actor.entity.kind === 'unit' && actor.fog.state === FogState.VISIBLE &&
          ability && ability.remainingTicks > 0 && styles.has(ability.id)) this.active.push(actor);
    }
    for (let i = this.pulses.length - 1; i >= 0; i--) {
      const p = this.pulses[i]!;
      if (!visible(p.x, p.z)) this.pulses.splice(i, 1);
    }
    for (const event of snapshot.events) {
      if (event.type === 'ability_activated') {
        const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
        if (visible(x, z)) this.pulses.push({ x, z, style: RIPPLE, age: 0, life: .5 });
      } else if (event.type === 'edict_enacted') {
        const hall = snapshot.entities.find(e => e.ownerId === event.playerId && e.defId === 'town_center' &&
          (e.constructionProgress ?? 1) === 1 &&
          visible(e.x / MILLI_TILE, e.y / MILLI_TILE) &&
          (event.x === undefined || event.y === undefined || (e.x === event.x && e.y === event.y)));
        if (!hall) continue;
        const x = hall.x / MILLI_TILE, z = hall.y / MILLI_TILE;
        this.pulses.push({ x, z, style: EDICT, age: 0, life: 2.1 });
        this.markEdict(x, z);
      }
    }
    const royals = this.pulses.filter(p => p.style === EDICT).length;
    this.units = this.reserve(this.units, this.active.length + this.pulses.length - royals);
    this.royal = this.reserve(this.royal, royals);
  }

  private ring(mesh: THREE.InstancedMesh, x: number, z: number, radius: number, style: number, alpha: number): void {
    // Each instance carries its radius, style and opacity in the unused scale axes.
    this.matrix.makeScale(radius, style, alpha).setPosition(x, 0, z);
    mesh.setMatrixAt(mesh.count++, this.matrix);
  }

  update(dt: number): void {
    const clock = this.ink.uniforms.clock!;
    const before = clock.value as number, now = before + dt;
    clock.value = now;
    this.units.count = this.royal.count = 0;
    for (const actor of this.active) {
      const { x, z } = actor.root.position;
      const style = styles.get(actor.entity.activeAbility!.id)!;
      const radius = THREE.MathUtils.clamp((actor.entity.radiusMilli ?? 350) / MILLI_TILE + .36, .60, 1.4);
      this.ring(this.units, x, z, radius, style, .94);
      const phase = actor.entity.id * .618;
      if (style === 2 && actor.isTranslating && Math.floor(now*5 + phase) > Math.floor(before*5 + phase)) {
        const dx = x - .36*Math.sin(actor.currentYaw), dz = z - .36*Math.cos(actor.currentYaw);
        this.vfx.spawnGoldDust(dx, this.terrain.getHeightAtWorld(dx, dz) + .10, dz);
      }
    }
    for (let i = this.pulses.length - 1; i >= 0; i--) {
      const p = this.pulses[i]!, age = p.age;
      p.age += dt;
      const t = p.age / p.life;
      if (t >= 1) { this.pulses.splice(i, 1); continue; }
      const royal = p.style === EDICT;
      const radius = royal ? 2.0 + 4.2*t*(2-t) : .38 + 1.35*t;
      this.ring(royal ? this.royal : this.units, p.x, p.z, radius, p.style, 1-t*t);
      if (royal && Math.floor(p.age*9) > Math.floor(age*9)) {
        for (let j = 0; j < 3; j++) {
          const angle = Math.floor(p.age*9)*2.4 + j*2.0944;
          const x = p.x + Math.cos(angle)*radius*.9, z = p.z + Math.sin(angle)*radius*.9;
          this.vfx.spawnGoldDust(x, this.terrain.getHeightAtWorld(x, z) + .16, z, 1);
        }
      }
    }
    if (this.units.count) this.units.instanceMatrix.needsUpdate = true;
    if (this.royal.count) this.royal.instanceMatrix.needsUpdate = true;
  }

  dispose(): void {
    for (const mesh of [this.units, this.royal]) {
      mesh.removeFromParent();
      mesh.dispose();
      mesh.geometry.dispose();
    }
    this.heights.dispose();
    this.ink.dispose();
    this.active.length = this.pulses.length = 0;
  }
}
