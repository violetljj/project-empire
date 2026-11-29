import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { EntityRenderState } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import type { EntitySurface } from './entity-death-fx.js';
import type { VfxSystem } from './vfx-system.js';
import { isModelMesh } from '../assets/model-nodes.js';
import { isTreeResource } from './cultural-scenery.js';
import { markResourceShadowGeometry } from './shadow-geometry.js';
import { StumpVisual } from './stump-batch.js';
import { TimberPileBatch } from './timber-pile-batch.js';

const treeLeaves: Record<string, number> = { oak_tree: 0x83994e, pine_tree: 0x2f855a, palm_tree: 0x768357,
  bamboo_grove: 0x819d51, sakura_tree: 0xffc7cf };
const mines = new Set(['gold_mine', 'stone_mine', 'rich_gold_mine', 'rich_stone_mine']);
const up = new THREE.Vector3(0, 1, 0);
const fallDuration = .65;
const woodColors = {
  log: [0x725337, 0xc5945e, 0xb57e4c],
  bamboo: [0x7b8d4f, 0xdac487, 0xa5ae72],
  stump: [0x765338, 0xc8915d, 0x674730],
  cane: [0x718449, 0xdbc891, 0x6e7042],
} as const;

function mergeTimber(parts: THREE.BufferGeometry[]): THREE.BufferGeometry {
  try { return mergeGeometries(parts)!; }
  finally { for (const part of parts) part.dispose(); }
}

export function isBatchableResource(id: string): boolean {
  return isTreeResource(id) || mines.has(id) || id === 'berry_bush';
}

