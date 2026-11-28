import { afterEach, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { FogState, type MapDocument } from '@empire/contracts';
import { BattleLighting } from '../src/render/battle-lighting.js';
import { EntityFrame } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { EntityGroup, RenderBudget } from '../src/render/render-budget.js';
import { RiverReflections } from '../src/render/river-reflections.js';
import type { FogSubject } from '../src/render/scenery-fog.js';
import { installShadowProxy } from '../src/render/shadow-proxy.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it('visits only visible bank buckets, relocates an inland actor, and resumes the same capture target after pressure', () => {
  const width = 160, height = 32;
  const map = { width, height, terrain: Array.from({length: width * height}, (_, i) =>
    Math.floor(i / width) === 3 ? 'shallow_water' : 'grass') } as MapDocument;
  const fogTexture = new THREE.DataTexture(new Uint8Array(width * height * 4).fill(255), width, height);
  const uniforms = { uBankReflection: { value: null }, uReflectionProjection: { value: null }, uReflectionStrength: { value: 0 } };
  const terrain = { fogTexture, getWaterHeightAtWorld: () => 0, waterMesh: { material: { uniforms } } } as unknown as TerrainRig;
  const river = new RiverReflections(map, terrain);
  const render = vi.fn();
  const renderer = { render, clear() {}, getRenderTarget: () => null, setRenderTarget() {}, getActiveCubeFace: () => 0,
    getActiveMipmapLevel: () => 0, getClearColor() {}, getClearAlpha: () => 1, setClearColor() {} } as unknown as THREE.WebGLRenderer;
  const camera = new THREE.OrthographicCamera(-5, 5, 5, -5, .1, 80);
  camera.position.set(3, 9, 9); camera.lookAt(3, 0, 3); camera.updateMatrixWorld();
  const geometry = new THREE.BoxGeometry(1, 2, 1), material = new THREE.MeshBasicMaterial();
  function bank(x: number, z: number): FogSubject {
    const mesh = new THREE.Mesh(geometry, material), root = new THREE.Group().add(mesh);
    root.position.set(x + .5, 1, z + .5);
    return { root, state: FogState.VISIBLE, tileIndex: z * width + x, parts: [{ mesh, lit: material }] } as FogSubject;
  }
  const actor = bank(3, 24), remote = bank(148, 3), inland = bank(2, 25);
  const readRemote = vi.fn(() => FogState.VISIBLE), readInland = vi.fn(() => FogState.VISIBLE);
  Object.defineProperty(remote, 'state', {get: readRemote});
  Object.defineProperty(inland, 'state', {get: readInland});
  try {
    river.track(actor); river.track(remote); river.track(inland);
    river.render(renderer, camera, 0);
    expect(render).not.toHaveBeenCalled();
    actor.root.position.z = 3.5; river.updateTile(actor, 3 * width + 3);
    river.render(renderer, camera, 1);
    expect(render).toHaveBeenCalledTimes(1);
    expect(uniforms.uReflectionStrength.value).toBe(1);
    const texture = uniforms.uBankReflection.value;
    river.setCaptureConfig(.2, true);
    river.render(renderer, camera, 2);
    expect(uniforms.uReflectionStrength.value).toBe(0);
    expect(uniforms.uBankReflection.value).toBe(texture);
    expect(render).toHaveBeenCalledTimes(1);
    river.setCaptureConfig(.1);
    river.render(renderer, camera, 2.01);
    expect(render).toHaveBeenCalledTimes(2);
    actor.root.position.z = 24.5; river.updateTile(actor, 24 * width + 3);
    expect(uniforms.uReflectionStrength.value).toBe(0);
    river.render(renderer, camera, 3);
    expect(render).toHaveBeenCalledTimes(2);
    expect(readRemote).not.toHaveBeenCalled();
    expect(readInland).not.toHaveBeenCalled();
  } finally { river.dispose(); geometry.dispose(); material.dispose(); fogTexture.dispose(); }
});

