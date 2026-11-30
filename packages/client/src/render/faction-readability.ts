import * as THREE from 'three';
import { FogState, TEAM_COLORS } from '@empire/contracts';
import type { SelectionRings } from './selection-rings.js';

interface MarkedUnit {
  entity: { hp: number; wildlifeEnraged?: boolean; mountedOnWallId?: number };
  root: THREE.Group;
  fog: { state: number };
  selectionRing: THREE.Mesh;
  factionColorIndex: number | undefined;
}

const dyes = TEAM_COLORS.map(hex => new THREE.Color(hex));
const RING_CROWD = 24;

interface RingEntry {
  unit: MarkedUnit;
  radius: number;
  waterborne: boolean;
  x: number;
  y: number;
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
      uniforms: { heights: { value: rings.heights }, fogGrid: { value: fog }, clock: { value: 0 }, crowd: { value: 1 } },
      transparent: true, depthWrite: false, toneMapped: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
      vertexShader: `
        uniform highp sampler2D heights;
        varying vec2 delta, tile;
        varying vec3 dye;
        varying float alert;
        void main() {
          vec2 centre = instanceMatrix[3].xz;
          ivec2 corner = clamp(ivec2(floor(centre) + position.xz), ivec2(0), textureSize(heights, 0) - 1);
          tile = vec2(corner);
          delta = (tile - centre) / instanceMatrix[0].x;
          dye = instanceColor;
          // The unused Y scale encodes land (1), a ship (2), or enraged wildlife (-1).
          float mode = instanceMatrix[1].y;
          alert = float(mode < 0.);
          float y = (mode > 1.5 ? instanceMatrix[3].y : texelFetch(heights, corner, 0).r) + .032;
          gl_Position = projectionMatrix * viewMatrix * vec4(tile.x, y, tile.y, 1.);
        }`,
      fragmentShader: `
        uniform highp sampler2D fogGrid;
        uniform float clock, crowd;
        varying vec2 delta, tile;
        varying vec3 dye;
        varying float alert;
        void main() {
          float radius = length(delta);
          float px = max(.018, fwidth(radius));
          ivec2 cell = clamp(ivec2(floor(tile)), ivec2(0), textureSize(fogGrid, 0) - 1);
          if (texelFetch(fogGrid, cell, 0).b < .5) discard;
          if (alert > .5) {
            float beat = fract(clock * 1.05);
            float rim = 1. - smoothstep(.026, .070 + px, abs(radius - 1.));
            float wake = (1. - smoothstep(.024, .08 + px, abs(radius - (.72 + .40 * beat)))) * (1. - beat);
            float opacity = .83 * rim + .58 * wake;
            if (opacity < .02) discard;
            gl_FragColor = vec4(mix(vec3(.23,.005,.008), vec3(.72,.029,.012), .48*rim + .5*wake), opacity);
          } else {
            float stroke = abs(radius - 1.);
            // Both edges soften by about one screen pixel, even at strategic zoom.
            float core = 1. - smoothstep(max(.018, px*.42), .055 + px*.85, stroke);
            float hem = 1. - smoothstep(.06 + px*.63, .09 + px*1.08, stroke);
            if (hem < .02) discard;
            // Two broken arcs keep the terrain visible through formations without glowing like toy bases.
            float arc = smoothstep(.12, .26 + px, abs(delta.x + .25 * delta.y));
            vec3 pigment = mix(vec3(.025, .022, .016), dye * 1.08 + .012, core);
            // In a mass battle hundreds of rings out-shout the soldiers; fade them as the crowd grows.
            gl_FragColor = vec4(pigment, arc * (.16 * hem + .32 * core) * crowd);
          }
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

  track(unit: MarkedUnit, radius: number, waterborne = false): void {
    this.units.set(unit.root, { unit, radius, waterborne, x: NaN, y: NaN, z: NaN });
  }

  remove(root: THREE.Group): void { this.units.delete(root); }

  frame(dt: number): void {
    this.ink.uniforms.clock!.value += dt;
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
      if (!unit.root.visible || unit.fog.state !== FogState.VISIBLE || unit.entity.hp <= 0) continue;
      const alert = unit.entity.wildlifeEnraged === true;
      if (!alert && (unit.selectionRing.visible || unit.factionColorIndex === undefined)) continue;
      const dye = alert ? -1 : unit.factionColorIndex!;
      const { x, z } = unit.root.position;
      const elevated = entry.waterborne || unit.entity.mountedOnWallId !== undefined;
      const y = elevated ? unit.root.position.y : 0;
      const newSlot = entry !== this.order[count];
      if (newSlot || entry.x !== x || entry.y !== y || entry.z !== z || dye !== entry.dye) {
        const size = alert ? radius * 1.25 : radius;
        this.batch.setMatrixAt(count, this.placement.makeScale(size, alert ? -1 : elevated ? 2 : 1, size).setPosition(x, y, z));
        entry.x = x; entry.y = y; entry.z = z;
        moved = true;
      }
      if (newSlot || entry.dye !== dye) {
        this.batch.setColorAt(count, dyes[Math.max(0, dye)]!);
        entry.dye = dye;
        recolored = true;
      }
      this.order[count++] = entry;
    }
    this.order.length = this.batch.count = count;
    // Full strength for a skirmish; past two dozen rings fade toward a third at a few hundred.
    this.ink.uniforms.crowd!.value = count <= RING_CROWD ? 1 : Math.max(.34, Math.sqrt(RING_CROWD / count));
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