// Parts are shared for the battlefield lifetime, including stumps after their entity exits.
class ResourceArt {
  readonly chip = new THREE.IcosahedronGeometry(1, 0);
  private readonly timber = new THREE.CylinderGeometry(.91, 1, 1, 8);
  private readonly wood = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .91, flatShading: true });
  private readonly coloredTimber = new Map<readonly number[], THREE.BufferGeometry>();
  private readonly pigments = new Map<number, THREE.MeshStandardMaterial>();
  private readonly clipped = new Map<THREE.BufferGeometry, Map<number, THREE.BufferGeometry>>();
  private bambooStump?: THREE.BufferGeometry;

  part(shape: THREE.BufferGeometry, pigment: number | number[]): THREE.Mesh {
    const ink = (color: number) => {
      let mat = this.pigments.get(color);
      if (!mat) this.pigments.set(color, mat = new THREE.MeshStandardMaterial({ color, roughness: .91, flatShading: true }));
      return mat;
    };
    const part = new THREE.Mesh(shape, Array.isArray(pigment) ? pigment.map(ink) : ink(pigment));
    part.castShadow = part.receiveShadow = true;
    return part;
  }

  private timberTemplate(palette: readonly number[]): THREE.BufferGeometry {
    let template = this.coloredTimber.get(palette);
    if (!template) {
      template = this.timber.toNonIndexed();
      const colors = new Float32Array(template.getAttribute('position').count * 3);
      for (const group of template.groups) {
        const color = new THREE.Color(palette[group.materialIndex ?? 0]);
        for (let i = group.start; i < group.start + group.count; i++) color.toArray(colors, i * 3);
      }
      template.clearGroups();
      template.setAttribute('color', new THREE.BufferAttribute(colors, 3));
      this.coloredTimber.set(palette, template);
    }
    return template;
  }

  bakeTimber(palette: readonly number[], pose: THREE.Object3D): THREE.BufferGeometry {
    pose.updateMatrix();
    return this.timberTemplate(palette).clone().applyMatrix4(pose.matrix);
  }

  timberMesh(geometry: THREE.BufferGeometry, castShadow: boolean): THREE.Mesh {
    const mesh = new THREE.Mesh(geometry, this.wood);
    mesh.castShadow = castShadow;
    mesh.receiveShadow = true;
    return mesh;
  }

  stump(bamboo: boolean): THREE.Mesh {
    if (!bamboo) {
      const stump = this.timberMesh(this.timberTemplate(woodColors.stump), false);
      stump.scale.set(.16,.21,.16);
      stump.position.y = .1;
      return stump;
    }
    if (!this.bambooStump) {
      const pose = new THREE.Object3D(), canes: THREE.BufferGeometry[] = [];
      for (let i = 0; i < 6; i++) {
        const height = .10 + (i % 3) * .045, angle = i * 2.4;
        pose.scale.set(.036, height, .036);
        pose.position.set(.17 * Math.sin(angle), height / 2, .17 * Math.cos(angle));
        canes.push(this.bakeTimber(woodColors.cane, pose));
      }
      this.bambooStump = mergeTimber(canes);
    }
    return this.timberMesh(this.bambooStump, false);
  }

  // Older GLBs bake berries, leaves and bark into a single painted primitive.
  // Only remove coloured triangles in harvested sectors; preserve twigs, roots and green stems.
  harvest(full: THREE.BufferGeometry, step: number, berries: boolean): THREE.BufferGeometry {
    if (!step || !full.hasAttribute('color') || full.groups.length) return full;
    let phases = this.clipped.get(full);
    if (!phases) this.clipped.set(full, phases = new Map());
    const cached = phases.get(step);
    if (cached) return cached;
    const color = full.getAttribute('color'), pos = full.getAttribute('position');
    const indices: number[] = [], index = full.index;
    for (let i = 0; i < (index?.count ?? pos.count); i += 3) {
      const a = index ? index.getX(i) : i, b = index ? index.getX(i+1) : i+1, c = index ? index.getX(i+2) : i+2;
      const r = color.getX(a), g = color.getY(a), blue = color.getZ(a);
      const painted = berries ? r > g*2.4 && blue > g*.87 : g > r*.91 && g > blue*1.14;
      const x = pos.getX(a)+pos.getX(b)+pos.getX(c), z = pos.getZ(a)+pos.getZ(b)+pos.getZ(c);
      const sector = Math.floor((Math.atan2(z,x)+Math.PI) * (2/Math.PI)) % 4;
      if (!painted || sector >= step) indices.push(a,b,c);
    }
    const cut = full.clone();
    cut.setIndex(indices);
    phases.set(step, cut);
    return cut;
  }

  dispose(): void {
    for (const phases of this.clipped.values()) for (const geometry of phases.values()) geometry.dispose();
    for (const material of this.pigments.values()) material.dispose();
    for (const geometry of this.coloredTimber.values()) geometry.dispose();
    this.bambooStump?.dispose();
    this.wood.dispose();
    this.timber.dispose(); this.chip.dispose();
  }
}
const artByScene = new WeakMap<VfxSystem, ResourceArt>();
export class ResourceVisual {
  static supports(id: string): boolean {
    return isTreeResource(id) || mines.has(id) || ['berry_bush','farm','sheep','deer'].includes(id);
  }
  static disposeShared(vfx: VfxSystem): void { artByScene.get(vfx)?.dispose(); artByScene.delete(vfx); }
  readonly isAnimal: boolean;
  isFelled = false;
  private readonly id: string;
  private readonly tree: boolean;
  private readonly art: ResourceArt;
  private readonly phase: number;
  private readonly size = new THREE.Vector3();
  private readonly windBounds?: THREE.Sphere;
  private readonly meshes: { mesh: THREE.Mesh; full: THREE.BufferGeometry }[] = [];
  private readonly tiers: THREE.Object3D[] = [];
  private readonly crown: { part: THREE.Object3D; restZ: number; flex: number }[] = [];
  private readonly debris = new THREE.Group();
  private logPile?: THREE.Mesh;
  private timber?: { batch: TimberPileBatch; anchor: THREE.Object3D };
  private readonly direction = new THREE.Vector3();
  private readonly blow = new THREE.Vector3();
  private readonly axis = new THREE.Vector3();
  private readonly point = new THREE.Vector3();
  private readonly rest = new THREE.Quaternion();
  private readonly rotation = new THREE.Quaternion();
  private readonly tint = new THREE.Color();
  private readonly floorY: number;
  private initial: number;
  private ratio = 1;
  private step = -1;
  private fallTime = 0;
  private fallAngle = Math.PI/2;
  private shake = 0;
  private seen = false;
  private staticPose = false;
  private stump: THREE.Object3D | null = null;

