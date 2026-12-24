import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');

export function guardActions(assetId) {
  const required = ['idle', 'walk', 'run', 'attack', 'death'];
  if (assetId.startsWith('v2_spearman_')) required.push('brace');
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
    const loop = !['attack', 'death'].includes(clip.name);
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
