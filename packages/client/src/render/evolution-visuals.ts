import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { ArchStyleId, EntityDef, EntityRenderState } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';
import { SceneryFog, type FogSubject } from './scenery-fog.js';
import type { PostFx } from './post-fx.js';
import type { VfxSystem } from './vfx-system.js';

import { buildingFamily, stampBuilding, BUILDING_PALETTES, type BuildingFamily } from './evolution-buildings.js';
import { stampUnit, unitFamily, type UnitFamily, type Shape, type Ink, type Socket, type Stamp } from './evolution-kits.js';
import { sockets, type Anchor } from './evolution-anchors.js';
import { EvolutionTiers } from './evolution-tiers.js';
import { overviewEquipment } from './evolution-model.js';

type Family = BuildingFamily | UnitFamily;
type Placement = [shape: Shape, x: number, y: number, z: number, w: number, h: number, d: number, tilt: number];
interface Batch { socket: Socket; ink: Ink; geometry: THREE.BufferGeometry; transform?: THREE.Matrix4 }

function outlined(points: number[][]): THREE.BufferGeometry {
  const path = new THREE.Shape(points.map(([x, y]) => new THREE.Vector2(x!, y!)));
  return new THREE.ExtrudeGeometry(path, { depth: 1, bevelEnabled: false }).translate(0, 0, -.5);
}

/** Steel and leather use the same mapless fog shader and differ only in uniform values. */
export function createUnitGearProgramProbe() {
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: true });
  const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshStandardMaterial();
  const mesh = new THREE.Mesh(geometry, ink);
  mesh.receiveShadow = true;
  fog.track(mesh, -1);
  return { mesh, dispose() { fog.dispose(); ink.dispose(); geometry.dispose(); texture.dispose(); } };
}

/** Batched geometry is shared across both armies, including teams with different banner colours. */
export class EvolutionVisuals {
  readonly gilding = new THREE.ShaderMaterial({
    uniforms: { sweep: { value: 0 }, base: { value: 0 }, height: { value: 1 } },
    vertexShader: `
      varying float worldY;
      void main() {
        vec4 p = modelMatrix * vec4(position + normal * .012, 1.);
        worldY = p.y;
        gl_Position = projectionMatrix * viewMatrix * p;
      }`,
    fragmentShader: `
      varying float worldY;
      uniform float sweep, base, height;
      void main() {
        float y = (worldY - base) / height;
        float beam = 1. - smoothstep(.015, .20, abs(y - mix(-.15, 1.18, sweep)));
        gl_FragColor = vec4(1., .67 + .18 * beam, .23, beam * sin(3.14159 * sweep) * .68);
      }`,
    transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1,
    polygonOffsetUnits: -1, blending: THREE.AdditiveBlending,
  });
  private readonly materials = new Map<string, THREE.MeshStandardMaterial>();
  private readonly forms: Record<Shape, THREE.BufferGeometry> = {
    box: new THREE.BoxGeometry(), orb: new THREE.SphereGeometry(.5,10,6), shaft: new THREE.CylinderGeometry(.5,.5,1,8),
    spire: new THREE.ConeGeometry(.5,1,8), pennant: outlined([[0,0],[1,-.28],[0,-1]]),
    banner: outlined([[-.5,0],[.5,0],[.47,-1],[0,-.72],[-.47,-1]]),
    cape: outlined([[-.31,0],[.31,0],[.5,-.84],[.24,-1],[0,-.92],[-.31,-.99],[-.5,-.82]]),
    eagle: outlined([[-.5,.48],[-.23,.26],[-.09,.22],[-.02,.39],[.13,.37],[.21,.23],[.09,.24],[.12,.12],[.5,.48],[.40,.05],[.22,-.13],[.06,-.16],[.14,-.43],[0,-.32],[-.14,-.43],[-.06,-.15],[-.29,-.10],[-.43,.09]]),
  };
  private readonly kits = new Map<string, Batch[]>();
  private readonly baked = new Map<string, THREE.BufferGeometry>();
  readonly tiers: EvolutionTiers;

  constructor(private readonly registry: ContentRegistry, private readonly assets: AssetManager,
    readonly fog: SceneryFog, readonly post: PostFx, readonly vfx: VfxSystem) {
    this.tiers = new EvolutionTiers(registry);
  }

  attach(entity: EntityRenderState, model: THREE.Group, bounds: THREE.Box3, colorIndex: number, fog: FogSubject): EvolutionRig | undefined {
    if (entity.ownerId < 0 || bounds.isEmpty()) return;
    const def = this.registry.entities.get(entity.defId);
    if (!def) return;
    const family = entity.kind === 'building' ? buildingFamily(def) : entity.kind === 'unit' ? unitFamily(def) : undefined;
    if (!family) return;
    const localBox = bounds.clone().applyMatrix4(model.matrix.clone().invert());
    return new EvolutionRig(this, family, def, model, localBox, this.assets.getTeamMaterial(colorIndex), fog);
  }

