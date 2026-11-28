import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import type { EntityRenderState, ModelAssetEntry, PlayerHudState } from '@empire/contracts';
import { uploadOpeningTextures } from '../src/assets/opening-textures.js';
import { prepareSkinIndexLayout } from '../src/assets/skin-index-layout.js';
import { cacheActorSkin } from '../src/render/actor-skin-palette.js';
import { crowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { installShadowProxy, shadowCasterGeometry } from '../src/render/shadow-proxy.js';
import { StaticShadowCache } from '../src/render/static-shadow-cache.js';
import { resolveQualityProfile } from '../src/render/perf-governor.js';
import { SnapshotDeltaEncoder, restoreSnapshotDelta } from '../src/worker/snapshot-delta.js';
import type { ClientBattleSnapshot, SnapshotPacket } from '../src/worker/sim.worker.js';

it('moves an attached skinned actor between pose samples without uploading or leaving its feet behind', () => {
  const root = new EntityGroup(), model = new THREE.Group(), bone = new THREE.Bone();
  const skin = new THREE.SkinnedMesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial());
  skin.geometry.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0], 3));
  skin.geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute([0, 0, 0, 0], 4));
  skin.geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute([1, 0, 0, 0], 4));
  root.add(model); model.add(skin, bone);
  bone.position.x = 2;
  root.updateMatrixWorld(true);
  const skeleton = new THREE.Skeleton([bone]);
  skin.bind(skeleton);
  skeleton.computeBoneTexture();
  cacheActorSkin(root, skin, model);
  root.setPoseThrottled(true);
  const draw = () => {
    root.updateMatrixWorld();
    skeleton.update();
    const gpu = new THREE.Vector3().applyMatrix4(skin.bindMatrix)
      .applyMatrix4(new THREE.Matrix4().fromArray(skeleton.boneMatrices))
      .applyMatrix4(skin.bindMatrixInverse).applyMatrix4(skin.matrixWorld);
    const picked = skin.getVertexPosition(0, new THREE.Vector3()).applyMatrix4(skin.matrixWorld);
    expect(picked.distanceTo(gpu)).toBeLessThan(.0001);
    return gpu;
  };
  expect(draw().x).toBeCloseTo(0);
  const upload = skeleton.boneTexture!.version, pose = root.poseVersion;
  root.position.set(12, 0, -4);
  root.rotation.y = Math.PI / 2;
  root.invalidateMatrix();
  expect(draw().distanceTo(root.position)).toBeLessThan(.0001);
  expect([root.poseVersion, skeleton.boneTexture!.version]).toEqual([pose, upload]);
  bone.position.x += 1;
  root.invalidatePose();
  expect(draw().z).toBeCloseTo(-5);
  expect(skeleton.boneTexture!.version).toBe(upload + 1);
  expect(bone.visible).toBe(false);
  const equipment = new THREE.Object3D();
  bone.add(equipment);
  expect(bone.visible).toBe(true);
  draw();
  expect(equipment.getWorldPosition(new THREE.Vector3()).z).toBeCloseTo(-7);
  root.setPoseThrottled(false);
  expect(draw().z).toBeCloseTo(-5);
  skeleton.dispose(); skin.geometry.dispose(); skin.material.dispose();
});

it('reduces the strategic skin mesh while retaining UVs, joint indices and normalized skin weights', () => {
  const source = new THREE.SphereGeometry(1, 80, 60);
  const count = source.attributes.position!.count;
  const weights = new Uint8Array(count * 4), joints = new Uint8Array(count * 4);
  for (let i = 0; i < count; i++) {
    weights[i * 4] = 255;
    joints[i * 4] = source.attributes.position!.getY(i) > 0 ? 1 : 0;
  }
  source.setAttribute('skinWeight', new THREE.BufferAttribute(weights, 4, true));
  source.setAttribute('skinIndex', new THREE.BufferAttribute(joints, 4));
  prepareSkinIndexLayout(source);
  const reduced = crowdSkinGeometry(source);
  try {
    expect(reduced.index!.count).toBeLessThan(source.index!.count / 2);
    expect(reduced.attributes.uv!.count).toBe(reduced.attributes.position!.count);
    expect(reduced.attributes.skinWeight!.normalized).toBe(true);
    expect(reduced.attributes.skinIndex).toBeInstanceOf(THREE.Float16BufferAttribute);
    const jointsInLod = new Set<number>();
    for (let i = 0; i < reduced.attributes.skinIndex!.count; i++) {
      jointsInLod.add(reduced.attributes.skinIndex!.getX(i));
      if (reduced.attributes.skinWeight!.getX(i) !== 1) throw Error('Incorrect joint weight');
    }
    expect([...jointsInLod].sort()).toEqual([0, 1]);
  } finally { reduced.dispose(); source.dispose(); }
});

it.each([
  ['building_standard', 'house'], ['building_standard', 'stone_gate'],
  ['resource', 'gold_mine'], ['resource', 'oak_tree'], ['building_standard', 'prop_bridge_wood'],
])('keeps the beauty geometry and gives %s/%s a cheaper shadow caster', (category, logicalKey) => {
  const geometry = new THREE.SphereGeometry(1, 18, 12), material = new THREE.MeshStandardMaterial();
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = true;
  installShadowProxy(new THREE.Group().add(mesh), { category: category as ModelAssetEntry['category'], logicalKey });
  const depth = shadowCasterGeometry(mesh);
  expect(mesh.geometry).toBe(geometry);
  expect(depth.index!.count).toBeLessThan(geometry.index!.count);
  geometry.dispose(); material.dispose();
});

