import { AGE_ORDER, type EntityRenderState } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { isFemaleVillager } from './villager-gender.js';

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
