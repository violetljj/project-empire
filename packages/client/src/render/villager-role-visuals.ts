import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { VillagerRoleSchema, type EntityRenderState, type ResourceType, type VillagerRole } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import type { VillagerAccessoryBatch } from './villager-accessory-batch.js';

const cloth = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.93, flatShading: true });
const wardrobe = new Map<VillagerRole, { head?: THREE.BufferGeometry; chest?: THREE.BufferGeometry }>();
const packs = new Map<ResourceType, THREE.BufferGeometry>();
let wearers = 0;

function piece(shape: THREE.BufferGeometry, color: number, x: number, y: number, z: number, tilt = 0) {
  const geo = shape.index ? shape.toNonIndexed() : shape;
  if (geo !== shape) shape.dispose();
  geo.rotateZ(tilt).translate(x, y, z);
  const ink = new THREE.Color(color);
  const count = geo.getAttribute('position').count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) ink.toArray(colors, i * 3);
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return geo;
}

function joined(parts: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const geometry = mergeGeometries(parts)!;
  for (const part of parts) part.dispose();
  return geometry;
}

const cylinder = (top: number, bottom: number, height: number, sides = 8) =>
  new THREE.CylinderGeometry(top, bottom, height, sides);
const box = (width: number, height: number, depth: number) => new THREE.BoxGeometry(width, height, depth);

function outfit(role: VillagerRole) {
  const cached = wardrobe.get(role);
  if (cached) return cached;
  const head: THREE.BufferGeometry[] = [];
  const chest: THREE.BufferGeometry[] = [];
  switch (role) {
    case 'farmer':
      head.push(
        piece(cylinder(0.11, 0.19, 0.028, 12), 0xc89848, 0, 0.12, 0),
        piece(cylinder(0.024, 0.17, 0.071, 12), 0xf0cc77, 0, 0.165, 0),
      );
      break;
    case 'gold_miner':
    case 'stone_miner':
      head.push(
        piece(cylinder(0.087, 0.14, 0.062), role === 'gold_miner' ? 0xac7147 : 0x65757b, 0, 0.14, 0),
        piece(cylinder(0.043, 0.088, 0.04), 0x586367, 0, 0.19, 0),
      );
      chest.push(
        piece(cylinder(0.014, 0.015, 0.34), 0x765233, 0.14, 0.09, -0.09, -0.21),
        piece(box(0.19, 0.029, 0.034), 0xb4bfc0, 0.173, 0.235, -0.09, 0.15),
        piece(cylinder(0.019, 0.002, 0.056, 5), 0x849093, 0.251, 0.229, -0.09, -0.55),
      );
      break;
    case 'lumberjack':
      // The authored forearm already carries an axe. The front apron and iron belt axe read from above.
      chest.push(
        piece(box(0.156, 0.222, 0.027), 0x985d36, 0, 0.047, 0.085),
        piece(box(0.172, 0.027, 0.035), 0x54392a, 0, 0.06, 0.09),
        piece(cylinder(0.013, 0.015, 0.21), 0x775131, 0.115, 0.005, 0.025, -0.27),
        piece(box(0.073, 0.063, 0.026), 0xabc0bd, 0.16, 0.083, 0.025, -0.16),
      );
      break;
    case 'forager':
      chest.push(
        piece(cylinder(0.084, 0.058, 0.112), 0xb88048, 0.144, 0.018, -0.015),
        piece(cylinder(0.088, 0.088, 0.015), 0xe1ba75, 0.144, 0.069, -0.015),
        piece(new THREE.TorusGeometry(0.057, 0.009, 4, 10, Math.PI), 0xc39d59, 0.144, 0.073, -0.015),
      );
      break;
    case 'hunter':
      chest.push(
        piece(cylinder(0.052, 0.034, 0.261), 0x684537, -0.118, 0.166, -0.123, 0.33),
        piece(cylinder(0.008, 0.008, 0.104, 5), 0xd7bc80, -0.169, 0.323, -0.12, 0.32),
        piece(cylinder(0.012, 0.006, 0.05, 4), 0xa5b991, -0.16, 0.34, -0.135, 0.24),
      );
      break;
    case 'shepherd':
      chest.push(
        piece(cylinder(0.012, 0.014, 0.51), 0xa97842, 0.182, 0.115, -0.035, -0.12),
        piece(new THREE.TorusGeometry(0.044, 0.012, 5, 12, Math.PI * 1.19), 0xc49761, 0.168, 0.369, -0.035),
      );
      break;
    case 'builder':
      head.push(
        piece(cylinder(0.083, 0.122, 0.053), 0xaa5845, 0, 0.147, 0),
        piece(box(0.049, 0.102, 0.037), 0xcf7c59, 0.079, 0.109, -0.069, -0.35),
      );
      chest.push(
        piece(cylinder(0.014, 0.016, 0.22), 0xa77844, 0.123, 0.004, 0.018, -0.19),
        piece(box(0.138, 0.072, 0.065), 0x70472d, 0.141, 0.093, 0.018, -0.19),
      );
      break;
  }
  const kit = { head: head.length ? joined(head) : undefined, chest: chest.length ? joined(chest) : undefined };
  wardrobe.set(role, kit);
  return kit;
}

