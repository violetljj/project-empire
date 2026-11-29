import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { ShadowActor } from '../src/render/render-budget.js';
import { markShadowGeometry } from '../src/render/shadow-geometry.js';
import { StaticShadowCache } from '../src/render/static-shadow-cache.js';

function fixture(actorBatches = true) {
  const scene = new THREE.Scene();
  const sun = new THREE.DirectionalLight();
  const camera = new THREE.OrthographicCamera();
  sun.position.set(0, 10, 10);
  sun.shadow.camera.far = 40;
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.mapSize.set(32, 32);
  scene.add(sun, sun.target);
  const ink = new THREE.MeshBasicMaterial(), geometry = new THREE.BoxGeometry();
  const shadowMap = { enabled: true, autoUpdate: false, needsUpdate: true, type: THREE.PCFSoftShadowMap };
  let now = 0, read: THREE.WebGLRenderTarget;
  const clock = vi.spyOn(performance, 'now').mockImplementation(() => now);
  const depth = new Map<THREE.WebGLRenderTarget, Set<number>>();
  const renderer = {
    shadowMap, properties: { get: (target: THREE.WebGLRenderTarget) => ({ __webglFramebuffer: target }) },
    clear() { depth.set(sun.shadow.map!, new Set()); },
    getContext: () => ({
      READ_FRAMEBUFFER: 1, COLOR_BUFFER_BIT: 2, DEPTH_BUFFER_BIT: 4, NEAREST: 0,
      bindFramebuffer(_mode: number, target: THREE.WebGLRenderTarget) { read = target; },
      blitFramebuffer() { depth.set(sun.shadow.map!, new Set(depth.get(read)!)); },
    }),
  };
  const cache = new StaticShadowCache(renderer as unknown as THREE.WebGLRenderer, scene, sun, actorBatches);
  function paint(time: number, request = true) {
    now = time;
    scene.updateMatrixWorld();
    shadowMap.needsUpdate = request;
    cache.render((_lights, drawScene, view) => {
      if (!shadowMap.autoUpdate && !shadowMap.needsUpdate) return;
      sun.shadow.map ??= new THREE.WebGLRenderTarget(sun.shadow.mapSize.x, sun.shadow.mapSize.y);
      renderer.clear();
      const output = depth.get(sun.shadow.map)!;
      const transform = new THREE.Matrix4();
      drawScene.traverseVisible(node => {
        if (!(node instanceof THREE.Mesh) || !node.castShadow || !node.layers.test(view.layers)) return;
        if (node instanceof THREE.InstancedMesh) {
          for (let i = 0; i < node.count; i++) {
            node.getMatrixAt(i, transform);
            output.add(transform.premultiply(node.matrixWorld).elements[12]!);
          }
        } else output.add(node.matrixWorld.elements[12]!);
      });
      shadowMap.needsUpdate = false;
    }, [sun], scene, camera);
    return [...depth.get(sun.shadow.map!)!].sort((a, b) => a - b);
  }
  function add(x: number) {
    const root = new ShadowActor(() => {});
    const mesh = new THREE.Mesh(geometry, ink);
    mesh.castShadow = true;
    markShadowGeometry(mesh);
    root.add(mesh);
    root.position.x = x;
    root.fog = { root: mesh, state: FogState.VISIBLE, tileIndex: 0, parts: [] };
    scene.add(root);
    return { root, mesh, fog: root.fog };
  }
  function dispose() {
    clock.mockRestore();
    cache.dispose();
    sun.shadow.dispose();
    geometry.dispose();
    ink.dispose();
  }
  return { scene, sun, cache, paint, add, dispose, geometry, ink };
}