it('replaces a medium building above 1,200 rigid triangles with a bounded shadow mesh', () => {
  for (const segments of [25, 26]) {
    const geometry = new THREE.SphereGeometry(1, segments, 25), material = new THREE.MeshBasicMaterial();
    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = true;
    const proxy = installShadowProxy(new THREE.Group().add(mesh), { category: 'building_standard', logicalKey: 'house' });
    expect(geometry.index!.count / 3).toBe(segments * 48);
    expect(mesh.castShadow).toBe(segments === 25);
    if (segments === 25) expect(proxy).toBeUndefined();
    else { expect(proxy?.castShadow).toBe(true); expect(proxy!.geometry.index!.count / 3).toBeLessThanOrEqual(60); }
    proxy?.geometry.dispose(); geometry.dispose(); material.dispose();
  }
});

it('coalesces moving casters and does not redraw a stationary light between motion samples', () => {
  const ctx = { createRadialGradient: () => ({ addColorStop() {} }), fillRect() {} };
  vi.stubGlobal('document', { createElement: () => ({ getContext: () => ctx }) });
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  const renderer = { shadowMap: { enabled: true }, capabilities: { maxTextureSize: 4096 },
    extensions: { has: () => false } } as unknown as THREE.WebGLRenderer;
  const lighting = new BattleLighting(new THREE.Scene(), renderer);
  const camera = new THREE.OrthographicCamera(-10, 10, 8, -8), target = new THREE.Vector3();
  camera.position.set(20, 20, 20); camera.lookAt(target); camera.updateMatrixWorld();
  const frame = (time: number) => {
    now = time; renderer.shadowMap.needsUpdate = false; lighting.frame(camera, target);
    return renderer.shadowMap.needsUpdate;
  };
  try {
    lighting.setShadowConfig(66, 3);
    expect(frame(0)).toBe(true);
    for (let i = 0; i < 100; i++) lighting.invalidateMovingShadows();
    expect(frame(70)).toBe(false);
    expect(frame(160)).toBe(true);
    expect(frame(330)).toBe(false);
    lighting.setShadowConfig(350, 3);
    lighting.invalidateMovingShadows();
    expect(frame(500)).toBe(false);
    expect(frame(510)).toBe(true);
  } finally { lighting.dispose(); }
});

it('uses contact shadows in a close-up crowd and includes heavy and waterborne units at tier two', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget(), camera = new THREE.OrthographicCamera(-10, 10, 10, -10, .1, 30);
  budget.update(camera, 0);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const nodes = new Map<number, EntityVisualNode>();
  for (let id = 0; id < 48; id++) {
    const root = new EntityGroup(), body = new THREE.Mesh();
    root.position.z = -4; body.castShadow = true;
    nodes.set(id, { root, targetPos: root.position, entity: { id, kind: 'unit' }, modelHeight: id ? 1 : 3.5,
      cullRadius: id ? .5 : 2, inView: true, motion: {}, contactShadow: id === 1 ? undefined : new THREE.Mesh(),
      waterborne: id === 1, fog: { state: FogState.VISIBLE, parts: [{ mesh: body, castsShadow: true }] },
    } as unknown as EntityVisualNode);
  }
  const update = (tier: number) => {
    frame.begin(1, 1, .016, 0, true, undefined, tier);
    for (const node of frame.nodes(nodes)) frame.update(node);
  };
  update(0);
  expect(frame.visibleUnitCount).toBe(48);
  expect(nodes.get(2)!.fog.parts[0]!.mesh.castShadow).toBe(false);
  expect(nodes.get(0)!.fog.parts[0]!.mesh.castShadow).toBe(true);
  update(2);
  for (const node of nodes.values()) expect(node.root.contactShadowOnly).toBe(true);
  const revealed = nodes.get(0)!.fog.parts[0]!.mesh;
  revealed.castShadow = true;
  update(2);
  expect(revealed.castShadow).toBe(false);
  for (let id = 3; id < 48; id++) nodes.delete(id);
  update(0);
  expect(frame.visibleUnitCount).toBe(3);
  for (const node of nodes.values()) expect(node.fog.parts[0]!.mesh.castShadow).toBe(true);
});