function* outfitPieces(): Iterable<[string, THREE.BufferGeometry]> {
  for (const role of VillagerRoleSchema.options) {
    const kit = outfit(role);
    if (kit.head) yield [role + ':head', kit.head];
    if (kit.chest) yield [role + ':chest', kit.chest];
  }
}

function fallbackPack(type: ResourceType): THREE.Mesh {
  let geo = packs.get(type);
  if (!geo) {
    let parts: THREE.BufferGeometry[];
    switch (type) {
      case 'wood':
        parts = ([[0.05, -0.057], [0.05, 0.057], [0.134, 0]] as const).map(([y, z]) =>
          piece(cylinder(0.055, 0.058, 0.4), 0x996c43, 0, y, z, Math.PI / 2));
        break;
      case 'gold':
        parts = [piece(cylinder(0.086, 0.123, 0.14), 0xa87b45, 0, 0.07, 0),
          piece(new THREE.DodecahedronGeometry(0.082), 0xe6b645, 0, 0.143, 0)];
        break;
      case 'stone':
        parts = [piece(new THREE.DodecahedronGeometry(0.105), 0x99a6a8, -0.067, 0.091, 0),
          piece(new THREE.DodecahedronGeometry(0.096), 0xb7b9ac, 0.08, 0.082, 0)];
        break;
      case 'food':
        parts = [piece(cylinder(0.132, 0.091, 0.132), 0xc3934d, 0, 0.066, 0),
          piece(new THREE.IcosahedronGeometry(0.072), 0xb5523f, -0.042, 0.13, 0),
          piece(new THREE.IcosahedronGeometry(0.064), 0xe5b85b, 0.056, 0.135, 0)];
        break;
    }
    geo = joined(parts);
    packs.set(type, geo);
  }
  return new THREE.Mesh(geo, cloth);
}

// Keep the socket axes in model space at bind pose, then follow the authored pivot's animation.
function socket(model: THREE.Group, name: string, fallbackHeight: number) {
  const mount = new THREE.Group();
  model.add(mount);
  const joint = model.getObjectByName(name);
  if (joint) {
    joint.getWorldPosition(mount.position);
    model.worldToLocal(mount.position);
    joint.attach(mount);
  } else {
    mount.position.y = fallbackHeight;
  }
  return mount;
}

export class VillagerRoleVisuals {
  private readonly head: THREE.Group;
  private readonly chest: THREE.Group;
  private readonly chestOutfit = new THREE.Group();
  private readonly packMount = new THREE.Group();
  private role: VillagerRole = 'idle';
  private carriedType?: ResourceType;

  constructor(model: THREE.Group, private readonly assets: AssetManager, private readonly batch?: VillagerAccessoryBatch) {
    wearers++;
    this.head = socket(model, 'Head', 0.644);
    this.chest = socket(model, 'Chest', 0.31);
    this.chest.add(this.chestOutfit, this.packMount);
    batch?.prepareOutfits(outfitPieces(), cloth);
  }

  sync(entity: EntityRenderState, visible: boolean): boolean {
    this.head.visible = this.chest.visible = visible;
    const carried = (entity.carryAmount ?? 0) > 0 ? entity.carryType : undefined;
    this.packMount.visible = visible && Boolean(carried);
    if (!visible) return false;

    const role = entity.villagerRole ?? 'idle';
    const changedRole = role !== this.role;
    if (changedRole) {
      this.role = role;
      const kit = outfit(role);
      if (this.batch) {
        if (kit.head) this.batch.track(this.head, role + ':head');
        else this.batch.untrack(this.head);
        if (kit.chest) this.batch.track(this.chestOutfit, role + ':chest');
        else this.batch.untrack(this.chestOutfit);
      } else {
        this.head.clear();
        this.chestOutfit.clear();
        if (kit.head) this.head.add(new THREE.Mesh(kit.head, cloth));
        if (kit.chest) this.chestOutfit.add(new THREE.Mesh(kit.chest, cloth));
      }
    }
    if (carried && carried !== this.carriedType) {
      this.carriedType = carried;
      const bag = this.assets.createPropVisual('prop_carry_' + carried) ?? fallbackPack(carried);
      bag.position.set(0.028, 0.102, -0.158);
      bag.rotation.z = -0.1;
      bag.scale.multiplyScalar(0.87);
      if (this.batch) this.batch.track(this.packMount, { bag, type: carried });
      else this.packMount.clear().add(bag);
      return true;
    }
    return changedRole;
  }

  dispose(): void {
    this.batch?.untrack(this.head);
    this.batch?.untrack(this.chestOutfit);
    this.batch?.untrack(this.packMount);
    this.head.removeFromParent();
    this.chest.removeFromParent();
    if (--wearers > 0) return;
    for (const kit of wardrobe.values()) {
      kit.head?.dispose();
      kit.chest?.dispose();
    }
    for (const pack of packs.values()) pack.dispose();
    wardrobe.clear();
    packs.clear();
    cloth.dispose();
  }
}
