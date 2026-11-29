import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { prepareCrowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { EntitySurface } from '../src/render/entity-death-fx.js';
import { EntityGroup, updateBattlefieldMatrices } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { WallBatches } from '../src/render/wall-batches.js';

function field() {
  const scene = new THREE.Scene();
  scene.matrixAutoUpdate = scene.matrixWorldAutoUpdate = false;
  const walls = new WallBatches(scene);
  const texture = new THREE.DataTexture(), sceneryFog = new SceneryFog(texture, 1, 1, { value: false });
  const geometry = new THREE.BoxGeometry(), material = new THREE.MeshStandardMaterial();
  const cleanup: (() => void)[] = [];
  const actors: Parameters<WallBatches['track']>[0][] = [];

  function add(kind: EntityRenderState['kind'] = 'building', source: THREE.Mesh = new THREE.Mesh(geometry, material)) {
    const id = actors.length, root = new EntityGroup(), model = new THREE.Group(), body = new THREE.Group();
    const marks = new THREE.Group(), selection = new THREE.Mesh(geometry, material);
    const socket = new THREE.Group();
    marks.add(selection);
    root.add(model, marks);
    body.add(source, socket);
    model.add(body);
    root.position.x = id * 3;
    scene.add(root);
    const fog = sceneryFog.track(model, 0);
    sceneryFog.update(fog, Uint8Array.of(FogState.VISIBLE));
    const entity: EntityRenderState = {
      id, kind, defId: kind === 'resource' ? 'oak_tree' : kind === 'building' ? 'house' : 'archer',
      ownerId: 0, age: 'dark', archStyle: 'generic', x: id * 3000, y: 0, z: 0,
      facingMilliDeg: 0, hp: 10, maxHp: 10, action: 'idle',
    };
    const motion = { mixer: kind === 'unit' ? new THREE.AnimationMixer(model) : null };
    root.contactShadowOnly = root.poseThrottled = root.farGeometryAllowed = true;
    root.fullUnitDetail = false;
    const actor = { root, model, body, source, socket, fog, entity, motion, marks, selection };
    actors.push(actor);
    walls.track(actor);
    return actor;
  }

  const frame = () => { updateBattlefieldMatrices(scene); walls.frame(null, false, actors); };
  const render = (draw: () => void, shadowMap?: Pick<THREE.WebGLShadowMap, 'render'>) =>
    walls.renderCompacted(actors, draw, shadowMap);
  const dispose = () => {
    walls.dispose();
    sceneryFog.dispose();
    texture.dispose();
    geometry.dispose();
    material.dispose();
    for (const release of cleanup) release();
  };
  return { scene, walls, geometry, material, add, frame, render, cleanup, dispose };
}

it('prunes fully batched sources during projection and keeps ground marks and authored visibility', () => {
  const board = field();
  try {
    const a = board.add(), b = board.add();
    board.frame();
    expect([a.source.layers.mask, b.source.layers.mask]).toEqual([0, 0]);
    const project = () => {
      const visited: THREE.Object3D[] = [];
      board.scene.traverseVisible(object => visited.push(object));
      return visited;
    };
    expect(project()).toContain(a.source);
    board.render(() => {
      const visited = project();
      expect(visited).not.toContain(a.source);
      expect(visited).not.toContain(b.socket);
      expect(visited).toContain(a.selection);
      expect(visited).toContain(b.marks);
      expect(a.root.visible).toBe(true);
    });
    expect(project()).toContain(a.source); // Reflection and picking see the authored scene.
    expect(b.model.visible).toBe(true);
  } finally { board.dispose(); }
});

it('preserves unbatched descendants and shadow-only renderables, including late attachments', () => {
  const board = field();
  try {
    const a = board.add();
    board.add();
    board.frame();
    const equipment = new THREE.Mesh(board.geometry, board.material);
    board.render(() => {
      expect(a.model.visible).toBe(false);
      a.socket.add(equipment);
      expect(a.model.visible).toBe(true);
    });
    const shadow = new THREE.Mesh(board.geometry, board.material);
    shadow.visible = false;
    shadow.castShadow = true;
    a.model.add(shadow);
    board.frame();
    board.render(() => {
      expect(a.model.visible).toBe(true);
      expect(a.socket.visible).toBe(true);
      expect(a.source.visible).toBe(false);
      const picks = new THREE.Raycaster(new THREE.Vector3(0, 0, 4), new THREE.Vector3(0, 0, -1));
      expect(picks.intersectObject(a.model).some(hit => hit.object === equipment)).toBe(true);
      shadow.visible = true; // A depth-only pass may show it after beauty has been projected.
      const drawn: THREE.Object3D[] = [];
      a.model.traverseVisible(object => drawn.push(object));
      expect(drawn).toContain(shadow);
      shadow.visible = false;
    });
    expect(a.source.visible).toBe(true);
    expect(shadow.visible).toBe(false);
  } finally { board.dispose(); }
});

it.each(['hit', 'construction', 'death', 'geometry swap', 'harvest'] as const)(
  'draws the native model again in the same frame after %s',
  (transition) => {
    const board = field();
    try {
      const kind = transition === 'harvest' ? 'resource' : 'building';
      const a = board.add(kind);
      board.add(kind);
      board.frame();
      board.render(() => { expect(a.model.visible).toBe(false); });

      if (transition === 'hit') {
        const surface = new EntitySurface(a.fog);
        surface.hit();
        board.cleanup.push(() => surface.dispose());
      } else if (transition === 'construction') a.entity.constructionProgress = .5;
      else if (transition === 'death') a.entity.action = 'dead';
      else if (transition === 'harvest') a.entity.resourceFelled = true;
      else {
        const replacement = board.geometry.clone();
        a.source.geometry = replacement;
        board.cleanup.push(() => replacement.dispose());
      }
      board.frame();
      board.render(() => {
        expect(a.source.layers.mask).toBe(1);
        expect(a.model.visible).toBe(true);
        expect(a.root.canSkipBatchMatrixUpdate).toBe(false);
      });
    } finally { board.dispose(); }
  },
);

it('skips clean static roots while preserving explicit, dirty and post-untrack matrix propagation', () => {
  const board = field();
  try {
    const a = board.add(), b = board.add();
    board.frame();
    board.render(() => {});
    const update = vi.spyOn(a.root, 'updateMatrixWorld'), child = vi.spyOn(a.socket, 'updateMatrixWorld');
    updateBattlefieldMatrices(board.scene);
    expect(update).not.toHaveBeenCalled();
    a.root.position.x = 4;
    a.root.invalidateMatrix();
    updateBattlefieldMatrices(board.scene);
    expect(child).toHaveBeenCalledTimes(1);
    expect(a.socket.matrixWorld.elements[12]).toBe(4);
    a.root.updateMatrixWorld(true);
    expect(child).toHaveBeenCalledTimes(2);

    board.render(() => {
      board.walls.untrack(b.root);
      expect(a.model.visible).toBe(true); // Losing the other batch member unmasks this one too.
      expect(b.model.visible).toBe(true);
    });
    update.mockClear();
    updateBattlefieldMatrices(board.scene);
    expect(update).toHaveBeenCalledTimes(1);
    expect(a.source.layers.mask).toBe(1);
  } finally { board.dispose(); }
});

it('restores the original scene when the draw throws', () => {
  const board = field();
  try {
    const a = board.add(), b = board.add();
    board.frame();
    expect(() => board.render(() => {
      expect(a.model.visible).toBe(false);
      throw new Error('draw failed');
    })).toThrow('draw failed');
    expect(a.model.visible).toBe(true);
    expect(b.model.visible).toBe(true);
  } finally { board.dispose(); }
});

it.each([true, false])('restores masked tree casters when the shadow update flag is %s', needsUpdate => {
  const board = field();
  try {
    const a = board.add('resource');
    board.add('resource');
    board.frame();
    const camera = new THREE.OrthographicCamera();
    const render = vi.fn<THREE.WebGLShadowMap['render']>((_lights, scene) => {
      if (scene !== board.scene) return;
      expect(a.source.layers.mask).toBe(0);
      expect(a.model.visible).toBe(true);
      const visited: THREE.Object3D[] = [];
      scene.traverseVisible((object: THREE.Object3D) => visited.push(object));
      expect(visited).toContain(a.source);
    });
    const shadowMap = { render, autoUpdate: false, needsUpdate };
    board.render(() => {
      expect(a.model.visible).toBe(false);
      shadowMap.render([], new THREE.Scene(), camera);
      expect(a.model.visible).toBe(false);
      shadowMap.render([], board.scene, camera);
      expect(a.model.visible).toBe(true);
    }, shadowMap);
    expect(shadowMap.render).toBe(render);
    expect(render).toHaveBeenCalledTimes(2);
  } finally { board.dispose(); }
});

it('rechecks masks from real skinned pages on normal and focused frames', async () => {
  const board = field();
  const geometry = new THREE.SphereGeometry(1, 16, 12);
  const count = geometry.getAttribute('position').count;
  const weights = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) weights[i * 4] = 1;
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(new Uint16Array(count * 4), 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weights, 4));
  board.cleanup.push(() => geometry.dispose());
  const makeSkin = () => {
    const mesh = new THREE.SkinnedMesh(geometry, board.material), bone = new THREE.Bone();
    mesh.add(bone);
    mesh.bind(new THREE.Skeleton([bone]), new THREE.Matrix4());
    board.cleanup.push(() => mesh.skeleton.dispose());
    return mesh;
  };
  try {
    const a = board.add('unit', makeSkin()), b = board.add('unit', makeSkin());
    await prepareCrowdSkinGeometry(geometry);
    board.frame();
    expect([a.source.layers.mask, b.source.layers.mask]).toEqual([0, 0]);
    board.render(() => {
      expect(a.model.visible).toBe(false);
      expect(b.model.visible).toBe(false);
      expect(a.root.canSkipBatchMatrixUpdate).toBe(false);
    });
    a.root.fullUnitDetail = true;
    board.frame();
    board.render(() => {
      expect([a.source.layers.mask, b.source.layers.mask]).toEqual([1, 1]);
      expect(a.model.visible).toBe(true);
      expect(b.model.visible).toBe(true);
    });
  } finally { board.dispose(); }
});
