import * as THREE from 'three';
import { GAIA_PLAYER_ID, MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot, type SimCommand, type Vec2i } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';

const MOVE = 0, ATTACK = 1, GATHER = 2, BUILD = 3;
const stride = 7;
// The snapshot supplies positions but does not distinguish two ground orders at the same point.
// Hints only color points that the authoritative viewer snapshot actually contains.
type GroundHint = { point: Vec2i; tone: number };
const sceneHints = new WeakMap<THREE.Scene, Map<EntityId, GroundHint[]>>();
export function rememberGroundOrder(scene: THREE.Scene, command: SimCommand): void {
  const hints = sceneHints.get(scene);
  if (!hints) return;
  if (command.type === 'stop') {
    for (const id of command.entityIds) hints.delete(id);
    return;
  }
  if (command.type !== 'move' && command.type !== 'attack_move') return;
  for (const id of command.entityIds) {
    if (!command.queued) hints.delete(id);
    const list = hints.get(id);
    if (command.type === 'move' && !list) continue;
    const recent = list ?? [];
    if (!list) hints.set(id, recent);
    recent.push({ point: command.target, tone: command.type === 'attack_move' ? ATTACK : MOVE });
    if (recent.length > 17) recent.shift();
  }
}

const segments = [[0, 8, 4, 8], [4, 8, 4, 4], [4, 4, 4, 0], [0, 0, 4, 0],
  [0, 4, 0, 0], [0, 8, 0, 4], [0, 4, 4, 4]] as const;
const digits = [0x3f, 0x06, 0x5b, 0x4f, 0x66, 0x6d, 0x7d, 0x07, 0x7f, 0x6f] as const;

/** Routes, numbered pins and dashed lines all share one draw call. */
export class QueuePathVisuals {
  private readonly lines: THREE.LineSegments<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private readonly legs = new Set<string>();
  private readonly markers = new Set<number>();
  private readonly targets = new Map<number, number>();
  private readonly hints = new Map<EntityId, GroundHint[]>();
  private readonly tones: number[] = [];
  private indexedTargets = false;
  private lastPrunedTick = 0;
  private snapshot?: RenderSnapshot;
  private buffer = new THREE.InterleavedBuffer(new Float32Array(0), stride);
  private count = 0;
  private tone = MOVE;

  constructor(scene: THREE.Scene, private readonly terrain: TerrainRig) {
    sceneHints.set(scene, this.hints);
    const viewport = new THREE.Vector2();
    const ink = new THREE.ShaderMaterial({
      uniforms: { fogMap: { value: terrain.fogTexture }, viewport: { value: viewport } },
      vertexShader: `attribute float arc, tone; attribute vec2 labelOffset; uniform vec2 viewport;
        varying vec2 tile; varying float distanceAlong; varying vec3 inkColor;
        void main() {
          tile = position.xz; distanceAlong = arc;
          inkColor = tone < .5 ? vec3(1., .71, .23) : tone < 1.5 ? vec3(1., .17, .10)
            : tone < 2.5 ? vec3(.16, .92, .34) : vec3(.17, .68, 1.);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
          gl_Position.xy += labelOffset * 2. / viewport * gl_Position.w;
          if (labelOffset.x > 0.) gl_Position.z = -.99 * gl_Position.w;
        }`,
      fragmentShader: `uniform highp sampler2D fogMap;
        varying vec2 tile; varying float distanceAlong; varying vec3 inkColor;
        void main() {
          ivec2 cell = ivec2(floor(tile)), size = textureSize(fogMap, 0);
          if (any(lessThan(cell, ivec2(0))) || any(greaterThanEqual(cell, size))) discard;
          vec4 fog = texelFetch(fogMap, cell, 0);
          if (fog.g < .5) discard;
          float phase = abs(fract(distanceAlong / .53) - .5);
          float aa = min(.18, fwidth(distanceAlong) / .53);
          float alpha = distanceAlong < 0. ? .95 : .82 * (1. - smoothstep(.27, .30 + aa, phase));
          if (alpha < .015) discard;
          gl_FragColor = vec4(inkColor, alpha * mix(.72, 1., fog.b));
          #include <colorspace_fragment>
        }`,
      transparent: true, depthWrite: false, toneMapped: false,
    });
    this.lines = new THREE.LineSegments(new THREE.BufferGeometry(), ink);
    this.lines.name = 'Queued orders';
    this.lines.visible = this.lines.frustumCulled = false;
    this.lines.renderOrder = 5;
    this.lines.onBeforeRender = renderer => { renderer.getSize(viewport); };
    scene.add(this.lines);
  }

