import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import { EntitySurface, hitFlashDuration, surfaceOrigins } from './entity-death-fx.js';
import type { FogSubject } from './scenery-fog.js';
import type { SurfaceMaterialPool } from './surface-material-pool.js';

const white = new THREE.Color(1, 1, 1);
const buildingFlashCooldownMs = 450;

/** Return a healed/completed model to shared fog slots. Keep consecutive hits on the same set. */
export class ScenerySurface extends EntitySurface {
  private effect?: EntitySurface;
  private partCount = 0;
  private lastPart?: FogSubject['parts'][number];
  private hitHold = 0;
  private hitKind: EntityRenderState['kind'] = 'unit';
  private nextBuildingHit = -Infinity;
  private tintColor: THREE.Color = white;
  private clipPlane: THREE.Plane | null = null;
  private readonly constructionDust = { value: 0 };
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
      if (this.clipPlane) this.finishConstructionMaterials();
      if (this.hitHold > 0) {
        next.hit(this.hitKind);
        next.frame(hitFlashDuration(this.hitKind) - this.hitHold);
      }
      next.fade(this.alpha);
    }
    return next;
  }

  private releaseIfIntact(): void {
    if (this.retiring || this.hitHold > 0 || this.tintColor !== white || this.clipPlane || this.alpha < 1) return;
    this.effect?.dispose();
    this.effect = undefined;
  }

  override get active(): boolean {
    if (this.hitHold > 0) return true;
    if (!this.effect) return false;
    const { parts } = this.fog;
    return this.partCount !== parts.length || this.lastPart !== parts[parts.length - 1];
  }

  override hit(kind: EntityRenderState['kind'] = 'unit'): boolean {
    if (kind === 'building') {
      const now = performance.now();
      if (now < this.nextBuildingHit) return false;
      this.nextBuildingHit = now + buildingFlashCooldownMs;
    }
    this.hitKind = kind;
    this.hitHold = hitFlashDuration(kind);
    return this.edit().hit(kind);
  }

  override frame(dt: number): void {
    if (!this.active) return;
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
    if (plane) this.finishConstructionMaterials();
    this.releaseIfIntact();
  }

  setConstructionProgress(progress: number): void {
    this.constructionDust.value = 1 - THREE.MathUtils.smoothstep(progress, .58, 1);
  }

  // The clipping plane already owns both fog slots. Shade the textured albedo
  // (including vertex paint); the GLB's baseColorFactor alone is often white.
  private finishConstructionMaterials(): void {
    const dust = this.constructionDust;
    const slots = new Set<THREE.Material>();
    for (const { lit, remembered } of this.fog.parts) {
      for (const slot of [lit, remembered]) {
        if (Array.isArray(slot)) slot.forEach(material => slots.add(material));
        else slots.add(slot);
      }
    }
    for (const material of slots) {
      const source = surfaceOrigins.get(material);
      if (!source || !(material instanceof THREE.MeshStandardMaterial)) continue;
      material.customProgramCacheKey = () => source.customProgramCacheKey() + '/construction-dust';
      material.onBeforeCompile = (shader, renderer) => {
        source.onBeforeCompile(shader, renderer);
        shader.uniforms.uConstructionDust = dust;
        shader.fragmentShader = 'uniform float uConstructionDust;\n' + shader.fragmentShader
          .replace('#include <alphatest_fragment>', `#include <alphatest_fragment>
            float chalk = dot(diffuseColor.rgb, vec3(.2126, .7152, .0722));
            vec3 unfinished = mix(diffuseColor.rgb, vec3(chalk), .29) * vec3(.62, .52, .41);
            diffuseColor.rgb = mix(diffuseColor.rgb, unfinished,
              uConstructionDust * (.32 + .68 * smoothstep(.055, .6, chalk)));`)
          .replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
            roughnessFactor = mix(roughnessFactor, max(.89, roughnessFactor), uConstructionDust);
            metalnessFactor *= 1. - .68 * uConstructionDust;`)
          .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
            totalEmissiveRadiance *= 1. - .94 * uConstructionDust;`);
      };
      material.needsUpdate = true;
    }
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
    this.hitHold = 0;
  }
}