it('reuses baked depth across 33 beauty culls and uploads while the light view holds', () => {
  const f = fixture();
  try {
    const tree = f.add(-2), house = f.add(2);
    const batch = new THREE.InstancedMesh(f.geometry, f.ink, 2);
    batch.name = 'Masonry';
    batch.castShadow = true;
    f.scene.add(batch);
    const pose = new THREE.Matrix4();
    const submit = (order: number[]) => {
      batch.count = order.length;
      order.forEach((x, slot) => batch.setMatrixAt(slot, pose.makeTranslation(x, 0, 0)));
      batch.instanceMatrix.needsUpdate = true;
    };
    tree.mesh.layers.mask = house.mesh.layers.mask = 0;
    submit([-2, 2]);
    f.paint(0);
    expect(f.paint(500)).toEqual([-2, 2]);
    for (let i = 0; i < 33; i++) {
      tree.root.visible = i % 2 === 0;
      tree.root.position.x = -2 + ((i % 2) * 0.01);
      tree.root.updateMatrixWorld();
      submit(i % 2 === 0 ? [2, -2] : [2]);
      expect(f.paint(600 + i * 120)).toEqual([-2, 2]);
    }
    expect(f.cache.getStats()).toMatchObject({ hits: 33, rebuilds: 1 });
    expect(f.cache.getStats().hitRate).toBeGreaterThanOrEqual(.9);
    expect(tree.mesh.layers.mask).toBe(0);
    batch.dispose();
  } finally { f.dispose(); }
});

it('draws a new building and a moving gate live, then promotes only after a quiet window', () => {
  const f = fixture();
  try {
    f.add(-3);
    f.paint(0);
    f.paint(500);
    const gate = f.add(1);
    expect(f.paint(510)).toEqual([-3, 1]);
    expect(f.cache.getStats().rebuilds).toBe(1);
    gate.root.position.x = 2;
    gate.root.invalidateMatrix();
    expect(f.paint(600)).toEqual([-3, 2]);
    expect(f.paint(1049)).toEqual([-3, 2]);
    expect(f.cache.getStats().rebuilds).toBe(1);
    f.paint(1050);
    expect(f.cache.getStats().rebuilds).toBe(1);
    f.paint(4050);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-settled' });
    gate.root.position.x = 1;
    gate.root.invalidateMatrix();
    expect(f.paint(4100)).toEqual([-3, 1]);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 3, lastReason: 'caster-changed' });
  } finally { f.dispose(); }
});

it('clears felled trees and fogged or destroyed buildings and rebakes a shifted light projection', () => {
  const f = fixture();
  try {
    const tree = f.add(-2), house = f.add(2);
    f.add(0);
    f.paint(0);
    f.paint(500);
    tree.mesh.castShadow = false;
    f.paint(620);
    expect(f.cache.getStats().rebuilds).toBe(1);
    expect(f.paint(1620)).toEqual([0, 2]);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-removed' });
    house.fog.state = FogState.EXPLORED;
    expect(f.paint(1740)).toEqual([0]);
    expect(f.cache.getStats().rebuilds).toBe(3);
    house.fog.state = FogState.VISIBLE;
    expect(f.paint(1860)).toEqual([0, 2]);
    expect(f.paint(4860)).toEqual([0, 2]);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 4, lastReason: 'caster-settled' });
    house.root.visible = false;
    house.root.removeFromParent();
    f.paint(5020, false);
    expect(f.paint(6020, false)).toEqual([0]);
    expect(f.cache.getStats().rebuilds).toBe(5);
    // The camera pan crosses its guard band and moves the light with it.
    f.sun.position.x = f.sun.target.position.x = 1;
    expect(f.paint(6100)).toEqual([0]);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 6, lastReason: 'projection' });
  } finally { f.dispose(); }
});

it('compares real instance transforms independent of their upload version and slot order', () => {
  const f = fixture(false);
  const batch = new THREE.InstancedMesh(f.geometry, f.ink, 2);
  batch.name = 'Masonry';
  batch.castShadow = true;
  f.scene.add(batch);
  const transform = new THREE.Matrix4();
  const write = (a: number, b: number) => {
    batch.setMatrixAt(0, transform.makeTranslation(a, 0, 0));
    batch.setMatrixAt(1, transform.makeTranslation(b, 0, 0));
    batch.instanceMatrix.needsUpdate = true;
  };
  try {
    f.add(0);
    write(-2, 2);
    expect(f.paint(0)).toEqual([-2, 0, 2]);
    write(2, -2);
    expect(f.paint(120)).toEqual([-2, 0, 2]);
    expect(f.cache.getStats()).toMatchObject({ hits: 1, rebuilds: 1 });
    write(2, -3);
    expect(f.paint(240)).toEqual([-3, 0, 2]);
    expect(f.cache.getStats()).toMatchObject({ rebuilds: 2, lastReason: 'caster-changed' });
  } finally { batch.dispose(); f.dispose(); }
});
