import { FogState, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { EntityGroup } from '../src/render/render-budget.js';
import {
  busyWorkshop, farmFullness, layoutLinks, LivingEconomyWorld, loadedTradeCart, marketRoutes, planningMarks, wallGaps,
} from '../src/render/living-economy-visuals.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function entity(id: number, defId: string, tileX: number, tileY: number,
  extra: Partial<EntityRenderState> = {}): EntityRenderState {
  const { kind, footprint, health } = registry.getEntity(defId);
  return {
    id, defId, kind, ownerId: 0, age: 'castle', archStyle: 'generic', action: 'idle',
    hp: health?.maxHp ?? 1, maxHp: health?.maxHp ?? 1, facingMilliDeg: 0,
    x: tileX * 1000, y: tileY * 1000, z: 0,
    footprintTilesX: footprint.tilesX, footprintTilesY: footprint.tilesY, ...extra,
  };
}

function placement(defId: string) {
  const { tilesX, tilesY } = registry.getEntity(defId).footprint;
  return { defId, tileX: 10, tileY: 10, tilesX: tilesX!, tilesY: tilesY! };
}

function visualNode(e: EntityRenderState, translating = false): EntityVisualNode {
  const root = new EntityGroup();
  root.position.set(e.x / 1000, 0, e.y / 1000);
  return { entity: e, root, inView: true, modelHeight: 1, model: new THREE.Group(),
    fog: { state: FogState.VISIBLE }, currentYaw: 0, isTranslating: translating } as EntityVisualNode;
}

it('connects a planned farm to the nearest finished friendly food drop-off and labels long trips', () => {
  const mill = entity(1, 'mill', 15, 12), tc = entity(2, 'town_center', 30, 12);
  const near = layoutLinks(placement('farm'), [
    tc, entity(3, 'lumber_camp', 13, 12), entity(4, 'mill', 14, 12, { ownerId: 1 }),
    entity(5, 'mill', 13, 12, { constructionProgress: .5 }), mill,
  ], 0, registry).filter(link => link.kind === 'delivery');
  expect(near).toHaveLength(1);
  expect(near[0]).toMatchObject({ targetId: mill.id, label: '近交货点' });
  const far = layoutLinks(placement('farm'), [tc], 0, registry);
  expect(far).toContainEqual(expect.objectContaining({ kind: 'delivery', targetId: tc.id, label: '交货较远' }));
});

it('previews a real granary aura in both directions and respects its radius and ownership', () => {
  const radius = registry.getEntity('granary').buildingAura!.radiusTiles;
  const granary = entity(1, 'granary', 11.5 + radius, 11.5);
  const outside = entity(2, 'granary', 11.501 + radius, 11.5);
  const enemy = entity(3, 'granary', 15, 11.5, { ownerId: 1 });
  const farmLinks = layoutLinks(placement('farm'), [outside, enemy, granary], 0, registry);
  expect(farmLinks.filter(link => link.kind === 'aura').map(link => link.targetId)).toEqual([granary.id]);
  const farm = entity(4, 'farm', 15, 11);
  const plannedAura = layoutLinks(placement('granary'), [farm, entity(5, 'farm', 25, 11)], 0, registry);
  expect(plannedAura.filter(link => link.kind === 'aura').map(link => link.targetId)).toEqual([farm.id]);
});

it('marks one passable gap at each drag endpoint and ignores closed or wider gaps', () => {
  const wall = [4, 5, 6].map(tileX => ({ tileX, tileY: 7, valid: true }));
  const endBlock = (x: number, y: number) => y === 7 && (x === 2 || x === 8);
  const open = (x: number, y: number) => !endBlock(x, y);
  const gaps = wallGaps(wall, endBlock, open);
  expect(gaps).toHaveLength(2);
  expect(gaps).toEqual(expect.arrayContaining([{ tileX: 3, tileY: 7 }, { tileX: 7, tileY: 7 }]));
  expect(wallGaps(wall, (x, y) => y === 7 && (x === 3 || x === 9), () => true)).toEqual([]);
  expect(wallGaps(wall, endBlock, (x, y) => open(x, y) && x !== 7)).toEqual([{ tileX: 3, tileY: 7 }]);
});

