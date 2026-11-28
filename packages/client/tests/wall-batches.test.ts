import * as THREE from 'three';
import { expect, it } from 'vitest';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { EntityGroup } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { WallBatches } from '../src/render/wall-batches.js';

it('compacts shadowless masonry to visible geometry without changing its batch or losing offscreen shadow casters', () => {
  const scene = new THREE.Scene(), walls = new WallBatches(scene);
  const fog = new SceneryFog(new THREE.DataTexture(), 1, 1, { value: true });
  const geo = new THREE.BoxGeometry(2, 2, 2), ink = new THREE.MeshStandardMaterial();
  const actors = [-5, .5, 5].map((x, id) => {
    const root = new EntityGroup(), model = new THREE.Group(), mesh = new THREE.Mesh(geo, ink);
    mesh.castShadow = true;
    root.position.x = x;
    scene.add(root);
    root.add(model);
    model.add(mesh);
    const subject = fog.track(model, 0);
    fog.update(subject, Uint8Array.of(FogState.VISIBLE));
    const entity: EntityRenderState = { id, ownerId: 0, defId: 'castle', kind: 'building', age: 'castle',
      archStyle: 'west_europe', x: 0, y: 0, z: 0, hp: 100, maxHp: 100, facingMilliDeg: 0, action: 'idle' };
    walls.track({ root, model, fog: subject, entity, motion: { mixer: null } });
    return { root, mesh, subject };
  });
  scene.updateMatrixWorld();
  const view = new THREE.Frustum();
  for (const plane of view.planes) plane.set(new THREE.Vector3(1, 0, 0), 100);
  const right = view.planes[0]!.set(new THREE.Vector3(-1, 0, 0), 0);
  walls.frame(view, true);
  const batch = scene.getObjectByName('Masonry') as THREE.InstancedMesh;
  const xs = () => Array.from({ length: batch.count }, (_, i) => batch.instanceMatrix.array[16 * i + 12]);
  expect(xs()).toEqual([-5, .5]); // Edge overlap still draws even though its origin is outside.
  const uploaded = batch.instanceMatrix.version;
  walls.frame(view, false);
  expect(batch.instanceMatrix.version).toBe(uploaded);
  right.constant = -8;
  walls.frame(view, true);
  expect(xs()).toEqual([]);
  expect(batch.visible).toBe(false);
  expect(actors.every(actor => actor.mesh.layers.mask === 0)).toBe(true);
  walls.frame(null, false); // Shadows enabled without a camera change.
  expect(xs()).toEqual([-5, .5, 5]);
  actors[2]!.root.position.x = -9;
  actors[2]!.root.invalidateMatrix();
  scene.updateMatrixWorld();
  walls.frame(view, false); // A single survivor still uses the same batch and program.
  expect(xs()).toEqual([-9]);
  actors[0]!.root.position.x = -12;
  actors[0]!.root.invalidateMatrix();
  scene.updateMatrixWorld();
  walls.frame(view, false);
  expect(xs()).toEqual([-12, -9]);
  fog.update(actors[0]!.subject, Uint8Array.of(FogState.EXPLORED));
  walls.frame(view, false);
  expect(xs()).toEqual([-9]);
  expect(actors[0]!.mesh.layers.mask).toBe(1);
  walls.untrack(actors[1]!.root);
  walls.untrack(actors[0]!.root);
  walls.frame(view, false);
  expect(batch.visible).toBe(false);
  expect(actors[2]!.mesh.layers.mask).toBe(1); // Last real actor returns to its standalone mesh.
  walls.dispose();
  fog.dispose();
  geo.dispose();
  ink.dispose();
});
