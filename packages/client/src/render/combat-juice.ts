import * as THREE from 'three';
import { FogState, MILLI_TILE, SIM_TPS, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { IsometricCameraRig } from './camera-rig.js';
import type { TerrainRig } from './terrain-builder.js';
import type { VfxSystem } from './vfx-system.js';

const SLOTS = 32, LIFE = 25;
const callouts = {
  ambush: ['伏击!', '#c8ea98'], charge: ['冲锋!', '#ff994d'], brace: ['拒马!', '#a7d8ee'],
  stakes: ['反骑!', '#ffcb65'], wall_breach: ['城墙破口!', '#ff7863'], counter: ['克制!', '#ffd97a'],
  shield_cover: ['掩护!', '#9fd4f2'],
} as const;

/** Each instance follows the same three-by-three patch of triangles as the terrain.
 * Sample its sixteen corner heights once at impact. Only the clock changes during fading. */
class CraterPool {
  private readonly style = new THREE.InstancedBufferAttribute(new Float32Array(SLOTS * 4), 4);
  private readonly rows = Array.from({ length: 4 }, () =>
    new THREE.InstancedBufferAttribute(new Float32Array(SLOTS * 4), 4));
  private readonly transform = new THREE.Matrix4();
  readonly mesh: THREE.InstancedMesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private next = 0;
  private expires = 0;

  constructor(private readonly scene: THREE.Scene, private readonly terrain: TerrainRig) {
    const geometry = new THREE.PlaneGeometry(3, 3, 3, 3).rotateX(-Math.PI / 2).translate(1.5, 0, 1.5);
    geometry.setAttribute('scar', this.style.setUsage(THREE.DynamicDrawUsage));
    for (let i = 0; i < 4; i++) geometry.setAttribute('row' + i, this.rows[i]!.setUsage(THREE.DynamicDrawUsage));
    const material = new THREE.ShaderMaterial({
      uniforms: { clock: { value: 0 }, vision: { value: terrain.fogTexture } },
      transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1,
      vertexShader: `attribute vec4 scar, row0, row1, row2, row3;
        varying vec4 mark; varying vec2 field;
        void main() {
          ivec2 cell = ivec2(position.xz + .5);
          vec4 heights = cell.y == 0 ? row0 : cell.y == 1 ? row1 : cell.y == 2 ? row2 : row3;
          vec4 world = instanceMatrix * vec4(position.x, heights[cell.x] + .012, position.z, 1.);
          field = world.xz; mark = scar;
          gl_Position = projectionMatrix * viewMatrix * world;
        }`,
      fragmentShader: `uniform float clock;
        uniform sampler2D vision; varying vec4 mark; varying vec2 field;
        void main() {
          vec2 p = (field - mark.xy) / mark.z;
          float dist = length(p), life = clamp(1. - (clock - mark.w) / 25., 0., 1.);
          if (dist > 1. || life <= 0.) discard;
          ivec2 tile = ivec2(floor(field)), size = textureSize(vision, 0);
          if (any(lessThan(tile, ivec2(0))) || any(greaterThanEqual(tile, size)) ||
              texelFetch(vision, tile, 0).b < .5) discard;
          float phase = dot(mark.xy, vec2(3.71, 7.13));
          float angle = atan(p.y, p.x + .00001);
          float r = dist * (1.13 + .074*sin(angle*5.+phase) + .052*cos(angle*9.-phase));
          float basin = 1. - smoothstep(.16,.77,r);
          float rim = 1. - smoothstep(.015,.13,abs(r-.65));
          float grit = fract(sin(dot(floor(field*54.), vec2(12.9898,78.233))) * 43758.54);
          float alpha = (1.-smoothstep(.68,1.,r))*(.45+.37*basin+.14*grit)*smoothstep(0.,1.,life);
          vec3 earth = mix(vec3(.023,.016,.013),vec3(.17,.108,.063),rim*(.65+.35*grit));
          gl_FragColor = vec4(earth,alpha);
          #include <colorspace_fragment>
        }`,
    });
    this.mesh = new THREE.InstancedMesh(geometry, material, SLOTS);
    this.mesh.name = 'Artillery craters';
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.frustumCulled = false;
    this.mesh.count = 0;
    this.mesh.visible = false;
    this.mesh.renderOrder = 1;
  }

  stamp(x: number, z: number, radius: number, now: number): void {
    const slot = this.next, left = Math.floor(x) - 1, top = Math.floor(z) - 1;
    for (let row = 0; row < 4; row++) {
      const attr = this.rows[row]!;
      for (let col = 0; col < 4; col++) attr.array[slot * 4 + col] = this.terrain.getHeightAtWorld(left + col, top + row);
      attr.needsUpdate = true;
    }
    this.mesh.setMatrixAt(slot, this.transform.makeTranslation(left, 0, top));
    this.mesh.instanceMatrix.needsUpdate = true;
    this.style.setXYZW(slot, x, z, radius, now);
    this.style.needsUpdate = true;
    this.mesh.count = Math.max(slot + 1, this.mesh.count);
    if (!this.mesh.parent) this.scene.add(this.mesh);
    this.mesh.visible = true;
    this.expires = now + LIFE;
    this.next = (slot + 1) % SLOTS;
  }

  frame(now: number): void {
    if (!this.mesh.visible) return;
    if (now >= this.expires) this.clear();
    else this.mesh.material.uniforms.clock!.value = now;
  }

  clear(): void {
    this.mesh.removeFromParent();
    this.mesh.visible = false;
    this.next = this.mesh.count = 0;
  }

  dispose(): void {
    this.mesh.removeFromParent(); this.mesh.dispose(); this.mesh.geometry.dispose(); this.mesh.material.dispose();
  }
}

export class CombatJuice {
  private readonly pool: CraterPool;
  private readonly point = new THREE.Vector3();
  private readonly motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
  private readonly lastLabel = new Map<keyof typeof callouts, number>();
  private gameTime = 0;
  private realTime = 0;
  private eventTick = -1;
  private lastTick = -1;
  private viewer?: number;
  private recentCounter?: { tick: number; x: number; y: number };
  private lastCounterHint = -Infinity;
  private shakeAge = 0;
  private amplitude = 0;
  private duration = .18;

  constructor(scene: THREE.Scene, private readonly terrain: TerrainRig,
    private readonly camera: IsometricCameraRig, private readonly vfx: VfxSystem, private readonly map: MapDocument) {
    this.pool = new CraterPool(scene, terrain);
  }

  /** The compile target is the real pool, detached and empty until the first visible impact. */
  get craterTemplate(): THREE.InstancedMesh { return this.pool.mesh; }

  private reduced(): boolean {
    return document.documentElement.dataset.reducedMotion === 'true' || this.motionPreference.matches;
  }

  private inView(x: number, y: number, z: number): boolean {
    const p = this.point.set(x, y, z).project(this.camera.camera);
    return Math.abs(p.x) <= 1 && Math.abs(p.y) <= 1 && Math.abs(p.z) <= 1;
  }

  private kick(strength: number, duration: number): void {
    if (this.reduced()) return;
    this.amplitude = Math.max(this.amplitude * Math.exp(-4 * this.shakeAge / this.duration), strength);
    this.shakeAge = 0;
    this.duration = duration;
  }

  impact(x: number, z: number, kind: 'siege' | 'cannonball'): void {
    const tx = Math.floor(x), tz = Math.floor(z), tile = tz * this.map.width + tx;
    if (tx < 0 || tx >= this.map.width || tz < 0 || tz >= this.map.height ||
        (this.terrain.fogTexture.image.data as Uint8Array)[tile * 4 + 2] !== 255) return;
    if (this.map.terrain[tile] === 'deep_water' || this.map.terrain[tile] === 'shallow_water') return;
    this.stamp(x, z, kind === 'cannonball' ? .72 : .55);
    if (this.inView(x, this.terrain.getHeightAtWorld(x,z), z)) this.kick(kind === 'cannonball' ? .12 : .08, .18);
  }

  private stamp(x: number, z: number, radius: number): void {
    this.pool.stamp(x, z, radius, this.gameTime);
  }

  sync(snapshot: RenderSnapshot): void {
    const newView = this.viewer !== snapshot.viewerPlayerId;
    if (this.lastTick === snapshot.tick && !newView) return;
    if (snapshot.tick < this.lastTick || newView) {
      this.pool.clear(); this.lastLabel.clear(); this.eventTick = -1;
      this.amplitude = 0; this.camera.setImpactOffset(0, 0);
      this.recentCounter = undefined;
      this.lastCounterHint = -Infinity;
    }
    // A new observer or a rewind can carry historical events; only the arrival tick belongs to this view.
    const earliest = newView || this.lastTick < 0 || snapshot.tick < this.lastTick ? snapshot.tick - 1 : this.lastTick;
    this.viewer = snapshot.viewerPlayerId;
    this.lastTick = snapshot.tick;
    let latest = this.eventTick;
    for (const event of snapshot.events) {
      if (event.type !== 'tactical_callout' || event.tick < earliest || event.tick <= this.eventTick) continue;
      latest = Math.max(event.tick, latest);
      const x = event.x / MILLI_TILE, z = event.y / MILLI_TILE;
      const tile = Math.floor(z) * this.map.width + Math.floor(x);
      if (snapshot.fogGrid[tile] !== FogState.VISIBLE) continue;
      if (event.kind === 'counter') this.observeCounter(snapshot, event);
      const y = this.terrain.getHeightAtWorld(x, z), shown = this.inView(x, y, z);
      if (event.kind === 'wall_breach') {
        this.stamp(x, z, .92);
        this.vfx.spawnBurst(x, y + .52, z, 0x897461, 9, 2.4, .82);
        if (shown) this.kick(.14, .21);
      } else if (shown && event.kind === 'charge') this.kick(.075, .15);
      // One label per kind in a brief volley, even when a whole line charges together at 8x.
      if (!shown || this.realTime - (this.lastLabel.get(event.kind) ?? -Infinity) < .65) continue;
      this.lastLabel.set(event.kind, this.realTime);
      const [text, ink] = callouts[event.kind];
      this.vfx.spawnFloatingLabel(x, y + (event.kind === 'wall_breach' ? 1.6 : 1.15), z, text, ink);
    }
    this.eventTick = latest;
  }

  private observeCounter(snapshot: RenderSnapshot, hit: { tick: number; x: number; y: number }): void {
    const playerId = snapshot.viewerPlayerId;
    if (playerId < 0 || this.realTime - this.lastCounterHint < 15) return;
    // The callout carries impact coordinates, not an attacker or victim ID.
    // Match the actual target tile position or its simultaneous attack alert.
    const alert = snapshot.events.find(e => e.type === 'under_attack' && e.playerId === playerId &&
      e.tick === hit.tick && e.x === hit.x && e.y === hit.y);
    const ownUnit = snapshot.entities.some(unit => unit.ownerId === playerId && unit.kind === 'unit' &&
      ((unit.x === hit.x && unit.y === hit.y) || (alert?.type === 'under_attack' && unit.id === alert.entityId)));
    if (!ownUnit) return;
    const prior = this.recentCounter;
    this.recentCounter = hit;
    if (!prior || hit.tick - prior.tick > 6 * SIM_TPS ||
        (hit.x - prior.x) ** 2 + (hit.y - prior.y) ** 2 > (8 * MILLI_TILE) ** 2) return;
    this.recentCounter = undefined;
    this.lastCounterHint = this.realTime;
    window.dispatchEvent(new CustomEvent('empire:counter-pressure', { detail: { playerId, tick: hit.tick, x: hit.x, y: hit.y } }));
  }

  frame(dt: number, gameDt: number): void {
    this.realTime += dt;
    this.gameTime += gameDt;
    this.pool.frame(this.gameTime);
    if (!this.amplitude) return;
    this.shakeAge += dt;
    const t = this.shakeAge / this.duration;
    if (t >= 1 || this.reduced()) {
      this.amplitude = 0;
      this.camera.setImpactOffset(0, 0);
      return;
    }
    const envelope = this.amplitude * (1-t) * (1-t) * (1-t);
    this.camera.setImpactOffset(envelope * .88 * Math.cos(t * 13), envelope * .46 * Math.sin(t * 17));
  }

  dispose(): void { this.camera.setImpactOffset(0, 0); this.pool.dispose(); }
}
