import * as THREE from 'three';
import type { BuildingFamily } from './evolution-buildings.js';
import type { Socket, UnitFamily } from './evolution-kits.js';

export interface Anchor {
  parent: THREE.Object3D;
  matrix: THREE.Matrix4;
}

// Clones of a skinned GLB share its inverse-bind array. Sample the authored
// head surfaces once per skin, even in a parade of hundreds of identical riders.
const headSurfaces = new WeakMap<THREE.Matrix4[], { crown: THREE.Vector3; brow?: THREE.Vector3 }>();

/** bounds is the model-local bind box, before placement, animation or attachments. */
export function sockets(model: THREE.Group, bounds: THREE.Box3, family: BuildingFamily | UnitFamily): Map<Socket, Anchor> {
  model.parent?.updateWorldMatrix(true, false);
  model.updateMatrixWorld(true); // Also refresh SkinnedMesh.bindMatrixInverse before raycasting.
  const toLocal = model.matrixWorld.clone().invert();
  const size = bounds.getSize(new THREE.Vector3()), center = bounds.getCenter(new THREE.Vector3());
  const at = (x: number, y: number, z: number) =>
    new THREE.Vector3(center.x + x * size.x, bounds.min.y + y * size.y, center.z + z * size.z);
  const joint = (name: string) => model.getObjectByName(name) ?? model.getObjectByName(name.replace('.', ''));
  const origin = (part: THREE.Object3D) => new THREE.Vector3().setFromMatrixPosition(part.matrixWorld).applyMatrix4(toLocal);
  const anchors = new Map<Socket, Anchor>();
  const anchor = (slot: Socket, parent: THREE.Object3D, pos: THREE.Vector3, scale: THREE.Vector3) => {
    // Stamp coordinates use the model's +Y up, +Z forward, even for Blender
    // bones whose local axes differ. The resulting child follows the bone from here.
    const local = new THREE.Matrix4().makeTranslation(pos.x, pos.y, pos.z).scale(scale);
    if (parent !== model) local.premultiply(model.matrixWorld).premultiply(parent.matrixWorld.clone().invert());
    anchors.set(slot, { parent, matrix: local });
  };
  const surface = (from: THREE.Vector3, direction: THREE.Vector3): THREE.Vector3 | undefined => {
    const ray = new THREE.Raycaster(from.applyMatrix4(model.matrixWorld), direction.transformDirection(model.matrixWorld));
    return ray.intersectObject(model, true)[0]?.point.applyMatrix4(toLocal);
  };
  const rigidBounds = (part: THREE.Object3D) => {
    const box = new THREE.Box3();
    part.traverse(obj => {
      if (!(obj instanceof THREE.Mesh) || obj instanceof THREE.SkinnedMesh) return;
      if (!obj.geometry.boundingBox) obj.geometry.computeBoundingBox();
      const relative = new THREE.Matrix4().multiplyMatrices(toLocal, obj.matrixWorld);
      box.union(obj.geometry.boundingBox!.clone().applyMatrix4(relative));
    });
    return box;
  };

  anchor('body', model, at(0, 0, 0), size);
  if (family === 'wall' || family === 'gate' || family === 'farm') return anchors;
  if (family === 'building' || family === 'tower' || family === 'wonder') {
    let roof: THREE.Vector3 | undefined;
    for (const [x, z] of [[0, 0], [-.19, 0], [.19, 0], [0, -.19], [0, .19]] as const) {
      const hit = surface(at(x, 1.15, z), new THREE.Vector3(0, -1, 0));
      if (hit && (!roof || hit.y > roof.y)) roof = hit;
      if (roof && roof.y > bounds.min.y + size.y * .44) break;
    }
    anchor('roof', model, roof ?? at(0, 1, 0), size);
    return anchors;
  }
  if (family === 'cart') {
    // The full box includes the draught horse and traces. Centre the kit on
    // the bed joint and scale it to the canvas hood, with y=0 at the plank deck.
    const wagon = joint('Wagon') ?? joint('CartBed');
    const bed = wagon ? origin(wagon) : at(0, .31, -.22);
    anchor('body', wagon ?? model, bed, size.clone().multiply(new THREE.Vector3(.80, .57, .44)));
    return anchors;
  }
  if (family === 'siege') {
    const chassis = joint('Chassis');
    const keg = !chassis && joint('Chest') ? joint('Weapon') : undefined;
    if (keg) {
      const barrel = rigidBounds(keg);
      if (!barrel.isEmpty()) {
        const base = barrel.getCenter(new THREE.Vector3());
        base.y = barrel.min.y;
        anchor('body', keg, base, barrel.getSize(new THREE.Vector3()));
      }
    } else if (chassis) anchor('body', chassis, at(0, 0, 0), size);
    return anchors;
  }

  const mounted = family === 'cavalry';
  const head = joint('Head'), chest = joint('Chest'), neck = joint('HorseHead');
  const left = joint('Arm.L'), right = joint('Arm.R'), hand = joint('Fore.L');
  const span = left && right ? origin(left).distanceTo(origin(right)) : Math.min(size.x * .84, size.y * (mounted ? .27 : .38));
  const human = new THREE.Vector3(span, span, span);
  const l = left ? origin(left) : at(.31, mounted ? .78 : .68, 0);
  const r = right ? origin(right) : at(-.31, mounted ? .78 : .68, 0);
  const shoulders = l.clone().lerp(r, .5);
  const waist = chest ? origin(chest) : at(0, mounted ? .65 : .47, 0);
  let crown = at(0, .94, 0), brow: THREE.Vector3 | undefined;
  const skin = model.getObjectByProperty('isSkinnedMesh', true) as THREE.SkinnedMesh | undefined;
  const key = skin?.skeleton.boneInverses;
  const cached = key && headSurfaces.get(key);
  if (cached) {
    crown = cached.crown;
    brow = cached.brow;
  } else if (head) {
    const skull = rigidBounds(head);
    if (!skull.isEmpty()) {
      crown = skull.getCenter(crown);
      crown.y = skull.max.y;
    } else {
      const pivot = origin(head);
      crown = surface(new THREE.Vector3(pivot.x, bounds.max.y + span, pivot.z), new THREE.Vector3(0, -1, 0))
        ?? pivot.add(new THREE.Vector3(0, span * .77, 0));
    }
    crown.y -= .04 * span;
    if (mounted && neck) {
      const bridle = origin(neck);
      const y = THREE.MathUtils.lerp(bridle.y, origin(head).y, .79);
      brow = surface(new THREE.Vector3(bridle.x, y, bounds.max.z + span), new THREE.Vector3(0, 0, -1))
        ?? at(0, .77, .36);
    }
    if (key) headSurfaces.set(key, { crown, brow });
  }
  anchor('left', left ?? model, l, human);
  anchor('right', right ?? model, r, human);
  anchor('head', head ?? model, crown, human);
  anchor('waist', chest ?? model, waist, human);
  const collar = shoulders.clone().add(new THREE.Vector3(0, .06 * span, -.32 * span));
  anchor('back', chest ?? model, collar, human);
  anchor('hand', hand ?? model, hand ? origin(hand) : l.clone().add(new THREE.Vector3(0, -.49 * span, .15 * span)), human);
  if (mounted) {
    anchor('horseHead', neck ?? model, brow ?? at(0, .75, .37), human);
    const saddle = waist.clone();
    saddle.y -= .18 * span;
    anchor('saddle', joint('Withers') ?? model, saddle, human);
  }
  return anchors;
}