  sync(snapshot: RenderSnapshot, selected: ReadonlySet<EntityId>): void {
    if (this.snapshot && (snapshot.tick < this.snapshot.tick || snapshot.viewerPlayerId !== this.snapshot.viewerPlayerId)) {
      this.hints.clear();
      this.lastPrunedTick = snapshot.tick;
    }
    if (this.hints.size && snapshot.tick - this.lastPrunedTick >= 100) {
      const missing = new Set(this.hints.keys());
      for (const entity of snapshot.entities) if (entity.action !== 'dead') missing.delete(entity.id);
      for (const id of missing) this.hints.delete(id);
      this.lastPrunedTick = snapshot.tick;
    }
    this.indexedTargets = false;
    this.snapshot = snapshot;
    this.select(selected);
  }

  select(selected: ReadonlySet<EntityId>): void {
    this.count = 0;
    this.legs.clear();
    this.markers.clear();
    const snapshot = this.snapshot;
    if (snapshot && selected.size) {
      for (const e of snapshot.entities) {
        if (!selected.has(e.id) || e.kind !== 'unit' || e.action === 'dead' || e.ownerId !== snapshot.viewerPlayerId || !e.queuedWaypoints?.length) continue;
        let from: Vec2i = e;
        const active = e.waypoints?.at(-1);
        if (active) {
          this.tone = e.action === 'attacking' ? ATTACK : e.action === 'building' || e.action === 'repairing' ? BUILD :
            e.action === 'gathering' || e.action === 'returning' ? GATHER : MOVE;
          this.leg(from, active);
          this.marker(active, 0);
          from = active;
        }
        this.queueTones(snapshot, e, e.queuedWaypoints);
        for (const [i, point] of e.queuedWaypoints.entries()) {
          this.tone = this.tones[i]!;
          this.leg(from, point);
          this.marker(point, i + 1);
          from = point;
        }
      }
    }
    this.lines.visible = this.count > 0;
    this.lines.geometry.setDrawRange(0, this.count);
    if (this.count) {
      this.buffer.clearUpdateRanges();
      this.buffer.addUpdateRange(0, this.count * stride);
      this.buffer.needsUpdate = true;
    }
  }

  private pointKey(point: Vec2i): number { return point.y * (this.snapshot!.mapWidth * MILLI_TILE + 1) + point.x; }

  private queueTones(snapshot: RenderSnapshot, e: EntityRenderState, points: readonly Vec2i[]): void {
    if (!this.indexedTargets) {
      this.indexedTargets = true;
      this.targets.clear();
      const viewer = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
      for (const target of snapshot.entities) {
        if (target.action === 'dead') continue;
        let tone = MOVE;
        if (target.ownerId === GAIA_PLAYER_ID || target.ownerId === snapshot.viewerPlayerId) {
          if (target.wildlifeEnraged) tone = ATTACK;
          else if ((target.constructionProgress ?? 1) < 1) tone = BUILD;
          else if (target.resourceRemaining !== undefined) tone = GATHER;
          else if (target.kind === 'building' && target.hp < target.maxHp) tone = BUILD;
        } else {
          const owner = snapshot.players.find(p => p.playerId === target.ownerId);
          const ally = (viewer?.diplomacy?.[target.ownerId] ?? (owner?.team === viewer?.team ? 'ally' : 'enemy')) === 'ally';
          if (!ally) tone = ATTACK;
          else if (target.kind === 'building' && target.hp < target.maxHp) tone = BUILD;
        }
        if (tone !== MOVE) this.targets.set(this.pointKey(target), tone);
      }
    }
    const hints = this.hints.get(e.id);
    let cursor = (hints?.length ?? 0) - 1;
    for (let i = points.length - 1; i >= 0; i--) {
      const point = points[i]!;
      this.tones[i] = this.targets.get(this.pointKey(point)) ?? MOVE;
      for (let j = cursor; j >= 0; j--) {
        const hint = hints![j]!;
        if (hint.point.x === point.x && hint.point.y === point.y) {
          this.tones[i] = hint.tone;
          cursor = j - 1;
          break;
        }
      }
    }
  }

