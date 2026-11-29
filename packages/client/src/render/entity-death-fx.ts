import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import type { BuildingLifecycleFx } from './building-lifecycle-fx.js';
import type { FogSubject } from './scenery-fog.js';
import type { SurfaceMaterialPool } from './surface-material-pool.js';
import { StumpVisual } from './stump-batch.js';

type SurfaceMaterial = THREE.Material & {
  color?: THREE.Color;
  emissive?: THREE.Color;
  emissiveIntensity?: number;
};
type Slot = THREE.Material | THREE.Material[];
const unitHit = { seconds: .10, color: new THREE.Color(0xf4cf9a), diffuse: .42, emissive: .32 };
const buildingHit = { seconds: .11, color: new THREE.Color(0xdcb27d), diffuse: .16, emissive: .14 };
const hitStyle = (kind: EntityRenderState['kind']) => kind === 'building' ? buildingHit : unitHit;
export const hitFlashDuration = (kind: EntityRenderState['kind']): number => hitStyle(kind).seconds;
// A hit can arrive on the same tick as a model refit. Batch against the shared
// original once its temporary char/flash/clip has cleared.
export const surfaceOrigins = new WeakMap<THREE.Material, THREE.Material>();

/** The fog variants normally belong to the whole scene. Only an altered entity needs its own copies. */
export class EntitySurface {
  private copies?: Map<SurfaceMaterial, SurfaceMaterial>;
  private readonly restore: Array<() => void> = [];
  private readonly tint = new THREE.Color(1, 1, 1);
  private flash = 0;
  private flashStyle = unitHit;
  private opacity = 1;
  private plane: THREE.Plane | null = null;
  private fading = false;
  private fadePrepared = false;

  constructor(private readonly subject: FogSubject | THREE.Object3D, protected readonly materials?: SurfaceMaterialPool) {}

  private cloneSlot(slot: Slot): Slot {
    const copies = this.copies!;
    const own = (source: SurfaceMaterial): SurfaceMaterial => {
      let mat = copies.get(source);
      if (!mat) {
        mat = this.materials?.take(source, this.fadePrepared) ?? source.clone();
        surfaceOrigins.set(mat, source);
        mat.onBeforeCompile = source.onBeforeCompile;
        mat.customProgramCacheKey = source.customProgramCacheKey;
        mat.onBeforeRender = source.onBeforeRender;
        copies.set(source, mat);
      }
      return mat;
    };
    return Array.isArray(slot) ? slot.map(own) : own(slot);
  }

  private ownMaterials(): void {
    if (this.copies) return;
    this.copies = new Map();
    if (this.subject instanceof THREE.Object3D) return;
    const fog = this.subject;
    for (const part of fog.parts) {
      const { lit, remembered } = part;
      part.lit = this.cloneSlot(lit);
      part.remembered = this.cloneSlot(remembered);
      part.mesh.material = fog.state === FogState.EXPLORED ? part.remembered : part.lit;
      this.restore.push(() => {
        part.lit = lit;
        part.remembered = remembered;
        part.mesh.material = fog.state === FogState.EXPLORED ? remembered : lit;
      });
    }
  }

  setTint(color: THREE.Color): void {
    if (this.tint.equals(color)) return;
    this.tint.copy(color);
    this.ownMaterials();
    this.paint();
  }

  setClipPlane(plane: THREE.Plane | null): void {
    if (plane === this.plane) return;
    this.plane = plane;
    this.ownMaterials();
    const planes = plane ? [plane] : null;
    for (const [source, mat] of this.copies!) {
      mat.clippingPlanes = planes ?? source.clippingPlanes;
      mat.clipShadows = plane !== null || source.clipShadows;
      mat.needsUpdate = true;
    }
  }

  get active(): boolean { return this.flash > 0; }

  hit(kind: EntityRenderState['kind'] = 'unit'): boolean {
    this.ownMaterials();
    this.flashStyle = hitStyle(kind);
    this.flash = this.flashStyle.seconds;
    this.paint();
    return true;
  }

  frame(dt: number): void {
    if (this.flash <= 0) return;
    this.flash = Math.max(0, this.flash - dt);
    this.paint();
  }