  private ink(ink: Exclude<Ink, 'team'>, style: ArchStyleId): THREE.MeshStandardMaterial {
    const palette = BUILDING_PALETTES[style];
    const pigment = { steel: 0xc8d1d2, iron: 0x484744, leather: 0x87502c, lamp: 0xffd68b, ...palette }[ink];
    const key = ink + pigment;
    let material = this.materials.get(key);
    if (!material) {
      const polished = ink === 'steel' || ink === 'gold' || ink === 'bronze' || ink === 'iron';
      material = new THREE.MeshStandardMaterial({
        name: 'Evolution ' + ink, color: pigment, metalness: polished ? .65 : 0,
        roughness: polished ? .34 : ink === 'marble' ? .57 : .86,
        emissive: ink === 'lamp' ? 0xffac45 : 0, emissiveIntensity: ink === 'lamp' ? 1.1 : 0,
      });
      this.materials.set(key, material);
    }
    return material;
  }

  fit(family: Family, tier: number, entity: EntityRenderState, team: THREE.Material, anchors: Map<Socket,Anchor>,
    model?: THREE.Group): THREE.Group[] {
    const architecture = entity.kind === 'building';
    const style = architecture ? entity.archStyle : 'generic';
    const key = family + '/' + tier + '/' + style;
    let batches = this.kits.get(key);
    if (!batches) {
      const parts = new Map<Socket, Map<Ink, Placement[]>>();
      const stamp: Stamp = (shape,ink,x,y,z,w,h,d,socket='body',tilt=0) => {
        let byInk = parts.get(socket);
        if (!byInk) parts.set(socket, byInk = new Map());
        const pieces = byInk.get(ink);
        const placement: Placement = [shape, x, y, z, w, h, d, tilt];
        if (pieces) pieces.push(placement); else byInk.set(ink, [placement]);
      };
      if (architecture) stampBuilding(stamp, family as BuildingFamily, tier, style);
      else stampUnit(stamp, family as UnitFamily, tier);
      batches = [];
      for (const [socket, mats] of parts) for (const [ink, pieces] of mats) {
        // Keep steel and leather on shared shapes across sockets, tiers and units.
        // Each piece keeps its exact fit, including the socket's animated transform.
        if (ink === 'lamp' || (!architecture || pieces.length === 1) && (ink === 'steel' || ink === 'leather')) {
          for (const piece of pieces) {
            const [shape, x, y, z, w, h, d, tilt] = piece;
            if (shape === 'cape') {
              batches.push({ socket, ink, geometry: this.bake([piece]) });
              continue;
            }
            const transform = new THREE.Matrix4().makeRotationZ(tilt).scale(new THREE.Vector3(w, h, d)).setPosition(x, y, z);
            batches.push({ socket, ink, geometry: this.forms[shape], transform });
          }
        } else batches.push({ socket, ink, geometry: this.bake(pieces) });
      }
      this.kits.set(key,batches);
    }
    const nodes = new Map<Socket,THREE.Group>();
    for (const {socket, ink, geometry, transform} of batches) {
      let group = nodes.get(socket);
      if (!group) {
        group = new THREE.Group();
        group.name = 'Evolution_'+socket;
        const anchor = anchors.get(socket)!;
        // Keep even the shear from a nonuniformly scaled bone. Only the parent animates.
        group.matrix.copy(anchor.matrix);
        group.matrixAutoUpdate = false;
        anchor.parent.add(group);
        nodes.set(socket,group);
      }
      const mesh = new THREE.Mesh(geometry, ink === 'team' ? team : this.ink(ink, style));
      mesh.matrixAutoUpdate = false;
      if (transform) mesh.matrix.copy(transform);
      if (model && !architecture && ink !== 'team') {
        // Measure the actual fitted piece in tiles, including bone and socket scale.
        // Keep long standards and broad capes even when their material is thin.
        if (!geometry.boundingBox) geometry.computeBoundingBox();
        const pose = new THREE.Matrix4().multiplyMatrices(group.parent!.matrixWorld, group.matrix).multiply(mesh.matrix);
        const extent = geometry.boundingBox!.clone().applyMatrix4(pose).getSize(new THREE.Vector3());
        const sides = [extent.x, extent.y, extent.z].sort((a, b) => a - b);
        if (sides[1]! <= .095 && sides[2]! <= .23) {
          let authored = true;
          Object.defineProperty(mesh, 'visible', { configurable: true, get: () => authored && !overviewEquipment(model),
            set: (value: boolean) => { authored = value; } });
        }
      }
      // Gear receives the figure's shadow; tiny rivets need no shadow-map draws.
      mesh.receiveShadow = true;
      group.add(mesh);
    }
    return [...nodes.values()];
  }