it('uses cached mine depth for a moving unit and rebakes it when the mine reappears', () => {
  const scene = new THREE.Scene(), sun = new THREE.DirectionalLight(), camera = new THREE.OrthographicCamera();
  const mine = new THREE.Mesh(new THREE.SphereGeometry(1, 18, 12)), unit = new THREE.Mesh(new THREE.BoxGeometry());
  mine.castShadow = unit.castShadow = true;
  const deposit = new THREE.Group().add(mine);
  installShadowProxy(deposit, { category: 'resource', logicalKey: 'gold_mine' });
  scene.add(deposit, unit, sun);
  const gl = { READ_FRAMEBUFFER: 1, COLOR_BUFFER_BIT: 2, DEPTH_BUFFER_BIT: 4, NEAREST: 0,
    bindFramebuffer: vi.fn(), blitFramebuffer: vi.fn() };
  const renderer = { shadowMap: { enabled: true, autoUpdate: false, needsUpdate: true, type: THREE.PCFSoftShadowMap },
    properties: { get: (target: object) => ({ __webglFramebuffer: target }) }, clear() {}, getContext: () => gl,
  } as unknown as THREE.WebGLRenderer;
  const cache = new StaticShadowCache(renderer, scene, sun), passes: boolean[][] = [];
  const capture = () => {
    renderer.shadowMap.needsUpdate = true;
    cache.render(() => {
      sun.shadow.map ??= new THREE.WebGLRenderTarget(sun.shadow.mapSize.x, sun.shadow.mapSize.y);
      renderer.clear();
      passes.push([mine.visible && mine.castShadow, unit.castShadow]);
      renderer.shadowMap.needsUpdate = false;
    }, [sun], scene, camera);
  };
  try {
    capture(); unit.position.x++; unit.updateMatrixWorld(); capture();
    mine.visible = false; capture(); mine.visible = true; capture();
    expect(passes).toEqual([[true,false], [false,true], [false,true], [false,true], [true,false], [false,true]]);
    expect(gl.blitFramebuffer).toHaveBeenCalledTimes(3);
    expect(gl.blitFramebuffer.mock.calls[0]).toContain(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  } finally {
    cache.dispose(); sun.shadow.dispose();
    mine.geometry.dispose(); mine.material.dispose(); unit.geometry.dispose(); unit.material.dispose();
  }
});

it('initializes full-size opening atlases once, including duplicates and already resident textures', () => {
  const atlas = new THREE.Texture({ width: 1024, height: 1024 });
  const resident = new THREE.Texture({ width: 512, height: 512 });
  const properties = new Map([[resident, { __version: resident.version }]]);
  const initTexture = vi.fn((t: THREE.Texture) => { properties.set(t, { __version: t.version }); });
  const upload = uploadOpeningTextures({ properties, initTexture } as unknown as THREE.WebGLRenderer,
    [resident, atlas, atlas], texture => texture);
  while (!upload()) { /* drive successive curtain frames */ }
  expect(upload()).toBe(true);
  expect(initTexture.mock.calls).toEqual([[atlas]]);
  expect(atlas.image.width).toBe(1024);
  atlas.dispose(); resident.dispose();
});

it('restores unit order, moving routes and per-player lists across the actual clone boundary', () => {
  const encoder = new SnapshotDeltaEncoder();
  const units = Array.from({ length: 800 }, (_, id) => ({
    kind: 'unit', id, hp: 100, x: 100 * id, y: 0, action: 'idle', waypoints: [{ x: 42, y: 23 }],
  } as EntityRenderState));
  const players = [0, 1].map(playerId => ({ playerId, researchedTechIds: ['loom'], idleVillagerIds: [playerId + 1] } as PlayerHudState));
  let previousEntities: EntityRenderState[] = [], previousPlayers: PlayerHudState[] = [];
  function publish(entities: EntityRenderState[], hud: PlayerHudState[], resetView = false) {
    const snapshot = { entities, players: hud, viewerPlayerId: 0 } as ClientBattleSnapshot;
    const packet: SnapshotPacket = { type: 'snapshot', snapshot, resetView };
    const transfer: Transferable[] = [];
    encoder.encode(packet, transfer);
    const wire = structuredClone(packet, { transfer });
    const transmitted = wire.snapshot.entities.length;
    restoreSnapshotDelta(wire, previousEntities, previousPlayers);
    expect(wire.snapshot).toEqual(snapshot);
    previousEntities = wire.snapshot.entities; previousPlayers = wire.snapshot.players;
    return { transmitted, wire };
  }
  expect(publish(units, players).transmitted).toBe(800);
  const moved = structuredClone(units).reverse();
  moved[0]!.x++; moved[1]!.waypoints![0]!.x++;
  const hud = structuredClone(players).reverse();
  hud[0]!.researchedTechIds.push('wheelbarrow');
  const { transmitted, wire } = publish(moved, hud);
  expect(transmitted).toBe(2);
  expect(wire.entityListRefs?.length).toBe(3);
  expect(wire.playerListMask?.length).toBe(2);
  const empty = structuredClone(moved);
  empty[0]!.waypoints = [];
  delete empty[1]!.waypoints;
  expect(publish(empty, hud).transmitted).toBe(2);
  expect(publish(empty, hud, true).transmitted).toBe(800);
});

it('holds presentation resolution at full scale on every quality and relief step', () => {
  for (const quality of ['low', 'medium', 'high', 'ultra'] as const)
    for (const tier of [0, 1, 2] as const) expect(resolveQualityProfile(quality, tier).renderScale).toBe(1);
});