  constructor(entity: EntityRenderState, private readonly root: THREE.Group, private readonly model: THREE.Group,
    private readonly assets: AssetManager, private readonly vfx: VfxSystem, private readonly surface: EntitySurface,
    private readonly heightAt: (x: number,z: number) => number, private readonly cameraFrustum: THREE.Frustum) {
    this.id = entity.defId;
    this.tree = isTreeResource(this.id);
    this.isAnimal = this.id === 'sheep' || this.id === 'deer';
    this.initial = entity.resourceInitial ?? entity.resourceRemaining ?? 1;
    this.phase = entity.id * 2.39996;
    this.direction.set(Math.cos(this.phase),0,Math.sin(this.phase));
    this.blow.copy(this.direction);
    this.floorY = model.position.y;
    this.art = artByScene.get(vfx) ?? new ResourceArt();
    artByScene.set(vfx,this.art);
    const yaw = model.rotation.y;
    if (this.isAnimal) model.rotation.y = 0; // Measure the flank in model space at every heading.
    model.updateWorldMatrix(true, false);
    const bounds = new THREE.Box3().setFromObject(model);
    bounds.getSize(this.size);
    if (this.tree || this.id === 'berry_bush') {
      this.windBounds = bounds.getBoundingSphere(new THREE.Sphere());
      this.windBounds.radius += .06 * this.size.y;
    }
    if (this.isAnimal) model.rotation.y = yaw;
    model.traverse(part => {
      if (isModelMesh(part)) {
        if (isBatchableResource(this.id)) markResourceShadowGeometry(part);
        this.meshes.push({ mesh: part, full: part.geometry });
      }
      if (/^(?:Ore_Tier_|Rock_Tier_|Mineral_Surface_|Berry_Cluster_)\d+/i.test(part.name) || (this.tree && /canopy|crown|frond|blossom|leaf.cluster/i.test(part.name))) {
        // A GLB tier may itself contain named primitives for bark and leaves.
        for (let parent = part.parent; parent && parent !== model; parent = parent.parent) {
          if (this.tiers.includes(parent)) return;
        }
        this.tiers.push(part);
      }
    });
    if (this.id === 'berry_bush' && !this.tiers.length && !this.meshes.some(p => p.full.hasAttribute('color'))) {
      for (let i=0; i<4; i++) {
        const berry = this.art.part(this.art.chip,0xac4152), a = i*Math.PI/2 + this.phase;
        berry.position.set(.32*Math.sin(a),.48,.32*Math.cos(a)); berry.scale.set(.063,.071,.057);
        this.debris.add(berry); this.tiers.push(berry);
      }
    }
    this.tiers.sort((a,b) => a.name.localeCompare(b.name, 'en', { numeric: true }));
    if (this.tree) this.tiers.forEach((part, i) => {
      this.crown.push({ part, restZ: part.rotation.z, flex: .005 + .010 * (i + 1) / this.tiers.length });
    });
    (this.id === 'berry_bush' ? model : root).add(this.debris);
  }

  get batchReady(): boolean { return !this.isFelled && this.step <= 0; }

  get active(): boolean { return this.shake > 0 || (this.isFelled && this.fallTime < fallDuration); }

  useStaticPose(): void { this.staticPose = true; }

  private settleRecoil(): void {
    this.model.rotation.x = this.model.rotation.z = 0;
    for (const branch of this.crown) branch.part.rotation.z = branch.restZ;
  }

