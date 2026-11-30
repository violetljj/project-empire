import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { ContentRegistry } from '@empire/data';
import { expect, it, vi } from 'vitest';
import { prepareCrowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { CrowdPoseCohorts, EntityFrame, RigidUnitBatchViews } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { InstancedSkinBatches } from '../src/render/instanced-skin-batches.js';
import { LivingMotion } from '../src/render/living-motion.js';
import { FrozenBoneBranches } from '../src/render/frozen-bone-branches.js';
import { cacheCrowdSkin, EntityGroup, EntityVisibility, prepareActorTransforms, RenderBudget, ShadowActor } from '../src/render/render-budget.js';
import { MeadowDrawList } from '../src/render/meadow-draw-list.js';
import { markShadowGeometry } from '../src/render/shadow-geometry.js';
import { StaticShadowCache } from '../src/render/static-shadow-cache.js';
import { SnapshotVisualIndex } from '../src/render/snapshot-visual-index.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { WallBatches } from '../src/render/wall-batches.js';

function infantry(id: number): EntityRenderState {
  return { id, kind: 'unit', ownerId: 0, defId: 'archer', x: id * 1000, y: 0, z: 0,
    facingMilliDeg: 0, age: 'castle', archStyle: 'generic', hp: 20, maxHp: 20, action: 'attacking' };
}

it('refreshes stationary actors on changed fog tiles or equipment research across sparse snapshots', () => {
  const index = new SnapshotVisualIndex(), registry = new ContentRegistry([]);
  const active = Array.from({ length: 450 }, (_, i) => infantry(i));
  const player = { playerId: 0, colorIndex: 1, researchedTechIds: ['first'] };
  const snapshot = { mapWidth: 450, entities: active, events: [], players: [player] } as unknown as RenderSnapshot;
  index.update(snapshot, registry);
  const before = new Uint8Array(450).fill(FogState.VISIBLE), fog = before.slice();
  fog[1] = fog[400] = FogState.EXPLORED;
  const moved = { ...active[7]!, x: 400000 };
  expect(index.update(snapshot, registry, { upserts: [moved], removed: [1] })).toBe(false);
  const touched = new Set<number>();
  index.addFogChanges(touched, before, fog, snapshot.mapWidth);
  expect(touched).toEqual(new Set([7, 400]));
  const players = [{ ...snapshot.players[0]!, researchedTechIds: ['replacement'] }];
  expect(index.update({ ...snapshot, players }, registry, { upserts: [], removed: [] })).toBe(true);
});

it('reprojects mirrored walls in one depth draw without reuploading settled transforms', () => {
  const scene = new THREE.Scene(), sun = new THREE.DirectionalLight(), camera = new THREE.OrthographicCamera();
  sun.position.set(0, 10, 10);
  sun.shadow.mapSize.set(32, 32);
  scene.add(sun, sun.target);
  const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshBasicMaterial();
  const atlas = new Set<number>();
  const renderer = { shadowMap: { enabled: true, autoUpdate: false, needsUpdate: true, type: THREE.PCFSoftShadowMap },
    clear() { atlas.clear(); }, getContext: () => ({}), properties: { get: () => ({}) } };
  const cache = new StaticShadowCache(renderer as unknown as THREE.WebGLRenderer, scene, sun, true);
  const clock = vi.spyOn(performance, 'now');
  const uploads: { version: number; count: number; positions: number[] }[] = [];
  function addWall(x: number) {
    const wall = new THREE.Mesh(geometry, ink);
    wall.castShadow = true;
    markShadowGeometry(wall);
    wall.position.x = x;
    wall.scale.x = -1;
    scene.add(wall);
  }
  function paint(ms: number) {
    clock.mockReturnValue(ms);
    scene.updateMatrixWorld();
    renderer.shadowMap.needsUpdate = true;
    cache.render((_lights, pass) => {
      sun.shadow.map ??= new THREE.WebGLRenderTarget(32, 32);
      if (pass !== scene) {
        renderer.clear();
        expect(pass.children).toHaveLength(1);
        const batch = pass.children.find((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh)!;
        expect(batch.matrixWorld.determinant()).toBe(-1);
        const matrix = new THREE.Matrix4();
        const positions = Array.from({ length: batch.count }, (_, i) => {
          batch.getMatrixAt(i, matrix);
          expect(matrix.determinant()).toBe(1);
          matrix.premultiply(batch.matrixWorld);
          atlas.add(matrix.elements[12]);
          return matrix.elements[12];
        });
        uploads.push({ version: batch.instanceMatrix.version, count: batch.count, positions });
      }
      renderer.shadowMap.needsUpdate = false;
    }, [sun], scene, camera);
  }
  try {
    addWall(-1); addWall(1); paint(0); paint(500);
    expect(cache.getStats()).toMatchObject({ rebuilds: 1, hits: 1 });
    sun.position.x += .5;
    paint(600);
    expect(cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'projection' });
    expect(uploads[1]).toEqual(uploads[0]);
    addWall(2); paint(700); paint(1200); paint(4300);
    expect(uploads.at(-1)?.positions).toEqual([2]); // Previously baked depth survives the append.
    expect([...atlas].sort((a, b) => a - b)).toEqual([-1, 1, 2]);
    expect(uploads.at(-1)!.version).toBeGreaterThan(uploads[0]!.version);
  } finally {
    clock.mockRestore(); cache.dispose(); sun.shadow.dispose(); ink.dispose(); geometry.dispose();
  }
});

it('reuses the interior frustum classification across small movements and fog uploads, and expires it on a pan', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  try {
    const budget = new RenderBudget(), root = new EntityGroup(), foot = new THREE.Vector3();
    const camera = new THREE.OrthographicCamera(-12, 12, 12, -12, .1, 50);
    camera.position.y = 20; camera.rotation.x = -Math.PI / 2; camera.updateMatrixWorld();
    budget.update(camera, 0);
    const planes = budget.frustum.planes.map(plane => vi.spyOn(plane, 'distanceToPoint'));
    const visible = () => budget.visibility(foot, .5, 1, undefined, true, root);
    expect(visible()).toBe(EntityVisibility.InView);
    for (const plane of planes) plane.mockClear();
    foot.x += .3;
    budget.update(camera, 1);
    expect(visible()).toBe(EntityVisibility.InView);
    expect(planes.every(spy => !spy.mock.calls.length)).toBe(true);
    foot.x = 40;
    expect(visible()).toBe(EntityVisibility.Hidden);
    for (const plane of planes) plane.mockClear();
    expect(visible()).toBe(EntityVisibility.Hidden);
    expect(planes.reduce((sum, spy) => sum + spy.mock.calls.length, 0)).toBe(1);
    camera.position.x = 40; camera.updateMatrixWorld(); budget.update(camera, 1);
    expect(visible()).toBe(EntityVisibility.InView);
  } finally { vi.restoreAllMocks(); vi.unstubAllGlobals(); }
});

