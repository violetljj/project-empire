import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';
import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { FogState, type EntityRenderState, type MapBridge, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { createSandboxScenario } from '@empire/sim';
import { AssetManager } from '../src/assets/asset-manager.js';
import { getGamePreferences, updateGamePreferences } from '../src/app/game-preferences.js';
import { AtmosphereFx } from '../src/render/atmosphere-fx.js';
import { BuildingFoundations, BuildingLifecycleFx } from '../src/render/building-lifecycle-fx.js';
import { EntitySurface } from '../src/render/entity-death-fx.js';
import { MapScenery } from '../src/render/map-scenery.js';
import { RiverReflections } from '../src/render/river-reflections.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';
import { VfxSystem } from '../src/render/vfx-system.js';
import { updateWallBastionView } from '../src/render/wall-bastions.js';

const crossings: MapBridge[] = [
  { id: 'timber', style: 'wood', startTileX: 4, startTileY: 6, endTileX: 13, endTileY: 6, widthTiles: 2, deckHeightOffset: .4 },
  { id: 'arch', style: 'stone', startTileX: 9, startTileY: 16, endTileX: 9, endTileY: 25, widthTiles: 2, deckHeightOffset: .58 },
  { id: 'bamboo', style: 'east_asia', startTileX: 28, startTileY: 15, endTileX: 19, endTileY: 15, widthTiles: 2, deckHeightOffset: .38 },
];

function riverMap(bridges: MapBridge[]): MapDocument {
  const width = 32;
  const terrain: MapDocument['terrain'] = Array.from({ length: width * width }, (_, i) => {
    const x = i % width, z = Math.floor(i / width);
    return ((x > 4 && x < 13 && z < 13) || (z > 16 && z < 25 && x < 15) ||
      (x > 19 && x < 28 && z > 10)) ? 'deep_water' : 'dirt';
  });
  return { id: 'three-crossings', name: 'Three crossings', templateId: 'open_plains',
    width, height: width, seed: 15, bridges, terrain, elevation: terrain.map((tile, i) =>
      tile === 'deep_water' ? 0 : i % width >= 13 ? 2 : 1), placements: [], playerStarts: [] };
}

function sceneryOn(map: MapDocument, createPropVisual: (key: string) => THREE.Group | null = () => null) {
  const { width, height, terrain } = map;
  const rig = buildTerrainRig(map), scene = new THREE.Scene();
  const fog = new SceneryFog(rig.fogTexture, width, height, rig.fullyVisible), reflections = new RiverReflections(map, rig);
  const props = new MapScenery(scene, map, { getTexture: () => undefined, createPropVisual }, rig, fog, reflections);
  const grid = new Uint8Array(terrain.length).fill(FogState.VISIBLE), frustum = new THREE.Frustum();
  const update = () => props.update(grid, frustum, 1);
  update();
  return { scene, rig, map, reflections, update, dispose() { props.dispose(); reflections.dispose(); fog.dispose(); rig.dispose(); } };
}

function batches(scene: THREE.Scene, name: string) {
  const result: THREE.InstancedMesh[] = [];
  scene.traverse(object => { if (object instanceof THREE.InstancedMesh && object.name === name) result.push(object); });
  return result;
}

function positions(batch: THREE.InstancedMesh) {
  const transform = new THREE.Matrix4();
  return Array.from({ length: batch.count }, (_, i) => {
    batch.getMatrixAt(i, transform);
    return new THREE.Vector3().setFromMatrixPosition(transform);
  });
}

it('uses no bridge atmosphere draws on a river without crossings', () => {
  const world = sceneryOn(riverMap([]));
  try {
    expect(batches(world.scene, 'Bridge bank approaches')).toHaveLength(0);
    expect(batches(world.scene, 'Bridge pier wakes')).toHaveLength(0);
  } finally { world.dispose(); }
});

it('seats both approaches of each bridge style on its banks and draws wet piers together at water height', () => {
  const world = sceneryOn(riverMap(crossings));
  try {
    const approaches = batches(world.scene, 'Bridge bank approaches'), foam = batches(world.scene, 'Bridge pier wakes');
    expect(approaches).toHaveLength(1);
    expect(foam).toHaveLength(1);
    const banks = positions(approaches[0]!), wakes = positions(foam[0]!);
    for (const bridge of crossings) {
      const horizontal = bridge.startTileY === bridge.endTileY;
      for (const [bx, bz] of [[bridge.startTileX, bridge.startTileY], [bridge.endTileX, bridge.endTileY]] as const) {
        const cx = bx + (horizontal ? .5 : 1), cz = bz + (horizontal ? 1 : .5);
        expect(banks.some(p => Math.hypot(p.x - cx, p.z - cz) < 2.5 &&
          Math.abs(p.y - world.rig.getHeightAtWorld(p.x, p.z)) < .22), bridge.id + ' bank').toBe(true);
      }
      expect(wakes.some(p => horizontal ? Math.abs(p.z - bridge.startTileY - 1) < 2 &&
        p.x > Math.min(bridge.startTileX, bridge.endTileX) && p.x < Math.max(bridge.startTileX, bridge.endTileX) :
        Math.abs(p.x - bridge.startTileX - 1) < 2 && p.z > bridge.startTileY && p.z < bridge.endTileY), bridge.id + ' pier').toBe(true);
    }
    for (const p of wakes) {
      expect(world.map.terrain[Math.floor(p.z) * world.map.width + Math.floor(p.x)]).toBe('deep_water');
      expect(Math.abs(p.y - world.rig.getWaterHeightAtWorld(p.x, p.z))).toBeLessThan(.09);
    }
    world.reflections.setCaptureConfig(0);
    world.update();
    expect(approaches[0]!.count).toBeGreaterThan(0);
    expect(approaches[0]!.count).toBeLessThan(banks.length);
    expect(foam[0]!.visible && foam[0]!.count > 0).toBe(false);
    world.reflections.setCaptureConfig(1/8);
    world.update();
    expect(foam[0]!.visible && foam[0]!.count === wakes.length).toBe(true);
  } finally { world.dispose(); }
});

// Decode the shipped bridge for headless raycasts. Only triangle positions/indices are needed.
// The browser uses this same Draco WASM; no GPU, image decoder or fixture mesh is involved.
async function oakTrestle() {
  const asset = (path: string) => new URL('../public/assets/' + path, import.meta.url);
  const [file, wrapper, wasmBinary] = await Promise.all([readFile(asset('models/props/prop_bridge_wood.glb')),
    readFile(asset('draco/draco_wasm_wrapper.js'), 'utf8'), readFile(asset('draco/draco_decoder.wasm'))]);
  const jsonSize = file.readUInt32LE(12), gltf = JSON.parse(file.toString('utf8', 20, 20 + jsonSize));
  const node = gltf.nodes.find((n: { extras?: { bridgeDeckLength?: number } }) => n.extras?.bridgeDeckLength);
  const primitive = gltf.meshes[node.mesh].primitives[0].extensions.KHR_draco_mesh_compression;
  const view = gltf.bufferViews[primitive.bufferView], start = 28 + jsonSize + (view.byteOffset ?? 0);
  const compressed = file.subarray(start, start + view.byteLength);
  const load = runInNewContext(wrapper + '\nDracoDecoderModule', { WebAssembly, TextDecoder, console });
  const draco = await load({ wasmBinary }), decoder = new draco.Decoder(), mesh = new draco.Mesh();
  const xyz = new draco.DracoFloat32Array(), face = new draco.DracoInt32Array();
  try {
    expect(decoder.DecodeArrayToMesh(compressed, compressed.length, mesh).ok()).toBe(true);
    decoder.GetAttributeFloatForAllPoints(mesh, decoder.GetAttributeByUniqueId(mesh, primitive.attributes.POSITION), xyz);
    const geometry = new THREE.BufferGeometry(), material = new THREE.MeshStandardMaterial();
    geometry.setAttribute('position', new THREE.BufferAttribute(Float32Array.from({ length: xyz.size() }, (_, i) => xyz.GetValue(i)), 3));
    const indices = new Uint32Array(mesh.num_faces() * 3);
    for (let i = 0; i < mesh.num_faces(); i++) {
      decoder.GetFaceFromMesh(mesh, i, face);
      for (let j = 0; j < 3; j++) indices[3 * i + j] = face.GetValue(j);
    }
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    geometry.computeVertexNormals();
    const model = new THREE.Group(); model.userData = node.extras;
    model.add(new THREE.Mesh(geometry, material));
    return { model, dispose() { geometry.dispose(); material.dispose(); } };
  } finally { for (const owned of [face, xyz, mesh, decoder]) draco.destroy(owned); }
}

it('lands both undeclared slope-march oak trestles on the sand and keeps the wet decks clear', async () => {
  const { map } = createSandboxScenario('slope_march', new ContentRegistry([BASE_CONTENT_PACK]), 42);
  expect(map.bridges ?? []).toHaveLength(0);
  const oak = await oakTrestle(), world = sceneryOn(map, key => key === 'prop_bridge_wood' ? oak.model : null);
  try {
    world.scene.updateMatrixWorld(true);
    const decks: THREE.InstancedMesh[] = [];
    world.scene.traverse(o => { if (o instanceof THREE.InstancedMesh && o.visible && o.name.startsWith('prop_bridge_wood')) decks.push(o); });
    const lanes = new Set(decks.flatMap(batch => positions(batch).map(p => p.x)));
    expect(lanes.size).toBe(2);
    const banks = batches(world.scene, 'Bridge bank approaches'), foam = batches(world.scene, 'Bridge pier wakes');
    expect(banks).toHaveLength(1); expect(foam).toHaveLength(1);
    const approaches = positions(banks[0]!), wakes = positions(foam[0]!);
    const ray = new THREE.Raycaster();
    ray.ray.direction.set(0, -1, 0);
    for (const x of lanes) {
      const plank = (z: number) => {
        ray.ray.origin.set(x + .04, 4, z);
        return ray.intersectObjects(decks, false)[0]?.point;
      };
      for (const side of [-1, 1]) {
        // Scan inland to river so this measures the first actual plank, including its bevel.
        let contact: THREE.Vector3 | undefined;
        for (let d = 3; d >= 1.5 && !contact; d -= .04) contact = plank(24.5 + side * d);
        expect(contact).toBeDefined();
        const { y, z } = contact!;
        expect(map.terrain[Math.floor(z) * map.width + Math.floor(x)]).toBe('sand');
        expect(Math.abs(y - world.rig.getHeightAtWorld(x, z))).toBeLessThan(.085);
        expect(approaches.some(p => Math.hypot(p.x - x, p.z - z) < 1.2)).toBe(true);
      }
      for (const z of [23.4, 24.18, 24.82, 25.6]) {
        const top = plank(z) ?? plank(z + .03); // Narrow seams separate the oak boards.
        expect(top).toBeDefined();
        expect(top!.y - world.rig.getWaterHeightAtWorld(x, top!.z)).toBeGreaterThan(.04);
      }
      expect(wakes.some(p => Math.abs(p.x - x) < 1 && map.terrain[Math.floor(p.z) * map.width + Math.floor(x)] === 'shallow_water')).toBe(true);
    }
  } finally { world.dispose(); oak.dispose(); }
});

function building(id: number, defId: string, x: number, z: number, ownerId = 0): EntityRenderState {
  return { id, defId, ownerId, kind: 'building', hp: 100, maxHp: 100, archStyle: 'generic', age: 'feudal',
    x: x * 1000, y: z * 1000, z: 0, facingMilliDeg: 0, action: 'idle' };
}

it('scorches only the observed building’s own yard and releases its damage binding when removed', () => {
  const map = riverMap([]), rig = buildTerrainRig(map), scene = new THREE.Scene();
  const town = new AtmosphereFx(scene, map, rig), foundations = new BuildingFoundations();
  const vfx = new VfxSystem(scene, rig.fogTexture), assets = new AssetManager();
  const geometry = new THREE.BoxGeometry(2, 2, 2).translate(0, 1, 0), material = new THREE.MeshStandardMaterial();
  const frame = () => town.frame(0, new THREE.Vector3(), new THREE.Frustum(), false, null, 0);
  function place(id: number, defId: string, x: number) {
    const e = building(id, defId, x, 3.5, id);
    const root = new THREE.Group(), model = new THREE.Group(), marks = new THREE.Group();
    root.position.set(x, 0, 3.5); model.add(new THREE.Mesh(geometry, material)); root.add(marks, model); scene.add(root);
    const { base } = foundations.place(e, root, model, marks, rig);
    town.addBuilding(id, marks, base, false);
    const surface = new EntitySurface(root), fx = new BuildingLifecycleFx(e, root, model, 2, assets, vfx, surface);
    return { e, marks, base, fx, surface };
  }
  const keep = place(1, 'castle', 3.5), market = place(2, 'market', 17.5);
  try {
    frame();
    const aprons = scene.getObjectByName('Compacted earth') as THREE.Mesh;
    expect(aprons).toBeDefined();
    expect(keep.marks.children).toEqual([]);
    expect(market.marks.children).toEqual([]);
    expect(keep.base.yardStyle).not.toBe(market.base.yardStyle);
    const mergedGeometry = aprons.geometry;
    const scorchAttr = () => aprons.geometry.getAttribute('groundScorch') as THREE.BufferAttribute;
    const total = scorchAttr().count, keepCount = total / 2;
    const at = (hp: number, visible: boolean) => keep.fx.sync({ ...keep.e, hp }, visible, 0);
    at(10, false); expect(scorchAttr().getX(0)).toBe(0);
    at(42, true); const partial = scorchAttr().getX(0);
    expect(partial).toBeGreaterThan(0);
    at(10, true); const severe = scorchAttr().getX(0);
    expect(severe).toBeGreaterThan(partial);
    expect(scorchAttr().array.slice(keepCount)).toEqual(new Float32Array(keepCount));
    at(100, false); expect(scorchAttr().getX(0)).toBe(severe);
    expect(scorchAttr().getX(keepCount)).toBe(0);
    at(100, true); expect(scorchAttr().getX(0)).toBe(0);
    const release = vi.spyOn(mergedGeometry, 'dispose');
    town.removeBuilding(keep.e.id);
    frame();
    expect(release).toHaveBeenCalledTimes(1);
    expect(keep.base.onGroundScorch).toBeUndefined();
    at(10, true);
    expect(scorchAttr().array).toEqual(new Float32Array(keepCount));
  } finally {
    for (const b of [keep, market]) { b.fx.dispose(); b.surface.dispose(); }
    town.dispose(); foundations.dispose(); vfx.dispose(); rig.dispose(); geometry.dispose(); material.dispose();
  }
});

it('moves castellated piers with the wall ends and corners, keeping each owner and material separate', () => {
  const scene = new THREE.Scene(), assets = new AssetManager(), texture = new THREE.DataTexture();
  const borrowed = vi.spyOn(texture, 'dispose');
  vi.spyOn(assets, 'getTexture').mockReturnValue(texture);
  const vfx = new VfxSystem(scene, texture);
  const actors: { fx: BuildingLifecycleFx; surface: EntitySurface }[] = [];
  const masonry = new THREE.BoxGeometry(1, 1, .33).translate(0, .5, 0), paint = new THREE.MeshStandardMaterial();
  function place(x: number, z: number, defId = 'stone_wall', owner = 1, progress = 1) {
    const state = { ...building(actors.length + 1, defId, x, z, owner), constructionProgress: progress };
    const root = new THREE.Group(), model = new THREE.Group(), surface = new EntitySurface(root);
    root.position.set(x, 2, z); model.add(new THREE.Mesh(masonry, paint)); root.add(model); scene.add(root);
    root.updateMatrixWorld();
    const fx = new BuildingLifecycleFx(state, root, model, 1, assets, vfx, surface);
    actors.push({ fx, surface });
    fx.sync(state, true);
    return { fx, state };
  }
  const advance = () => { for (const actor of actors) actor.fx.frame(.6, true); };
  const stoneTiles = () => positions(batches(scene, 'WallBastions:stone')[0]!).map(p => [p.x, p.z].join(',')).sort();
  try {
    place(5.5, 6.5); const center = place(6.5, 6.5);
    advance();
    expect(stoneTiles()).toEqual(['5.5,6.5', '6.5,6.5']);
    const extension = place(7.5, 6.5, 'stone_wall', 1, .5);
    advance();
    expect(stoneTiles()).toEqual(['5.5,6.5', '6.5,6.5']);
    extension.fx.sync({ ...extension.state, constructionProgress: 1 }, true);
    advance();
    expect(stoneTiles()).toEqual(['5.5,6.5', '7.5,6.5']);
    place(6.5, 7.5, 'stone_wall', 2);
    place(6.5, 5.5, 'palisade_wall');
    advance();
    expect(stoneTiles()).toEqual(['5.5,6.5', '6.5,7.5', '7.5,6.5']);
    const south = place(5.5, 7.5); advance();
    expect(stoneTiles()).toContain('5.5,6.5'); // L
    place(4.5, 6.5); advance();
    expect(stoneTiles()).toContain('5.5,6.5'); // T
    place(5.5, 5.5); advance();
    expect(stoneTiles()).toContain('5.5,6.5'); // cross
    south.fx.dispose(); center.fx.dispose(); advance();
    expect(stoneTiles()).not.toContain('6.5,6.5');
    const stone = batches(scene, 'WallBastions:stone'), wood = batches(scene, 'WallBastions:wood');
    expect(stone).toHaveLength(1); expect(wood).toHaveLength(1); expect(wood[0]!.count).toBe(1);
    const camera = new THREE.OrthographicCamera(-4, 4, 4, -4, .1, 80), liveStone = stone[0]!.count;
    const pan = (x: number) => {
      camera.position.set(x, 15, 11); camera.lookAt(x, 2, 6); camera.updateMatrixWorld();
      const view = new THREE.Frustum().setFromProjectionMatrix(camera.projectionMatrix.clone().multiply(camera.matrixWorldInverse));
      updateWallBastionView(scene, view, true);
    };
    pan(100); expect([stone[0]!.count, wood[0]!.count]).toEqual([0, 0]);
    pan(6); expect([stone[0]!.count, wood[0]!.count]).toEqual([liveStone, 1]);
    const released = [...stone, ...wood].flatMap(batch => {
      const mat = batch.material as THREE.MeshStandardMaterial;
      expect(mat).toBeInstanceOf(THREE.MeshStandardMaterial);
      expect(mat.map).toBeInstanceOf(THREE.Texture);
      batch.computeBoundingBox();
      expect(batch.boundingBox!.max.y).toBeGreaterThanOrEqual(3.27);
      expect(batch.boundingBox!.max.y).toBeLessThanOrEqual(3.39);
      const owned = [vi.spyOn(batch, 'dispose'), vi.spyOn(batch.geometry, 'dispose'), vi.spyOn(mat, 'dispose')];
      if (mat.map && mat.map !== texture) owned.push(vi.spyOn(mat.map, 'dispose'));
      return owned;
    });
    for (const actor of actors) actor.fx.dispose();
    expect(released.every(spy => spy.mock.calls.length === 1)).toBe(true);
    expect(batches(scene, 'WallBastions:stone')).toHaveLength(0);
    expect(batches(scene, 'WallBastions:wood')).toHaveLength(0);
    expect(borrowed).not.toHaveBeenCalled();
  } finally {
    for (const actor of actors) { actor.fx.dispose(); actor.surface.dispose(); }
    masonry.dispose(); paint.dispose(); vfx.dispose(); texture.dispose();
  }
});

it('gates roof fire by visibility and damage, then caps, recycles and disposes a saturated siege', () => {
  const scene = new THREE.Scene(), fog = new THREE.DataTexture(), vfx = new VfxSystem(scene, fog);
  const root = new THREE.Group(), model = new THREE.Group(), surface = new EntitySurface(root);
  root.add(model); scene.add(root);
  const state = building(7, 'barracks', 5.5, 8.5);
  root.position.set(5.5, 1, 8.5);
  const fx = new BuildingLifecycleFx(state, root, model, 2, new AssetManager(), vfx, surface);
  const emissions = () => scene.children.filter((o): o is THREE.Mesh =>
    o instanceof THREE.Mesh && o.visible && /^VFX (ember|ash|soot|flame)$/.test(o.name));
  const count = () => emissions().reduce((sum, o) => sum + (o instanceof THREE.InstancedMesh ? o.count : 1), 0);
  const previous = getGamePreferences().graphicsQuality;
  const borrowed = vi.spyOn(fog, 'dispose');
  const releaseChecks = new Map<THREE.Material | THREE.BufferGeometry | THREE.InstancedMesh, ReturnType<typeof vi.fn>>();
  try {
    fx.sync(state, true); fx.frame(1, true);
    fx.sync({ ...state, hp: 20 }, false); fx.frame(1, false);
    expect(count()).toBe(0);
    fx.sync({ ...state, hp: 20 }, true);
    for (let i = 0; i < 8; i++) fx.frame(.6, true);
    expect(emissions().map(o => o.name)).toEqual(expect.arrayContaining(['VFX soot', 'VFX flame', 'VFX ember']));
    vfx.update(8);
    expect(count()).toBe(0);

    let lowerCapacity = 0;
    for (const quality of ['low', 'ultra'] as const) {
      updateGamePreferences({ graphicsQuality: quality });
      for (let i = 0; i < 250; i++) vfx.spawnSmokePuff(5.5, 2, 8.5, 'ember');
      const batch = batches(scene, 'VFX ember');
      expect(batch).toHaveLength(1);
      const capacity = batch[0]!.count;
      if (quality === 'low') lowerCapacity = capacity;
      else expect(capacity).toBeGreaterThan(lowerCapacity);
      expect(capacity).toBeGreaterThan(0);
      expect(capacity).toBeLessThanOrEqual(batch[0]!.instanceMatrix.count);
      for (let i = 0; i < 300; i++) fx.frame(1, true);
      expect(count()).toBeGreaterThan(capacity);
      expect(count()).toBeLessThanOrEqual(199);
      const allocated = new Set(emissions());
      for (const o of allocated) {
        const resources = [o.geometry, ...[o.material].flat(), ...(o instanceof THREE.InstancedMesh ? [o] : [])];
        for (const resource of resources) {
          if (releaseChecks.has(resource)) continue;
          const onDispose = vi.fn();
          resource.addEventListener('dispose', onDispose);
          releaseChecks.set(resource, onDispose);
        }
      }
      vfx.update(8);
      expect(count()).toBe(0);
      fx.frame(1, true);
      expect(count()).toBeGreaterThan(0);
      expect(emissions().every(o => allocated.has(o))).toBe(true);
      vfx.update(8);
    }
  } finally {
    fx.dispose(); surface.dispose(); vfx.dispose(); updateGamePreferences({ graphicsQuality: previous });
    expect(borrowed).not.toHaveBeenCalled();
    fog.dispose();
  }
  expect(releaseChecks.size).toBeGreaterThan(1);
  expect([...releaseChecks.values()].every(released => released.mock.calls.length === 1)).toBe(true);
  expect(scene.children).toEqual([root]);
});
