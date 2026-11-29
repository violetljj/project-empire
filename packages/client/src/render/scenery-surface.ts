import * as THREE from 'three';
import type { EntityRenderState } from '@empire/contracts';
import { EntitySurface, hitFlashDuration, surfaceOrigins } from './entity-death-fx.js';
import type { FogSubject } from './scenery-fog.js';
import type { SurfaceMaterialPool } from './surface-material-pool.js';

const white = new THREE.Color(1, 1, 1);
const buildingFlashCooldownMs = 450;
const amber = new THREE.Color(0xffc382);
const windowSlots = new WeakMap<THREE.MeshStandardMaterial, THREE.MeshStandardMaterial>();
const isPane = (mat: THREE.Material): mat is THREE.MeshStandardMaterial =>
  mat instanceof THREE.MeshStandardMaterial && /window|glass/i.test(mat.name);

const leafName = /foliage|leaves|needles|fronds|canopy|crown|leaf/i;
function softenFoliage(fog: FogSubject): void {
  let unbound: Set<THREE.MeshStandardMaterial> | undefined;
  const isLeaf = (m: THREE.Material): m is THREE.MeshStandardMaterial =>
    m instanceof THREE.MeshStandardMaterial && leafName.test(m.name);
  function soften(m: THREE.Material): void {
    if (!isLeaf(m)) return;
    m.roughness = Math.max(.93, m.roughness);
    m.envMapIntensity = Math.min(.45, m.envMapIntensity);
    if (!m.envMap) (unbound ??= new Set()).add(m);
  }
  for (const part of fog.parts) {
    if (Array.isArray(part.lit) ? !part.lit.some(isLeaf) : !isLeaf(part.lit)) continue;
    for (const slot of [part.lit, part.remembered]) {
      if (Array.isArray(slot)) slot.forEach(soften);
      else soften(slot);
    }
  }
  if (!unbound) return;
  // Three uses scene.environmentIntensity for an implicit PMREM. Bind the same
  // texture to the shared leaf slots so their own intensity reaches the GPU.
  let root = fog.root;
  while (root.parent && !(root.parent instanceof THREE.Scene)) root = root.parent;
  const bind = () => {
    root.removeEventListener('added', bind);
    const scene = root instanceof THREE.Scene ? root : root.parent;
    if (scene instanceof THREE.Scene && scene.environment) {
      for (const material of unbound!) material.envMap = scene.environment;
    }
  };
  if (root.parent || root instanceof THREE.Scene) bind();
  else root.addEventListener('added', bind);
}

function windowSlot(source: THREE.Material, remembered: boolean): THREE.Material {
  if (!isPane(source)) return source;
  const cached = windowSlots.get(source);
  if (cached) return cached;
  // Keep each fog/ground variant and its shader key. All instances of this pane share one uniform set.
  const pane = source.clone();
  pane.onBeforeCompile = source.onBeforeCompile;
  pane.customProgramCacheKey = source.customProgramCacheKey;
  pane.onBeforeRender = source.onBeforeRender;
  const authoredLamp = source.emissive.r > source.emissive.b && source.emissive.r * source.emissiveIntensity > .025;
  pane.emissive.copy(amber);
  // Previously dark glass stays below the selective-bloom lamp threshold (no additional mask draw).
  pane.emissiveIntensity = remembered ? 0 : authoredLamp ? .20 : .022;
  windowSlots.set(source, pane);
  source.addEventListener('dispose', () => { pane.dispose(); windowSlots.delete(source); });
  return pane;
}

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

  constructor(private readonly fog: FogSubject, pool?: SurfaceMaterialPool) {
    super(fog, pool);
    // On slopes the foundation wraps the GLB in an assembly. Ships can use the same authored panes.
    if (fog.root.userData.shaderWarmupKind !== 'building' &&
        !fog.root.children.some(child => child.userData.shaderWarmupKind === 'building')) {
      if (fog.root.userData.shaderWarmupKind !== 'unit') softenFoliage(fog);
      return;
    }
    for (const part of fog.parts) {
      if (Array.isArray(part.lit) ? !part.lit.some(isPane) : !isPane(part.lit)) continue;
      const selected = part.mesh.material === part.remembered;
      part.lit = Array.isArray(part.lit) ? part.lit.map(m => windowSlot(m, false)) : windowSlot(part.lit, false);
      part.remembered = Array.isArray(part.remembered) ? part.remembered.map(m => windowSlot(m, true)) : windowSlot(part.remembered, true);
      part.mesh.material = selected ? part.remembered : part.lit;
    }
  }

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
        shader.uniforms.uClosedWindow = { value: isPane(material) ? 1 : 0 };
        shader.fragmentShader = 'uniform float uConstructionDust, uClosedWindow;\n' + shader.fragmentShader
          .replace('#include <alphatest_fragment>', `#include <alphatest_fragment>
            float chalk = dot(diffuseColor.rgb, vec3(.2126, .7152, .0722));
            vec3 unfinished = mix(diffuseColor.rgb, vec3(chalk), .29) * vec3(.62, .52, .41);
            diffuseColor.rgb = mix(diffuseColor.rgb, unfinished,
              uConstructionDust * (.32 + .68 * smoothstep(.055, .6, chalk)));`)
          .replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
            roughnessFactor = mix(roughnessFactor, max(.89, roughnessFactor), uConstructionDust);
            metalnessFactor *= 1. - .68 * uConstructionDust;`)
          .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
            totalEmissiveRadiance *= 1. - max(.94 * uConstructionDust, uClosedWindow);`);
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
