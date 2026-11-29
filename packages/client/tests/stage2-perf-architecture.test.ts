import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { ContentRegistry } from '@empire/data';
import { expect, it, vi } from 'vitest';
import { prepareCrowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { EntityFrame, RigidUnitBatchViews } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { InstancedSkinBatches } from '../src/render/instanced-skin-batches.js';
import { EntityGroup, EntityVisibility, RenderBudget } from '../src/render/render-budget.js';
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
    camera.position.x = 40; camera.updateMatrixWorld(); budget.update(camera, 1);
    expect(visible()).toBe(EntityVisibility.InView);
  } finally { vi.restoreAllMocks(); vi.unstubAllGlobals(); }
});

it('staggers only distant crowd poses at 4× while focused, close-up and native shadow casters keep their coverage', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  try {
    const budget = new RenderBudget(), camera = new THREE.OrthographicCamera(-12, 12, 12, -12, .1, 50);
    camera.position.y = 20; camera.rotation.x = -Math.PI / 2; camera.updateMatrixWorld();
    budget.update(camera, 0);
    const frame = new EntityFrame({} as TerrainRig, budget, { width: 32 } as MapDocument);
    const poses = new Uint16Array(256), nodes = new Map<number, EntityVisualNode>();
    for (let id = 0; id < poses.length; id++) {
      const root = new EntityGroup(), foot = new THREE.Vector3((id % 16 - 7.5) / 2, 0, (Math.floor(id / 16) - 7.5) / 2);
      root.position.copy(foot);
      nodes.set(id, { entity: infantry(id), root, prevPos: foot, targetPos: foot, normal: new THREE.Vector3(0, 1, 0),
        modelHeight: 1, cullRadius: .4, inView: false, surface: { frame() {} },
        fog: { state: FogState.VISIBLE, parts: [] }, selectionRing: { visible: id === 255 },
        hoverRing: { visible: id === 254 }, contactShadow: id === 1 ? undefined : {},
        motion: { animated: true, frame(...args: Parameters<EntityVisualNode['motion']['frame']>) {
          if (args[5]) poses[id] = poses[id]! + 1;
        } },
      } as unknown as EntityVisualNode);
    }
    function sample() {
      poses.fill(0);
      for (let i = 0; i < 24; i++) {
        frame.begin(1, i / 60, 1 / 60, 4 / 60, i === 0);
        for (const node of frame.nodes(nodes)) frame.update(node);
      }
      expect(frame.visibleUnitCount).toBe(256);
      expect(Math.min(...poses)).toBeGreaterThan(0);
    }
    sample();
    expect(poses[0]).toBe(3); // Eight staggered cohorts on the far flank.
    expect(poses[1]).toBe(4); // Native directional caster keeps the original six-frame stride.
    expect(nodes.get(1)!.root.contactShadowOnly).toBe(false);
    expect(poses[119]).toBe(24); // Protected centre of the formation.
    expect(poses[254]).toBe(24);
    expect(poses[255]).toBe(24);
    camera.zoom = 2; camera.updateProjectionMatrix(); budget.update(camera, 0);
    sample();
    expect(Math.min(...poses)).toBe(24);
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
  } finally {
    batches.dispose();
    for (const skeleton of skeletons) skeleton.dispose();
    ink.dispose(); geometry.dispose();
  }
});