it('returns actual cargo for the selected friendly market and skips unresolved or foreign routes', () => {
  const home = entity(1, 'market', 4, 4), remote = entity(2, 'neutral_market', 24, 5, { ownerId: -1 });
  const cart = entity(3, 'trade_cart', 12, 4, {
    action: 'trading', tradeHomeMarketId: home.id, tradeRemoteMarketId: remote.id, tradeGoldCarried: 37,
  });
  const empty = { ...cart, id: 4, tradeGoldCarried: 0 };
  const stopped: EntityRenderState = { ...cart, id: 7, action: 'idle' };
  const entities = [home, remote, empty, cart, stopped, { ...cart, id: 5, ownerId: 1 }, { ...cart, id: 6, tradeRemoteMarketId: 999 }];
  const routes = marketRoutes(entities, 0, new Set([home.id]), registry);
  expect(routes.map(route => [route.home.id, route.remote.id, route.cart.id, route.gold]).sort()).toEqual([
    [1, 2, 3, 37], [1, 2, 4, 0],
  ]);
  expect(marketRoutes(entities, 0, new Set([remote.id]), registry)).toEqual([]);
  expect(marketRoutes(entities, 0, new Set(), registry)).toEqual([]);
});

it('detects real gate and deep-water endpoints without revealing an unexplored shoreline', () => {
  const size = 32, shore = 7 * size + 8;
  const map: MapDocument = {
    formatVersion: 1, id: 'gaps', name: 'gaps', templateId: 'open_plains', seed: 1,
    width: size, height: size, elevation: Array(size * size).fill(0), terrain: Array(size * size).fill('grass'),
    playerStarts: [], placements: [], triggers: [],
  };
  map.terrain[shore] = 'deep_water';
  const gate = entity(1, 'stone_gate', 2.5, 7.5);
  const state: RenderSnapshot = { viewerPlayerId: 0, tick: 1, stateHash: 1, mapWidth: size, mapHeight: size,
    fogGrid: new Uint8Array(size * size).fill(FogState.VISIBLE), entities: [gate], players: [], projectiles: [], events: [] };
  const cells = [4, 5, 6].map(tileX => ({ tileX, tileY: 7, valid: true }));
  const gaps = (snapshot: RenderSnapshot) => planningMarks(snapshot, registry, map, new Set(), undefined, cells).gaps;
  expect(gaps(state)).toEqual([{ tileX: 3, tileY: 7 }, { tileX: 7, tileY: 7 }]);
  const fogGrid = state.fogGrid.slice();
  fogGrid[shore] = FogState.UNEXPLORED;
  expect(gaps({ ...state, fogGrid })).toEqual([{ tileX: 3, tileY: 7 }]);
  expect(gaps({ ...state, fogGrid, entities: [{ ...gate, ownerId: 1 }] })).toEqual([]);
});

it('tracks farm fullness continuously and restores it after reseeding', () => {
  const farm = entity(1, 'farm', 8, 8, { resourceInitial: 400, resourceRemaining: 400 });
  expect([400, 380, 200, 0, 400].map(left => farmFullness({ ...farm, resourceRemaining: left })))
    .toEqual([1, .95, .5, 0, 1]);
  expect(farmFullness(entity(2, 'granary', 10, 10))).toBeUndefined();
});

