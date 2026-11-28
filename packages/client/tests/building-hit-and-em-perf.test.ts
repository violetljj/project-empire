import * as THREE from 'three';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { expect, it, vi } from 'vitest';
import { BuildingLifecycleFx } from '../src/render/building-lifecycle-fx.js';
import { EntityFrame } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { EntityGroup, EntityVisibility, RenderBudget, updateBattlefieldMatrices } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { ScenerySurface } from '../src/render/scenery-surface.js';

const castle: EntityRenderState = {
  id: 1, ownerId: 0, defId: 'castle', kind: 'building', archStyle: 'generic', age: 'castle',
  x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle',
};

function surfaceRig() {
  const model = new THREE.Group(), geometry = new THREE.BoxGeometry();
  const material = new THREE.MeshStandardMaterial({ color: 0x57483c });
  const mesh = new THREE.Mesh(geometry, material);
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: true });
  model.add(mesh);
  const subject = fog.track(model, 0);
  fog.update(subject, Uint8Array.of(FogState.VISIBLE));
  const original = mesh.material;
  const surface = new ScenerySurface(subject);
  const dispose = () => { surface.dispose(); fog.dispose(); texture.dispose(); material.dispose(); geometry.dispose(); };
  return { model, mesh, subject, original, surface, dispose };
}

it('uses a brief amber hit and restores shared material without cloning on volleys within 450 ms', () => {
  const r = surfaceRig();
  let now = 100;
  const clock = vi.spyOn(performance, 'now').mockImplementation(() => now);
  const clone = vi.spyOn(r.original, 'clone');
  try {
    expect(r.surface.hit('building')).toBe(true);
    const flashing = r.mesh.material;
    expect(flashing).not.toBe(r.original);
    expect(flashing.color.toArray()).toEqual(r.original.color.clone().lerp(new THREE.Color(0xdcb27d), .16).toArray());
    expect(flashing.emissiveIntensity).toBeCloseTo(.14);
    expect(flashing.emissive.r).toBeGreaterThan(flashing.emissive.g);
    expect(flashing.emissive.g).toBeGreaterThan(flashing.emissive.b);
    r.surface.frame(.06);
    expect(flashing.emissiveIntensity).toBeLessThan(.07);
    now += 58;
    expect(r.surface.hit('building')).toBe(false);
    expect(flashing.emissiveIntensity).toBeLessThan(.07);
    r.surface.frame(.051);
    expect(r.surface.active).toBe(false);
    expect(r.mesh.material).toBe(r.original);
    now = 549;
    expect(r.surface.hit('building')).toBe(false);
    expect(clone).toHaveBeenCalledTimes(1);
    now = 550;
    expect(r.surface.hit('building')).toBe(true);
    expect(clone).toHaveBeenCalledTimes(2);
  } finally { clock.mockRestore(); r.dispose(); }
});

it('keeps the default unit flash punchier and retires it without clipping to white', () => {
  const r = surfaceRig();
  try {
    expect(r.surface.hit()).toBe(true);
    const { color, emissive, emissiveIntensity } = r.mesh.material;
    expect(emissiveIntensity).toBeCloseTo(.32);
    expect(color.r + emissive.r * emissiveIntensity).toBeLessThan(1);
    expect(r.surface.hit()).toBe(true);
    r.surface.frame(.10);
    expect(r.mesh.material).toBe(r.original);
  } finally { r.dispose(); }
});

it('damps building recoil to a small roll and restores the idle pose', () => {
  const r = surfaceRig(), root = new EntityGroup();
  const fx = new BuildingLifecycleFx(castle, root, r.model, 4, {} as ConstructorParameters<typeof BuildingLifecycleFx>[4],
    {} as ConstructorParameters<typeof BuildingLifecycleFx>[5], r.surface);
  try {
    expect(fx.active).toBe(false);
    fx.flinch(1.15);
    expect(fx.active).toBe(true);
    expect(fx.frame(.04, true)).toBe(true);
    expect(Math.abs(r.model.rotation.z)).toBeGreaterThan(0);
    expect(Math.abs(r.model.rotation.z)).toBeLessThan(.005);
    expect(fx.frame(.09, true)).toBe(true);
    expect(r.model.rotation.z).toBeCloseTo(0);
    expect(fx.active).toBe(false);
  } finally { fx.dispose(); r.dispose(); }
});

