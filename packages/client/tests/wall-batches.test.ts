import * as THREE from 'three';
import { expect, it } from 'vitest';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { EntityGroup } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { WallBatches } from '../src/render/wall-batches.js';
import { swatchBases } from '../src/render/entity-variety.js';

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
    const node = { root, model, fog: subject, entity, motion: { mixer: null } };
    walls.track(node);
    return { root, mesh, subject, node };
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
  batch.instanceMatrix.clearUpdateRanges();
  actors[0]!.root.invalidateMatrix();
  scene.updateMatrixWorld();
  walls.frame(view, false, actors.map(actor => actor.node).reverse());
  expect(batch.instanceMatrix.version).toBe(uploaded);
  expect(batch.instanceMatrix.updateRanges).toEqual([]);
  expect(xs()).toEqual([-5, .5]);
  walls.frame(view, false, actors.map(actor => actor.node));
  actors[1]!.root.position.x = .25;
  scene.updateMatrixWorld();
  walls.frame(view, false);
  expect(xs()).toEqual([-5, .25]);
  expect(batch.instanceMatrix.updateRanges).toEqual([{ start: 16, count: 16 }]);
  actors[1]!.root.position.x = .5;
  scene.updateMatrixWorld();
  walls.frame(view, false);
  right.constant = -8;
  walls.frame(view, true);
  expect(xs()).toEqual([]);
  expect(batch.visible).toBe(false);
  expect(actors.every(actor => actor.mesh.layers.mask === 0)).toBe(true);
  walls.frame(null, false); // Shadows enabled without a camera change.
  expect(xs()).toEqual([-5, .5, 5]);
  walls.frame(null, false, [actors[0]!.node, actors[1]!.node]);
  expect(xs()).toEqual([-5, .5]);
  expect(actors[2]!.mesh.layers.mask).toBe(1);
  const culledUpload = batch.instanceMatrix.version;
  walls.frame(null, false);
  expect(batch.instanceMatrix.version).toBe(culledUpload);
  walls.frame(null, false, actors.map(actor => actor.node));
  expect(xs()).toEqual([-5, .5, 5]);
  batch.instanceMatrix.clearUpdateRanges();
  walls.frame(null, false, [actors[0]!.node, actors[2]!.node]);
  expect(xs()).toEqual([-5, 5]);
  expect(batch.instanceMatrix.updateRanges).toEqual([{ start: 16, count: 16 }]); // Only the vacated slot is filled.
  walls.frame(null, false, actors.map(actor => actor.node));
  actors[2]!.root.position.x = -9;
  actors[2]!.root.invalidateMatrix();
  scene.updateMatrixWorld();
  walls.frame(view, false); // A single survivor still uses the same batch and program.
  expect(xs()).toEqual([-9]);
  actors[0]!.root.position.x = -12;
  actors[0]!.root.invalidateMatrix();
  scene.updateMatrixWorld();
  walls.frame(view, false);
  expect(xs()).toEqual([-9, -12]); // The survivor keeps slot zero as the next part enters.
  batch.instanceMatrix.clearUpdateRanges();
  fog.update(actors[0]!.subject, Uint8Array.of(FogState.EXPLORED));
  walls.frame(view, false);
  expect(xs()).toEqual([-9]);
  expect(batch.instanceMatrix.updateRanges).toEqual([]); // Removing the tail needs no upload.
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

