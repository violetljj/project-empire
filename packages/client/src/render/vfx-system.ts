import * as THREE from 'three';

interface Particle {
  mesh: THREE.Mesh;
  vx: number;
  vy: number;
  vz: number;
  gravity: number;
  age: number;
  life: number;
  startScale: number;
  endScale: number;
}

interface RingWave {
  mesh: THREE.Mesh;
  age: number;
  life: number;
  maxScale: number;
}

/**
 * Lightweight 3D particle & visual feedback system:
 * - Construction dust puffs & completion golden burst
 * - Age-up golden pillar / expanding ring wave
 * - Tree fall leaf/splinter burst
 * - Building fire & dark smoke embers when HP < 60%
 */
export class VfxSystem {
  private readonly particles: Particle[] = [];
  private readonly waves: RingWave[] = [];
  private readonly cubeGeo = new THREE.BoxGeometry(0.14, 0.14, 0.14);
  private readonly ringGeo: THREE.RingGeometry;
  private readonly stepGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  private readonly footsteps: Array<{ mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>; age: number; water: boolean }> = [];
  private readonly stepInk = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, water: { value: 0 } },
    transparent: true, depthWrite: false, toneMapped: false,
    vertexShader: `varying vec2 vStep; void main(){
      vStep = uv * 2.0 - 1.0;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
    fragmentShader: `uniform float time; uniform float water; varying vec2 vStep;
      void main() {
        float radius = length(vStep);
        float ring = 1.0 - smoothstep(0.035, 0.15 + fwidth(radius), abs(radius - 0.79));
        float dust = pow(max(0.0, 1.0 - radius), 1.5);
        float alpha = mix(dust * 0.31, ring * 0.41, water) * (1.0 - time);
        if (alpha < 0.012) discard;
        gl_FragColor = vec4(mix(vec3(0.53, 0.38, 0.19), vec3(0.66, 0.80, 0.66), water), alpha);
        #include <colorspace_fragment>
      }`,
  });

  constructor(private readonly scene: THREE.Scene) {
    this.ringGeo = new THREE.RingGeometry(0.45, 0.72, 28);
    this.ringGeo.rotateX(-Math.PI / 2);
  }

  spawnFootstep(x: number, surface: number, z: number, water: boolean, yaw: number): void {
    if (this.footsteps.length >= 48) return;
    const material = this.stepInk.clone();
    material.uniforms.water!.value = water ? 1 : 0;
    const mesh = new THREE.Mesh(this.stepGeo, material);
    if (water) mesh.renderOrder = 2;
    mesh.rotation.y = yaw;
    mesh.scale.setScalar(0.13);
    mesh.position.set(x, surface + (water ? 0.025 : 0.047), z);
    this.scene.add(mesh);
    this.footsteps.push({ mesh, age: 0, water });
  }

  spawnBurst(
    wx: number,
    wy: number,
    wz: number,
    colorHex: number,
    count = 10,
    speed = 1.6,
    lifeSec = 0.75,
  ): void {
    for (let i = 0; i < count; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: colorHex,
        transparent: true,
        opacity: 0.9,
      });
      const mesh = new THREE.Mesh(this.cubeGeo, mat);
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.4;
      const spd = speed * (0.55 + Math.random() * 0.7);
      mesh.position.set(wx + (Math.random() - 0.5) * 0.3, wy + 0.25, wz + (Math.random() - 0.5) * 0.3);
      this.scene.add(mesh);
      this.particles.push({
        mesh,
        vx: Math.cos(angle) * spd,
        vy: 1.4 + Math.random() * 1.5,
        vz: Math.sin(angle) * spd,
        gravity: 4.6,
        age: 0,
        life: lifeSec * (0.75 + Math.random() * 0.45),
        startScale: 0.8 + Math.random() * 0.6,
        endScale: 0.15,
      });
    }
  }

  spawnDamageSmoke(wx: number, wy: number, wz: number, onFire: boolean): void {
    const color = onFire ? (Math.random() > 0.45 ? 0xf97316 : 0xfacc15) : 0x374151;
    const mat = new THREE.MeshBasicMaterial({
      color,
      transparent: true,
      opacity: onFire ? 0.88 : 0.52,
    });
    const mesh = new THREE.Mesh(this.cubeGeo, mat);
    mesh.position.set(
      wx + (Math.random() - 0.5) * 1.1,
      wy + 0.8 + Math.random() * 0.8,
      wz + (Math.random() - 0.5) * 1.1,
    );
    this.scene.add(mesh);
    this.particles.push({
      mesh,
      vx: (Math.random() - 0.5) * 0.35,
      vy: onFire ? 1.5 : 1.0,
      vz: (Math.random() - 0.5) * 0.35,
      gravity: -0.25,
      age: 0,
      life: onFire ? 0.65 : 1.15,
      startScale: onFire ? 1.2 : 1.5,
      endScale: onFire ? 0.2 : 2.6,
    });
  }

  spawnAgeUpCelebration(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.6, wz, 0xf6e05e, 24, 3.0, 1.3);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xf6e05e,
      transparent: true,
      opacity: 0.95,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(this.ringGeo, mat);
    mesh.position.set(wx, wy + 0.12, wz);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life: 1.25, maxScale: 6.5 });
  }

  spawnBuildingComplete(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.3, wz, 0xe9c97b, 14, 2.0, 0.85);
    const mat = new THREE.MeshBasicMaterial({
      color: 0xfde68a,
      transparent: true,
      opacity: 0.85,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(this.ringGeo, mat);
    mesh.position.set(wx, wy + 0.1, wz);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life: 0.7, maxScale: 3.4 });
  }

  update(dtSec: number): void {
    for (let i = this.footsteps.length - 1; i >= 0; i--) {
      const step = this.footsteps[i]!;
      step.age += dtSec;
      const t = step.age / (step.water ? 0.60 : 0.43);
      if (t >= 1) {
        this.scene.remove(step.mesh);
        step.mesh.material.dispose();
        this.footsteps.splice(i, 1);
      } else {
        step.mesh.scale.setScalar(0.13 + t * (step.water ? 0.56 : 0.41));
        step.mesh.material.uniforms.time!.value = t;
        if (!step.water) step.mesh.position.y += dtSec * 0.12;
      }
    }
    for (let i = this.particles.length - 1; i >= 0; i--) {
      const p = this.particles[i]!;
      p.age += dtSec;
      const t = p.age / p.life;
      if (t >= 1) {
        this.scene.remove(p.mesh);
        (p.mesh.material as THREE.Material).dispose();
        this.particles.splice(i, 1);
      } else {
        p.vy -= p.gravity * dtSec;
        p.mesh.position.x += p.vx * dtSec;
        p.mesh.position.y = Math.max(0.1, p.mesh.position.y + p.vy * dtSec);
        p.mesh.position.z += p.vz * dtSec;
        p.mesh.rotation.x += dtSec * 3.5;
        p.mesh.rotation.y += dtSec * 2.7;
        const sc = p.startScale + (p.endScale - p.startScale) * t;
        p.mesh.scale.setScalar(sc);
        (p.mesh.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 1 - t);
      }
    }

    for (let i = this.waves.length - 1; i >= 0; i--) {
      const w = this.waves[i]!;
      w.age += dtSec;
      const t = w.age / w.life;
      if (t >= 1) {
        this.scene.remove(w.mesh);
        (w.mesh.material as THREE.Material).dispose();
        this.waves.splice(i, 1);
      } else {
        w.mesh.scale.setScalar(1 + t * w.maxScale);
        (w.mesh.material as THREE.MeshBasicMaterial).opacity = (1 - t) * 0.85;
      }
    }
  }

  dispose(): void {
    for (const { mesh } of [...this.footsteps, ...this.waves, ...this.particles]) {
      this.scene.remove(mesh);
      (mesh.material as THREE.Material).dispose();
    }
    this.footsteps.length = this.waves.length = this.particles.length = 0;
    this.stepGeo.dispose();
    this.stepInk.dispose();
    this.cubeGeo.dispose();
    this.ringGeo.dispose();
  }
}
