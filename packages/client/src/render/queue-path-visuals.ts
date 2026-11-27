import * as THREE from 'three';
import { MILLI_TILE, type EntityId, type RenderSnapshot, type Vec2i } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';

/** One line batch for all selected routes. Rebuilt only on snapshots or selection changes. */
export class QueuePathVisuals {
  private readonly lines: THREE.LineSegments<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private readonly legs = new Set<string>();
  private readonly markers = new Set<number>();
  private snapshot?: RenderSnapshot;
  private buffer = new THREE.InterleavedBuffer(new Float32Array(0), 4);
  private count = 0;

  constructor(scene: THREE.Scene, private readonly terrain: TerrainRig) {
    const ink = new THREE.ShaderMaterial({
      uniforms: { fogMap: { value: terrain.fogTexture } },
      vertexShader: `attribute float arc;
        varying vec2 tile; varying float distanceAlong;
        void main() {
          tile = position.xz; distanceAlong = arc;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
        }`,
      fragmentShader: `uniform highp sampler2D fogMap;
        varying vec2 tile; varying float distanceAlong;
        void main() {
          ivec2 cell = ivec2(floor(tile)), size = textureSize(fogMap, 0);
          if (any(lessThan(cell, ivec2(0))) || any(greaterThanEqual(cell, size))) discard;
          vec4 fog = texelFetch(fogMap, cell, 0);
          if (fog.g < .5) discard;
          float phase = abs(fract(distanceAlong / .53) - .5);
          float aa = min(.18, fwidth(distanceAlong) / .53);
          float alpha = distanceAlong < 0. ? .95 : .82 * (1. - smoothstep(.27, .30 + aa, phase));
          if (alpha < .015) discard;
          gl_FragColor = vec4(vec3(1., .71, .23), alpha * mix(.72, 1., fog.b));
          #include <colorspace_fragment>
        }`,
      transparent: true, depthWrite: false, toneMapped: false,
    });
    this.lines = new THREE.LineSegments(new THREE.BufferGeometry(), ink);
    this.lines.name = 'Queued orders';
    this.lines.visible = this.lines.frustumCulled = false;
    this.lines.renderOrder = 5;
    scene.add(this.lines);
  }

  sync(snapshot: RenderSnapshot, selected: ReadonlySet<EntityId>): void {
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
          this.leg(from, active);
          this.marker(active);
          from = active;
        }
        for (const point of e.queuedWaypoints) {
          this.leg(from, point);
          this.marker(point);
          from = point;
        }
      }
    }
    this.lines.visible = this.count > 0;
    this.lines.geometry.setDrawRange(0, this.count);
    if (this.count) {
      this.buffer.clearUpdateRanges();
      this.buffer.addUpdateRange(0, this.count * 4);
      this.buffer.needsUpdate = true;
    }
  }

  private reserve(vertices: number): void {
    if (this.count + vertices <= this.buffer.count) return;
    const capacity = Math.max(128, THREE.MathUtils.ceilPowerOfTwo(this.count + vertices));
    const array = new Float32Array(capacity * 4);
    array.set(this.buffer.array.subarray(0, this.count * 4));
    this.lines.geometry.dispose();
    this.buffer = new THREE.InterleavedBuffer(array, 4).setUsage(THREE.DynamicDrawUsage);
    this.lines.geometry.setAttribute('position', new THREE.InterleavedBufferAttribute(this.buffer, 3, 0));
    this.lines.geometry.setAttribute('arc', new THREE.InterleavedBufferAttribute(this.buffer, 1, 3));
  }

  private vertex(x: number, y: number, z: number, arc: number): void {
    const offset = this.count++ * 4, data = this.buffer.array;
    data[offset] = x;
    data[offset + 1] = y + .065;
    data[offset + 2] = z;
    data[offset + 3] = arc;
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

  private marker(point: Vec2i): void {
    const key = point.y * (this.snapshot!.mapWidth * MILLI_TILE + 1) + point.x;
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
  }

  dispose(): void {
    this.lines.removeFromParent();
    this.lines.geometry.dispose();
    this.lines.material.dispose();
    this.snapshot = undefined;
  }
}