it('updates moving equipment without invalidating or depending on the static view roster', () => {
  const scene = new THREE.Scene(), walls = new WallBatches(scene);
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: true });
  const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshStandardMaterial();
  const actors = [0, 1, 2].map(id => {
    const root = new EntityGroup(), model = new THREE.Group(), mesh = new THREE.Mesh(geometry, ink);
    root.position.x = id;
    scene.add(root);
    root.add(model);
    model.add(mesh);
    const subject = fog.track(model, 0);
    fog.update(subject, Uint8Array.of(FogState.VISIBLE));
    const entity: EntityRenderState = { id, ownerId: 0, defId: 'spearman', kind: 'unit', age: 'dark',
      archStyle: 'west_europe', x: 0, y: 0, z: 0, hp: 100, maxHp: 100, facingMilliDeg: 0, action: 'idle' };
    return { root, model, fog: subject, entity, motion: { mixer: new THREE.AnimationMixer(model) } };
  });
  walls.frame(null, true, []);
  for (const node of actors) walls.track(node);
  expect(walls.needsViewRefresh).toBe(false);
  actors[2]!.root.visible = false;
  scene.updateMatrixWorld();
  walls.frame(null, false);
  const batch = scene.getObjectByName('Rigid model parts') as THREE.InstancedMesh;
  expect(batch.count).toBe(2);
  actors[2]!.root.visible = true;
  scene.updateMatrixWorld();
  walls.frame(null, false);
  expect((scene.getObjectByName('Rigid model parts') as THREE.InstancedMesh).count).toBe(3);
  expect(walls.needsViewRefresh).toBe(false);
  walls.dispose();
  fog.dispose();
  texture.dispose();
  geometry.dispose();
  ink.dispose();
});

it('batches explored trees shadowlessly and transfers their meshes back to the live view', () => {
  const scene = new THREE.Scene(), walls = new WallBatches(scene);
  const texture = new THREE.DataTexture();
  const fog = new SceneryFog(texture, 1, 1, { value: false });
  const geometry = new THREE.BoxGeometry(), base = new THREE.MeshStandardMaterial();
  const nodes = [0x5a7832, 0x698155, 0x9c8e53].map((colour, id) => {
    const ink = base.clone();
    ink.color.setHex(colour);
    swatchBases.set(ink, base);
    const root = new EntityGroup(), model = new THREE.Group(), mesh = new THREE.Mesh(geometry, ink);
    mesh.castShadow = mesh.receiveShadow = true;
    root.position.x = id;
    scene.add(root);
    root.add(model);
    model.add(mesh);
    const subject = fog.track(model, 0);
    fog.update(subject, Uint8Array.of(FogState.EXPLORED));
    const entity: EntityRenderState = { id, ownerId: -1, defId: 'oak_tree', kind: 'resource', age: 'dark',
      archStyle: 'west_europe', x: 0, y: 0, z: 0, hp: 100, maxHp: 100, facingMilliDeg: 0, action: 'idle' };
    return { root, model, fog: subject, entity, motion: { mixer: null }, mesh, ink };
  });
  for (const node of nodes) walls.track(node);
  scene.updateMatrixWorld();
  walls.frame(null, true, nodes);
  const remembered = scene.getObjectByName('Remembered resources') as THREE.InstancedMesh;
  expect(remembered.count).toBe(3);
  expect(remembered.castShadow).toBe(false);
  expect(remembered.receiveShadow).toBe(true);
  const colour = new THREE.Color();
  remembered.getColorAt(2, colour);
  expect(colour.getHex()).toBe(nodes[2]!.ink.color.getHex());
  const uploaded = remembered.instanceMatrix.version;
  walls.frame(null, true, nodes);
  expect(remembered.instanceMatrix.version).toBe(uploaded);

  for (const node of nodes.slice(0, 2)) fog.update(node.fog, Uint8Array.of(FogState.VISIBLE));
  walls.frame(null, true, nodes);
  const live = scene.getObjectByName('Resource instances') as THREE.InstancedMesh;
  expect(live.count).toBe(2);
  expect(live.castShadow).toBe(true);
  expect(remembered.count).toBe(1);
  expect(nodes.map(node => node.mesh.layers.mask)).toEqual([0, 0, 0]);
  fog.update(nodes[2]!.fog, Uint8Array.of(FogState.UNEXPLORED));
  walls.frame(null, true, nodes.slice(0, 2));
  expect(remembered.visible).toBe(false);
  walls.dispose();
  expect(nodes.map(node => node.mesh.layers.mask)).toEqual([1, 1, 1]);
  fog.dispose();
  texture.dispose();
  geometry.dispose();
  base.dispose();
  for (const node of nodes) node.ink.dispose();
});
