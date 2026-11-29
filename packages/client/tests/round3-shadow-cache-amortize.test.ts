import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { ShadowActor } from '../src/render/render-budget.js';
import { markShadowGeometry } from '../src/render/shadow-geometry.js';
import { installShadowProxy } from '../src/render/shadow-proxy.js';
import { StaticShadowCache } from '../src/render/static-shadow-cache.js';

function field() {
  const scene = new THREE.Scene(), sun = new THREE.DirectionalLight(), camera = new THREE.OrthographicCamera();
  sun.position.set(0, 10, 10);
  sun.shadow.camera.left = -30;
  sun.shadow.camera.right = 30;
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.mapSize.set(32, 32);
  scene.add(sun, sun.target);
  const geometry = new THREE.BoxGeometry(), material = new THREE.MeshBasicMaterial();
  const shadowMap = { enabled: true, autoUpdate: false, needsUpdate: true, type: THREE.PCFSoftShadowMap };
  const depth = new Map<THREE.WebGLRenderTarget, Set<number>>();
  const staticBatches: THREE.InstancedMesh[][] = [];
  let read: THREE.WebGLRenderTarget;
  let live: Set<number>;
  const clock = vi.spyOn(performance, 'now');
  const renderer = {
    shadowMap,
    clear() { depth.set(sun.shadow.map!, new Set()); },
    properties: { get: (target: THREE.WebGLRenderTarget) => ({ __webglFramebuffer: target }) },
    getContext: () => ({
      READ_FRAMEBUFFER: 1, COLOR_BUFFER_BIT: 2, DEPTH_BUFFER_BIT: 4, NEAREST: 0,
      bindFramebuffer(_mode: number, target: THREE.WebGLRenderTarget) { read = target; },
      blitFramebuffer() { depth.set(sun.shadow.map!, new Set(depth.get(read))); },
    }),
  };
  const cache = new StaticShadowCache(renderer as unknown as THREE.WebGLRenderer, scene, sun, true);

  function frame(time: number, requested = true) {
    clock.mockReturnValue(time);
    scene.updateMatrixWorld();
    shadowMap.needsUpdate = requested;
    cache.render((_lights, drawScene, view) => {
      sun.shadow.map ??= new THREE.WebGLRenderTarget(32, 32);
      renderer.clear();
      const output = depth.get(sun.shadow.map!)!;
      const batches: THREE.InstancedMesh[] = [], matrix = new THREE.Matrix4(), drawn = new Set<number>();
      drawScene.traverseVisible(node => {
        if (!(node instanceof THREE.Mesh) || !node.castShadow || !node.layers.test(view.layers)) return;
        if (node instanceof THREE.InstancedMesh) {
          batches.push(node);
          for (let i = 0; i < node.count; i++) {
            node.getMatrixAt(i, matrix);
            drawn.add(matrix.premultiply(node.matrixWorld).elements[12]!);
          }
        } else drawn.add(node.matrixWorld.elements[12]!);
      });
      if (drawScene === scene) live = drawn;
      else staticBatches.push(batches);
      for (const x of drawn) output.add(x);
      shadowMap.needsUpdate = false;
    }, [sun], scene, camera);
    return depth.get(sun.shadow.map!)!;
  }

  function part() {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = true;
    markShadowGeometry(mesh);
    return mesh;
  }

  function add(x: number, meshCount = 1) {
    const root = new ShadowActor(() => {}), mesh = part();
    const fog: NonNullable<ShadowActor['fog']> = { root: mesh, state: FogState.VISIBLE, tileIndex: 0, parts: [] };
    root.fog = fog;
    root.position.x = x;
    root.add(mesh);
    for (let i = 1; i < meshCount; i++) root.add(part());
    scene.add(root);
    return { root, mesh, fog };
  }

  function initial() {
    frame(0);
    frame(450, false);
    expect(cache.getStats()).toMatchObject({ rebuilds: 1, lastReason: 'initial' });
  }

  function dispose() {
    clock.mockRestore();
    cache.dispose();
    sun.shadow.dispose();
    geometry.dispose();
    material.dispose();
  }
  return { scene, cache, frame, add, part, initial, staticBatches, dispose, live: () => live };
}

