import * as THREE from 'three';
import { FogState, TEAM_COLORS } from '@empire/contracts';
import type { SelectionRings } from './selection-rings.js';

interface MarkedUnit {
  root: THREE.Group;
  fog: { state: number };
  selectionRing: THREE.Mesh;
  factionColorIndex: number | undefined;
}

const dyes = TEAM_COLORS.map(hex => new THREE.Color(hex));

interface RingEntry {
  unit: MarkedUnit;
  radius: number;
  x: number;
  z: number;
  dye?: number;
}

/** One terrain-projected batch for all eight players. The selection ring takes its place. */
export class FactionUnitRings {
  private readonly units = new Map<THREE.Group, RingEntry>();
  private readonly order: RingEntry[] = [];
  private readonly placement = new THREE.Matrix4();
  private readonly ink: THREE.ShaderMaterial;
  private batch: THREE.InstancedMesh;

  constructor(private readonly scene: THREE.Scene, rings: SelectionRings, fog: THREE.DataTexture) {
    this.ink = new THREE.ShaderMaterial({
      uniforms: { heights: { value: rings.heights }, fogGrid: { value: fog } },
      transparent: true, depthWrite: false, toneMapped: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
      vertexShader: `
        uniform highp sampler2D heights;
        varying vec2 delta, tile;
        varying vec3 dye;
        void main() {
          vec2 centre = instanceMatrix[3].xz;
          ivec2 corner = clamp(ivec2(floor(centre) + position.xz), ivec2(0), textureSize(heights, 0) - 1);
          tile = vec2(corner);
          delta = (tile - centre) / instanceMatrix[0].x;
          dye = instanceColor;
          float y = texelFetch(heights, corner, 0).r + .032;
          gl_Position = projectionMatrix * viewMatrix * vec4(tile.x, y, tile.y, 1.);
        }`,
      fragmentShader: `
        uniform highp sampler2D fogGrid;
        varying vec2 delta, tile;
        varying vec3 dye;
        void main() {
          float radius = length(delta);
          float px = max(.018, fwidth(radius));
          float stroke = abs(radius - 1.);
          // Both edges soften by about one screen pixel, even at strategic zoom.
          float core = 1. - smoothstep(max(.018, px*.42), .055 + px*.85, stroke);
          float hem = 1. - smoothstep(.06 + px*.63, .09 + px*1.08, stroke);
          if (hem < .02) discard;
          ivec2 cell = clamp(ivec2(floor(tile)), ivec2(0), textureSize(fogGrid, 0) - 1);
          if (texelFetch(fogGrid, cell, 0).b < .5) discard;
          // Break the circumference into two arcs so a line of troops leaves the terrain legible.
          float arc = smoothstep(.10, .24 + px, abs(delta.x + .25 * delta.y));
          vec3 pigment = mix(vec3(.023, .022, .016), dye * 1.34 + .016, core);
          gl_FragColor = vec4(pigment, arc * (.30 * hem + .51 * core));
          #include <colorspace_fragment>
        }`,
    });
    this.batch = this.createBatch(rings.terrainPatch(1.18), 32);
  }

  private createBatch(geometry: THREE.BufferGeometry, capacity: number): THREE.InstancedMesh {
    const mesh = new THREE.InstancedMesh(geometry, this.ink, capacity);
    mesh.name = 'Faction unit rings';
    mesh.count = 0;
    mesh.visible = mesh.frustumCulled = false;
    mesh.renderOrder = 3;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.setColorAt(0, dyes[0]!);
    mesh.instanceColor!.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(mesh);
    return mesh;
  }

  track(unit: MarkedUnit, radius: number): void {
    this.units.set(unit.root, { unit, radius, x: NaN, z: NaN });
  }

  remove(root: THREE.Group): void { this.units.delete(root); }

  frame(): void {
    if (this.units.size > this.batch.instanceMatrix.count) {
      const previous = this.batch;
      this.batch = this.createBatch(previous.geometry, THREE.MathUtils.ceilPowerOfTwo(this.units.size));
      this.order.length = 0;
      previous.removeFromParent();
      previous.dispose();
    }
    let count = 0, moved = false, recolored = false;
    for (const entry of this.units.values()) {
      const { unit, radius } = entry;
      if (!unit.root.visible || unit.fog.state !== FogState.VISIBLE || unit.selectionRing.visible ||
          unit.factionColorIndex === undefined) continue;
      const { x, z } = unit.root.position;
      const newSlot = entry !== this.order[count];
      if (newSlot || entry.x !== x || entry.z !== z) {
        this.batch.setMatrixAt(count, this.placement.makeScale(radius, 1, radius).setPosition(x, 0, z));
        entry.x = x; entry.z = z;
        moved = true;
      }
      if (newSlot || entry.dye !== unit.factionColorIndex) {
        this.batch.setColorAt(count, dyes[unit.factionColorIndex]!);
        entry.dye = unit.factionColorIndex;
        recolored = true;
      }
      this.order[count++] = entry;
    }
    this.order.length = this.batch.count = count;
    this.batch.visible = count > 0;
    if (moved) this.batch.instanceMatrix.needsUpdate = true;
    if (recolored) this.batch.instanceColor!.needsUpdate = true;
  }

  dispose(): void {
    this.units.clear();
    this.order.length = 0;
    this.batch.removeFromParent();
    this.batch.dispose();
    this.ink.dispose();
  }
}