it('visits only live shadow branches, discovers a newly attached caster and restores the tree after a failed pass', () => {
  const scene = new THREE.Scene(), sun = new THREE.DirectionalLight(), camera = new THREE.OrthographicCamera();
  const geometry = new THREE.BoxGeometry(), material = new THREE.MeshBasicMaterial();
  const renderer = { shadowMap: { enabled: true, needsUpdate: true, type: THREE.PCFSoftShadowMap }, clear() {} };
  const cache = new StaticShadowCache(renderer as unknown as THREE.WebGLRenderer, scene, sun, true);
  const actor = new ShadowActor(() => {}), body = new THREE.Group(), socket = new THREE.Bone();
  const blade = new THREE.Mesh(geometry, material), tassel = blade.clone(), lamp = blade.clone();
  const hidden = new THREE.Group(), hiddenCaster = blade.clone(), masked = blade.clone();
  blade.castShadow = tassel.castShadow = lamp.castShadow = masked.castShadow = hiddenCaster.castShadow = true;
  hidden.visible = false; masked.layers.set(2);
  blade.add(tassel); hidden.add(hiddenCaster); body.add(socket, hidden, masked);
  socket.add(blade); actor.add(body);
  actor.fog = { root: body, state: FogState.VISIBLE, tileIndex: 0, parts: [] };
  scene.add(sun, actor); sun.position.set(0, 10, 5); scene.updateMatrixWorld();
  const original = actor.children;
  function pass(bound: THREE.Object3D[], fail = false) {
    const native = vi.fn(() => {
      expect(actor.children.map(node => node.id)).toEqual(bound.map(node => node.id));
      const submitted: number[] = [];
      actor.traverseVisible(node => { if (node.castShadow && node.layers.test(camera.layers)) submitted.push(node.id); });
      expect(submitted).toEqual([blade.id, tassel.id, ...(bound.includes(lamp) ? [lamp.id] : [])]);
      if (fail) throw new Error('interrupted draw');
    });
    const render = () => cache.render(native, [sun], scene, camera);
    if (fail) expect(render).toThrow('interrupted draw');
    else render();
    expect(native).toHaveBeenCalledOnce();
    expect(actor.children).toBe(original);
    expect(socket.parent).toBe(body);
  }
  try {
    pass([blade]);
    socket.add(lamp);
    pass([blade, lamp], true);
    socket.remove(lamp);
    pass([blade]);
  } finally { cache.dispose(); sun.shadow.dispose(); geometry.dispose(); material.dispose(); }
});

