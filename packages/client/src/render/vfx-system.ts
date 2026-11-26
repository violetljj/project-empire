import * as THREE from 'three';
import { FogState, MILLI_TILE, type EntityId, type EntityRenderState, type RenderSnapshot } from '@empire/contracts';
import { roleName } from '../app/entity-presentation.js';
import type { IsometricCameraRig } from './camera-rig.js';
import type { FogSubject } from './scenery-fog.js';

export interface HoverBadgeInfo {
  entityId: EntityId;
  title: string;
  subtitle: string;
  accentColor: string;
}

interface OverlayNode {
  root: THREE.Group;
  entity: EntityRenderState;
  modelHeight: number;
  fog: FogSubject;
}

const PUFF = {
  hearth: { color: 0xd8cfc0, alpha: 0.27, rise: 0.50, life: 1.85, from: 0.48, to: 1.45, aspect: 1.15 },
  ash:    { color: 0xaaa59d, alpha: 0.42, rise: 0.64, life: 1.55, from: 0.72, to: 1.95, aspect: 1.16 },
  soot:   { color: 0x393432, alpha: 0.68, rise: 0.88, life: 1.80, from: 1.05, to: 2.60, aspect: 1.12 },
  flame:  { color: 0xffa32e, alpha: 0.91, rise: 1.27, life: 0.48, from: 1.05, to: 0.18, aspect: 2.25 },
  dust:   { color: 0xa99677, alpha: 0.52, rise: 0.35, life: 1.10, from: 1.75, to: 3.30, aspect: 0.68 },
};
type PuffKind = keyof typeof PUFF;

interface Particle {
  mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
  vx: number;
  vy: number;
  vz: number;
  gravity: number;
  age: number;
  life: number;
  startScale: number;
  endScale: number;
  puff?: PuffKind;
}

interface RingWave {
  mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>;
  age: number;
  life: number;
  maxScale: number;
  realTime?: boolean;
}

