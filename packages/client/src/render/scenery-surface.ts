import * as THREE from 'three';
import { EntitySurface } from './entity-death-fx.js';
import type { FogSubject } from './scenery-fog.js';
import type { SurfaceMaterialPool } from './surface-material-pool.js';

const white = new THREE.Color(1, 1, 1);

/** Return a healed/completed model to shared fog slots. Keep consecutive hits on the same set. */
export class ScenerySurface extends EntitySurface {
  private effect?: EntitySurface;
  private partCount = 0;
  private lastPart?: FogSubject['parts'][number];
  private hitHold = 0;
  private tintColor: THREE.Color = white;
  private clipPlane: THREE.Plane | null = null;
  private alpha = 1;
  private retiring = false;

  constructor(private readonly fog: FogSubject, pool?: SurfaceMaterialPool) { super(fog, pool); }

  private edit(): EntitySurface {
    const parts = this.fog.parts, last = parts[parts.length - 1];
    if (this.effect && this.partCount === parts.length && this.lastPart === last) return this.effect;
    const changed = !!this.effect;
    this.effect?.dispose();
    this.partCount = parts.length;
    this.lastPart = last;
    const next = this.effect = new EntitySurface(this.fog, this.materials);
    if (changed) {
      // Evolution can replace or attach gear while its wearer is charred or flashing.
      next.setTint(this.tintColor);
      next.setClipPlane(this.clipPlane);
      if (this.hitHold > 0) { next.hit(); next.frame(.25 - this.hitHold); }
      next.fade(this.alpha);
    }
    return next;
  }

  private releaseIfIntact(): void {
    if (this.retiring || this.hitHold > 0 || this.tintColor !== white || this.clipPlane || this.alpha < 1) return;
    this.effect?.dispose();
    this.effect = undefined;
  }

  override hit(): void {
    this.hitHold = .25;
    this.edit().hit();
  }

  override frame(dt: number): void {
    if (!this.effect) return;
    this.edit().frame(dt);
    if (this.hitHold <= 0) return;
    this.hitHold -= dt;
    if (this.hitHold <= 0) this.releaseIfIntact();
  }

  override setTint(color: THREE.Color): void {
    if (this.tintColor.equals(color)) return;
    this.tintColor = color.equals(white) ? white : color.clone();
    this.edit().setTint(color);
    this.releaseIfIntact();
  }

  override setClipPlane(plane: THREE.Plane | null): void {
    if (this.clipPlane === plane) return;
    this.clipPlane = plane;
    this.edit().setClipPlane(plane);
    this.releaseIfIntact();
  }

  override fade(opacity: number): void {
    if (this.alpha === opacity) return;
    this.alpha = opacity;
    this.edit().fade(opacity);
    this.releaseIfIntact();
  }

  override prepareFade(compile?: (root: THREE.Object3D) => void): void {
    this.retiring = true;
    this.edit().prepareFade(compile);
  }

  override dispose(): void {
    this.effect?.dispose();
    this.effect = undefined;
  }
}
