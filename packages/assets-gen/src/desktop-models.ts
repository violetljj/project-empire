import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const desktopVillagerIds = ['v2_villager_west_europe', 'v2_villager_steppe_nomad'] as const;
export const desktopHumanIds = [
  ...desktopVillagerIds,
  'v2_spearman_west_europe', 'v2_shield_swordsman_west_europe', 'v2_archer_west_europe', 'v2_knight_west_europe',
  'v2_spearman_steppe_nomad', 'v2_shield_swordsman_steppe_nomad', 'v2_archer_steppe_nomad', 'v2_steppe_mangudai_steppe_nomad',
] as const;
export const desktopAuthoring = fileURLToPath(new URL('../blender/v2/authoring/desktop/', import.meta.url));

export function authoredDesktopModel(file: string) {
  const id = desktopHumanIds.find(candidate => file === `models/v2/${candidate}.glb`);
  return id === undefined ? undefined : { id, source: resolve(desktopAuthoring, `${id}.glb`) };
}