export class VfxSystem {
  private readonly particles: Particle[] = [];
  private readonly waves: RingWave[] = [];
  private readonly cubeGeo = new THREE.BoxGeometry(0.14, 0.14, 0.14);
  private readonly puffGeo = new THREE.IcosahedronGeometry(0.15, 0);
  private readonly pulseGeo = new THREE.RingGeometry(0.18, 0.34, 20).rotateX(-Math.PI / 2);
  private readonly arrow = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.45, 5),
    new THREE.MeshStandardMaterial({ color: 0xfde047, emissive: 0x4a3b00 }));
  private readonly boulder = new THREE.Mesh(new THREE.DodecahedronGeometry(0.18),
    new THREE.MeshStandardMaterial({ color: 0x6b7280 }));
  private readonly projectiles = new Map<number, THREE.Mesh>();
  private readonly labels: Array<{ x: number; y: number; z: number; text: string; color: string; age: number }> = [];
  private readonly overlayPoint = new THREE.Vector3();
  private fogGrid?: Uint8Array;
  private mapWidth = 0;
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

  spawnSmokePuff(x: number, y: number, z: number, kind: PuffKind): void {
    if (this.particles.length >= 200) return;
    const style = PUFF[kind];
    const color = kind === 'flame' && Math.random() > 0.5 ? 0xf6641c : style.color;
    const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0, depthWrite: false });
    const mesh = new THREE.Mesh(this.puffGeo, mat);
    mesh.position.set(x, y, z);
    mesh.rotation.y = Math.random() * 6.28;
    this.scene.add(mesh);
    const drift = kind === 'dust' ? 1.1 : 0.18;
    this.particles.push({
      mesh, vx: 0.10 + (Math.random() - 0.5) * drift, vz: (Math.random() - 0.5) * drift,
      vy: style.rise, gravity: 0, age: 0, life: style.life * (0.85 + Math.random() * 0.3),
      startScale: style.from, endScale: style.to, puff: kind,
    });
  }

  syncProjectiles(snapshot: RenderSnapshot): void {
    this.fogGrid = snapshot.fogGrid;
    this.mapWidth = snapshot.mapWidth;
    const visible = new Set<number>();
    for (const shot of snapshot.projectiles) {
      const x = shot.x / MILLI_TILE;
      const z = shot.y / MILLI_TILE;
      if (this.fogGrid[Math.floor(z) * this.mapWidth + Math.floor(x)] !== FogState.VISIBLE) continue;
      visible.add(shot.id);
      let mesh = this.projectiles.get(shot.id);
      if (!mesh) {
        mesh = (shot.kind === 'boulder' ? this.boulder : this.arrow).clone();
        this.projectiles.set(shot.id, mesh);
        this.scene.add(mesh);
      }
      mesh.position.set(x, shot.z / MILLI_TILE, z);
    }
    for (const [id, mesh] of this.projectiles) {
      if (visible.has(id)) continue;
      this.scene.remove(mesh);
      this.projectiles.delete(id);
    }
  }

  spawnOrderPulse(x: number, y: number, z: number, color: number): void {
    const material = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.92, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(this.pulseGeo, material);
    mesh.position.set(x, y, z);
    this.scene.add(mesh);
    this.waves.push({ mesh, age: 0, life: 0.55, maxScale: 2.1, realTime: true });
  }

  spawnFloatingLabel(x: number, y: number, z: number, text: string, color: string): void {
    this.labels.push({ x, y, z, text, color, age: 0 });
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

  /** M4B contract stubs — enriched by TASK-030 with light beams & coin shimmer. */
  spawnMapFlare(wx: number, wy: number, wz: number, colorHex = 0xf6e05e): void {
    this.spawnBurst(wx, wy + 0.3, wz, colorHex, 8, 1.4, 0.9);
  }

  spawnTradeCoins(wx: number, wy: number, wz: number): void {
    this.spawnBurst(wx, wy + 0.4, wz, 0xfacc15, 5, 0.9, 0.6);
  }

  update(dtSec: number, realDt = dtSec): void {
    for (let i = this.labels.length - 1; i >= 0; i--) {
      const label = this.labels[i]!;
      label.age += realDt;
      if (label.age >= 1.35) this.labels.splice(i, 1);
    }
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
        p.mesh.material.dispose();
        this.particles.splice(i, 1);
      } else {
        p.vy -= p.gravity * dtSec;
        p.mesh.position.x += p.vx * dtSec;
        p.mesh.position.y = Math.max(0.1, p.mesh.position.y + p.vy * dtSec);
        p.mesh.position.z += p.vz * dtSec;
        const sc = p.startScale + (p.endScale - p.startScale) * t;
        if (p.puff) {
          const style = PUFF[p.puff];
          const tile = Math.floor(p.mesh.position.z) * this.mapWidth + Math.floor(p.mesh.position.x);
          p.mesh.visible = !this.fogGrid || this.fogGrid[tile] === FogState.VISIBLE;
          p.mesh.scale.set(sc, sc * style.aspect, sc);
          p.mesh.material.opacity = style.alpha * Math.min(1, t * 8) * (1 - t);
        } else {
          p.mesh.rotation.x += dtSec * 3.5;
          p.mesh.rotation.y += dtSec * 2.7;
          p.mesh.scale.setScalar(sc);
          p.mesh.material.opacity = 1 - t;
        }
      }
    }

    for (let i = this.waves.length - 1; i >= 0; i--) {
      const w = this.waves[i]!;
      w.age += w.realTime ? realDt : dtSec;
      const t = w.age / w.life;
      if (t >= 1) {
        this.scene.remove(w.mesh);
        w.mesh.material.dispose();
        this.waves.splice(i, 1);
      } else {
        w.mesh.scale.setScalar(1 + t * w.maxScale);
        w.mesh.material.opacity = (1 - t) * (w.realTime ? 0.9 : 0.85);
      }
    }
  }

  drawOverlay(
    ctx: CanvasRenderingContext2D,
    viewportRect: DOMRect,
    cameraRig: IsometricCameraRig,
    nodes: ReadonlyMap<EntityId, OverlayNode>,
    selectedIds: ReadonlySet<EntityId>,
    hoverBadge?: HoverBadgeInfo | null,
  ): void {
    const { width, height, left, top } = viewportRect;
    const dpr = ctx.canvas.width / Math.max(1, width);
    ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.save();
    ctx.scale(dpr, dpr);
    const tmp = this.overlayPoint;

    for (const [id, node] of nodes) {
      const { entity } = node;
      const isSelected = selectedIds.has(id);
      if (node.fog.state !== FogState.VISIBLE || entity.kind === 'resource') continue;

      const progress = entity.constructionProgress ?? 1;
      const underBuild = entity.kind === 'building' && progress < 1;
      if (!isSelected && !underBuild && entity.hp >= entity.maxHp) continue;

      tmp.copy(node.root.position);
      tmp.y += node.modelHeight * Math.max(0.18, progress) + 0.16;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      const w = entity.kind === 'building' ? 51 : 27;
      const h = entity.kind === 'building' ? 4 : 3;
      const x = Math.round(sp.x - left - w * 0.5);
      const y = Math.round(sp.y - top);
      if (x < -w || x > width || y < 0 || y > height) continue;

      const ratio = underBuild ? progress : Math.max(0, Math.min(1, entity.hp / Math.max(1, entity.maxHp)));
      ctx.fillStyle = 'rgba(25, 33, 28, 0.94)';
      ctx.fillRect(x - 2, y - 1, w + 4, h + 2);
      ctx.fillStyle = underBuild ? '#e5bc6c' : ratio < 0.28 ? '#df8065'
        : ratio < 0.55 ? '#dfbc65' : entity.ownerId === 0 ? '#b5d29c' : '#d98d79';
      ctx.fillRect(x, y, Math.round(w * ratio), h);
      ctx.fillStyle = 'rgba(255, 244, 201, 0.42)';
      ctx.fillRect(x, y, Math.round(w * ratio), 1);
      if (entity.kind === 'building') {
        ctx.fillStyle = 'rgba(34, 42, 34, 0.58)';
        for (let j = 1; j < 4; j++) ctx.fillRect(x + Math.round(w * j / 4), y + 1, 1, h - 1);
      }
      ctx.fillStyle = '#beab7d';
      ctx.fillRect(x - 2, y, 1, h);
      ctx.fillRect(x + w + 1, y, 1, h);
    }

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 13px Georgia, "Microsoft YaHei", sans-serif';
    for (const lbl of this.labels) {
      const t = lbl.age / 1.35;
      tmp.set(lbl.x, lbl.y + t * 1.15, lbl.z);
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      ctx.globalAlpha = Math.max(0, 1 - t * t);
      ctx.lineWidth = 2.6;
      ctx.strokeStyle = '#273027';
      ctx.strokeText(lbl.text, sp.x - left, sp.y - top);
      ctx.fillStyle = lbl.color;
      ctx.fillText(lbl.text, sp.x - left, sp.y - top);
    }
    ctx.globalAlpha = 1;

    const hovered = hoverBadge && nodes.get(hoverBadge.entityId);
    if (hoverBadge && hovered?.root.visible) {
      tmp.copy(hovered.root.position);
      tmp.y += hovered.modelHeight * Math.max(0.18, hovered.entity.constructionProgress ?? 1) + 0.18;
      const sp = cameraRig.projectWorldToScreen(tmp, viewportRect);
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      const titleWidth = ctx.measureText(hoverBadge.title).width;
      const subtitle = hovered.entity.defId === 'villager' && hovered.entity.ownerId > 0
        ? `${roleName(undefined, hovered.entity)} · ${hoverBadge.subtitle}`
        : hoverBadge.subtitle;
      ctx.font = '11px "Microsoft YaHei", sans-serif';
      const detailWidth = subtitle ? ctx.measureText(subtitle).width + 9 : 0;
      const w = Math.ceil(titleWidth + detailWidth + 25);
      const x = Math.round(Math.max(6, Math.min(width - w - 6, sp.x - left - w / 2)));
      const y = Math.round(Math.max(42, Math.min(height - 32, sp.y - top - 32)));
      ctx.fillStyle = 'rgba(19, 34, 30, 0.96)';
      ctx.fillRect(x, y, w, 23);
      ctx.strokeStyle = '#8f805e';
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, 22);
      ctx.fillStyle = hoverBadge.accentColor;
      ctx.fillRect(x + 3, y + 4, 2, 15);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#f7eac5';
      ctx.font = 'bold 13px "Songti SC", SimSun, serif';
      ctx.fillText(hoverBadge.title, x + 11, y + 12);
      if (subtitle) {
        ctx.font = '11px "Microsoft YaHei", sans-serif';
        ctx.fillStyle = '#c8cbb6';
        ctx.fillText(subtitle, x + 20 + titleWidth, y + 12);
      }
    }
    ctx.restore();
  }

  dispose(): void {
    for (const mesh of this.projectiles.values()) this.scene.remove(mesh);
    this.projectiles.clear();
    for (const template of [this.arrow, this.boulder]) {
      template.material.dispose();
      template.geometry.dispose();
    }
    this.labels.length = 0;
    for (const { mesh } of [...this.footsteps, ...this.waves, ...this.particles]) {
      this.scene.remove(mesh);
      (mesh.material as THREE.Material).dispose();
    }
    this.footsteps.length = this.waves.length = this.particles.length = 0;
    this.stepGeo.dispose();
    this.stepInk.dispose();
    this.cubeGeo.dispose();
    this.ringGeo.dispose();
    this.puffGeo.dispose();
    this.pulseGeo.dispose();
  }
}
