import * as THREE from 'three';
import { expect, it } from 'vitest';
import { MeadowDrawList } from '../src/render/meadow-draw-list.js';

it('compacts visible tufts in authored blend order and restores them after fog, trampling and quality changes', () => {
  const geometry = new THREE.PlaneGeometry(1, 1);
  const xs = [12, 2, 18, 4];
  const mesh = new THREE.InstancedMesh(geometry, new THREE.MeshBasicMaterial(), xs.length);
  const tint = new THREE.InstancedBufferAttribute(new Float32Array(xs.length * 4), 4);
  xs.forEach((x, i) => {
    mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, 0, 0));
    tint.setXYZW(i, x, 0, 0, 1);
  });
  geometry.setAttribute('aTint', tint);
  const height = new THREE.InstancedBufferAttribute(new Float32Array(xs.length).fill(1), 1);
  const shade = new THREE.InstancedBufferAttribute(new Float32Array(xs), 1);
  const list = new MeadowDrawList(mesh, 24, height, shade);
  // The left cell at x=2..4 must still draw where a blade overlaps the x=4.5 edge.
  const view = new THREE.Frustum();
  view.planes[0]!.set(new THREE.Vector3(-1, 0, 0), 4.5);
  const fog = new Uint8Array(24).fill(1);
  const expectTufts = (visible: number[]) => {
    expect(mesh.count).toBe(visible.length);
    expect(mesh.visible).toBe(visible.length > 0);
    visible.forEach((x, i) => {
      expect(mesh.instanceMatrix.array[i * 16 + 12]).toBe(x);
      expect(geometry.getAttribute('aTint').getX(i)).toBe(x);
      expect(geometry.getAttribute('woodland').getX(i)).toBe(x);
    });
  };
  list.update(view, true, fog, 1);
  expectTufts([2, 4]);
  const uploaded = mesh.instanceMatrix.version;
  list.update(view, false, fog, 1);
  expect(mesh.instanceMatrix.version).toBe(uploaded);
  fog[2] = 0;
  list.update(view, false, fog, 2);
  expectTufts([4]);
  height.setX(3, 0);
  height.needsUpdate = true;
  list.update(view, false, fog, 2);
  expectTufts([]);
  fog[2] = 1;
  height.setX(3, .8);
  height.needsUpdate = true;
  view.planes[0]!.constant = 24;
  list.setDensity(.5);
  list.update(view, true, fog, 3);
  expectTufts([12, 2]);
  list.setDensity(0);
  list.update(view, false, fog, 3);
  expectTufts([]);
  list.setDensity(1);
  list.update(view, false, fog, 3);
  expectTufts(xs);
  expect(geometry.getAttribute('bladeHeight').getX(3)).toBeCloseTo(.8);
});