  /** The fall and linger give the driver time to link the real front/back fade
   * programs before the corpse first needs them. Keep normal depth/opacity until then. */
  prepareFade(compile?: (root: THREE.Object3D) => void): void {
    if (this.fadePrepared) return;
    this.fadePrepared = true;
    this.ownMaterials();
    // Include carried props and role accessories attached after the model entered fog tracking.
    const fog = this.subject instanceof THREE.Object3D ? null : this.subject;
    const tracked = new Set(fog?.parts.map(p => p.mesh));
    const root = this.subject instanceof THREE.Object3D ? this.subject : this.subject.root;
    root.traverse(part => {
      if (!(part instanceof THREE.Mesh) || tracked.has(part)) return;
      const original: Slot = part.material;
      part.material = this.cloneSlot(original);
      this.restore.push(() => { part.material = original; });
    });
    if (compile) {
      this.setFadeMode(true);
      try { compile(root); }
      finally { this.setFadeMode(false); }
    }
  }

  private setFadeMode(on: boolean): void {
    for (const [source, mat] of this.copies!) {
      mat.depthWrite = on ? false : source.depthWrite;
      if (mat.transparent !== (on || source.transparent)) {
        mat.transparent = on || source.transparent;
        mat.needsUpdate = true;
      }
    }
  }

  fade(opacity: number): void {
    if (opacity === this.opacity) return;
    this.opacity = opacity;
    if (!this.fading) {
      this.prepareFade();
      this.fading = true;
      this.setFadeMode(true);
    }
    this.paint();
  }

  private paint(): void {
    const style = this.flashStyle;
    const light = this.flash / style.seconds;
    for (const [source, mat] of this.copies!) {
      if (mat.color && source.color) {
        mat.color.copy(source.color).multiply(this.tint);
        if (light > 0) mat.color.lerp(style.color, light * style.diffuse);
      }
      if (mat.emissive && source.emissive) {
        const intensity = source.emissiveIntensity ?? 1;
        mat.emissive.copy(source.emissive);
        mat.emissiveIntensity = intensity;
        if (light > 0) {
          const glow = light * style.emissive;
          const base = source.emissive.r || source.emissive.g || source.emissive.b ? intensity : 0;
          const total = base + glow;
          mat.emissiveIntensity = total;
          mat.emissive.setRGB((source.emissive.r * base + style.color.r * glow) / total,
            (source.emissive.g * base + style.color.g * glow) / total,
            (source.emissive.b * base + style.color.b * glow) / total);
        }
      }
      mat.opacity = source.opacity * this.opacity;
    }
  }

  dispose(): void {
    for (const restore of this.restore) restore();
    if (this.copies) for (const [source, mat] of this.copies) {
      if (this.materials) this.materials.release(source, mat, this.fadePrepared);
      else mat.dispose();
    }
    this.restore.length = 0;
    this.copies?.clear();
  }
}

interface RetiringVisual {
  root: THREE.Object3D;
  age: number;
  duration: number;
  fade?: PendingFade;
  animate(age: number, dt: number): void;
  cleanup(): void;
}

interface PendingFade { surface: EntitySurface; ready?: () => boolean }

export class EntityDeathFx {
  private readonly retiring: RetiringVisual[] = [];
  private readonly pending = new Set<PendingFade>();
  private cancelIdle?: () => void;

  constructor(private readonly compileFade?: (root: THREE.Object3D) => () => boolean,
    private readonly materials?: SurfaceMaterialPool) {}

  private queueFade(surface: EntitySurface): PendingFade | undefined {
    if (!this.compileFade) return;
    const job: PendingFade = { surface };
    this.pending.add(job);
    return job;
  }

  // Admit at most one corpse per displayed frame. A busy driver can finish after
  // the corpse expires: continue its sink normally without ever drawing an unlinked variant.
  private scheduleFade(): void {
    if (!this.pending.size || this.cancelIdle) return;
    const run = (deadline?: IdleDeadline) => {
      this.cancelIdle = undefined;
      const job = this.pending.values().next().value;
      if (!job || (deadline && deadline.timeRemaining() < 2)) return;
      this.pending.delete(job);
      job.surface.prepareFade(root => { job.ready = this.compileFade!(root); });
    };
    if (typeof requestIdleCallback === 'function') {
      const id = requestIdleCallback(run);
      this.cancelIdle = () => cancelIdleCallback(id);
    } else {
      const id = setTimeout(run, 0);
      this.cancelIdle = () => clearTimeout(id);
    }
  }