it('keeps a masked, settled newcomer in dynamic depth until the 3 s window closes', () => {
  const f = field();
  try {
    f.add(-4);
    f.initial();
    const newcomer = f.add(3);
    newcomer.root.visible = false;
    newcomer.mesh.layers.disableAll();
    expect(f.frame(600)).toEqual(new Set([-4, 3]));
    expect(f.frame(1050, false)).toEqual(new Set([-4, 3]));
    expect(f.frame(3900)).toEqual(new Set([-4, 3]));
    expect(f.live()).toEqual(new Set([3]));
    expect(newcomer.mesh.layers.mask).toBe(0);
    expect(newcomer.root.visible).toBe(false);
    expect(f.cache.getStats().rebuilds).toBe(1);

    expect(f.frame(4050, false)).toEqual(new Set([-4, 3]));
    expect(f.live().size).toBe(0);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-settled' });

    newcomer.root.visible = true;
    newcomer.root.position.x = 4;
    newcomer.root.invalidateMatrix();
    expect(f.frame(4060)).toEqual(new Set([-4, 4]));
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 3, lastReason: 'caster-changed' });
  } finally { f.dispose(); }
});

it('flushes at twelve distinct settled owners without counting one actor’s primitives twice', () => {
  const f = field();
  try {
    f.add(-4);
    f.initial();
    for (let i = 0; i < 11; i++) f.add(i, i === 0 ? 3 : 1);
    f.frame(600);
    f.frame(1050);
    expect(f.live().size).toBe(11);
    expect(f.cache.getStats().rebuilds).toBe(1);
    f.add(11);
    f.frame(1200);
    expect(f.frame(1650).size).toBe(13);
    expect(f.live().size).toBe(0);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-settled' });
  } finally { f.dispose(); }
});

it('combines removals in a fixed 1 s window and flushes fog/projection changes immediately', () => {
  const f = field();
  try {
    f.add(-4);
    const tree = f.add(-2), house = f.add(2), fogged = f.add(4);
    f.initial();
    tree.mesh.castShadow = false;
    f.frame(600);
    house.root.removeFromParent();
    f.frame(1000);
    f.frame(1450);
    expect(f.cache.getStats().rebuilds).toBe(1);
    expect(f.frame(1600, false)).toEqual(new Set([-4, 4]));
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-removed' });

    fogged.fog.state = FogState.EXPLORED;
    expect(f.frame(1610)).toEqual(new Set([-4]));
    expect(f.cache.getStats().rebuilds).toBe(3);
    f.cache.invalidateProjection();
    expect(f.frame(1620, false)).toEqual(new Set([-4]));
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 4, lastReason: 'projection' });
  } finally { f.dispose(); }
});

it('bakes a felled tree out once and leaves its logs, stump and nearby small rocks live only', () => {
  const f = field();
  try {
    f.add(-4);
    const tree = f.add(1);
    f.initial();
    const logs = f.part(), stump = f.part(), chip = f.part(), rocks = new THREE.Group();
    logs.name = 'Bucked logs';
    stump.name = 'Tree stumps';
    logs.position.x = 1;
    stump.position.x = 2;
    rocks.position.x = 3;
    rocks.add(chip);
    expect(installShadowProxy(rocks, { logicalKey: 'prop_rock_cluster', category: 'resource' })).toBeUndefined();
    tree.mesh.castShadow = false;
    f.scene.add(logs, stump, rocks);
    f.frame(600);
    f.frame(1600, false);
    expect(f.frame(4100)).toEqual(new Set([-4, 1, 2, 3]));
    expect(f.live()).toEqual(new Set([1, 2, 3]));
    logs.removeFromParent();
    stump.removeFromParent();
    rocks.removeFromParent();
    expect(f.frame(4200)).toEqual(new Set([-4]));
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-removed' });
  } finally { f.dispose(); }
});

it('reuses the instance buffer until capacity grows and releases both allocations only on disposal', () => {
  const f = field();
  try {
    f.add(-4);
    f.initial();
    const first = f.staticBatches[0]![0]!;
    const firstDisposed = vi.fn(), grownDisposed = vi.fn();
    first.addEventListener('dispose', firstDisposed);
    f.cache.invalidateProjection();
    f.frame(500);
    expect(f.staticBatches[1]![0]).toBe(first);

    for (let i = 0; i < 6; i++) f.add(i);
    f.frame(600);
    f.cache.invalidateProjection();
    f.frame(1050);
    const grown = f.staticBatches[2]![0]!;
    grown.addEventListener('dispose', grownDisposed);
    expect(grown).not.toBe(first);
    expect(grown.count).toBe(7);
    expect(grown.instanceMatrix.usage).toBe(THREE.DynamicDrawUsage);
    f.cache.invalidateProjection();
    f.frame(1100);
    expect(f.staticBatches[3]![0]).toBe(grown);
    expect(firstDisposed).not.toHaveBeenCalled();
    expect(grownDisposed).not.toHaveBeenCalled();
    f.cache.dispose();
    expect(firstDisposed).toHaveBeenCalledOnce();
    expect(grownDisposed).toHaveBeenCalledOnce();
  } finally { f.dispose(); }
});
