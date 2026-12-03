import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Document } from '@gltf-transform/core';

/** Single-mesh buildings (TASK-239 follow-up): one `MAT_BUILDING_ATLAS` primitive per building. */
const ATLAS_MATERIAL = 'MAT_BUILDING_ATLAS';
const atlases = fileURLToPath(new URL('../../../packages/assets-gen/blender/v2/authoring/building-atlases/', import.meta.url));

/** The atlas-packed source for a desktop building model, when one has been authored. */
export function buildingAtlasModel(file: string) {
  const id = /^models\/v2\/(v2_[a-z0-9_]+)\.glb$/.exec(file)?.[1];
  const source = id === undefined ? undefined : resolve(atlases, `${id}.glb`);
  return source !== undefined && existsSync(source) ? { id: id!, source } : undefined;
}

/**
 * Bevy reads only `COLOR_0`. The atlas keeps the team mask in `COLOR_0.r` and the old per-material vertex
 * grime in `COLOR_1`, which is grey to within 0.03; fold its luminance into `COLOR_0.g` and drop `COLOR_1`.
 * The client writes the final vertex colour (team or grime) per team when the building spawns.
 */
export function foldBuildingGrime(doc: Document) {
  for (const mesh of doc.getRoot().listMeshes()) {
    for (const primitive of mesh.listPrimitives()) {
      const mask = primitive.getAttribute('COLOR_0'), grime = primitive.getAttribute('COLOR_1');
      if (primitive.getMaterial()?.getName() !== ATLAS_MATERIAL || !mask || !grime) continue;
      const folded = mask.clone();
      const rgba = [0, 0, 0, 0], rgb = [0, 0, 0, 0];
      for (let i = 0; i < folded.getCount(); i++) {
        folded.getElement(i, rgba);
        grime.getElement(i, rgb);
        rgba[1] = 0.2126 * rgb[0]! + 0.7152 * rgb[1]! + 0.0722 * rgb[2]!;
        folded.setElement(i, rgba);
      }
      primitive.setAttribute('COLOR_0', folded).setAttribute('COLOR_1', null);
      for (const accessor of [mask, grime]) if (accessor.listParents().length <= 1) accessor.dispose();
    }
  }
}