  sync(entity: EntityRenderState, visible: boolean, worker?: EntityRenderState): boolean {
    this.debris.visible = visible;
    if (this.stump) {
      this.stump.visible = visible;
      StumpVisual.track(this.stump)?.sync(visible);
    }
    if (!visible) {
      this.seen = false;
      const settle = !this.isFelled && this.staticPose && this.shake > 0;
      this.shake = 0;
      if (settle) {
        this.settleRecoil();
        return true;
      }
      if (!this.isFelled || this.fallTime >= fallDuration) return false;
      this.fallTime = fallDuration;
      this.pose(1);
      if (this.tree && this.step >= 1) this.buckLog();
      return true;
    }
    let changed = false;
    this.initial = entity.resourceInitial ?? Math.max(this.initial, entity.resourceRemaining ?? 0);
    this.ratio = THREE.MathUtils.clamp((entity.resourceRemaining ?? this.initial) / Math.max(1,this.initial),0,1);
    if (!this.isFelled && (this.tree || this.isAnimal) && (entity.resourceFelled || this.ratio < 1)) {
      if (this.tree && worker && (worker.x !== entity.x || worker.y !== entity.y))
        this.blow.copy(this.direction.set(entity.x-worker.x,0,entity.y-worker.y).normalize());
      this.isFelled = true;
      for (const branch of this.crown) branch.part.rotation.z = branch.restZ;
      this.fallTime = this.seen ? 0 : fallDuration;
      this.rest.setFromAxisAngle(up,this.model.rotation.y);
      if (this.isAnimal) this.direction.set(-Math.cos(this.model.rotation.y),0,Math.sin(this.model.rotation.y));
      const reach = Math.max(.2,this.size.y);
      const ground = this.ground(this.direction.x*reach,this.direction.z*reach);
      this.fallAngle = Math.PI*.5 - Math.atan2(ground,reach) - (this.isAnimal ? .06 : 0);
      if (this.tree) this.createStump();
      this.pose(this.fallTime/fallDuration);
      changed = true;
    }
    this.seen = true;
    const steps = this.id === 'farm' ? 32 : mines.has(this.id) ? 6 : this.tree ? 12 : 4;
    const step = Math.min(steps,Math.floor((1-this.ratio)*steps+.00001));
    if (this.step === step) return changed;
    this.step = step;
    if (this.tree && this.isFelled && this.fallTime >= fallDuration && step >= 1) {
      this.buckLog();
      return true;
    }
    if (this.tiers.length) {
      const loss = (1-this.ratio) * (this.tree ? 3 : 1);
      const removed = Math.min(this.tiers.length, Math.floor(loss*this.tiers.length+.00001));
      // The ore asset numbers its surface first; the trees number their crown from the ground up.
      this.tiers.forEach((part,i) => { part.visible = mines.has(this.id) ? i >= removed : i < this.tiers.length-removed; });
    }
    if (this.tree || this.id === 'berry_bush') {
      const berries = !this.tree;
      if (!this.tiers.length) for (const { mesh,full } of this.meshes)
        mesh.geometry = this.art.harvest(full, Math.min(4,step), berries);
    } else if (mines.has(this.id)) {
      if (!this.tiers.length) {
        const y = this.floorY - this.size.y*.095*step;
        if (this.model.position.y !== y) { this.model.position.y = y; changed = true; }
      }
      if (step > 0) { this.quarry(); return true; }
    } else if (this.id === 'farm') this.harvestRows();
    else if (this.isAnimal && step > 0) { this.dressCarcass(); return true; }
    return changed;
  }

