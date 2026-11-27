import * as THREE from 'three';
import { FogState, MILLI_TILE, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';

const jade = new THREE.Color(0x72d7b9), gold = new THREE.Color(0xffe4a0), red = new THREE.Color(0xff6551);

/** The per-cell mask is shared by the blueprint and the silhouette. Unit occupancy is transient. */
export class BuildBlueprint {
  readonly lines = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({
    vertexColors: true, transparent: true, opacity: .92, depthWrite: false, toneMapped: false,
  }));
  private readonly occupied: Uint8Array;
  private readonly wallOwners: Int16Array;
  private state?: RenderSnapshot;
  private dirty = true;
  private capacity = 0;
  private mask = new Uint8Array(0);
  private cursor = 0;
  private lastX = NaN;
  private lastZ = NaN;
  private lastWidth = 0;
  private lastDepth = 0;

  constructor(private readonly map: MapDocument, private readonly terrain: TerrainRig) {
    this.occupied = new Uint8Array(map.width * map.height);
    this.wallOwners = new Int16Array(this.occupied.length);
    this.lines.name = 'Build blueprint';
    this.lines.renderOrder = 10;
    this.lines.frustumCulled = false;
  }

  snapshot(state: RenderSnapshot): void { this.state = state; this.dirty = true; }

  private indexBuildings(): void {
    if (!this.dirty) return;
    this.dirty = false;
    this.occupied.fill(0);
    this.wallOwners.fill(-1);
    const { width, height } = this.map;
    if (!this.state) return;
    for (const e of this.state.entities) {
      if (e.kind === 'unit') continue;
      const x = e.x / MILLI_TILE, z = e.y / MILLI_TILE;
      const hw = (e.footprintTilesX ?? 1) * .5, hd = (e.footprintTilesY ?? 1) * .5;
      const left = Math.max(0, Math.floor(x - hw)), right = Math.min(width, Math.ceil(x + hw));
      const wall = e.defId.endsWith('_wall') && (e.constructionProgress ?? 1) >= 1 &&
        this.state.fogGrid[Math.floor(z) * width + Math.floor(x)] === FogState.VISIBLE;
      for (let j = Math.max(0, Math.floor(z - hd)); j < Math.min(height, Math.ceil(z + hd)); j++) {
        for (let i = left; i < right; i++) {
          this.occupied[j * width + i] = 1;
          if (wall) this.wallOwners[j * width + i] = e.ownerId;
        }
      }
    }
  }

  blocked(x: number, z: number): boolean {
    this.indexBuildings();
    const { width, height, terrain } = this.map;
    if (x < 1 || z < 1 || x + 1 >= width - 1 || z + 1 >= height - 1) return true;
    const i = z * width + x;
    return !!this.occupied[i] || terrain[i] === 'deep_water' || terrain[i] === 'shallow_water';
  }

  gateYaw(x: number, z: number, w: number, d: number, owner: number): number {
    if (owner < 0) return 0;
    this.indexBuildings();
    const wall = (tx: number, tz: number) => tx >= 0 && tx < this.map.width && tz >= 0 && tz < this.map.height &&
      this.wallOwners[tz * this.map.width + tx] === owner ? 1 : 0;
    let northSouth = 0, eastWest = 0;
    for (let i = 0; i < w; i++) northSouth += wall(x + i, z - 1) + wall(x + i, z + d);
    for (let j = 0; j < d; j++) eastWest += wall(x - 1, z + j) + wall(x + w, z + j);
    return northSouth > eastWest ? Math.PI / 2 : 0;
  }

  private vertex(x: number, z: number, ink: THREE.Color): void {
    const geometry = this.lines.geometry;
    geometry.getAttribute('position').setXYZ(this.cursor, x, this.terrain.getHeightAtWorld(x, z) + .032, z);
    geometry.getAttribute('color').setXYZ(this.cursor++, ink.r, ink.g, ink.b);
  }

  private stroke(x: number, z: number, dx: number, dz: number, ink: THREE.Color, steps = 1): void {
    for (let s = 0; s < steps; s++) {
      this.vertex(x + dx * s / steps, z + dz * s / steps, ink);
      this.vertex(x + dx * (s + 1) / steps, z + dz * (s + 1) / steps, ink);
    }
  }

  draw(x: number, z: number, w: number, d: number): boolean {
    const n = w * d, vertices = n * 40 + 16;
    if (this.capacity < vertices) {
      this.capacity = THREE.MathUtils.ceilPowerOfTwo(vertices);
      this.lines.geometry.dispose();
      this.lines.geometry = new THREE.BufferGeometry();
      for (const attr of ['position', 'color']) this.lines.geometry.setAttribute(attr,
        new THREE.BufferAttribute(new Float32Array(this.capacity * 3), 3).setUsage(THREE.DynamicDrawUsage));
    }
    if (this.mask.length !== n) this.mask = new Uint8Array(n);
    this.lines.userData.blockedCells = this.mask;
    let changed = this.lastX !== x || this.lastZ !== z || this.lastWidth !== w || this.lastDepth !== d;
    let low = Infinity;
    for (let j = 0; j < d; j++) for (let i = 0; i < w; i++) {
      if (x + i < 0 || x + i >= this.map.width || z + j < 0 || z + j >= this.map.height) continue;
      const height = this.map.elevation[(z + j) * this.map.width + x + i];
      if (height !== undefined) low = Math.min(low, height);
    }
    let clear = true;
    for (let j = 0; j < d; j++) for (let i = 0; i < w; i++) {
      const tx = x + i, tz = z + j;
      const blocked = this.blocked(tx, tz) || this.map.elevation[tz * this.map.width + tx]! - low > 1;
      if (this.mask[j * w + i] !== Number(blocked)) changed = true;
      this.mask[j * w + i] = Number(blocked);
      if (blocked) clear = false;
    }
    if (!changed) return clear;
    this.lastX = x; this.lastZ = z; this.lastWidth = w; this.lastDepth = d;
    this.cursor = 0;
    for (let j = 0; j < d; j++) for (let i = 0; i < w; i++) {
      const tx = x + i, tz = z + j, blocked = this.mask[j * w + i] === 1;
      const ink = blocked ? red : jade, a = tx + .039, b = tz + .039, side = .922;
      this.stroke(a, b, side, 0, ink, 4);
      this.stroke(a, b + side, side, 0, ink, 4);
      this.stroke(a, b, 0, side, ink, 4);
      this.stroke(a + side, b, 0, side, ink, 4);
      if (blocked) {
        this.stroke(tx + .35, tz + .35, .30, .30, red, 2);
        this.stroke(tx + .65, tz + .35, -.30, .30, red, 2);
      }
    }
    for (const sx of [-1,1]) for (const sz of [-1,1]) {
      const cx = x + (sx < 0 ? 0 : w) + sx * .075, cz = z + (sz < 0 ? 0 : d) + sz * .075;
      this.stroke(cx, cz, -sx * .28, 0, clear ? gold : red);
      this.stroke(cx, cz, 0, -sz * .28, clear ? gold : red);
    }
    const g = this.lines.geometry;
    g.setDrawRange(0, this.cursor);
    g.getAttribute('position').needsUpdate = g.getAttribute('color').needsUpdate = true;
    return clear;
  }

  dispose(): void { this.lines.geometry.dispose(); this.lines.material.dispose(); }
}
