import * as THREE from 'three';
import { afterEach, expect, it, vi } from 'vitest';
import { FogState, type EntityRenderState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { AssetManager } from '../src/assets/asset-manager.js';
import { BuildingLifecycleFx, prepareGateModel } from '../src/render/building-lifecycle-fx.js';
import { EntityDeathFx, EntitySurface } from '../src/render/entity-death-fx.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { stampUnit, unitFamily, type Stamp } from '../src/render/evolution-kits.js';
import { NavalCombatFx } from '../src/render/naval-combat-fx.js';
import { ProjectileVisuals } from '../src/render/projectile-visuals.js';
import { DeferredVisuals, EntityGroup, RenderBudget } from '../src/render/render-budget.js';
import type { VfxSystem } from '../src/render/vfx-system.js';
import { WorldRenderer } from '../src/render/world-renderer.js';
import type { ClientBattleSnapshot } from '../src/worker/sim.worker.js';

vi.mock('../src/app/game-state.js', () => ({ game: {} }));
afterEach(() => vi.unstubAllGlobals());
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const snapshot: ClientBattleSnapshot = { tick: 1, stateHash: 0, viewerPlayerId: 0, mapWidth: 1, mapHeight: 1,
  players: [], entities: [], events: [], fogGrid: Uint8Array.of(FogState.VISIBLE), projectiles: [] };
function entity(defId: string, id = 1): EntityRenderState {
  return { id, defId, kind: registry.getEntity(defId).kind, ownerId: 0, archStyle: 'generic', age: 'feudal',
    x: 0, y: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle' };
}

it('outfits foot and mounted firearms with a flask and cartridges and keeps guns and ships in their own families', () => {
  for (const id of ['hand_cannoneer', 'hand_cannoneer_guard', 'carbine_dragoon']) {
    const family = unitFamily(registry.getEntity(id));
    expect(family).toBe('gunpowder');
    for (const tier of [1, 2, 3]) {
      const kit = vi.fn<Stamp>();
      stampUnit(kit, family!, tier);
      const parts = kit.mock.calls;
      expect(parts.some(([shape, ink, , , , , , , socket]) =>
        shape === 'orb' && ink === 'bronze' && socket === 'waist')).toBe(true);
      expect(parts.some(([shape, , , , , , h, , socket]) =>
        shape === 'pennant' || socket === 'right' || socket === 'hand' || (shape === 'shaft' && socket === 'back' && h > .5))).toBe(false);
      if (tier > 1) expect(parts.filter(([shape, ink, , , , , , , socket]) =>
        shape === 'shaft' && ink === 'bronze' && socket === 'back')).toHaveLength(3);
    }
  }
  expect(unitFamily(registry.getEntity('organ_gun'))).toBe('siege');
  expect(unitFamily(registry.getEntity('cannon_galleon'))).not.toBe('gunpowder');
});

it('rotates a thrown axe on the observed segment and hides both handle and bit in fog', () => {
  const scene = new THREE.Scene(), fog = new THREE.DataTexture(), naval = new NavalCombatFx(scene, fog);
  const masked = new Set<THREE.Material>();
  let visible = true;
  const shots = new ProjectileVisuals(scene, naval, m => masked.add(m), () => visible, vi.fn());
  const flight = (tick: number, x: number) => shots.sync({ ...snapshot, tick, projectiles: [{
    id: 7, ownerId: 1, kind: 'axe', x, y: 500, z: 400, vx: 280, vy: 0, vz: 0,
  }] });
  try {
    flight(10, 300);
    const axe = scene.children.at(-1) as THREE.Mesh;
    expect(axe.name).toBe('axe');
    expect(axe.children).toHaveLength(1);
    axe.traverse(o => { if (o instanceof THREE.Mesh) expect(masked.has(o.material)).toBe(true); });
    flight(11, 580);
    shots.advance(.025);
    expect(axe.position.x).toBeCloseTo(.44);
    const spin = axe.quaternion.clone();
    shots.advance(.025);
    expect(axe.quaternion.angleTo(spin)).toBeCloseTo(Math.PI / 8);
    visible = false;
    flight(12, 860);
    expect(axe.parent).toBeNull();
  } finally {
    shots.dispose(); naval.dispose(); fog.dispose();
  }
});

it('gives the boulder drawn from a projectile snapshot the shared vision mask', () => {
  const scene = new THREE.Scene(), fog = new THREE.DataTexture(), naval = new NavalCombatFx(scene, fog);
  const masked = new Set<THREE.Material>();
  const shots = new ProjectileVisuals(scene, naval, m => masked.add(m), () => true, vi.fn());
  try {
    shots.sync({ ...snapshot, projectiles: [{ id: 9, ownerId: 1, kind: 'boulder', x: 500, y: 500, z: 300,
      vx: 30, vy: 0, vz: 20 }] });
    const boulder = scene.children.at(-1) as THREE.Mesh;
    expect(boulder.geometry).toBeInstanceOf(THREE.DodecahedronGeometry);
    expect(masked.has(boulder.material as THREE.Material)).toBe(true);
  } finally { shots.dispose(); naval.dispose(); fog.dispose(); }
});

it.each(['town_center', 'stone_gate'])('fits the %s halo to a ridge while its bell or gate moves', id => {
  const root = new THREE.Group(), model = new THREE.Group(), surface = new EntitySurface(model);
  root.position.set(8.5, 6, 9.5);
  root.add(model);
  if (id === 'stone_gate') prepareGateModel(id, model);
  const state = { ...entity(id), footprintTilesX: 4, footprintTilesY: 4, gateOpen: true, townBellActive: true };
  const terrain = vi.fn((x: number, z: number) => 2 + .25*x - .4*Math.abs(z-9));
  const fx = new BuildingLifecycleFx(state, root, model, 2, new AssetManager(registry),
    { spawnSmokePuff: vi.fn() } as unknown as VfxSystem, surface, terrain);
  try {
    fx.sync(state, true); fx.frame(.18, true);
    const halo = root.children.find(c => c instanceof THREE.Mesh && c.renderOrder === 5) as THREE.Mesh;
    expect(halo.visible).toBe(true);
    const pos = halo.geometry.getAttribute('position'), v = new THREE.Vector3();
    const height = terrain.getMockImplementation()!;
    for (let i = 0; i < pos.count; i++) {
      halo.localToWorld(v.fromBufferAttribute(pos, i));
      expect(v.y).toBeCloseTo(height(v.x,v.z) + .068, 5);
    }
    const samples = terrain.mock.calls.length;
    const uniforms = (halo.material as THREE.ShaderMaterial).uniforms;
    const radius = uniforms.radius!.value.x;
    fx.frame(.14, true);
    if (id === 'town_center') expect(uniforms.radius!.value.x).toBeGreaterThan(radius);
    expect(terrain).toHaveBeenCalledTimes(samples);
  } finally { fx.dispose(); surface.dispose(); }
});

it('cancels a linked model even during handoff and drops waiting actors, offscreen work and snapshot references', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const queue = new DeferredVisuals(), original = { entity: entity('archer'), model: new THREE.Group(), inView: true } as EntityVisualNode;
  const assets = { requestEntityModel: () => true, prioritizeModelTextures: vi.fn(), isStreamReplacementReady: () => true,
    modelRevision: 0 } as unknown as AssetManager;
  const staged = { node: original, ready: () => true, activate: vi.fn(), cancel: vi.fn() };
  const budget = new RenderBudget();
  budget.update(new THREE.OrthographicCamera(-3,3,3,-3,.1,30), 0);
  queue.begin(snapshot, new Set());
  expect(queue.defer(original.entity,100,0,0,budget)).toBe(true);
  queue.watch(original, assets);
  expect(queue.drain(assets, vi.fn(), () => staged)).toBe(true);
  queue.watch({ ...original, model: new THREE.Group() }, assets);
  queue.drain(assets, () => queue.dispose());
  queue.dispose();
  expect(staged.activate).not.toHaveBeenCalled();
  expect(staged.cancel).toHaveBeenCalledTimes(1);
  expect(queue.takeReplacement()).toBeUndefined();
  expect(queue['waiting'].size + queue['linking'].size + queue['offscreen'].length).toBe(0);
  expect(queue['snapshot']).toBeUndefined();
  expect(queue['selected']).toBeUndefined();
  expect(queue.drain(assets, vi.fn())).toBe(false);
});

it('releases a falling unit, a staged replacement and a live unit before the shared WebGL resources', () => {
  vi.stubGlobal('document', { removeEventListener: vi.fn() });
  const scene = new THREE.Scene(), deaths = new EntityDeathFx(), deferred = new DeferredVisuals();
  const releases: number[] = [];
  const geometry = new THREE.BufferGeometry(), material = new THREE.MeshStandardMaterial();
  const unit = (id: number) => {
    const root = new EntityGroup(), model = new THREE.Group(), bone = new THREE.Bone();
    const skin = new THREE.SkinnedMesh(geometry,material);
    root.add(model); model.add(skin); skin.add(bone); skin.bind(new THREE.Skeleton([bone]));
    skin.skeleton.computeBoneTexture();
    skin.skeleton.boneTexture!.addEventListener('dispose', () => releases.push(id));
    return { entity: entity('archer',id), root, model, inView: true, motion: { dispose: vi.fn() },
      fog: { state: FogState.VISIBLE }, surface: new EntitySurface(model) } as unknown as EntityVisualNode;
  };
  const released = { release: vi.fn(), remove: vi.fn(), untrack: vi.fn() };
  const assets = { cancelPendingModels: vi.fn(), releaseFallbackGeometry: vi.fn(), requestEntityModel: () => true,
    prioritizeModelTextures: vi.fn(), isStreamReplacementReady: () => true, modelRevision: 1 } as unknown as AssetManager;
  const live = unit(1), retiring = unit(2), staged = unit(3);
  scene.add(live.root,retiring.root);
  const world: WorldRenderer = Object.assign(Object.create(WorldRenderer.prototype), {
    assets, deaths, deferred, unsubscribePreferences: vi.fn(), entityNodes: new Map([[1,live]]), entityFrame: { clear: vi.fn() },
    lighting: { invalidateShadows: vi.fn(), dispose: vi.fn() }, vfx: { dispose: vi.fn() },
    renderer: { dispose: () => expect(releases).toEqual([2,3,1]) },
  });
  for (const name of ['turrets','naval','unitRings','pennants','ambience','walls','contacts','naturalGround','foundations']) {
    Object.assign(world, { [name]: { ...released, dispose: vi.fn() } });
  }
  deaths.startUnit(retiring.root, retiring.model, null, undefined, retiring.surface, () => world['releaseNode'](retiring));
  deferred.begin(snapshot, new Set()); deferred.watch(live, assets);
  deferred.drain(assets, vi.fn(), () => ({ node: staged, ready: () => false, activate: vi.fn(), cancel: () => world['releaseNode'](staged) }));
  try {
    world.dispose(); world.dispose();
    expect(releases).toEqual([2,3,1]);
    expect(scene.children).toHaveLength(0);
    expect(world['entityNodes'].size + deaths['retiring'].length + deferred['linking'].size).toBe(0);
  } finally { geometry.dispose(); material.dispose(); }
});
