import { T } from './gltf.mjs';

export const vertexStride = 96;
const identity = new T.Matrix4();
const pos = new T.Vector3(), normal = new T.Vector3(), tangent = new T.Vector3(), nmat = new T.Matrix3();
const tmp = new T.Matrix4();

// Bake static node transforms, retain each animated vertex's exact local joint indices.
// The exported GPU palette also covers rigid attachments animated by parent bones.
export function rigFor(pieces, animated) {
  const sources = [], offsets = new Map(), shared = new Map();
  for (const piece of pieces) {
    if (!animated) { offsets.set(piece, 0); continue; }
    if (!piece.isSkinnedMesh) {
      offsets.set(piece, sources.length);
      sources.push(() => piece.matrixWorld);
      continue;
    }
    const skeleton = piece.skeleton;
    const key = skeleton.uuid + '/' + piece.bindMatrix.elements.join(',');
    if (!shared.has(key)) {
      shared.set(key, sources.length);
      for (let i = 0; i < skeleton.bones.length; i++) {
        sources.push(() => tmp.multiplyMatrices(piece.matrixWorld, piece.bindMatrixInverse)
          .multiply(skeleton.bones[i].matrixWorld).multiply(skeleton.boneInverses[i]).multiply(piece.bindMatrix));
      }
    }
    offsets.set(piece, shared.get(key));
  }
  return { sources, offsets };
}

export function appendGeometry(part, animated, jointBase, vertexBase) {
  const geo = part.geometry, attr = geo.attributes, vertexCount = attr.position.count;
  const bytes = Buffer.alloc(vertexCount * vertexStride);
  const floats = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.length / 4);
  const joints = new Uint16Array(bytes.buffer, bytes.byteOffset, bytes.length / 2);
  const world = animated ? identity : part.matrixWorld;
  nmat.getNormalMatrix(world);
  for (let i = 0; i < vertexCount; i++) {
    const o = i * 24;
    pos.fromBufferAttribute(attr.position, i).applyMatrix4(world).toArray(floats, o);
    normal.fromBufferAttribute(attr.normal, i).applyNormalMatrix(nmat).toArray(floats, o + 3);
    const uv = attr.uv, uv1 = attr.uv1 ?? uv;
    floats[o + 6] = uv?.getX(i) ?? 0;
    floats[o + 7] = uv?.getY(i) ?? 0;
    const color = attr.color;
    floats[o + 8] = color?.getX(i) ?? 1;
    floats[o + 9] = color?.getY(i) ?? 1;
    floats[o + 10] = color?.getZ(i) ?? 1;
    floats[o + 11] = color?.itemSize === 4 ? color.getW(i) : 1;
    const ji = attr.skinIndex, sw = attr.skinWeight;
    for (let k = 0; k < 4; k++) {
      joints[o * 2 + 24 + k] = jointBase + (ji?.getComponent(i, k) ?? 0);
      floats[o + 14 + k] = sw?.getComponent(i, k) ?? Number(k === 0);
    }
    floats[o + 18] = uv1?.getX(i) ?? 0;
    floats[o + 19] = uv1?.getY(i) ?? 0;
    if (attr.tangent) {
      tangent.fromBufferAttribute(attr.tangent, i).transformDirection(world).toArray(floats, o + 20);
      floats[o + 23] = attr.tangent.getW(i);
    }
  }
  const source = geo.index?.array ?? Array.from({length: vertexCount}, (_, i) => i);
  const indices = Uint32Array.from(source, value => value + vertexBase);
  if (!animated && world.determinant() < 0) {
    for (let i = 0; i < indices.length; i += 3) [indices[i + 1], indices[i + 2]] = [indices[i + 2], indices[i + 1]];
  }
  return { bytes, indices: Buffer.from(indices.buffer), vertexCount };
}

export function chooseClip(clips, actor) {
  const moving = actor.track?.some((v, i, t) => i % 3 !== 2 && v !== t[i % 3]);
  const name = moving ? 'walk' : {attacking:'attack', gathering:'gather', building:'build'}[actor.action] ?? 'idle';
  return clips.find(clip => clip.name.toLowerCase().includes(name)) ?? clips[0];
}

export function sampleClip(root, clip, sources) {
  const duration = clip?.duration || 1;
  const steps = clip ? Math.max(1, Math.ceil(duration * 60)) : 1;
  const matrices = new Float32Array((steps + 1) * sources.length * 16);
  const mixer = new T.AnimationMixer(root);
  if (clip) mixer.clipAction(clip).reset().play();
  for (let step = 0; step <= steps; step++) {
    // The endpoint follows the same looping policy as AnimationMixer.setTime.
    mixer.setTime(step * duration / steps);
    root.updateMatrixWorld(true);
    for (let j = 0; j < sources.length; j++) sources[j]().toArray(matrices, (step * sources.length + j) * 16);
  }
  mixer.stopAllAction();
  mixer.uncacheRoot(root);
  root.updateMatrixWorld(true);
  return { duration, steps, joints: sources.length, bytes: Buffer.from(matrices.buffer) };
}