it('reuses one bone upload across passes for a lone actor, matching native skin matrices through translation and death', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget();
  budget.update(new THREE.OrthographicCamera(-10, 10, 10, -10, .1, 30), 0);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const root = new EntityGroup(), hip = new THREE.Bone(), knee = new THREE.Bone();
  root.position.z = -4; hip.add(knee); knee.position.y = .7; root.add(hip); root.updateMatrixWorld();
  const skin = new THREE.Skeleton([hip, knee]), native = new THREE.Skeleton(skin.bones, skin.boneInverses);
  skin.computeBoneTexture(); native.computeBoneTexture();
  const first = new THREE.SkinnedMesh(), second = new THREE.SkinnedMesh();
  first.bind(skin, new THREE.Matrix4()); second.bind(skin, new THREE.Matrix4()); root.add(first, second);
  const node = { root, targetPos: root.position, entity: { id: 1, kind: 'unit' }, modelHeight: 1, cullRadius: 1,
    motion: { animated: true }, fog: { state: FogState.VISIBLE, parts: [{ mesh: first }, { mesh: second }] },
  } as unknown as EntityVisualNode;
  frame.begin(1, 0, 0, 0, true); frame.nodes(new Map([[1, node]]));
  try {
    for (let pass = 0; pass < 3; pass++) {
      if (pass === 1) { root.position.x += 2; root.invalidateMatrix(); }
      if (pass === 2) { root.retiring = true; knee.rotation.z = .4; }
      root.updateMatrixWorld();
      const before = skin.boneTexture!.version;
      first.skeleton.update(); second.skeleton.update(); first.skeleton.update();
      native.update();
      expect(skin.boneTexture!.version - before).toBe(1);
      expect(skin.boneMatrices).toEqual(native.boneMatrices);
    }
  } finally { skin.dispose(); native.dispose(); }
});

it('keeps selected and centre poses at full cadence under pressure while sampling distant poses and pausing ambient wind', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget();
  budget.update(new THREE.OrthographicCamera(-10, 10, 10, -10, .1, 30), 0);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const actors = new Map<number, EntityVisualNode>(), poses = new Uint8Array(49);
  for (let id = 1; id <= 48; id++) {
    const root = new EntityGroup(); root.position.set(id / 10, 0, -5);
    const motion = { animated: true, frame(...args: Parameters<EntityVisualNode['motion']['frame']>) {
      if (args[5]) poses[id]++;
    } };
    actors.set(id, { root, targetPos: root.position, entity: { id, kind: 'unit', action: id === 47 ? 'dead' : 'idle' },
      modelHeight: 1, cullRadius: .5, selectionRing: { visible: id === 48 }, motion, surface: { frame() {} },
      fog: { state: FogState.VISIBLE, parts: [] },
    } as unknown as EntityVisualNode);
  }
  const tree = new EntityGroup(), resourceFrame = vi.fn();
  tree.position.z = -5;
  actors.set(99, { root: tree, targetPos: tree.position, entity: { id: 99, kind: 'resource' }, modelHeight: 2, cullRadius: 1,
    resource: { frame: resourceFrame }, motion: {}, surface: { frame() {} }, fog: { state: FogState.VISIBLE, parts: [] },
  } as unknown as EntityVisualNode);
  for (let n = 0; n < 6; n++) {
    frame.begin(1, n / 60, 1 / 60, 1 / 60, n === 0, undefined, 2);
    for (const node of frame.nodes(actors)) frame.update(node);
  }
  expect(Array.from(poses.slice(1, 9))).toEqual(Array(8).fill(6));
  expect(Array.from(poses.slice(9, 33))).toEqual(Array(24).fill(2));
  expect(Array.from(poses.slice(33, 47))).toEqual(Array(14).fill(1));
  expect(Array.from(poses.slice(47))).toEqual([6, 6]);
  expect(resourceFrame).toHaveBeenCalledTimes(6); // recoil, felling and collapse still get every step
  expect(resourceFrame.mock.calls.filter(args => args[3])).toHaveLength(0);
});
