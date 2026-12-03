import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { AssetManifestSchema } from '@empire/contracts';

export const desktopVillagerIds = ['v2_villager_west_europe', 'v2_villager_steppe_nomad'] as const;
export const desktopHumanIds = [
  ...desktopVillagerIds,
  'v2_spearman_west_europe', 'v2_shield_swordsman_west_europe', 'v2_archer_west_europe', 'v2_knight_west_europe',
  'v2_spearman_steppe_nomad', 'v2_shield_swordsman_steppe_nomad', 'v2_archer_steppe_nomad', 'v2_steppe_mangudai_steppe_nomad',
] as const;
export const desktopAuthoring = fileURLToPath(new URL('../blender/v2/authoring/desktop/', import.meta.url));
export const desktopAnimalModels = AssetManifestSchema.shape.models.parse(
  JSON.parse(readFileSync(resolve(desktopAuthoring, 'animals.json'), 'utf8')),
);
export const desktopAnimalIds = desktopAnimalModels.map(entry => entry.id);
export const desktopBuildingAtlases = fileURLToPath(new URL('../blender/v2/authoring/building-atlases/', import.meta.url));
export const desktopBuildingModels = AssetManifestSchema.shape.models.parse(
  JSON.parse(readFileSync(resolve(desktopBuildingAtlases, 'manifest.json'), 'utf8')),
);
export const desktopBuildingFiles = desktopBuildingModels.map(entry => ({
  id: entry.id,
  file: entry.url.slice('/assets/'.length),
}));
const regimentRoles = ['spearman', 'knight', 'standard_bearer_spearman', 'standard_bearer_heavy_cavalry'];
export const desktopRegimentIds = ['west_europe', 'steppe_nomad'].flatMap(style =>
  regimentRoles.map(role => `v2_${role}_${style}`),
);
const humanModelIds = new Set<string>(desktopHumanIds);
export const desktopRegimentModels = desktopRegimentIds.filter(id => !humanModelIds.has(id))
  .map(id => ({ id, file: `models/v2/${id}.glb` }));
const authoredIds = [...desktopHumanIds, ...desktopAnimalIds, ...desktopRegimentModels.map(entry => entry.id)];

export function authoredDesktopModel(file: string) {
  const id = authoredIds.find(candidate => file === `models/v2/${candidate}.glb`);
  return id === undefined ? undefined : { id, source: resolve(desktopAuthoring, `${id}.glb`) };
}