it('enables workshop effects only with a live queue and cargo only for a loaded unit', () => {
  const forge = entity(1, 'arsenal', 8, 8);
  const order = { kind: 'unit' as const, id: 'hand_cannoneer', progressTicks: 1, totalTicks: 10 };
  expect(busyWorkshop(forge)).toBe(false);
  expect(busyWorkshop({ ...forge, productionQueue: [order] })).toBe(true);
  expect(busyWorkshop({ ...forge, constructionProgress: .5, productionQueue: [order] })).toBe(false);
  expect(busyWorkshop({ ...forge, productionQueue: [] })).toBe(false);
  const cart = entity(2, 'trade_cart', 8, 9);
  expect(loadedTradeCart(cart)).toBe(false);
  expect(loadedTradeCart({ ...cart, tradeGoldCarried: 24 })).toBe(true);
  expect(loadedTradeCart({ ...cart, tradeGoldCarried: 0 })).toBe(false);
  expect(loadedTradeCart({ ...forge, tradeGoldCarried: 24 })).toBe(false);
});

it('prewarms one standard cargo mesh, caps it at 48 visible loads, and clears unloaded or hidden carts', () => {
  const scene = new THREE.Scene(), warm = vi.fn();
  const visuals = new LivingEconomyWorld(scene, { spawnSmokePuff: vi.fn() }, warm);
  try {
    const batch = scene.children[0] as THREE.InstancedMesh;
    expect(scene.children).toHaveLength(1);
    expect(batch).toBeInstanceOf(THREE.InstancedMesh);
    expect(batch.material).toBeInstanceOf(THREE.MeshStandardMaterial);
    expect(warm).toHaveBeenCalledExactlyOnceWith(batch);
    const carts = Array.from({ length: 50 }, (_, i) => visualNode(entity(i, 'trade_cart', i, 2, { tradeGoldCarried: 10 })));
    carts.forEach(cart => visuals.sync(cart));
    visuals.frame(1 / 60);
    expect(batch.count).toBe(48);
    const slot = new THREE.Matrix4();
    batch.getMatrixAt(0, slot);
    expect(new THREE.Vector3().setFromMatrixPosition(slot).z).toBeLessThan(carts[0]!.root.position.z);
    for (const cart of carts.slice(1)) {
      cart.entity.tradeGoldCarried = 0;
      visuals.sync(cart);
    }
    visuals.frame(1 / 60);
    expect(batch.count).toBe(1);
    carts[0]!.fog.state = FogState.EXPLORED;
    visuals.frame(1 / 60);
    expect(batch.count).toBe(0);
    expect(batch.visible).toBe(false);
    carts[0]!.fog.state = FogState.VISIBLE;
    carts[0]!.root.retiring = true;
    visuals.frame(1 / 60);
    expect(batch.count).toBe(0);
  } finally { visuals.dispose(); }
  expect(scene.children).toHaveLength(0);
});

it('paces smoke from a busy workshop and hoof dust from a moving, charge-ready horse', () => {
  const puff = vi.fn();
  const effects = new LivingEconomyWorld(new THREE.Scene(), { spawnSmokePuff: puff }, vi.fn());
  try {
    const workshop = visualNode(entity(1, 'arsenal', 2, 3, { productionQueue: [
      { kind: 'unit', id: 'hand_cannoneer', progressTicks: 1, totalTicks: 10 },
    ] }));
    const horse = visualNode(entity(2, 'knight', 4, 5, { chargeReady: true }), true);
    const still = visualNode(entity(3, 'knight', 6, 7, { chargeReady: true }));
    for (const node of [workshop, horse, still]) effects.sync(node);
    const kinds = () => puff.mock.calls.map(call => call[3]);
    effects.frame(0);
    expect(kinds()).toEqual([]);
    effects.frame(1 / 60);
    expect(kinds().sort()).toEqual(['ash', 'ember', 'hoof']);
    puff.mockClear();
    effects.frame(1 / 60);
    expect(kinds()).toEqual([]);
    workshop.entity.productionQueue = [];
    horse.entity.chargeReady = false;
    effects.sync(workshop); effects.sync(horse);
    effects.frame(4);
    expect(kinds()).toEqual([]);
  } finally { effects.dispose(); }
});
