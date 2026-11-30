import { AGE_ORDER, type EntityRenderState } from '@empire/contracts';
import * as THREE from 'three';
import type { AssetManager } from '../assets/asset-manager.js';
import { EntityGroup } from './render-budget.js';
import { buildProjectedGeometry } from './scenery-instances.js';
import { isFemaleVillager } from './villager-gender.js';

const rigidLods = new WeakMap<THREE.BufferGeometry, THREE.BufferGeometry | null>();

/** Selection and close zoom restore the authored pose even when simulation time is paused. */
export function overviewEquipment(model: THREE.Group): boolean {
  const root = model.parent;
  return root instanceof EntityGroup && !root.retiring && root.farGeometryAllowed && !root.fullUnitDetail && root.poseThrottled;
}

function rigidLod(source: THREE.BufferGeometry): THREE.BufferGeometry | null {
  const cached = rigidLods.get(source);
  if (cached !== undefined) return cached;
  if (!source.boundingBox) source.computeBoundingBox();
  const size = source.boundingBox!.getSize(new THREE.Vector3());
  const cell = Math.max(size.x, size.y, size.z) / 22;
  const lod = cell > 0 ? buildProjectedGeometry(source, cell)?.geometry ?? null : null;
  rigidLods.set(source, lod);
  if (lod) source.addEventListener('dispose', () => { rigidLods.delete(source); lod.dispose(); });
  return lod;
}

/** Wheels, barrels and beams stay on their original animated joint. Both beauty
 * variants register once with the ordinary fog and rigid-instance batches. */
export function prepareEquipmentLod(model: THREE.Group): void {
  const parts: THREE.Mesh[] = [];
  model.traverseVisible(part => {
    if (part instanceof THREE.Mesh && !part.children.length && !(part instanceof THREE.SkinnedMesh) &&
        !(part instanceof THREE.InstancedMesh) && !part.morphTargetInfluences?.length &&
        !part.customDepthMaterial && !Array.isArray(part.material) && !part.material.transparent &&
        (part.geometry.index?.count ?? 0) >= 900) parts.push(part);
  });
  for (const full of parts) {
    const geometry = rigidLod(full.geometry);
    if (!geometry || !full.parent) continue;
    const lod = full.clone(false);
    lod.name += '_overview';
    lod.geometry = geometry;
    lod.matrix = full.matrix;
    lod.matrixAutoUpdate = false;
    let visible = full.visible;
    let lodVisible = true;
    // Three's animation mixer keeps owning the original transform and visibility.
    // The checks also apply to reflection, picking and batching on a paused frame.
    Object.defineProperty(full, 'visible', { configurable: true, get: () => visible && !overviewEquipment(model),
      set: (value: boolean) => { visible = value; } });
    Object.defineProperty(lod, 'visible', { configurable: true, get: () => lodVisible && visible && overviewEquipment(model),
      set: (value: boolean) => { lodVisible = value; } });
    full.parent.add(lod);
  }
}

// Keep a Feudal house at Castle/Imperial when its style has no later authored
// model. The ordinary manifest resolver still owns variant seeds and load failures.
function resolveModel(assets: AssetManager, entity: EntityRenderState) {
  const { defId, archStyle, age, id } = entity;
  if (isFemaleVillager(entity)) {
    const female = assets.resolveModelVariant('villager_female', archStyle, age, id);
    if (female) return female;
  }
  const direct = assets.resolveModelVariant(defId, archStyle, age, id);
  if (entity.kind !== 'building' || !direct || direct.age === age) return direct;
  for (let i = AGE_ORDER.indexOf(age) - 1; i >= 0; i--) {
    const earlier = AGE_ORDER[i]!;
    const entry = assets.resolveModelVariant(defId, archStyle, earlier, id);
    if (entry?.archStyle === direct.archStyle && entry.age === earlier) return entry;
  }
  return direct;
}

export function createEvolutionModel(assets: AssetManager, entity: EntityRenderState, colorIndex: number) {
  if (entity.kind === 'resource') return assets.createEntityVisual(entity, colorIndex);
  const entry = resolveModel(assets, entity);
  // Only the asset lookup sees the visual variant; equipment and animation still see a villager.
  let requested = entity;
  if (entry && entry.logicalKey !== entity.defId) requested = { ...entity, defId: entry.logicalKey };
  else if (entity.kind === 'building' && entry?.age && entry.age !== entity.age) requested = { ...entity, age: entry.age };
  const visual = assets.createEntityVisual(requested, colorIndex);
  if (entity.kind === 'unit' && visual.animations.length) prepareEquipmentLod(visual.group);
  visual.group.userData.evolutionModelId = entry?.id;
  return visual;
}

export function needsModelSwap(assets: AssetManager, node: { entity: EntityRenderState; model: { userData: Record<string, unknown> } },
                               next: EntityRenderState): boolean {
  const old = node.entity;
  if (old.defId !== next.defId || old.ownerId !== next.ownerId || old.archStyle !== next.archStyle ||
      old.waystationOwnerId !== next.waystationOwnerId) return true;
  return next.kind !== 'resource' && old.age !== next.age && resolveModel(assets, next)?.id !== node.model.userData.evolutionModelId;
}
