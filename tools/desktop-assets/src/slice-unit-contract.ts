import type { NodeIO } from '@gltf-transform/core';
import type { ModelAssetEntry } from '../../../packages/contracts/src/assets.js';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { desktopAuthoring } from '../../../packages/assets-gen/src/desktop-models.js';
import { unitAnimations } from '../../../packages/assets-gen/src/v2/slice-units.js';
import { boundsOf } from './fingerprint.js';

interface UnitVat {
  assetId: string;
  sourceSha256: string;
  clips: { name: string }[];
  primitives: { teamColorAttribute?: string }[];
}

function hasUnitAnimations(names: readonly string[]) {
  return names.length === unitAnimations.length && unitAnimations.every(name => names.includes(name));
}

/** Check the actual packed GLB and its matching VAT before accepting a desktop receipt. */
export async function checkSliceUnitContract(io: NodeIO, model: ModelAssetEntry, glb: Buffer, hash: string, isShip: boolean) {
  const [doc, metadata] = await Promise.all([
    io.readBinary(glb),
    readFile(join(desktopAuthoring, 'vat', model.id, 'vat.json'), 'utf8'),
  ]);
  const vat: UnitVat = JSON.parse(metadata);
  if (vat.assetId !== model.id || vat.sourceSha256 !== hash) {
    throw new Error(`${model.id}: VAT sourceSha256 or assetId differs from the packed GLB`);
  }
  const root = doc.getRoot();
  const meshNodes = root.listNodes().filter(node => node.getMesh());
  const parts = meshNodes.flatMap(node => node.getMesh()!.listPrimitives());
  const part = parts[0];
  const binding = vat.primitives[0];
  if (parts.length !== 1 || root.listMaterials().length !== 1 ||
      part?.getMaterial()?.getName() !== 'MAT_VAT_ATLAS' ||
      part.getExtras().empireTeamColorAttribute !== 'COLOR_0.r' ||
      binding?.teamColorAttribute !== 'COLOR_0.r' || vat.primitives.length !== 1) {
    throw new Error(`${model.id}: expected one MAT_VAT_ATLAS primitive with the bound COLOR_0.r team mask`);
  }
  const indices = part.getIndices();
  const triangles = (indices?.getCount() ?? 0) / 3;
  if (part.getMode() !== 4 || !Number.isInteger(triangles) || triangles < 1) {
    throw new Error(`${model.id}: expected nonempty indexed triangles, found ${triangles}`);
  }
  if (triangles > 6000) console.warn(`[art-review] ${model.id}: ${triangles} drawn triangles vs 6000 reference`);
  const vertices = part.getAttribute('POSITION')?.getCount();
  const uvs = part.listSemantics().filter(name => name.startsWith('TEXCOORD_')).sort();
  if (!vertices || uvs.join(',') !== 'TEXCOORD_0,TEXCOORD_1' || uvs.some(name => {
    const stream = part.getAttribute(name);
    return stream?.getType() !== 'VEC2' || stream.getCount() !== vertices;
  })) {
    throw new Error(`${model.id}: each vertex requires exactly two UV sets`);
  }
  const mask = part.getAttribute('COLOR_0');
  const painted = new Set<number>();
  if (mask?.getCount() === vertices && mask.getType() === 'VEC4') {
    const color: number[] = [];
    for (let i = 0; i < vertices; i++) painted.add(mask.getElement(i, color)[0]!);
  }
  if (painted.size !== 2 || !painted.has(0) || !painted.has(1)) {
    throw new Error(`${model.id}: expected both team and ordinary vertices in the red channel`);
  }
  if (!hasUnitAnimations(root.listAnimations().map(clip => clip.getName())) ||
      !hasUnitAnimations(vat.clips.map(clip => clip.name))) {
    throw new Error(`${model.id}: GLB and VAT each need the six unit clips: ${unitAnimations.join(', ')}`);
  }
  const bounds = boundsOf(doc)[0]!;
  const [minX, minY, minZ, maxX, maxY, maxZ] = bounds as [number, number, number, number, number, number];
  const length = maxZ - minZ;
  if (!isShip) {
    if (minY < -.15 || minY > .12 || maxY <= 0) throw new Error(`${model.id}: expected a grounded unit, found minY=${minY}`);
    if (maxX - minX > model.footprintTiles[0] + .35 || length > model.footprintTiles[1] + .35) {
      throw new Error(`${model.id}: bind-pose geometry exceeds the registered ground footprint`);
    }
    return;
  }
  if (Math.abs(length - model.footprintTiles[1]) > .001) {
    throw new Error(`${model.id}: bind-pose length ${length} m differs from the registered ${model.footprintTiles[1]} m by over 1 mm`);
  }
  // Test at rest. The death animation deliberately lowers the ship through the water.
  if (!(minY >= -.30 && minY < 0 && maxY > 0)) {
    throw new Error(`${model.id}: expected the bind-pose keel within 0.30 m below the waterline, found y=${minY}`);
  }
  if (maxX - minX > model.footprintTiles[0] + .35) {
    throw new Error(`${model.id}: bind width ${maxX - minX} m exceeds the registered width envelope`);
  }
}
