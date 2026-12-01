import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const desktopVillagerIds = ['v2_villager_west_europe', 'v2_villager_steppe_nomad'] as const;
export const desktopAuthoring = fileURLToPath(new URL('../blender/v2/authoring/desktop/', import.meta.url));

export function authoredDesktopModel(file: string) {
  const id = desktopVillagerIds.find(candidate => file === `models/v2/${candidate}.glb`);
  return id === undefined ? undefined : { id, source: resolve(desktopAuthoring, `${id}.glb`) };
}
