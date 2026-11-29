import * as THREE from 'three';
import { ResourceTypeSchema, type EntityRenderState, type MapDocument } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { createFittedFieldGeometry } from './building-foundations.js';
import { isTreeResource } from './cultural-scenery.js';
import type { SceneryFog } from './scenery-fog.js';
import { ScenerySurface } from './scenery-surface.js';
import { SurfaceMaterialPool } from './surface-material-pool.js';
import { VillagerRoleVisuals } from './villager-role-visuals.js';

/** Farm GLBs can first enter play long after the opening models. Link both
 * their finished surfaces and the actual clipped construction shaders. */
export function warmFarmPrograms(assets: AssetManager, fog: SceneryFog, pool: SurfaceMaterialPool,
  compile: (object: THREE.Object3D, clipped: boolean) => void): void {
  const probes = assets.createStaticProgramProbes(new Set(['farm']));
  if (!probes.children.length) return;
  // Uneven ground converts authored RGBA paint to RGB and adds a position
  // morph target. Both changes affect Three's program key.
  const fitted: THREE.Mesh[] = [];
  for (const part of probes.children) {
    if (!(part instanceof THREE.Mesh)) continue;
    const { geometry } = createFittedFieldGeometry(part.geometry);
    const probe = new THREE.Mesh(geometry, part.material);
    probe.receiveShadow = part.receiveShadow;
    fitted.push(probe);
  }
  probes.add(...fitted);
  const subject = fog.track(probes, -1);
  probes.visible = true;
  for (const mesh of probes.children) mesh.frustumCulled = false;
  const surface = new ScenerySurface(subject, pool);
  try {
    compile(probes, false);
    surface.setClipPlane(new THREE.Plane(new THREE.Vector3(0, -1, 0)));
    compile(probes, true);
  } finally {
    // The regular material pool keeps the linked construction copies alive.
    surface.dispose();
    for (const probe of fitted) probe.geometry.dispose();
  }
}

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
    const scaffolding = assets.createPropVisual('prop_scaffold_frame');
    if (scaffolding) compile(scaffolding);

    // A rebuilt observer view also enters through this path, without a loading-curtain pass.
    const surfaces = new SurfaceMaterialPool();
    warmFarmPrograms(assets, fog, surfaces, compile);
    const buildings = assets.createOpeningProgramProbes(0, 'buildings');
    if (buildings.children.length) {
      const surface = new ScenerySurface(fog.track(buildings, -1), surfaces);
      try {
        compile(buildings);
        surface.setClipPlane(new THREE.Plane(new THREE.Vector3(0, -1, 0)));
        compile(buildings);
      } finally { surface.dispose(); }
    }

    const fallbacks = assets.createFallbackProgramProbes(worker);
    const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshStandardMaterial();
    // Mapless rigid upgrade attachments share this stock fogged Standard program on death.
    const upgrade = new THREE.Mesh(geometry, ink);
    upgrade.receiveShadow = true;
    fallbacks.add(upgrade);
    const fade = new ScenerySurface(fog.track(fallbacks, -1), surfaces);
    try {
      compile(fallbacks);
      fade.prepareFade(compile);
    } finally {
      fade.dispose();
      geometry.dispose();
      ink.dispose();
    }
  } finally {
    kit.dispose();
  }
}