  private bake(placements: Placement[]): THREE.BufferGeometry {
    // Unchanged accessories share geometry across tiers and styles.
    const key = JSON.stringify(placements);
    let geometry = this.baked.get(key);
    if (geometry) return geometry;
    const pieces = placements.map(([shape, x, y, z, w, h, d, tilt]) => {
      const source = this.forms[shape];
      const copy = source.index ? source.toNonIndexed() : source.clone();
      // A cape falls behind the back rather than intersecting the legs.
      if (shape === 'cape') {
        const pos = copy.getAttribute('position');
        for (let i = 0; i < pos.count; i++) pos.setZ(i, pos.getZ(i) + pos.getY(i) * .26 * h / d + Math.cos(pos.getX(i) * 14) * .22);
        copy.computeVertexNormals();
      }
      return copy.scale(w, h, d).rotateZ(tilt).translate(x, y, z);
    });
    geometry = mergeGeometries(pieces)!;
    for (const piece of pieces) piece.dispose();
    this.baked.set(key, geometry);
    return geometry;
  }

  dispose(): void {
    for (const geometry of this.baked.values()) geometry.dispose();
    for (const shape of Object.values(this.forms)) shape.dispose();
    for (const mat of this.materials.values()) mat.dispose();
    this.gilding.dispose();
    this.kits.clear();
    this.baked.clear();
    this.materials.clear();
  }
}

export class EvolutionRig {
  private anchors?: Map<Socket, Anchor>;
  private readonly hulls: THREE.Mesh[] = [];
  private groups?: THREE.Group[];
  private tracked?: Set<FogSubject['parts'][number]>;
  private tier = 0;
  private pulse = 0;
  private seen = false;
  private completed = false;
  private base = 0;
  private height = 1;

  constructor(private readonly kit: EvolutionVisuals, private readonly family: Family, private readonly def: EntityDef,
    private readonly model: THREE.Group, private readonly bounds: THREE.Box3,
    private readonly team: THREE.Material, private readonly fog: FogSubject) {
    // Capture the unit's unanimated rest pose. Dark buildings need no roof raycast or geometry.
    if (def.kind === 'unit') this.anchors = sockets(model, bounds, family);
  }

  get observedTier(): number | undefined { return this.seen && this.completed ? this.tier : undefined; }

  sync(entity: EntityRenderState, visible: boolean, local: boolean, replacedTier?: number): boolean {
    const previous = replacedTier ?? this.observedTier;
    this.seen = visible;
    if (!visible) {
      if (this.pulse) this.stopPulse();
      return false;
    }
    this.completed = (entity.constructionProgress ?? 1) >= 1;
    const next = this.completed ? this.kit.tiers.tier(entity, this.def) : 0;
    if (next === this.tier) return false;
    this.clearGear();
    this.tier = next;
    if (next) {
      this.anchors ??= sockets(this.model, this.bounds, this.family);
      this.groups = this.kit.fit(this.family, next, entity, this.team, this.anchors, this.model);
      this.tracked = new Set();
      for (const group of this.groups) {
        const parts = this.kit.fog.track(group, -1).parts;
        group.visible = true;
        for (const part of parts) this.tracked.add(part);
        this.fog.parts.push(...parts);
        if (entity.kind === 'building') this.kit.post.tagModel(group, entity, this.fog);
      }
      if (previous !== undefined && next > previous && (local || entity.kind === 'building')) this.promote();
    }
    return true;
  }

  private promote(): void {
    const p = this.model.getWorldPosition(new THREE.Vector3());
    const building = this.def.kind === 'building';
    this.kit.vfx.spawnBurst(p.x, p.y + (building ? .34 : .48), p.z, 0xf2c573,
      building ? 13 : 5, building ? 1.35 : .66, building ? .95 : .42);
    if (!building) return;
    this.stopPulse();
    const worldBounds = this.bounds.clone().applyMatrix4(this.model.matrixWorld);
    this.base = worldBounds.min.y;
    this.height = Math.max(.16, worldBounds.max.y - this.base);
    this.pulse = .72;
    // Use only the actual asset surfaces; neither terrain skirts nor other effect shells belong in the sweep.
    this.model.traverse(object => {
      if (!(object instanceof THREE.Mesh) || object.parent?.name.startsWith('Evolution_')) return;
      const shell = new THREE.Mesh(object.geometry, this.kit.gilding);
      shell.userData.source = object;
      shell.onBeforeRender = this.setSweep;
      this.hulls.push(shell);
    });
    for (const shell of this.hulls) (shell.userData.source as THREE.Mesh).add(shell);
  }

  private readonly setSweep = () => {
    const material = this.kit.gilding;
    material.uniforms.sweep!.value = 1 - this.pulse / .72;
    material.uniforms.base!.value = this.base;
    material.uniforms.height!.value = this.height;
    material.uniformsNeedUpdate = true;
  };

  frame(dt: number): void {
    if (this.pulse && (this.pulse = Math.max(0, this.pulse - dt)) === 0) this.stopPulse();
  }

  private stopPulse(): void {
    this.pulse = 0;
    for (const hull of this.hulls) hull.removeFromParent();
    this.hulls.length = 0;
  }

  private clearGear(): void {
    const old = this.tracked;
    if (old) this.fog.parts = this.fog.parts.filter(part => !old.has(part));
    this.tracked = undefined;
    if (this.groups) for (const group of this.groups) group.removeFromParent();
    this.groups = undefined;
  }

  dispose(): void { this.stopPulse(); this.clearGear(); }
}
