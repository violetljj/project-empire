import assert from 'node:assert/strict';
import test from 'node:test';
import {
  Bone, Box3, BufferGeometry, Float32BufferAttribute, Group, Matrix4, Skeleton,
  SkinnedMesh, Uint16BufferAttribute,
} from '../../client/node_modules/three/build/three.module.js';
import { poseBounds } from './vat-pose.mjs';
import { checkGuardRanks } from './guard-frames.mjs';
import { checkSingleMesh } from './vat-bounds.mjs';

function character() {
  const geometry = new BufferGeometry();
  // A UV seam, a second binding for the same point, a hash collision, and a
  // two-bone blend with an unused weight slot between the influences.
  geometry.setAttribute('position', new Float32BufferAttribute([7,0,0, 7,0,0, 7,0,0, 0,1,0, 0,0,-3], 3));
  geometry.setAttribute('skinIndex', new Uint16BufferAttribute([0,0,0,0, 0,0,0,0, 1,0,0,0, 0,0,0,0, 0,0,1,0], 4));
  geometry.setAttribute('skinWeight', new Float32BufferAttribute([1,0,0,0, 1,0,0,0, 1,0,0,0, 1,0,0,0, .25,0,.75,0], 4));
  const mesh = new SkinnedMesh(geometry);
  const root = new Bone(), tip = new Bone();
  mesh.add(root);
  root.add(tip);
  mesh.bind(new Skeleton([root, tip]), new Matrix4());
  const scene = new Group();
  scene.add(mesh);
  return { scene, mesh, root, tip };
}

test('exact skinned boxes match Three over animated bone, mesh and scene transforms', () => {
  const { scene, mesh, root, tip } = character();
  const sample = poseBounds(scene);
  for (let i = 0; i < 12; i++) {
    scene.rotation.y = i / 8;
    mesh.position.x = -i / 11;
    root.rotation.x = i / 13;
    tip.position.set(i, -i, 2 * i);
    tip.rotation.z = -i / 7;
    scene.updateMatrixWorld(true);
    assert.deepEqual(sample(new Box3()), new Box3().setFromObject(scene, true));
  }
});

test('animated morph targets still use live positions', () => {
  const { scene, mesh } = character();
  mesh.geometry.morphAttributes.position = [new Float32BufferAttribute(new Array(15).fill(10), 3)];
  mesh.updateMorphTargets();
  const sample = poseBounds(scene);
  for (const weight of [0, 1]) {
    mesh.morphTargetInfluences[0] = weight;
    scene.updateMatrixWorld(true);
    assert.deepEqual(sample(new Box3()), new Box3().setFromObject(scene, true));
  }
});

test('an invalid nonzero joint is not silently coerced by the packed arrays', () => {
  const { scene, mesh } = character();
  mesh.geometry.attributes.skinIndex.setX(1, 42);
  assert.throws(() => poseBounds(scene), /Invalid skin joint/);
});

test('front-only checks keep masks, and reversed backs require an exact vertex match', () => {
  const bytes = Buffer.alloc(1024);
  const accessors = [], bufferViews = [];
  let offset = 28;
  function stream(type, count, stride, componentType = 5126) {
    const bufferView = bufferViews.push({ buffer: 0, byteOffset: offset - 28 }) - 1;
    offset += count * stride;
    return accessors.push({ type, count, bufferView, componentType }) - 1;
  }
  const position = stream('VEC3', 7, 12);
  const normal = stream('VEC3', 7, 12);
  const tangent = stream('VEC4', 7, 16);
  const color = stream('VEC4', 7, 4, 5121);
  accessors[color].normalized = true;
  const indices = stream('SCALAR', 6, 2, 5123);
  const at = index => 28 + bufferViews[index].byteOffset;
  for (let i = 0; i < 7; i++) {
    bytes.writeUInt32LE(i === 6 ? 0xffffffff : 0xffffff00, at(color) + 4 * i);
    bytes.writeFloatLE(i % 3, at(position) + 12 * i);
    bytes.writeFloatLE(i < 3 ? 1 : -1, at(normal) + 12 * i);
  }
  [0, 1, 2, 3, 5, 4].forEach((v, i) => bytes.writeUInt16LE(v, at(indices) + 2 * i));
  const extras = { empireTeamColorAttribute: 'COLOR_0.r', empireFrontVertices: 3, empireFrontTriangles: 1 };
  const attributes = { POSITION: position, NORMAL: normal, TANGENT: tangent, COLOR_0: color };
  const gltf = { accessors, bufferViews, materials: [{ name: 'MAT_VAT_ATLAS', doubleSided: false }],
    nodes: [{ mesh: 0 }], meshes: [{ primitives: [{ material: 0, indices, attributes, extras }] }] };
  const meta = { assetId: 'v2_test', vertices: 7, primitives: [{ node: 0, mesh: 0, primitive: 0, vertexOffset: 0,
    vertexCount: 7, positionAccessor: position, isTeamColor: false, teamColorAttribute: 'COLOR_0.r' }] };
  const check = () => checkSingleMesh(bytes, gltf, meta);
  check();
  bytes.writeFloatLE(-.999999, at(normal) + 12 * 3);
  assert.throws(check, /no matching/);
  accessors[indices].count = 3;
  check();
  bytes.writeUInt32LE(0xffffffff, at(color));
  assert.throws(check, /mixes team/);
});

test('alternate guard indices cannot change VAT addresses, masks or tier order', () => {
  const attributes = { POSITION: 5, NORMAL: 6, COLOR_0: 7 };
  const accessors = [15, 12, 9, 6].map(count => ({ count, componentType: 5123, bufferView: 0 }));
  const meshes = accessors.map((_, i) => ({ name: 'GuardLOD' + i,
    primitives: [{ material: 0, mode: 4, indices: i, attributes: { ...attributes } }] }));
  const gltf = { meshes, accessors, bufferViews: [{ byteLength: 24 }] };
  const bytes = Buffer.alloc(24);
  [0,1,2,3,4,5,1,2,6,4,5,7].forEach((v, i) => bytes.writeUInt16LE(v, 2 * i));
  const check = () => checkGuardRanks(bytes, gltf, meshes[0].primitives[0],
    i => ({ acc: accessors[i], offset: 0 }), [0,0,0,255,255,255,0,255]);
  check();
  meshes[1].primitives[0].attributes.POSITION++;
  assert.throws(check, /stream mismatch/);
  meshes[1].primitives[0].attributes.POSITION--;
  accessors[3].count = 9;
  assert.throws(check, /index stream/);
  accessors[3].count = 6;
  bytes.writeUInt16LE(4, 0);
  assert.throws(check, /triangle/);
});