it('updates meadow fog and woodland shade in place and only retests cells after the frustum moves', () => {
  const xs = [2, 4, 13], geometry = new THREE.PlaneGeometry(), material = new THREE.MeshBasicMaterial();
  const mesh = new THREE.InstancedMesh(geometry, material, xs.length);
  xs.forEach((x, i) => mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, 0, 0)));
  geometry.setAttribute('aTint', new THREE.InstancedBufferAttribute(new Float32Array(4 * xs.length), 4));
  const height = new THREE.InstancedBufferAttribute(new Float32Array(xs.length).fill(1), 1);
  const shade = new THREE.InstancedBufferAttribute(new Float32Array(xs.length), 1);
  const list = new MeadowDrawList(mesh, 16, height, shade), view = new THREE.Frustum();
  const fog = new Uint8Array(16).fill(FogState.VISIBLE), cull = vi.spyOn(view, 'intersectsBox');
  const positions = () => Array.from({ length: mesh.count }, (_, i) => mesh.instanceMatrix.array[i * 16 + 12]);
  try {
    view.planes[0]!.set(new THREE.Vector3(-1, 0, 0), 6);
    list.update(view, true, fog, 0);
    expect(positions()).toEqual([2, 4]);
    cull.mockClear();
    fog[2] = FogState.UNEXPLORED;
    list.update(view, true, fog, 1);
    expect(positions()).toEqual([4]);
    const version = mesh.instanceMatrix.version;
    shade.setX(1, .75); shade.needsUpdate = true;
    list.update(view, true, fog, 1);
    expect(geometry.getAttribute('woodland').getX(0)).toBe(.75);
    expect(mesh.instanceMatrix.version).toBe(version);
    expect(cull).not.toHaveBeenCalled();
    view.planes[0]!.constant = 16;
    list.update(view, true, fog, 1);
    expect(cull).toHaveBeenCalled();
    expect(positions()).toEqual([4, 13]);
  } finally { list.dispose(); mesh.dispose(); geometry.dispose(); material.dispose(); }
});

it('translates a fixed-scene crowd hierarchy between poses while preserving native skin binds and full invalidations', () => {
  const scene = new THREE.Scene(), root = new EntityGroup(), geometry = new THREE.BoxGeometry();
  const material = new THREE.MeshBasicMaterial(), rigid = new THREE.Mesh(geometry, material);
  const mark = new THREE.Mesh(geometry, material), skin = new THREE.SkinnedMesh(geometry, material);
  const bone = new THREE.Bone(), skeleton = new THREE.Skeleton([bone]);
  scene.matrixWorldAutoUpdate = scene.matrixAutoUpdate = false;
  root.poseThrottled = root.contactShadowOnly = true;
  scene.add(root); root.add(rigid); rigid.add(mark, skin); skin.add(bone);
  skin.position.y = 1; bone.position.x = .25; bone.rotation.z = .28;
  prepareActorTransforms(rigid, () => skin.bind(skeleton));
  root.rotation.y = Math.PI / 2; rigid.scale.set(-2, 2, 1.5);
  mark.position.set(1, .25, 2); root.updateMatrixWorld();
  const compose = vi.spyOn(rigid, 'updateMatrix');
  const verify = () => {
    for (const obj of [root, rigid, mark, skin, bone]) {
      const local = new THREE.Matrix4().compose(obj.position, obj.quaternion, obj.scale);
      const expected = local.premultiply(obj.parent!.matrixWorld);
      expected.elements.forEach((value, i) => expect(obj.matrixWorld.elements[i]).toBeCloseTo(value, 10));
    }
    expect(skin.bindMatrixInverse.elements).toEqual(skin.matrixWorld.clone().invert().elements);
  };
  try {
    root.position.set(2, 1, 4); root.invalidateTranslation(); root.updateMatrixWorld();
    expect(compose).not.toHaveBeenCalled(); verify();
    root.position.x++; root.invalidateTranslation();
    mark.position.z++; root.invalidatePose(); root.updateMatrixWorld();
    expect(compose).toHaveBeenCalledOnce(); verify();
    mark.position.y++; root.invalidateMatrix();
    root.position.y++; root.invalidateTranslation(); root.updateMatrixWorld();
    expect(compose).toHaveBeenCalledTimes(2); verify();
    const parent = new THREE.Group();
    parent.rotation.y = Math.PI / 6; parent.position.x = 10; scene.add(parent); parent.add(root);
    parent.updateMatrixWorld(true); compose.mockClear();
    root.position.z++; root.invalidateTranslation(); root.updateMatrixWorld();
    expect(compose).toHaveBeenCalledOnce(); verify();
  } finally { skeleton.dispose(); geometry.dispose(); material.dispose(); }
});

it('skips bare frozen joints between poses but keeps the weapon and CPU picking at the moving actor', () => {
  const scene = new THREE.Scene(), actor = new EntityGroup(), model = new THREE.Group();
  scene.matrixAutoUpdate = scene.matrixWorldAutoUpdate = false;
  scene.add(actor); actor.add(model); actor.poseThrottled = actor.contactShadowOnly = true;
  const joint = new THREE.Bone(), tip = new THREE.Bone(), hand = new THREE.Bone(), weapon = new THREE.Group();
  model.add(joint, hand); joint.add(tip); hand.add(weapon); tip.position.x = .75; weapon.position.x = .5;
  const skeleton = new THREE.Skeleton([joint, tip, hand]), branches = new FrozenBoneBranches(actor);
  prepareActorTransforms(model, () => branches.register(skeleton));
  actor.updateMatrixWorld();
  actor.position.x += 3; actor.invalidateTranslation(); actor.updateMatrixWorld();
  expect(tip.matrixWorld.elements[12]).toBe(.75);
  expect(weapon.matrixWorld.elements[12]).toBe(3.5);
  branches.ensureWorld();
  expect(tip.matrixWorld.elements[12]).toBe(3.75);
  skeleton.dispose();
});