it('updates dirty and retiring roots but skips invisible and settled children', () => {
  const scene = new THREE.Scene();
  scene.matrixAutoUpdate = scene.matrixWorldAutoUpdate = false;
  const dirty = new EntityGroup(), settled = new EntityGroup(), retiring = new EntityGroup(), fall = new EntityGroup();
  const hidden = new THREE.Group();
  hidden.visible = false;
  scene.add(dirty, settled, retiring, fall, hidden);
  for (const root of [settled, retiring, fall]) root.updateMatrixWorld();
  retiring.retiring = true;
  fall.trackUnitFall(new THREE.Group());
  fall.updateMatrixWorld();
  expect([dirty, settled, retiring, fall].map(root => root.needsMatrixUpdate)).toEqual([true, false, true, true]);
  dirty.visible = false;
  expect(dirty.needsMatrixUpdate).toBe(false);
  const updates = [dirty, settled, retiring, fall, hidden].map(root => vi.spyOn(root, 'updateMatrixWorld'));
  updateBattlefieldMatrices(scene);
  expect(updates.map(update => update.mock.calls.length)).toEqual([0, 0, 1, 1, 0]);
  dirty.visible = true;
  updateBattlefieldMatrices(scene);
  expect(updates[0]).toHaveBeenCalledTimes(1);
  expect(dirty.needsMatrixUpdate).toBe(false);
});

it('keeps settled buildings in the visible list while skipping their idle frame work', () => {
  const r = surfaceRig(), root = new EntityGroup(), normal = new THREE.Vector3(0, 1, 0);
  const budget = { visibility: () => EntityVisibility.InView,
    poseBudget: () => ({ near: 8, middle: 32, middleStride: 3, farStride: 6 }), distant: false };
  const frame = new EntityFrame({} as ConstructorParameters<typeof EntityFrame>[0],
    budget as RenderBudget, {} as ConstructorParameters<typeof EntityFrame>[2]);
  const building = { active: false, frame: vi.fn(() => false) };
  const node = { root, targetPos: root.position.clone(), prevPos: root.position.clone(), model: r.model, inView: true,
    surface: r.surface, normal, fog: r.subject, building, entity: castle, cullRadius: 2, modelHeight: 4,
    motion: { animated: false, isAnimal: false } } as unknown as EntityVisualNode;
  const actors = new Map([[castle.id, node]]);
  try {
    frame.begin(1, 0, .02, .02, true);
    for (const visible of frame.nodes(actors)) frame.update(visible);
    building.frame.mockClear();
    frame.begin(1, .02, .02, .02, false);
    expect(frame.nodes(actors)).toEqual([node]);
    expect(frame.update(node)).toBe(false);
    expect(building.frame).not.toHaveBeenCalled();
    r.surface.hit('building');
    frame.update(node);
    expect(building.frame).toHaveBeenCalledTimes(1);
  } finally { r.dispose(); }
});

it('opens the far geometry thresholds at gameplay zoom and preserves full detail in close-ups', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  try {
    const budget = new RenderBudget();
    const testZoom = (zoom: number) => budget.update(new THREE.OrthographicCamera(-15, 15, zoom / 2, -zoom / 2), 0);
    testZoom(17);
    expect(budget.useFarUnitGeometry(.09, 0, false, false)).toBe(false);
    expect(budget.useFarUnitGeometry(.09, 0, false, true)).toBe(true);
    expect(budget.useFarUnitGeometry(.091, 0, false, true)).toBe(false);
    testZoom(15);
    expect(budget.useFarUnitGeometry(.105, 1, false)).toBe(true);
    expect(budget.useFarUnitGeometry(.09, 0, false)).toBe(false);
    testZoom(13.9);
    expect(budget.keepFullUnitDetail(.06)).toBe(true);
    expect(budget.useFarUnitGeometry(.12, 2, true)).toBe(false);
  } finally { vi.unstubAllGlobals(); }
});
