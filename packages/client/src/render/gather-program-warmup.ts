import * as THREE from 'three';
import { ResourceTypeSchema, type EntityRenderState, type MapDocument } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { isTreeResource } from './cultural-scenery.js';
import type { SceneryFog } from './scenery-fog.js';
import { VillagerRoleVisuals } from './villager-role-visuals.js';

/** Compile the ordinary (unbatched) fog pass and the plain outfit/cargo passes
 * while the opening world loads. None of the probes enter the rendered scene. */
export function warmGatherPrograms(map: MapDocument, worker: EntityRenderState, ghost: THREE.Group,
  assets: AssetManager, fog: SceneryFog, compile: (object: THREE.Object3D) => void): void {
  const trees = new Set<string>();
  for (const placement of map.placements) if (isTreeResource(placement.defId)) trees.add(placement.defId);
  const woods = assets.createStaticProgramProbes(trees);
  fog.track(woods, -1);
  const templates = new THREE.Group();
  const outfit = new THREE.Group();
  const kit = new VillagerRoleVisuals(outfit, assets);
  try {
    kit.sync({ ...worker, villagerRole: 'forager', carryType: undefined, carryAmount: 0 }, true);
    templates.add(woods, outfit);
    for (const type of ResourceTypeSchema.options) {
      const bag = assets.createPropVisual('prop_carry_' + type);
      if (bag) templates.add(bag);
    }
    compile(templates);
    compile(ghost);
  } finally {
    kit.dispose();
  }
}