it('retains the local GPU bind on a moving crowd skin and picks the same vertex as a native rig', () => {
  const scene = new THREE.Scene(), geometry = new THREE.BufferGeometry(), material = new THREE.MeshBasicMaterial();
  scene.matrixAutoUpdate = scene.matrixWorldAutoUpdate = false;
  geometry.setAttribute('position', new THREE.Float32BufferAttribute([.3, 1, -.2], 3));
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute([0, 1, 0, 0], 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute([.25, .75, 0, 0], 4));
  function rig(cached: boolean) {
    const root = new EntityGroup(), model = new THREE.Group(), skin = new THREE.SkinnedMesh(geometry, material);
    const hip = new THREE.Bone(), hand = new THREE.Bone(), weapon = new THREE.Object3D();
    scene.add(root); root.add(model); model.add(hip, skin); hip.add(hand); hand.add(weapon);
    model.scale.set(-1.25, 2, .75); model.rotation.y = .4;
    skin.scale.x = -.8; skin.position.z = -.2; hand.position.y = 1; weapon.position.x = .4;
    root.updateMatrixWorld(true);
    const skeleton = new THREE.Skeleton([hip, hand]);
    skin.bind(skeleton, skin.matrixWorld.clone());
    hand.rotation.z = .3;
    if (cached) {
      root.setPoseThrottled(true); root.contactShadowOnly = true;
      prepareActorTransforms(model, () => cacheCrowdSkin(root, skin, model));
    }
    root.updateMatrixWorld(true);
    return { root, model, skin, skeleton, weapon };
  }
  const fast = rig(true), native = rig(false);
  const position = new THREE.Vector3(.3, 1, -.2);
  function comparePose() {
    fast.weapon.matrixWorld.elements.forEach((value, i) => expect(value).toBeCloseTo(native.weapon.matrixWorld.elements[i]!, 8));
    const pick = (r: typeof fast) => r.skin.applyBoneTransform(0, position.clone()).applyMatrix4(r.skin.matrixWorld);
    expect(pick(fast).distanceTo(pick(native))).toBeLessThan(1e-6);
    // Reconstruct the shader's weighted local palette immediately after CPU picking.
    fast.skeleton.update();
    const bound = position.clone().applyMatrix4(fast.skin.bindMatrix), skinned = new THREE.Vector3();
    for (const [i, weight] of [.25, .75].entries()) {
      const bone = new THREE.Matrix4().fromArray(fast.skeleton.boneMatrices, i * 16);
      skinned.addScaledVector(bound.clone().applyMatrix4(bone), weight);
    }
    skinned.applyMatrix4(fast.skin.bindMatrixInverse).applyMatrix4(fast.skin.matrixWorld);
    expect(skinned.distanceTo(pick(native))).toBeLessThan(1e-5);
  }
  try {
    const localBind = fast.skin.bindMatrixInverse.clone();
    const invert = vi.spyOn(fast.skin.bindMatrixInverse, 'invert');
    for (let step = 0; step < 3; step++) {
      for (const actor of [fast, native]) actor.root.position.add(new THREE.Vector3(.5, .25, -.75));
      native.root.updateMatrixWorld(true); fast.root.invalidateTranslation(); fast.root.updateMatrixWorld();
      expect(fast.skin.bindMatrixInverse.elements).toEqual(localBind.elements);
    }
    expect(invert).not.toHaveBeenCalled();
    comparePose();
    fast.root.setPoseThrottled(false); fast.root.contactShadowOnly = false;
    fast.root.updateMatrixWorld(); comparePose();
  } finally { fast.skeleton.dispose(); native.skeleton.dispose(); geometry.dispose(); material.dispose(); }
});

