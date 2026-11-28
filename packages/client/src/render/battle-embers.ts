import * as THREE from 'three';
import type { GamePreferences } from '../app/game-preferences.js';

const capacity = { low: 12, medium: 24, high: 48, ultra: 64 } as const;

/** Camera-facing flecks from every burning roof share one additive draw. Lifetime and drift
 * are evaluated by the shader. CPU work is limited to retiring slots and uploading births. */
export class BattleEmbers {
  private readonly mesh: THREE.InstancedMesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private readonly slots: THREE.InstancedBufferAttribute['array'];
  private time = 0;
  private oldestExpiry = Infinity;

  constructor(private readonly scene: THREE.Scene, vision: THREE.DataTexture) {
    const material = new THREE.ShaderMaterial({
      uniforms: { vision: { value: vision }, clock: { value: 0 } },
      transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
      vertexShader: `uniform float clock;
        varying vec2 uvFlake;
        varying vec2 ground;
        varying float heat;
        void main() {
          vec4 birth = instanceMatrix[0], motion = instanceMatrix[1];
          float age = max(0., clock - birth.w), t = min(1., age / motion.w);
          float phase = instanceMatrix[2].x;
          vec3 center = birth.xyz + motion.xyz * age;
          center.xz += vec2(sin(phase + age * 4.) - sin(phase), cos(phase + age * 3.) - cos(phase)) * .11;
          heat = 1. - t;
          ground = center.xz;
          vec4 mv = viewMatrix * vec4(center, 1.);
          uvFlake = uv * 2. - 1.;
          mv.xy += position.xy * vec2(.082,.14) * (.56 + heat * .67);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `uniform sampler2D vision;
        varying vec2 uvFlake;
        varying vec2 ground;
        varying float heat;
        void main() {
          if (texelFetch(vision, ivec2(floor(ground)), 0).b < .5) discard;
          float radial = max(0., 1. - dot(uvFlake, uvFlake));
          vec3 pigment = mix(vec3(.82,.07,.009), vec3(1.7,.87,.24), radial * heat);
          gl_FragColor = vec4(pigment, radial * radial * smoothstep(0., .35, heat));
          #include <colorspace_fragment>
        }`,
    });
    const mesh = this.mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), material, capacity.ultra);
    mesh.name = 'VFX ember';
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.slots = mesh.instanceMatrix.array;
    mesh.count = 0;
    mesh.visible = false;
    mesh.frustumCulled = false;
  }

  get count(): number { return this.mesh.count; }

  spawn(x: number, y: number, z: number, dx: number, dz: number, quality: GamePreferences['graphicsQuality']): void {
    if (this.count >= capacity[quality]) return;
    const i = this.mesh.count++ * 16;
    const life = .64 + Math.random() * .55;
    const slots = this.slots;
    slots[i] = x; slots[i + 1] = y; slots[i + 2] = z; slots[i + 3] = this.time;
    slots[i + 4] = dx + .20; slots[i + 5] = .60 + Math.random() * .65;
    slots[i + 6] = dz; slots[i + 7] = life; slots[i + 8] = Math.random() * Math.PI * 2;
    this.oldestExpiry = Math.min(this.oldestExpiry, this.time + life);
    this.mesh.instanceMatrix.needsUpdate = true;
    if (!this.mesh.parent) this.scene.add(this.mesh);
    this.mesh.visible = true;
  }

  update(dt: number): void {
    if (!this.count) return;
    this.time += dt;
    this.mesh.material.uniforms.clock!.value = this.time;
    if (this.time < this.oldestExpiry) return;
    this.oldestExpiry = Infinity;
    for (let slot = this.count - 1; slot >= 0; slot--) {
      const i = slot * 16, expiry = this.slots[i + 3]! + this.slots[i + 7]!;
      if (expiry <= this.time) {
        const tail = --this.mesh.count * 16;
        if (tail !== i) this.slots.copyWithin(i, tail, tail + 16);
      } else this.oldestExpiry = Math.min(this.oldestExpiry, expiry);
    }
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.visible = this.count !== 0;
    if (!this.count) this.mesh.material.uniforms.clock!.value = this.time = 0;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.mesh.material.dispose();
    this.mesh.dispose();
  }
}
