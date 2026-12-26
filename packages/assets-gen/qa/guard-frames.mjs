import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');

// Only the first mesh has a scene node. The other three may change
// indices but must reuse every vertex stream (including the VAT address).
export function checkGuardRanks(bytes, gltf, prim, accessor, mask) {
  let previous = gltf.accessors[prim.indices].count;
  for (let tier = 1; tier <= 3; tier++) {
    const mesh = gltf.meshes[tier];
    const alt = mesh?.primitives?.[0];
    if (mesh?.name !== 'GuardLOD' + tier || mesh.primitives.length !== 1 ||
        alt.mode !== 4 || alt.material !== prim.material ||
        Object.keys(alt.attributes).length !== Object.keys(prim.attributes).length ||
        Object.entries(prim.attributes).some(([name, i]) => alt.attributes[name] !== i)) {
      throw new Error('Guard LOD vertex stream mismatch: ' + tier);
    }
    const { offset, acc } = accessor(alt.indices, 'SCALAR');
    const count = acc.count;
    if (acc.componentType !== 5123 || !Number.isSafeInteger(count) || count % 3 || count <= 0 ||
        count >= previous || offset + 2 * count > bytes.length ||
        gltf.bufferViews[acc.bufferView].byteLength < (acc.byteOffset ?? 0) + 2 * count) {
      throw new Error('Invalid guard index stream: ' + tier);
    }
    previous = count;
    let flags = 0;
    for (let i = 0; i < count; i += 3) {
      const a = bytes.readUInt16LE(offset + i * 2);
      const b = bytes.readUInt16LE(offset + i * 2 + 2);
      const c = bytes.readUInt16LE(offset + i * 2 + 4);
      if (a === b || b === c || a === c || mask[a] === undefined ||
          mask[a] !== mask[b] || mask[a] !== mask[c]) throw new Error('Invalid guard LOD triangle');
      flags |= mask[a] ? 1 : 2;
    }
    if (flags !== 3) throw new Error('Missing cloth or base on guard LOD');
  }
}

export function guardActions(assetId) {
  if (assetId === 'v2_captive') return ['idle', 'walk'];
  if (assetId === 'v2_solar_captive_laborer_meso_sun') {
    return ['idle', 'walk', 'run', 'attack', 'death', 'gather', 'build', 'mine'];
  }
  if (/^v2_villager_/u.test(assetId)) {
    return ['idle', 'walk', 'attack', 'death', 'gather', 'build', 'mine', 'forage'];
  }
  const required = ['idle', 'walk', 'run', 'attack', 'death'];
  if (/^v2_(?:spearman|halberdier|manor_bill|standard_bearer_spearman)_/u.test(assetId)) required.push('brace');
  if (/^v2_(?:knight|templar_paladin|scout_cavalry|herd_outrider|hussar_raider|standard_bearer_(?:heavy|light)_cavalry|carbine_dragoon|cavalry_archer|nomad_horse_archer|steppe_mangudai|cataphract|camel_rider|imperial_camel)_/u.test(assetId)) required.push('charge', 'recoil');
  return required;
}

// Guard motion is sampled on the fitted cage, not from glTF bone tracks.
// Compare decoded samples to the pre-tiling author record and unquantized extrema.
export async function guardFrames({ folder, meta, text, positions, scale }) {
  const { assetId, frames, vertices, clips, bounds, atlas } = meta;
  const file = join(folder, '../../../sources/form-guard/reference', assetId + '.json');
  const ref = JSON.parse(await readFile(file, 'utf8'));
  const normalHash = digest(await readFile(join(folder, 'normals.png')));
  if (ref.asset !== assetId || ref.source !== meta.sourceSha256 || ref.normals !== normalHash ||
      ref.samples.length !== frames || ref.extents.length !== frames ||
      ref.metadata !== digest(text.trimEnd() + '\n')) throw new Error('Mismatched guard bake or source');
  const required = guardActions(assetId);
  if (clips.map(c => c.name).join() !== required.join() || meta.fps !== 30) throw new Error('Wrong guard clips');
  for (const clip of clips) {
    const loop = !['attack', 'death', 'recoil'].includes(clip.name);
    const last = clip.firstFrame + clip.frameCount - 1;
    if (clip.loopByDefault !== loop || (loop && ref.samples[clip.firstFrame] !== ref.samples[last]) ||
        Math.abs(clip.durationSeconds * meta.fps + 1 - clip.frameCount) > 1e-4 ||
        new Set(ref.samples.slice(clip.firstFrame, last + 1)).size < 3) {
      throw new Error('Invalid guard motion: ' + clip.name);
    }
  }
  const samples = new Uint16Array(vertices * 3);
  for (let frame = 0; frame < frames; frame++) {
    for (let lane = 0; lane < atlas.vertexLanes; lane++) {
      const start = (lane * frames + frame) * atlas.width * 3;
      const count = Math.min(atlas.width, vertices - lane * atlas.width) * 3;
      samples.set(positions.subarray(start, start + count), lane * atlas.width * 3);
    }
    if (digest(samples) !== ref.samples[frame]) throw new Error('Corrupt pose at frame ' + frame);
    const box = ref.extents[frame];
    if (box.length !== 6 || !box.every(Number.isFinite) || box[1] < -.015 || box[1] > .07) {
      throw new Error('Invalid ground contact at frame ' + frame);
    }
    const min = [65535, 65535, 65535], max = [0, 0, 0];
    for (let i = 0; i < samples.length; i++) {
      const axis = i % 3;
      min[axis] = Math.min(min[axis], samples[i]);
      max[axis] = Math.max(max[axis], samples[i]);
    }
    for (const [i, x] of [...min, ...max].entries()) {
      const axis = i % 3;
      if (Math.abs(bounds.min[axis] + x * scale[axis] - box[i]) > .001) {
        throw new Error('Guard envelope differs by over 1 mm at frame ' + frame);
      }
    }
  }
  return { asset: assetId, frames, vertices, samples: frames * vertices, failures: [] };
}