it('staggers only distant crowd poses at 4× while focused, close-up and native shadow casters keep their coverage', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  try {
    const budget = new RenderBudget(), camera = new THREE.OrthographicCamera(-12, 12, 12, -12, .1, 50);
    camera.position.y = 20; camera.rotation.x = -Math.PI / 2; camera.updateMatrixWorld();
    budget.update(camera, 0);
    const frame = new EntityFrame({} as TerrainRig, budget, { width: 32 } as MapDocument);
    const poses = new Uint16Array(324), nodes = new Map<number, EntityVisualNode>();
    let relaxed = true;
    for (let id = 0; id < poses.length; id++) {
      const root = new EntityGroup(), foot = new THREE.Vector3((id % 18 - 8.5) / 2, 0, (Math.floor(id / 18) - 8.5) / 2);
      const entity = infantry(id);
      if (id === 2) entity.action = 'idle';
      root.position.copy(foot);
      nodes.set(id, { entity, root, prevPos: foot, targetPos: foot, normal: new THREE.Vector3(0, 1, 0),
        modelHeight: 1, cullRadius: id === 3 ? 1.9 : .4, inView: false, surface: { frame() {} },
        fog: { state: FogState.VISIBLE, parts: [] }, selectionRing: { visible: id === 323 },
        hoverRing: { visible: id === 322 }, contactShadow: id === 1 ? undefined : {},
        motion: { animated: true, get relaxedIdle() { return relaxed; }, frame(...args: Parameters<EntityVisualNode['motion']['frame']>) {
          if (args[5]) poses[id] = poses[id]! + 1;
        } },
      } as unknown as EntityVisualNode);
    }
    function sample(speed = 4, tier = 0) {
      poses.fill(0);
      for (let i = 0; i < 24; i++) {
        frame.begin(1, i / 60, 1 / 60, speed / 60, i === 0, undefined, tier);
        for (const node of frame.nodes(nodes)) frame.update(node);
      }
      expect(frame.visibleUnitCount).toBe(poses.length);
      expect(Math.min(...poses)).toBeGreaterThan(0);
    }
    sample(1);
    expect(poses[2]).toBe(3);
    sample(4);
    expect(poses[0]).toBe(3); // Eight staggered cohorts on the far flank.
    expect(poses[1]).toBe(4); // Native directional caster keeps the original six-frame stride.
    expect(nodes.get(1)!.root.contactShadowOnly).toBe(false);
    expect(poses[2]).toBe(2); // A settled idle guard can use the longer 4× interval.
    expect(poses[152]).toBe(24); // Protected centre of the formation.
    expect(poses[322]).toBe(24);
    expect(poses[323]).toBe(24);
    relaxed = false;
    sample(4, 1);
    expect(poses[2]).toBe(3); // Recoil or renewed movement leaves the idle cadence.
    expect(poses[3]).toBe(12); // A large distant silhouette on the tactical skin path.
    expect(poses[322]).toBe(24);
    expect(poses[323]).toBe(24);
    camera.zoom = 2; camera.updateProjectionMatrix(); budget.update(camera, 0);
    sample();
    expect(Math.min(...poses)).toBe(24);

    const geometry = new THREE.BufferGeometry(), cohorts = new CrowdPoseCohorts();
    const phases = Array.from({ length: 384 }, () => cohorts.phase(geometry));
    const samples = new Uint8Array(phases.length);
    let pageUpdates = 0, peak = 0;
    for (let first = 0; first < phases.length; first += 12)
      expect(new Set(phases.slice(first, first + 12)).size).toBe(1);
    for (let frameIndex = 0; frameIndex < 24; frameIndex++) {
      const pages = new Set<number>();
      let due = 0;
      phases.forEach((phase, index) => {
        if ((phase + frameIndex) % 8 !== 0) return;
        samples[index] = samples[index]! + 1;
        pages.add(Math.floor(index / 64));
        due++;
      });
      peak = Math.max(peak, due);
      pageUpdates += pages.size;
    }
    expect(new Set(phases).size).toBe(24);
    expect(new Set(samples)).toEqual(new Set([3]));
    expect(peak).toBeLessThanOrEqual(60);
    expect(pageUpdates).toBeLessThanOrEqual(108); // entityId % 8 dirtied all six pages on all 24 frames (144).
    geometry.dispose();
  } finally { vi.unstubAllGlobals(); }
});

it('samples the authored building rest pose once and wakes the mixer for a moving work clip', () => {
  const entity: EntityRenderState = { ...infantry(1), kind: 'building', action: 'idle' };
  const model = new THREE.Group(), wheel = new THREE.Object3D();
  wheel.name = 'Wheel'; model.add(wheel);
  const clip = (name: string, end: number) => new THREE.AnimationClip(name, 1, [new THREE.NumberKeyframeTrack('Wheel.position[y]', [0, 1], [2, end])]);
  const motion = new LivingMotion(entity, model, [clip('idle', 2), clip('build', 6)]);
  const frame = () => motion.frame(entity, 0, .25, .25, model.up, true);
  frame(); expect([wheel.position.y, motion.animated, motion.mixer!.time]).toEqual([2, false, 0]);
  entity.action = 'building'; motion.sync(entity, 0, 0, 1); expect(motion.animated).toBe(true);
  frame(); expect(wheel.position.y).toBeGreaterThan(2);
  entity.action = 'idle'; motion.sync(entity, 0, 0, 1); frame(); frame();
  expect([wheel.position.y, motion.animated, motion.mixer!.time]).toEqual([2, false, .5]);
});
it('skips settled masonry and offscreen actors, and resumes building effects on activity or re-entry', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  try {
    const budget = new RenderBudget(), camera = new THREE.OrthographicCamera(-12, 12, 12, -12, .1, 50);
    camera.position.y = 20; camera.rotation.x = -Math.PI / 2; camera.updateMatrixWorld();
    budget.update(camera, 0);
    const frame = new EntityFrame({} as TerrainRig, budget, { width: 64 } as MapDocument);
    const size = vi.spyOn(budget, 'screenHeightFraction');
    const model = new THREE.Group(), root = new EntityGroup(), foot = new THREE.Vector3();
    const building = { active: false, frame: vi.fn() }, surface = { active: false, frame: vi.fn() };
    const motion = { animated: false, isAnimal: false, hidePose: vi.fn() }, evolution = { frame: vi.fn() };
    const node = { root, model, prevPos: foot, targetPos: foot, modelHeight: 1, cullRadius: 1,
      entity: { ...infantry(1), kind: 'building' }, inView: false, fog: { state: FogState.VISIBLE, parts: [] },
      motion, building, surface, evolution } as unknown as EntityVisualNode;
    const nodes = new Map([[1, node]]);
    function tick(cull = true) {
      frame.begin(1, 0, 1 / 60, 4 / 60, cull);
      for (const visible of frame.nodes(nodes)) frame.update(visible);
    }
    tick();
    expect(building.frame).toHaveBeenCalledOnce();
    size.mockClear(); evolution.frame.mockClear();
    budget.update(camera, 1); tick(); tick(false);
    expect(size).not.toHaveBeenCalled();
    expect(surface.frame).toHaveBeenCalledOnce();
    expect(evolution.frame).toHaveBeenCalledTimes(2);
    building.active = true; tick(false);
    expect(building.frame).toHaveBeenCalledTimes(2);
    camera.position.x = 50; camera.updateMatrixWorld(); budget.update(camera, 1);
    tick(); tick(false);
    expect(motion.hidePose).toHaveBeenCalledOnce();
    expect(frame.visibleNodes).toHaveLength(0);
    expect(building.frame).toHaveBeenCalledTimes(2);
    camera.position.x = 0; camera.zoom = 1.1; camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    budget.update(camera, 1); tick();
    expect(size).toHaveBeenCalled();
    expect(frame.visibleNodes).toEqual([node]);
    expect(building.frame).toHaveBeenCalledTimes(3);
  } finally { vi.unstubAllGlobals(); }
});