  private reserve(vertices: number): void {
    if (this.count + vertices <= this.buffer.count) return;
    const capacity = Math.max(128, THREE.MathUtils.ceilPowerOfTwo(this.count + vertices));
    const array = new Float32Array(capacity * stride);
    array.set(this.buffer.array.subarray(0, this.count * stride));
    this.lines.geometry.dispose();
    this.buffer = new THREE.InterleavedBuffer(array, stride).setUsage(THREE.DynamicDrawUsage);
    this.lines.geometry.setAttribute('position', new THREE.InterleavedBufferAttribute(this.buffer, 3, 0));
    this.lines.geometry.setAttribute('arc', new THREE.InterleavedBufferAttribute(this.buffer, 1, 3));
    this.lines.geometry.setAttribute('tone', new THREE.InterleavedBufferAttribute(this.buffer, 1, 4));
    this.lines.geometry.setAttribute('labelOffset', new THREE.InterleavedBufferAttribute(this.buffer, 2, 5));
  }

  private vertex(x: number, y: number, z: number, arc: number, dx = 0, dy = 0): void {
    const offset = this.count++ * stride, data = this.buffer.array;
    data[offset] = x;
    data[offset + 1] = y + .065;
    data[offset + 2] = z;
    data[offset + 3] = arc;
    data[offset + 4] = this.tone;
    data[offset + 5] = dx;
    data[offset + 6] = dy;
  }

  private leg(from: Vec2i, to: Vec2i): void {
    if (from.x === to.x && from.y === to.y) return;
    const key = `${from.x},${from.y}:${to.x},${to.y}`;
    if (this.legs.has(key)) return;
    this.legs.add(key);
    const x = from.x / MILLI_TILE, z = from.y / MILLI_TILE;
    const dx = (to.x - from.x) / MILLI_TILE, dz = (to.y - from.y) / MILLI_TILE;
    const length = Math.hypot(dx, dz), steps = Math.ceil(length / .35);
    this.reserve(steps * 2);
    let px = x, pz = z, py = this.terrain.getWaterHeightAtWorld(x, z);
    for (let i = 1; i <= steps; i++) {
      this.vertex(px, py, pz, length * (i - 1) / steps);
      px = x + dx * i / steps;
      pz = z + dz * i / steps;
      py = this.terrain.getWaterHeightAtWorld(px, pz);
      this.vertex(px, py, pz, length * i / steps);
    }
  }

  private marker(point: Vec2i, ordinal: number): void {
    const key = this.pointKey(point);
    if (this.markers.has(key)) return;
    this.markers.add(key);
    this.reserve(8);
    const x = point.x / MILLI_TILE, z = point.y / MILLI_TILE, r = .14;
    for (let i = 0; i < 4; i++) {
      const next = (i + 1) % 4;
      for (let end = 0; end < 2; end++) {
        const k = end === 0 ? i : next;
        const px = x + (k === 0 || k === 3 ? -r : r), pz = z + (k < 2 ? -r : r);
        this.vertex(px, this.terrain.getWaterHeightAtWorld(px, pz), pz, -1);
      }
    }
    if (!ordinal) return;
    const label = String(ordinal), y = this.terrain.getWaterHeightAtWorld(x, z);
    this.reserve(label.length * 14);
    for (let i = 0; i < label.length; i++) {
      const mask = digits[Number(label[i])]!, dx = 5 + i * 6;
      for (let s = 0; s < segments.length; s++) {
        if (!(mask & (1 << s))) continue;
        const [x1, y1, x2, y2] = segments[s]!;
        this.vertex(x, y, z, -1, dx + x1, 4 + y1);
        this.vertex(x, y, z, -1, dx + x2, 4 + y2);
      }
    }
  }

  dispose(): void {
    this.lines.removeFromParent();
    this.lines.geometry.dispose();
    this.lines.material.dispose();
    this.snapshot = undefined;
  }
}