  startUnit(root: THREE.Group, model: THREE.Group, mixer: THREE.AnimationMixer | null,
    death: THREE.AnimationAction | undefined, surface: EntitySurface, cleanup: () => void): void {
    const ground = root.position.y;
    const tilt = model.rotation.z;
    const fallTime = death ? THREE.MathUtils.clamp(death.getClip().duration, 0.9, 2.2) : 1.15;
    const lingerTime = 1.6;
    const fadeTime = 0.8;
    const fadeStart = fallTime + lingerTime;
    const fade = this.queueFade(surface);
    mixer?.stopAllAction();
    if (death) {
      death.reset().setLoop(THREE.LoopOnce, 1).setEffectiveTimeScale(1);
      death.clampWhenFinished = true;
      death.play();
    }
    this.retiring.push({
      root, age: 0, duration: fadeStart + fadeTime, cleanup, fade,
      animate(age, dt) {
        surface.frame(dt);
        if (death) mixer?.update(dt);
        else model.rotation.z = tilt + THREE.MathUtils.smoothstep(age, 0, fallTime) * 1.47;
        if (age > fadeStart) {
          const sink = THREE.MathUtils.smoothstep(age, fadeStart, fadeStart + fadeTime);
          root.position.y = ground - sink * 0.65;
          if (!fade || fade.ready?.()) surface.fade(1 - sink);
        }
      },
    });
  }

  startBuilding(root: THREE.Group, building: BuildingLifecycleFx, cleanup: () => void): void {
    building.startCollapse();
    this.retiring.push({ root, age: 0, duration: 1.2, cleanup,
      animate: age => building.collapse(age / 1.2),
    });
  }

  addStump(stump: THREE.Object3D, cleanup?: () => void): void {
    const visual = StumpVisual.track(stump);
    // Scene stumps sink through terrain. Preserve the fade path for detached FX callers.
    const surface = !stump.parent ? new EntitySurface(stump, this.materials) : undefined;
    const fade = surface ? this.queueFade(surface) : undefined;
    const ground = stump.position.y;
    const top = new THREE.Box3().setFromObject(stump).max.y;
    const depth = Number.isFinite(top) ? Math.max(.05, top - ground + .04) : .5;
    let visible: boolean | undefined;
    this.retiring.push({
      root: stump, age: 0, duration: 4, fade,
      animate: age => {
        if (age > 3) {
          const sink = THREE.MathUtils.smoothstep(age, 3, 4);
          if (surface && (!fade || fade.ready?.())) surface.fade(1 - sink);
          else stump.position.y = ground - sink * depth;
        }
        if (age < 4 && (stump.visible !== visible || (age > 3 && stump.visible))) {
          visible = stump.visible;
          visual?.sync(visible);
        }
      },
      cleanup: () => {
        StumpVisual.untrack(stump);
        surface?.dispose();
        cleanup?.();
      },
    });
  }

  update(dt: number, grid: Uint8Array, mapWidth: number): void {
    for (let i = this.retiring.length - 1; i >= 0; i--) {
      const fx = this.retiring[i]!;
      const { x, z } = fx.root.position;
      fx.root.visible = grid[Math.floor(z) * mapWidth + Math.floor(x)] === FogState.VISIBLE;
      fx.age = Math.min(fx.duration, fx.age + dt);
      fx.animate(fx.age, dt);
      if (fx.age >= fx.duration) {
        if (fx.fade) this.pending.delete(fx.fade);
        fx.root.removeFromParent();
        fx.cleanup();
        this.retiring.splice(i, 1);
      }
    }
    this.scheduleFade();
  }

  dispose(): void {
    this.cancelIdle?.();
    this.cancelIdle = undefined;
    this.pending.clear();
    for (const fx of this.retiring) {
      fx.root.removeFromParent();
      fx.cleanup();
    }
    this.retiring.length = 0;
  }
}