it('batches moving siege models and restores a focused caster without drawing either model twice', () => {
  const scene = new THREE.Scene(), batches = new WallBatches(scene), views = new RigidUnitBatchViews();
  const vision = new THREE.DataTexture(), fogger = new SceneryFog(vision, 1, 1, { value: false });
  const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshStandardMaterial();
  try {
    const parts = [0, 1].map(id => {
      const root = new EntityGroup(), model = new THREE.Group(), part = new THREE.Mesh(geometry, ink);
      part.castShadow = true;
      model.add(part); root.add(model); scene.add(root);
      root.position.x = id * 2;
      const fog = fogger.track(model, 0);
      fogger.update(fog, Uint8Array.of(FogState.VISIBLE));
      const node = { entity: { ...infantry(id), defId: 'battering_ram', action: 'moving' }, root, model, fog,
        inView: true, motion: { mixer: new THREE.AnimationMixer(model) } } as EntityVisualNode;
      root.contactShadowOnly = true;
      part.castShadow = false;
      views.track(node, batches);
      return { node, part };
    });
    const actors = parts.map(p => p.node), layers = new THREE.Layers();
    function draw() {
      scene.updateMatrixWorld();
      batches.frame(null, false, actors);
      const submissions: { x: number; shadow: boolean }[] = [];
      let draws = 0;
      batches.renderCompacted(actors, () => scene.traverseVisible(object => {
        if (!(object instanceof THREE.Mesh) || !object.layers.test(layers)) return;
        draws++;
        if (object instanceof THREE.InstancedMesh) {
          const transform = new THREE.Matrix4();
          for (let i = 0; i < object.count; i++) {
            object.getMatrixAt(i, transform);
            submissions.push({ x: transform.premultiply(object.matrixWorld).elements[12], shadow: object.castShadow });
          }
        } else submissions.push({ x: object.matrixWorld.elements[12], shadow: object.castShadow });
      }));
      return { draws, submissions: submissions.sort((a, b) => a.x - b.x) };
    }
    expect(draw()).toEqual({ draws: 1, submissions: [{ x: 0, shadow: false }, { x: 2, shadow: false }] });
    expect(actors.every(node => node.fog.parts[0]?.castsShadow)).toBe(true);
    const focused = parts[0]!;
    focused.node.root.position.x = .5;
    focused.node.root.invalidateMatrix();
    focused.node.root.contactShadowOnly = false;
    focused.part.castShadow = focused.node.fog.parts[0]!.castsShadow;
    expect(views.changed(focused.node, true)).toBe(true);
    views.track(focused.node, batches);
    expect(draw()).toEqual({ draws: 2, submissions: [{ x: .5, shadow: true }, { x: 2, shadow: false }] });
  } finally {
    batches.dispose(); fogger.dispose(); vision.dispose(); geometry.dispose(); ink.dispose();
  }
});

