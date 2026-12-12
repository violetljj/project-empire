import { Matrix4, Vector3 } from '../../client/node_modules/three/build/three.module.js';

// Position, joint order and weights determine skinning. UV seams, faceted normals
// and separately drawn backs often repeat the *same* vertex in that space.
// Hash only to locate candidates; a collision must never discard an extremum.
function bindVertices(mesh) {
  const { position, skinIndex, skinWeight } = mesh.geometry.attributes;
  const xyz = new Float64Array(position.count * 3);
  const joints = new Uint32Array(position.count * 4);
  const weights = new Float64Array(position.count * 4);
  const offsets = new Uint32Array(position.count + 1);
  const next = new Int32Array(position.count);
  const seen = new Map();
  const point = new Vector3();
  let count = 0, end = 0;
  for (let i = 0; i < position.count; i++) {
    const { x, y, z } = point.fromBufferAttribute(position, i).applyMatrix4(mesh.bindMatrix);
    const key = x + y * 7 + z * 31;
    const first = seen.get(key) ?? -1;
    const start = end;
    for (let c = 0; c < 4; c++) {
      const w = skinWeight.getComponent(i, c);
      if (w === 0) continue;
      const joint = skinIndex.getComponent(i, c);
      if (!Number.isInteger(joint) || joint < 0 || joint >= mesh.skeleton.bones.length) throw new Error('Invalid skin joint');
      joints[end] = joint;
      weights[end++] = w;
    }
    let duplicate = false;
    for (let j = first; j !== -1; j = next[j]) {
      if (xyz[j * 3] !== x || xyz[j * 3 + 1] !== y || xyz[j * 3 + 2] !== z || offsets[j + 1] - offsets[j] !== end - start) continue;
      let k = start, other = offsets[j];
      while (k < end && joints[k] === joints[other] && weights[k] === weights[other]) { k++; other++; }
      if (k === end) { duplicate = true; break; }
    }
    if (duplicate) { end = start; continue; }
    seen.set(key, count);
    next[count] = first;
    point.toArray(xyz, count * 3);
    offsets[++count] = end;
  }
  return { count, xyz, offsets, joints, weights };
}

// Called after scene.updateMatrixWorld(true). Match Three's SkinnedMesh.getVertexPosition
// arithmetic order (including both final matrix applications) and double precision.
// Three's GPU boneMatrices would introduce a float32 round-trip.
export function poseBounds(scene) {
  const objects = [];
  scene.traverse(node => { if (node.geometry) objects.push(node); });
  const [mesh] = objects;
  if (objects.length !== 1 || !mesh.isSkinnedMesh || mesh.geometry.morphAttributes.position || mesh.isInstancedMesh) {
    return box => box.setFromObject(scene, true);
  }
  const { bones, boneInverses } = mesh.skeleton;
  const palette = bones.map(() => new Matrix4());
  const { count, xyz, offsets, joints, weights } = bindVertices(mesh);
  const identity = new Matrix4();
  const rest = new Vector3(), posed = new Vector3(), part = new Vector3();
  return box => {
    box.makeEmpty();
    const inWorld = mesh.bindMatrixInverse.equals(identity) && mesh.matrixWorld.equals(identity);
    for (let i = 0; i < bones.length; i++) palette[i].multiplyMatrices(bones[i].matrixWorld, boneInverses[i]);
    for (let i = 0; i < count; i++) {
      rest.fromArray(xyz, i * 3);
      posed.set(0, 0, 0);
      for (let j = offsets[i]; j < offsets[i + 1]; j++) {
        posed.addScaledVector(part.copy(rest).applyMatrix4(palette[joints[j]]), weights[j]);
      }
      if (!inWorld) posed.applyMatrix4(mesh.bindMatrixInverse).applyMatrix4(mesh.matrixWorld);
      box.expandByPoint(posed);
    }
    return box;
  };
}
