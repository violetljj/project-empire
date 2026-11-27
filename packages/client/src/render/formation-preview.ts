import * as THREE from 'three';
import type { TerrainRig } from './terrain-builder.js';

type GroundPoint = { x: number; z: number };
const MAX_MARKERS = 64;
// The drag API supplies a head count. Show the sim's standard one-tile infantry pitch.
const RANK_SPACING = 1;

/** All station rings and the facing arrow share one draw and one permanent instance buffer. */
export class FormationPreview {
  private readonly material = new THREE.ShaderMaterial({
    uniforms: { ringCount: { value: 0 } },
    vertexShader: `
      uniform int ringCount;
      varying vec2 p;
      varying float arrow;
      void main() {
        p = position.xy;
        arrow = float(gl_InstanceID == ringCount);
        gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.);
      }`,
    fragmentShader: `
      varying vec2 p;
      varying float arrow;
      void main() {
        float edge;
        if (arrow > .5) {
          float shaft = min(.22 - abs(p.x), min(p.y + .88, .05 - p.y));
          float head = min(p.y + .11, (.88 - p.y) * .87 - abs(p.x));
          edge = max(shaft, head);
        } else {
          edge = .105 - abs(length(p) - .68);
        }
        float aa = clamp(fwidth(edge), .012, .17);
        float core = smoothstep(-aa, aa, edge);
        float glow = 1. - smoothstep(0., .18, -edge);
        float opacity = .22 * glow + .77 * core;
        if (opacity < .008) discard;
        gl_FragColor = vec4(mix(vec3(1.,.39,.055), vec3(1.,.83,.34), core), opacity);
        #include <colorspace_fragment>
      }`,
    transparent: true, depthWrite: false, toneMapped: false, side: THREE.DoubleSide,
  });
  private readonly mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(2, 2), this.material, MAX_MARKERS + 1);
  private readonly matrix = new THREE.Matrix4();

  constructor(private readonly scene: THREE.Scene, private readonly terrain: Pick<TerrainRig, 'getWaterHeightAtWorld'>) {
    this.material.forceSinglePass = true;
    this.mesh.name = 'Formation stations and facing';
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.frustumCulled = false;
    this.mesh.visible = false;
    this.mesh.count = 0;
    this.mesh.renderOrder = 6;
    scene.add(this.mesh);
  }

  update(start?: GroundPoint, end?: GroundPoint, count = 0): void {
    const n = Math.min(MAX_MARKERS, Math.floor(count));
    if (!start || !end || n < 1) {
      this.mesh.visible = false;
      this.mesh.count = 0;
      return;
    }
    const dx = end.x - start.x, dz = end.z - start.z;
    const length = Math.hypot(dx, dz);
    const tx = length ? dx / length : 1, tz = length ? dz / length : 0;
    const midX = (start.x + end.x) * .5, midZ = (start.z + end.z) * .5;
    const rows = Math.min(3, Math.ceil(n / (Math.floor(length / RANK_SPACING) + 1)));
    let i = 0;
    for (let row = 0; row < rows; row++) {
      const inRow = Math.floor((row + 1) * n / rows) - i;
      const pitch = inRow > 1 ? length / (inRow - 1) : RANK_SPACING;
      const radius = Math.min(.31, pitch * .44);
      for (let col = 0; col < inRow; col++) {
        const along = (col - (inRow - 1) * .5) * pitch;
        this.place(i++, midX + tx * along + tz * row * RANK_SPACING,
          midZ + tz * along - tx * row * RANK_SPACING, tx, tz, radius, radius);
      }
    }
    // A drag east faces south in map coordinates. Ranks extend behind that front.
    this.place(n, midX - tz * .96, midZ + tx * .96, tx, tz, .55, .64);
    this.material.uniforms.ringCount!.value = n;
    this.mesh.count = n + 1;
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.visible = true;
  }

  private place(slot: number, x: number, z: number, tx: number, tz: number, width: number, depth: number): void {
    const ax = tx * width, az = tz * width, bx = -tz * depth, bz = tx * depth;
    const height = this.terrain.getWaterHeightAtWorld;
    // Fit the decal to the ground (or water fan) along both drag axes.
    const ay = (height(x + ax, z + az) - height(x - ax, z - az)) * .5;
    const by = (height(x + bx, z + bz) - height(x - bx, z - bz)) * .5;
    this.matrix.set(ax, bx, 0, x, ay, by, 1, height(x, z) + .075, az, bz, 0, z, 0, 0, 0, 1);
    this.mesh.setMatrixAt(slot, this.matrix);
  }

  dispose(): void {
    this.scene.remove(this.mesh);
    this.mesh.dispose();
    this.mesh.geometry.dispose();
    this.material.dispose();
  }
}
