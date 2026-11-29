import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { FogState, MILLI_TILE, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { BuildPlacement, gateBuildCost, gateFootprint, gateIntersectsMarquee, pickGateInFootprint } from '../src/render/build-placement.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { poseGate, prepareGateModel, releaseGateModel } from '../src/render/gate-assembler.js';
import { EntityGroup } from '../src/render/render-budget.js';
import type { SelectionRings } from '../src/render/selection-rings.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';
import { createWallBastion, type WallBastion } from '../src/render/wall-bastions.js';
import { WallTopArchers } from '../src/render/wall-top-archers.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function building(id: number, defId: string, tileX: number, tileY: number, w = 1, d = 1): EntityRenderState {
  return { id, defId, kind: 'building', ownerId: 2, archStyle: 'generic', age: 'castle',
    x: (tileX + w / 2) * MILLI_TILE, y: (tileY + d / 2) * MILLI_TILE, z: 0, footprintTilesX: w, footprintTilesY: d,
    facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle' };
}

function wallField() {
  const scene = new THREE.Scene(), atlas = new THREE.Texture(), normal = new THREE.Texture();
  const paint = new THREE.MeshStandardMaterial({ name: 'PBR stone_wall', map: atlas, normalMap: normal, roughness: .9 });
  const geometry = new THREE.BoxGeometry(.76, .95, 1);
  const entries: WallBastion[] = [];
  function add(defId: string, x: number, y: number, w = 1, d = 1, owner = 2) {
    const e = building(entries.length + 1, defId, x, y, w, d);
    e.ownerId = owner;
    const root = new THREE.Group(), model = new THREE.Group().add(new THREE.Mesh(geometry, paint));
    root.position.set(e.x / MILLI_TILE, 2, e.y / MILLI_TILE);
    scene.add(root.add(model)); root.updateMatrixWorld();
    const entry = createWallBastion(defId, root, model, .95, { getTexture: () => atlas });
    if (!entry) throw new Error('Missing wall connection for ' + defId);
    entries.push(entry);
    entry.sync(e, true);
    return entry;
  }
  function members() {
    entries.forEach(entry => entry.frame(1));
    return scene.children.filter((o): o is THREE.InstancedMesh => o instanceof THREE.InstancedMesh);
  }
  function dispose() {
    entries.forEach(entry => entry.dispose());
    atlas.dispose(); normal.dispose(); geometry.dispose(); paint.dispose();
  }
  return { add, members, atlas, normal, dispose };
}

it.each([
  ['stone_wall', 'stone_gate', 'watch_tower'], ['stone_wall', 'stone_gate', 'keep_tower'],
  ['palisade_wall', 'palisade_gate', 'castle'], ['stone_wall', 'stone_gate', 'stone_bastion'],
])('joins %s to the end of a long %s and the outer tile of a %s', (wall, gate, tower) => {
  const field = wallField();
  try {
    // x=4 is the far jamb, and x=6 is the tower's west edge. Neither is a centre tile.
    field.add(wall, 5, 4); field.add(gate, 1, 4, 4, 1);
    const joined = field.add(tower, 6, 3, 3, 3);
    expect(field.members().reduce((sum, mesh) => sum + mesh.count, 0)).toBe(0);
    joined.dispose();
    expect(field.members().reduce((sum, mesh) => sum + mesh.count, 0)).toBe(1);
  } finally { field.dispose(); }
});

it('keeps the stone junction on the wall walk, in one shadow-casting textured batch', () => {
  const field = wallField();
  try {
    field.add('stone_wall', 5, 5);
    for (const [x, z] of [[4,5],[6,5],[5,4],[5,6]] as const) field.add('stone_wall', x, z);
    const batches = field.members();
    expect(batches).toHaveLength(1);
    const batch = batches[0]!;
    expect(batch.count).toBe(5);
    expect(batch.castShadow && batch.receiveShadow).toBe(true);
    const mat = batch.material as THREE.MeshStandardMaterial;
    expect(mat.map).toBe(field.atlas); expect(mat.normalMap).toBe(field.normal);
    expect(mat.roughness).toBeGreaterThanOrEqual(.88);
    // Evaluate the same per-instance deformations that are sent to the GPU.
    const shape = new THREE.Mesh(batch.geometry, mat), transform = new THREE.Matrix4(), vertex = new THREE.Vector3();
    const tops = new Map<string, number>();
    for (let slot = 0; slot < batch.count; slot++) {
      batch.getMatrixAt(slot, transform); batch.getMorphAt(slot, shape);
      let peak = -Infinity;
      for (let v = 0; v < shape.geometry.getAttribute('position').count; v++) {
        shape.getVertexPosition(v, vertex).applyMatrix4(transform);
        peak = Math.max(peak, vertex.y);
      }
      vertex.setFromMatrixPosition(transform);
      tops.set([Math.floor(vertex.x), Math.floor(vertex.z)].join(','), peak);
    }
    expect(tops.get('5,5')).toBeCloseTo(2 + .68, 3);
    for (const end of ['4,5', '6,5', '5,4', '5,6']) expect(tops.get(end)).toBeCloseTo(2 + .95, 3);
  } finally { field.dispose(); }
});

function actor(e: EntityRenderState): EntityVisualNode {
  const root = new EntityGroup();
  root.position.set(e.x / MILLI_TILE, 2, e.y / MILLI_TILE);
  return { entity: e, root, model: new THREE.Group(), modelHeight: .95, selectionRing: new THREE.Mesh(),
    hoverRing: new THREE.Mesh(), groundMarks: new THREE.Group(), prevPos: root.position.clone(),
    targetPos: root.position.clone(), normal: new THREE.Vector3(0, 1, 0) } as EntityVisualNode;
}

it.each([[4, 1], [1, 4]])('spaces archers along the %i × %i gate walk and lowers their marks', (w, d) => {
  const host = actor(building(1, 'stone_gate', 13, 7, w, d));
  const guards = [9, 4, 7].map(id => actor({ ...host.entity, id, kind: 'unit', defId: 'archer', mountedOnWallId: 1 }));
  const stand = new WallTopArchers({} as TerrainRig, { setElevated() {} } as SelectionRings);
  const nodes = new Map([host, ...guards].map(n => [n.entity.id, n]));
  guards.forEach(n => stand.observe(n)); stand.place(nodes);
  const values = guards.map(n => {
    expect(n.targetPos.y).toBeCloseTo(2 + .95 * .72);
    expect(n.root.position).toEqual(n.targetPos);
    expect(n.selectionRing.scale.x).toBeLessThan(1);
    const across = w === 1 ? 'x' : 'z';
    expect(Math.abs(n.targetPos[across] - host.root.position[across])).toBeLessThan(.38);
    return n.targetPos[w === 1 ? 'z' : 'x'];
  }).sort((a, b) => a - b);
  expect(values[1]! - values[0]!).toBeGreaterThan(.4);
  expect(values[1]! - values[0]!).toBeCloseTo(values[2]! - values[1]!);
});

function gateModules(wood: boolean) {
  const model = new THREE.Group(), geometries: THREE.BufferGeometry[] = [];
  const paint = new THREE.MeshStandardMaterial();
  function block(name: string, width: number, x: number, y: number) {
    const geometry = new THREE.BoxGeometry(width, .28, .3), part = new THREE.Mesh(geometry, paint);
    part.name = name; part.position.set(x, y, 0); model.add(part); geometries.push(geometry);
    return part;
  }
  block('gate_pier_left', .2, -.4, .3); block('gate_pier_right', .2, .4, .3);
  block(wood ? 'gate_span' : 'gate_arch_span', .6, 0, .7);
  if (wood) { block('gate_leaf_left', .3, -.15, .2); block('gate_leaf_right', .3, .15, .2); }
  else block('portcullis', .6, 0, .2);
  return { model, dispose() { geometries.forEach(g => g.dispose()); paint.dispose(); } };
}

it.each(['stone_gate', 'palisade_gate'])('fits %s for every span without scaling its piers or losing a moving leaf', id => {
  for (let span = 1; span <= 5; span++) {
    const wood = id === 'palisade_gate', fixture = gateModules(wood);
    const rig = prepareGateModel(id, fixture.model, span, 1)!;
    try {
      fixture.model.updateMatrixWorld(true);
      const left = new THREE.Box3().setFromObject(fixture.model.getObjectByName('gate_pier_left')!);
      const right = new THREE.Box3().setFromObject(fixture.model.getObjectByName('gate_pier_right')!);
      expect(left.min.x).toBeCloseTo(-span / 2);
      expect(right.max.x).toBeCloseTo(span / 2);
      expect(left.max.x - left.min.x).toBeCloseTo(.2);
      expect(right.max.x - right.min.x).toBeCloseTo(.2);
      expect(rig.pivots.length).toBeGreaterThanOrEqual(wood ? 2 : 1);
      if (span > 1) expect(rig.pivots.length).toBeGreaterThan(wood ? 2 : 1);
      const deck = [
        ...fixture.model.getObjectsByProperty('name', wood ? 'gate_span' : 'gate_arch_span'),
        ...fixture.model.getObjectsByProperty('name', 'Gate arch bearing'),
      ].map(node => new THREE.Box3().setFromObject(node)).sort((a, b) => a.min.x - b.min.x);
      let walkEdge = left.max.x;
      for (const section of deck) {
        expect(section.min.x).toBeLessThanOrEqual(walkEdge + .0001);
        walkEdge = Math.max(walkEdge, section.max.x);
      }
      expect(walkEdge).toBeGreaterThanOrEqual(right.min.x - .0001);
      const closed = rig.pivots.map(p => { p.updateMatrix(); return p.matrix.clone(); });
      poseGate(rig, 1);
      rig.pivots.forEach((p, i) => { p.updateMatrix(); expect(p.matrix.equals(closed[i]!)).toBe(false); });
      poseGate(rig, 0);
      rig.pivots.forEach((p, i) => { p.updateMatrix(); expect(p.matrix.equals(closed[i]!)).toBe(true); });
    } finally { releaseGateModel(fixture.model); fixture.dispose(); }
  }
});

it('opens a legacy gate without named modules and keeps its prepared rig on repeated setup', () => {
  const root = new THREE.Group();
  const rig = prepareGateModel('palisade_gate', root, 1, 3);
  try {
    expect(rig?.pivots.length).toBeGreaterThan(0);
    expect(prepareGateModel('palisade_gate', root, 1, 3)).toBe(rig);
    poseGate(rig!, 1);
    expect(new THREE.Box3().setFromObject(root).isEmpty()).toBe(false);
  } finally { releaseGateModel(root); }
});

it('centres clicks, clamps signed drags, snaps to the wall and prices the selected span', () => {
  const start = { x: 8, y: 6 }, stone = registry.getEntity('stone_gate');
  expect(gateFootprint(start, undefined, 'x', stone.footprint.variableSpan)).toEqual({ tileX: 7, tileY: 6, width: 3, height: 1 });
  expect(gateFootprint(start, undefined, 'y', stone.footprint.variableSpan)).toEqual({ tileX: 8, tileY: 5, width: 1, height: 3 });
  expect(gateFootprint(start, {x: 7, y: 6}, undefined)).toEqual({ tileX: 7, tileY: 6, width: 2, height: 1 });
  expect(gateFootprint(start, {x: 9, y: -4}, undefined)).toEqual({ tileX: 8, tileY: 2, width: 1, height: 5 });
  expect(gateBuildCost(stone, 3).stone).toBe(stone.cost!.stone + 2 * stone.footprint.variableSpan!.extraTileCost.stone);
  const size = 32, map: MapDocument = { formatVersion: 1, id: 'gate-range', name: 'Gate range', templateId: 'open_plains',
    seed: 2, width: size, height: size, terrain: Array(size*size).fill('grass'), elevation: Array(size*size).fill(0),
    placements: [], playerStarts: [], triggers: [] };
  const placement = new BuildPlacement(map, registry);
  const walls = [4, 5, 6, 7, 8].map(y => building(y, 'stone_wall', start.x, y));
  walls[0]!.hp = 50;
  const snap: RenderSnapshot = { tick: 1, stateHash: 0, viewerPlayerId: 2, mapWidth: size, mapHeight: size,
    players: [], entities: walls, events: [], fogGrid: new Uint8Array(size*size).fill(FogState.VISIBLE), projectiles: [] };
  placement.sync(snap);
  expect(placement.gateAxisAt(8, 6, 2)).toBe('y');
  expect(placement.issue(8, 4, 1, 5, 'land', undefined, 'stone_gate', 2)).toBeUndefined();
  expect(placement.issue(8, 4, 1, 5, 'land', undefined, 'stone_gate', 3)).toBe('blocked');
  const initial = gateBuildCost(stone, 5), wallStone = registry.getEntity('stone_wall').cost!.stone;
  const quote = placement.gateReplacementQuote({ tileX: 8, tileY: 4, width: 1, height: 5 }, 2, initial, id => registry.getEntity(id));
  expect(quote.replacing).toBe(true);
  expect(quote.net.stone).toBe(initial.stone - 4 * wallStone - Math.floor(wallStone / 2));
  placement.sync({ ...snap, entities: [building(46, 'stone_gate', 8, 4, 1, 5)] });
  expect(placement.issue(8, 6, 1, 1, 'land', undefined, 'stone_wall', 2)).toBe('blocked');
});

it('sends the released drag as one build order with the exact validated footprint', async () => {
  const site = gateFootprint({ x: 6, y: 7 }, { x: 6, y: 4 }, 'y');
  const builder = { ...building(73, 'villager', 5, 6), kind: 'unit' as const };
  const player = { playerId: 2, civId: 'aegis_kingdom', age: 'castle', researchedTechIds: [],
    resources: { stone: 900, gold: 900, food: 900, wood: 900 } };
  const game = { localPlayerId: 2, latestSnapshot: { viewerPlayerId: 2, players: [player], entities: [builder] },
    pendingPlacement: { defId: 'stone_gate' } };
  const sendCommand = vi.fn(), check = vi.fn();
  vi.doMock('../src/app/game-state.js', () => ({ game, registry, sendCommand, buildingPlacementIssue: check,
    getSelectedEntities: () => [builder], canBuildWith: () => true, sound: { playBuildPlace: vi.fn() } }));
  vi.doMock('../src/app/hud-controller.js', () => ({ invalidateCommands: vi.fn(), updateHud: vi.fn() }));
  vi.doMock('../src/ui/age-branch-modal.js', () => ({ ageAdvanceIssue: vi.fn() }));
  const { issuePrimaryOrder } = await import('../src/app/battlefield-orders.js');
  const world = { cameraRig: { screenToWorld: () => ({ x: 6, z: 4 }) }, updateBuildGhost: vi.fn(), spawnOrderPulse: vi.fn() };
  const brush = { getBrush: () => ({ active: false }) };
  expect(issuePrimaryOrder({ shiftKey: false } as PointerEvent, {} as DOMRect,
    world as unknown as Parameters<typeof issuePrimaryOrder>[2], brush as unknown as Parameters<typeof issuePrimaryOrder>[3], site)).toBe(true);
  expect(check).toHaveBeenCalledWith(6, 4, 1, 4, registry.getEntity('stone_gate').footprint.placementRule, 'stone_gate');
  expect(sendCommand.mock.calls).toEqual([[{ type: 'build', playerId: 2, buildingDefId: 'stone_gate', builderIds: [73],
    tileX: 6, tileY: 4, footprintTilesX: 1, footprintTilesY: 4, queued: false }]]);
});

it('picks the distant pier and a marquee grazing it, while leaving the empty corner of its isometric bounds clear', () => {
  const gate = building(39, 'stone_gate', 8, 6, 5, 1);
  const world = { getEntityWorldPosition: () => new THREE.Vector3(), cameraRig: {
    projectWorldToScreen: (v: THREE.Vector3) => ({ x: 100 + (v.x - v.z) * 20, y: 100 + (v.x + v.z) * 10 - v.y * 20 }),
  } } as unknown as Parameters<typeof pickGateInFootprint>[0];
  const snapshot = { entities: [gate] } as RenderSnapshot;
  const rect = {} as DOMRect;
  expect(pickGateInFootprint(world, snapshot, 148, 114, rect)).toBe(gate);
  expect(gateIntersectsMarquee(world, gate, rect, 158, 113, 180, 117)).toBe(true);
  expect(pickGateInFootprint(world, snapshot, 41, 128, rect)).toBeNull();
  expect(gateIntersectsMarquee(world, gate, rect, 40, 124, 46, 129)).toBe(false);
});