  hit(worker: THREE.Vector3): void {
    if (!this.seen) return;
    const {x,y,z} = this.root.position;
    this.blow.set(x-worker.x,0,z-worker.z).normalize();
    if (!this.blow.lengthSq()) this.blow.copy(this.direction);
    if (!this.isFelled) this.direction.copy(this.blow);
    this.shake = .17;
    const p = this.point.set(x-.24*this.blow.x,y+.16,z-.24*this.blow.z);
    if (this.tree) {
      if (this.isFelled) p.addScaledVector(this.direction, this.size.y*Math.max(.12,this.ratio*.68));
      p.y = this.heightAt(p.x,p.z)+.15;
      const leaf = treeLeaves[this.id] ?? 0x83994e;
      const bucked = this.logPile || this.timber;
      if (this.id === 'palm_tree' && !bucked && this.step < 4) this.vfx.spawnWorkBurst(p.x,p.y,p.z,'wood');
      else this.vfx.spawnBurst(p.x,p.y,p.z,0xa77842,3,.69,.39);
      if (!bucked && this.step < 4) {
        this.model.localToWorld(p.set(0,this.size.y*.64/this.model.scale.y,0));
        this.vfx.spawnBurst(p.x,p.y,p.z,this.id === 'palm_tree' ? 0x83994e : leaf,2,.48,.66);
      }
    } else if (mines.has(this.id)) {
      this.vfx.spawnBurst(p.x,p.y,p.z,this.id.endsWith('gold_mine') ? 0xf2c573 : 0x9b8e75,4,.75,.39);
      this.vfx.spawnSmokePuff(p.x,p.y,p.z,'hoof');
    } else if (this.id === 'berry_bush') {
      this.vfx.spawnWorkBurst(p.x,p.y+.1,p.z,'food',true);
      this.vfx.spawnBurst(p.x,p.y+.1,p.z,0x2f855a,2,.45,.42);
    } else if (this.id === 'farm') {
      this.model.worldToLocal(p.copy(worker));
      p.set((this.ratio-.5)*2.6, .20, THREE.MathUtils.clamp(p.z,-1.2,1.2));
      this.model.localToWorld(p);
      this.vfx.spawnWorkBurst(p.x,this.heightAt(p.x,p.z)+.20,p.z,'food');
    }
  }

  frame(dt: number, elapsed: number, visible: boolean, ambientWind = true): boolean {
    if (!visible) return false;
    const wasShaking = this.shake > 0;
    if (!this.isFelled && !wasShaking && (this.staticPose || !this.windBounds || !ambientWind)) return false;
    this.shake = Math.max(0,this.shake-dt);
    const recoil = this.shake > 0 ? Math.sin((.17-this.shake)*72)*this.shake/.17 : 0;
    if (this.isFelled) {
      if (this.fallTime >= fallDuration && !(this.tree && wasShaking)) return false;
      const before = this.fallTime;
      this.fallTime = Math.min(fallDuration,before+dt);
      this.pose(this.fallTime/fallDuration,recoil);
      if (before < fallDuration && this.fallTime === fallDuration) {
        if (this.tree && this.step >= 1) this.buckLog();
        const {x,z} = this.root.position, reach = this.size.y*.70;
        const px = x+this.direction.x*reach, pz = z+this.direction.z*reach;
        this.vfx.spawnSmokePuff(px,this.heightAt(px,pz)+.07,pz,this.tree ? 'dust' : 'hoof');
        if (this.tree) this.vfx.spawnBurst(px,this.heightAt(px,pz)+.10,pz,treeLeaves[this.id] ?? 0x83994e,6,.82,.65);
      }
      return true;
    }
    if (this.staticPose && wasShaking) {
      if (this.shake === 0) {
        this.settleRecoil();
      } else if (mines.has(this.id)) {
        this.model.rotation.x = this.blow.z * recoil * .026;
        this.model.rotation.z = -this.blow.x * recoil * .026;
      } else {
        this.model.rotation.set(this.blow.z * recoil * .056, this.model.rotation.y, -this.blow.x * recoil * .056);
      }
      return true;
    }
    if (wasShaking && mines.has(this.id)) {
      this.model.rotation.x = this.blow.z * recoil * .026;
      this.model.rotation.z = -this.blow.x * recoil * .026;
      return true;
    }
    if (this.windBounds && this.cameraFrustum.intersectsSphere(this.windBounds)) {
      const gust = Math.sin(elapsed*1.3 + this.phase);
      const tip = Math.sin(elapsed*1.67 + this.phase*.71);
      const sway = this.staticPose ? 0 : this.tree ? .009 : .018;
      this.model.rotation.set(sway*gust + this.blow.z*recoil*.056, this.model.rotation.y,
        sway*tip*.45 - this.blow.x*recoil*.056);
      for (const {part, restZ, flex} of this.crown) {
        if (part.visible) part.rotation.z = restZ + (this.staticPose ? 0 : flex * (.7*tip + .3*gust));
      }
      return true;
    }
    return false;
  }

