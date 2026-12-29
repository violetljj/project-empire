import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const sha = bytes => createHash('sha256').update(bytes).digest('hex');

// Bind GLB and the author-side per-vertex motion are distinct inputs.
// A digest is computed over each quantized frame BEFORE PNG tiling; the
// unquantized source envelope independently tests decode and scale.
export async function checkWorkerFrames({ folder, meta, text, positions, scale }) {
  const { assetId, frames, vertices, fps, clips, backSocket, atlas, bounds } = meta;
  const [source, normals] = await Promise.all([
    readFile(join(folder, '../../../sources/field-workers/reference', assetId + '.json'), 'utf8'),
    readFile(join(folder, 'normals.png')),
  ]);
  const ref = JSON.parse(source);
  if (ref.assetId !== assetId || ref.glb !== meta.sourceSha256 || ref.normals !== sha(normals)
    || ref.metadata !== sha(text.trimEnd() + '\n') || ref.positions.length !== frames || ref.bounds.length !== frames
    || JSON.stringify(ref.clips) !== JSON.stringify(clips)) {
    throw new Error('Worker bind, normals or clips differ from authoring reference');
  }
  if (backSocket?.poses?.length !== frames || !(backSocket.scale > 0) || !(backSocket.travel > 0)
    || clips.map(c => c.name).sort().join() !== 'attack,build,death,forage,gather,idle,mine,walk') {
    throw new Error('Expected eight distinct work clips and a continuous back socket');
  }
  for (const clip of clips) {
    const loop = !['attack', 'death'].includes(clip.name);
    const first = clip.firstFrame, last = first + clip.frameCount - 1;
    if (clip.loopByDefault !== loop || clip.frameCount !== Math.ceil(clip.durationSeconds * fps - 1e-5) + 1
      || (loop && (ref.positions[first] !== ref.positions[last]
        || String(backSocket.poses[first]) !== String(backSocket.poses[last])))) {
      throw new Error('Invalid timing or seam: ' + clip.name);
    }
  }
  const samples = new Uint16Array(vertices * 3);
  for (let frame = 0; frame < frames; frame++) {
    const socket = backSocket.poses[frame];
    if (socket.length !== 7 || !socket.every(Number.isFinite)
      || Math.abs(Math.hypot(...socket.slice(3)) - 1) > 1e-4) {
      throw new Error('Invalid socket pose at ' + frame);
    }
    for (let lane = 0; lane < atlas.vertexLanes; lane++) {
      const start = (lane * frames + frame) * atlas.width * 3;
      const count = Math.min(atlas.width, vertices - lane * atlas.width) * 3;
      samples.set(positions.subarray(start, start + count), lane * atlas.width * 3);
    }
    if (sha(new Uint8Array(samples.buffer)) !== ref.positions[frame]) throw new Error('Vertex mismatch at ' + frame);
    const envelope = ref.bounds[frame];
    if (envelope.length !== 6 || !envelope.every(Number.isFinite) || envelope[1] < -0.001) {
      throw new Error('Invalid worker bounds at ' + frame);
    }
    const low = [65535, 65535, 65535], high = [0, 0, 0];
    for (let i = 0; i < samples.length; i++) {
      const axis = i % 3;
      low[axis] = Math.min(low[axis], samples[i]);
      high[axis] = Math.max(high[axis], samples[i]);
    }
    for (const [index, value] of [...low, ...high].entries()) {
      const axis = index % 3;
      if (Math.abs(envelope[index] - bounds.min[axis] - value * scale[axis]) > 0.001) {
        throw new Error('Decoded source bounds differ by over 1 mm at ' + frame);
      }
    }
  }
  return { asset: assetId, frames, vertices, samples: frames * vertices, failures: [] };
}