it('packs visible skinned infantry across three registration pages without stealing native or shadow draws', async () => {
  const scene = new THREE.Scene(), batches = new InstancedSkinBatches(scene);
  const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshStandardMaterial();
  const skeletons: THREE.Skeleton[] = [];
  try {
    const vertices = geometry.getAttribute('position').count;
    geometry.setAttribute('skinIndex', new THREE.BufferAttribute(new Uint8Array(vertices * 4), 4));
    const weights = new Float32Array(vertices * 4);
    for (let i = 0; i < vertices; i++) weights[i * 4] = 1;
    geometry.setAttribute('skinWeight', new THREE.BufferAttribute(weights, 4));
    await prepareCrowdSkinGeometry(geometry);
    const actors = Array.from({ length: 130 }, (_, id) => {
      const root = new EntityGroup(), model = new THREE.Group(), skin = new THREE.SkinnedMesh(geometry, ink);
      const bone = new THREE.Bone(), skeleton = new THREE.Skeleton([bone]);
      skin.add(bone); skin.bind(skeleton); skeletons.push(skeleton);
      model.add(skin); root.add(model); scene.add(root);
      root.position.x = id;
      root.fullUnitDetail = false;
      root.contactShadowOnly = root.poseThrottled = root.farGeometryAllowed = true;
      const actor = { entity: infantry(id), root, model, skin, inView: id % 64 === 0,
        fog: { root: model, state: FogState.VISIBLE, parts: [], tileIndex: 0 } };
      batches.track(actor, skin, ink);
      return actor;
    });
    actors[2]!.inView = true;
    actors[2]!.skin.castShadow = true;
    actors[3]!.inView = true;
    actors[3]!.root.fullUnitDetail = true;
    scene.updateMatrixWorld();
    batches.frame();
    expect(batches.getStats()).toMatchObject({ eligible: 3, batchedInstances: 3, activePages: 1 });
    const page = scene.children.find((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh && o.visible)!;
    const matrix = new THREE.Matrix4();
    const positions = () => Array.from({ length: page.count }, (_, i) => {
      page.getMatrixAt(i, matrix);
      return matrix.elements[12];
    });
    expect(positions().sort((a, b) => a - b)).toEqual([0, 64, 128]);
    expect(actors[2]!.skin.castShadow).toBe(true);
    expect(actors[2]!.skin.layers.mask).toBe(1);
    expect(actors[3]!.skin.layers.mask).toBe(1);
    const version = page.instanceMatrix.version;
    batches.frame();
    expect(page.instanceMatrix.version).toBe(version);
    actors[64]!.inView = false;
    actors[65]!.inView = true;
    batches.frame();
    expect(positions().sort((a, b) => a - b)).toEqual([0, 65, 128]);
    expect(actors[64]!.skin.layers.mask).toBe(1);
    expect(actors[65]!.skin.layers.mask).toBe(0);

    // Refill the page in registration order, then emulate a skipped GPU submission and context restoration.
    for (const actor of actors) actor.inView = false;
    batches.frame();
    const canvas = new EventTarget(), stage = new THREE.Group();
    batches.prewarm(stage, { domElement: canvas, initTexture() {} } as unknown as THREE.WebGLRenderer);
    for (const actor of actors.slice(0, 32)) {
      actor.inView = true; actor.root.fullUnitDetail = false; actor.skin.castShadow = false;
    }
    batches.frame();
    const enlarged = scene.children.find((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh && o.visible)!;
    const shader = { ...THREE.ShaderLib.standard, uniforms: {} as Record<string, THREE.IUniform> };
    (enlarged.material as THREE.MeshStandardMaterial).onBeforeCompile(shader, {} as THREE.WebGLRenderer);
    const palette = shader.uniforms.crowdBones!.value as THREE.DataArrayTexture;
    expect(palette).toBeInstanceOf(THREE.DataArrayTexture);
    expect([enlarged.count, palette.image.height, palette.image.depth]).toEqual([32, 8, 4]);
    expect(palette.layerUpdates.size).toBe(0); // The first upload initializes every layer.
    palette.onUpdate();
    const sample = (slot: number, radians: number) => {
      const actor = actors[slot]!;
      actor.skin.skeleton.bones[0]!.rotation.y = radians;
      actor.root.invalidatePose(); actor.root.updateMatrixWorld(); batches.frame();
    };
    sample(17, .3); expect(palette.layerUpdates).toEqual(new Set([2]));
    sample(2, .6); expect(palette.layerUpdates).toEqual(new Set([0, 2]));
    const bytes = (palette.image.data as Float32Array).slice(), beforeRestore = palette.version;
    canvas.dispatchEvent(new Event('webglcontextrestored'));
    expect(palette.layerUpdates.size).toBe(0);
    expect(palette.version).toBeGreaterThan(beforeRestore);
    expect(palette.image.data).toEqual(bytes);
    sample(1, .4); expect(palette.layerUpdates.size).toBe(0); // Full initialization is still pending.
    palette.onUpdate(); sample(1, .8); expect(palette.layerUpdates).toEqual(new Set([0]));
    for (const probe of stage.children) if (probe instanceof THREE.InstancedMesh) probe.dispose();
  } finally {
    batches.dispose();
    for (const skeleton of skeletons) skeleton.dispose();
    ink.dispose(); geometry.dispose();
  }
});

it('coalesces 4× HUD statistics, preserves the last snapshot on pause and switches selected commands synchronously', async () => {
  const nodes = new Map<string, HudElement>(), attributes: string[] = [];
  const element = (id: string) => {
    if (!nodes.has(id)) nodes.set(id, new HudElement());
    return nodes.get(id)!;
  };
  class HudElement extends EventTarget {
    id = ''; dataset: Record<string, string> = {}; hidden = false; disabled = false;
    private text = '';
    get textContent() { return this.text; }
    set textContent(value: string) { this.text = value; }
    private attrs = new Map<string, string>();
    classList = { toggle() {}, remove() {}, add() {} };
    style = { setProperty() {} };
    setAttribute(name: string, value: string) { attributes.push(this.id + '/' + name); this.attrs.set(name, value); }
    getAttribute(name: string) { return this.attrs.get(name) ?? null; }
    hasAttribute(name: string) { return this.attrs.has(name); }
    removeAttribute(name: string) { this.attrs.delete(name); }
    toggleAttribute(name: string, force = !this.hasAttribute(name)) {
      if (force) this.setAttribute(name, '');
      else this.removeAttribute(name);
      return force;
    }
    closest() { return this; }
    querySelector(id: string) { return element(this.id + id); }
    append() {} before() {} after() {} add() {}
    matches() { return false; }
    getBoundingClientRect() { throw new Error('background HUD statistics forced a layout read'); }
    get offsetHeight(): number { throw new Error('background HUD statistics forced a layout read'); }
    get offsetWidth(): number { throw new Error('background HUD statistics forced a layout read'); }
  }
  const player = { playerId: 0, civId: 'test', age: 'castle', resources: { food: 10, wood: 0, gold: 0, stone: 0 },
    population: 2, populationCap: 20, idleVillagerIds: [], defeated: false };
  const entities = Array.from({ length: 450 }, (_, i) => infantry(i + 2));
  const game = { localPlayerId: 0, autopilotAllowed: true, readOnly: false, matchEnded: false,
    selectedIds: new Set([2]), controlGroups: new Map(),
    latestSnapshot: { tick: 0, stateHash: 0, viewerPlayerId: 0, players: [player], entities, mapWidth: 8, mapHeight: 8, events: [] } };
  const gatherers = vi.fn(), select = vi.fn(), clear = vi.fn(), ticker = vi.fn();
  vi.doMock('../src/app/game-state.js', () => ({ game, registry: new ContentRegistry([]), isIdleMilitary: () => false,
    canvas: {}, minimapCanvas: {}, showToast() {}, sendCommand: vi.fn(), sound: {} }));
  vi.doMock('../src/app/command-panel.js', () => ({ activeCommandHotkeys: [], invalidateCommands() {}, mountBuildTabs() {},
    clearCommandSelection: clear, renderCommandButtons: select }));
  vi.doMock('../src/app/selection-panel.js', () => ({ renderSelectionDetails() {} }));
  vi.doMock('../src/app/gatherer-counts.js', () => ({ mountGathererCounts() {}, updateGathererCounts: gatherers }));
  vi.doMock('../src/app/building-ruins.js', () => ({ recordBuildingRuins() {}, syncReinforcementControlGroups() {}, getActiveBuildingRuins: () => [] }));
  vi.doMock('../src/ui/rich-tooltip.js', () => ({ mountRichTooltip() {} }));
  vi.doMock('../src/ui/campaign-directive-bar.js', () => ({ CampaignDirectiveBar: class { update() {} } }));
  vi.doMock('../src/ui/chronicle-drawer.js', () => ({ ChronicleDrawer: class { update() {} } }));
  vi.doMock('../src/ui/imperial-policy-panel.js', () => ({ ImperialPolicyPanel: class { update() {} } }));
  vi.doMock('../src/ui/event-ticker.js', () => ({ EventTicker: class { update = ticker; }, victoryObjective: {} }));
  vi.doMock('../src/render/battle-overlay.js', () => ({ setCampaignMapOverlay() {} }));
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'performance'] });
  vi.stubGlobal('window', Object.assign(new EventTarget(), { setTimeout }));
  vi.stubGlobal('Option', class {});
  vi.stubGlobal('requestAnimationFrame', (fn: () => void) => setTimeout(fn, 1));
  vi.stubGlobal('cancelAnimationFrame', clearTimeout);
  vi.stubGlobal('document', { createElement: () => new HudElement(), getElementById: element, querySelector: element, querySelectorAll: () => [] });
  try {
    const food = element('res-food'), foodWrite = vi.spyOn(food, 'textContent', 'set');
    const { mountHudChrome, updateHud } = await import('../src/app/hud-controller.js');
    mountHudChrome(); updateHud(); attributes.length = 0;
    for (let tick = 1; tick <= 7; tick++) {
      vi.advanceTimersByTime(12);
      game.latestSnapshot = { ...game.latestSnapshot, tick, players: [{ ...player, resources: { ...player.resources, food: 10 + tick } }] };
      updateHud();
    }
    expect(element('res-food').textContent).toBe('10');
    expect(ticker).toHaveBeenCalledTimes(8);
    expect(gatherers).toHaveBeenCalledTimes(1);
    expect(attributes).not.toContain('btn-autopilot/aria-pressed');
    game.selectedIds.clear(); game.selectedIds.add(3); updateHud();
    expect(select.mock.lastCall?.[0]).toEqual([entities[1]]);
    game.selectedIds.clear(); updateHud(); updateHud();
    expect(clear).toHaveBeenCalledOnce();
    expect(element('selection-panel').hidden).toBe(true);
    expect(ticker).toHaveBeenCalledTimes(8);
    vi.advanceTimersByTime(25);
    expect(element('res-food').textContent).toBe('17');
    expect(gatherers).toHaveBeenCalledTimes(2);
    vi.advanceTimersByTime(101);
    game.latestSnapshot = { ...game.latestSnapshot, tick: 8 }; updateHud();
    expect(foodWrite.mock.calls).toEqual([['10'], ['17']]); // No DOM write for the next unchanged stockpile.
  } finally {
    vi.clearAllTimers(); vi.useRealTimers(); vi.unstubAllGlobals();
    for (const name of ['app/game-state', 'app/command-panel', 'app/selection-panel', 'app/gatherer-counts', 'app/building-ruins',
      'ui/rich-tooltip', 'ui/campaign-directive-bar', 'ui/chronicle-drawer', 'ui/imperial-policy-panel', 'ui/event-ticker', 'render/battle-overlay'])
      vi.doUnmock('../src/' + name + '.js');
  }
});