  private ground(x: number,z: number): number {
    return this.heightAt(this.root.position.x+x,this.root.position.z+z)-this.root.position.y;
  }
  private pose(t: number,recoil=0): void {
    const lean = t*t*(2-t);
    this.axis.set(this.direction.z,0,-this.direction.x);
    this.rotation.setFromAxisAngle(this.axis,this.fallAngle*lean);
    this.model.quaternion.copy(this.rotation).multiply(this.rest);
    this.model.position.y = this.floorY + lean*(this.tree ? .13 : this.size.x*.46);
    if (this.tree) {
      this.rotation.setFromAxisAngle(this.axis.set(this.blow.z,0,-this.blow.x),.017*recoil);
      this.model.quaternion.premultiply(this.rotation);
      this.debris.quaternion.copy(this.rotation);
    }
  }
  private createStump(): void {
    const bamboo = this.id === 'bamboo_grove';
    this.stump = (bamboo ? null : this.assets.createPropVisual?.('prop_tree_stump')) ?? this.art.stump(bamboo);
    this.stump.rotation.y = this.phase;
    this.stump.scale.multiply(this.model.scale);
    this.stump.castShadow = false;
    this.root.add(this.stump);
    StumpVisual.track(this.stump)?.sync(true);
  }
  detachStump(depleted = false): THREE.Object3D | null {
    if (!this.stump && depleted && this.tree) this.createStump();
    const stump = this.stump;
    if (!stump) return null;
    this.stump = null;
    stump.updateWorldMatrix(true,false); stump.removeFromParent();
    stump.matrixWorld.decompose(stump.position,stump.quaternion,stump.scale);
    return stump;
  }

  private buckLog(): void {
    for (const {mesh} of this.meshes) mesh.visible = false;
    const length = this.size.y*.86/11, {x,z} = this.direction;
    const bamboo = this.id === 'bamboo_grove';
    const batch = this.timber?.batch ?? TimberPileBatch.acquire(this.debris);
    const parts: THREE.BufferGeometry[] = [], segments: THREE.Matrix4[] = [], pose = new THREE.Object3D();
    for (let i=0; i<12-this.step; i++) {
      const a = .13+i*length, b = a+length, r = this.size.y*(bamboo ? .016 : .068-.003*i);
      const dy = this.ground(x*b,z*b)-this.ground(x*a,z*a);
      pose.scale.set(r,Math.hypot(length,dy),r);
      pose.position.set(x*(a+b)/2,this.ground(x*(a+b)/2,z*(a+b)/2)+r,z*(a+b)/2);
      pose.quaternion.setFromUnitVectors(up,this.point.set(x*length,dy,z*length).normalize());
      if (!batch) parts.push(this.art.bakeTimber(bamboo ? woodColors.bamboo : woodColors.log, pose));
      else {
        pose.updateMatrix();
        segments.push(pose.matrix.clone());
      }
    }
    if (batch) {
      if (!this.timber) {
        const anchor = new THREE.Object3D();
        anchor.name = 'Bucked logs';
        this.debris.add(anchor);
        this.timber = { batch, anchor };
        this.logPile?.geometry.dispose();
        this.logPile?.removeFromParent();
        this.logPile = undefined;
      }
      if (segments.length) batch.set(this.timber.anchor, segments, bamboo);
      else batch.remove(this.timber.anchor);
      return;
    }
    if (!parts.length) {
      this.logPile?.geometry.dispose();
      this.logPile?.removeFromParent();
      this.logPile = undefined;
      return;
    }
    const geometry = mergeTimber(parts);
    if (this.logPile) {
      this.logPile.geometry.dispose();
      this.logPile.geometry = geometry;
    } else {
      this.logPile = this.art.timberMesh(geometry, true);
      this.logPile.name = 'Bucked logs';
      this.debris.add(this.logPile);
    }
  }

  private quarry(): void {
    this.debris.clear();
    const radius = this.size.x*.47;
    for (let i=0; i<3*this.step; i++) {
      const a = this.phase+i*2.4, r = radius*(.86+.21*Math.sin(i*5));
      const x = r*Math.sin(a), z = r*Math.cos(a), h = .035+.018*(i%3);
      const chip = this.art.part(this.art.chip,i%3 === 0 ? 0x6b6459 : 0x504f49);
      chip.position.set(x,this.ground(x,z)+h*.35,z); chip.scale.set(h*1.7,h,h*1.2);
      chip.rotation.y = a; this.debris.add(chip);
    }
    this.surface.setTint(this.tint.setRGB(1-.027*this.step,1-.025*this.step,1-.021*this.step));
  }

  private dressCarcass(): void {
    this.debris.clear();
    this.model.add(this.debris);
    // Attachments inherit the animal's varied scale; these measurements belong in its local frame.
    const h = this.size.y / this.model.scale.y, w = .42*this.size.x / this.model.scale.x, d = .42*this.size.z / this.model.scale.z;
    for (let i=0; i<this.step; i++) {
      const piece = this.art.part(this.art.chip,i === 0 ? 0x653d35 : 0xc2ad89);
      piece.position.set(w*.91,h*(.54+.025*i),d*(i*.24-.45));
      if (!i) piece.scale.set(w*.23,h*.14,d*.57);
      else { piece.scale.set(w*.21,h*.115,d*.044); piece.rotation.x = -.22; }
      this.debris.add(piece);
    }
  }

  private harvestRows(): void {
    const edge = THREE.MathUtils.lerp(1.55,-1.55,this.step/32);
    for (const {mesh,full} of this.meshes) {
      const rows = /wind.bent.rows|awn|wheat|oat|barley/i.test(mesh.name);
      if (!rows && !/farm/i.test(mesh.name)) continue;
      if (!this.step) {
        if (mesh.geometry !== full) mesh.geometry.dispose();
        mesh.geometry = full;
        continue;
      }
      if (mesh.geometry===full) mesh.geometry = full.clone();
      const source = full.getAttribute('position'), pos = mesh.geometry.getAttribute('position');
      const base = full.getAttribute('color'), color = mesh.geometry.getAttribute('color');
      for (let i=0;i<pos.count;i++) {
        const x=source.getX(i), y=source.getY(i), z=source.getZ(i);
        // Older fields have the fence and sheaves in the same primitive as the crop.
        if (!rows && (Math.abs(x)>1.31 || Math.abs(z)>1.31 || (x>.44 && z>.80))) continue;
        const cut = 1-THREE.MathUtils.smoothstep(edge-x,-.11,.11);
        if (y>.118) pos.setY(i,THREE.MathUtils.lerp(y,.091+.017*Math.abs(Math.sin(x*33+z*11)),cut));
        if (color && base) {
          const shade = 1-.26*cut*THREE.MathUtils.smoothstep(this.step,22,32);
          color.setXYZ(i,base.getX(i)*shade,base.getY(i)*shade,base.getZ(i)*shade);
        }
      }
      pos.needsUpdate=true;
      if (color) color.needsUpdate=true;
    }
  }
  dispose(): void {
    if (this.timber) this.timber.batch.remove(this.timber.anchor);
    this.logPile?.geometry.dispose();
    if (this.stump) {
      StumpVisual.untrack(this.stump);
      this.stump.removeFromParent();
    }
    this.debris.removeFromParent();
    for (const {mesh,full} of this.meshes) {
      if (this.id==='farm' && mesh.geometry !== full) mesh.geometry.dispose();
      mesh.geometry=full;
    }
  }
}
