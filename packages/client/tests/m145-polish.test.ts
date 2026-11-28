import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { FogState, NetRoomConfigSchema, type EntityRenderState, type MapDocument, type NetSeatState,
  type PlayerHudState, type RenderSnapshot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { contextualHover } from '../src/app/battlefield-picking.js';
import { AssetManager } from '../src/assets/asset-manager.js';
import { BuildingLifecycleFx } from '../src/render/building-lifecycle-fx.js';
import { EntityDeathFx, EntitySurface } from '../src/render/entity-death-fx.js';
import { SurfaceMaterialPool } from '../src/render/surface-material-pool.js';
import { FactionPennants } from '../src/render/faction-pennants.js';
import { NavalCombatFx } from '../src/render/naval-combat-fx.js';
import { NavalVisuals } from '../src/render/naval-visuals.js';
import { ProjectileVisuals } from '../src/render/projectile-visuals.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';
import { VfxSystem } from '../src/render/vfx-system.js';
import { MatchArchive, parseArchiveReplay } from '../src/storage/match-archive.js';
import { terrainPreview } from '../src/ui/multiplayer-lobby.js';
import { formatChatText } from '../src/ui/mp-chat-bar.js';
import { LockstepClient } from '../src/net/lockstep-client.js';

// The picking module also exports a canvas entry point; exercise its decision logic without a HUD.
vi.mock('../src/app/game-state.js', () => ({ game: {}, canvas: {}, getSelectedEntities: () => [] }));
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function entity(defId: string, ownerId: number, fields: Partial<EntityRenderState> = {}): EntityRenderState {
  return { id: 101, defId, kind: registry.getEntity(defId).kind, ownerId, archStyle: 'generic', age: 'feudal',
    x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle', ...fields };
}
function player(playerId: number, team: number, diplomacy?: PlayerHudState['diplomacy']): PlayerHudState {
  return { playerId, team, diplomacy, name: String(playerId), civId: 'aegis_kingdom', archStyle: 'generic',
    colorIndex: playerId, age: 'feudal', resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: 0,
    populationCap: 10, idleVillagerIds: [], researchedTechIds: [], score: 0, defeated: false };
}

it('uses diplomacy ahead of team colour and offers only eligible wall, repair and trade actions from seat 3', () => {
  const players = [player(3, 0, { 1: 'enemy', 2: 'ally' }), player(0, 0), player(1, 0), player(2, 1, { 3: 'ally' })];
  const hover = (target: EntityRenderState, selected: string) =>
    contextualHover(target, [entity(selected, 3, { id: 102 })], players, 3, registry.entities);
  for (const id of [0, 2]) {
    const ally = hover(entity('militia', id), 'archer');
    expect(ally?.subtitle).toContain('盟友');
    expect(ally?.cursor).not.toBe('crosshair');
  }
  expect(hover(entity('militia', 1), 'archer')?.subtitle).toContain('敌方');
  const wall = entity('stone_wall', 3, { garrisonCount: 1 });
  expect(hover(wall, 'archer')).toMatchObject({ subtitle: expect.stringContaining('登墙驻守 (1/2)'), cursor: 'pointer' });
  for (const unavailable of [
    hover(wall, 'cavalry_archer'), hover({ ...wall, garrisonCount: 2 }, 'archer'),
    hover({ ...wall, constructionProgress: .5 }, 'archer'), hover({ ...wall, ownerId: 2 }, 'archer'),
  ]) expect(unavailable?.subtitle ?? '').not.toContain('登墙');
  for (const id of [2, 3]) expect(hover(entity('house', id, { hp: 60 }), 'villager')).toMatchObject({
    subtitle: expect.stringContaining('右键修理 (60/100)'), cursor: 'pointer',
  });
  for (const target of [entity('market', 2), entity('neutral_market', -1), entity('trade_waystation', -1)]) {
    expect(hover(target, 'trade_cart')).toMatchObject({ subtitle: expect.stringContaining('建立商路'), cursor: 'pointer' });
  }
});

it('draws different fog-masked arrows and spears, reuses their resources and releases them on teardown', () => {
  const scene = new THREE.Scene(), fog = new THREE.DataTexture(), naval = new NavalCombatFx(scene, fog);
  const masked = new Set<THREE.Material>();
  let visible = true;
  const shots = new ProjectileVisuals(scene, naval, m => masked.add(m), () => visible, vi.fn());
  const snapshot: RenderSnapshot = { tick: 1, stateHash: 0, viewerPlayerId: 0, mapWidth: 1, mapHeight: 1,
    players: [], entities: [], events: [], fogGrid: new Uint8Array([FogState.VISIBLE]),
    projectiles: (['arrow', 'arrow', 'spear'] as const).map((kind, id) => ({
      id, kind, ownerId: 1, x: 0, y: 0, z: 100, vx: 0, vy: 0, vz: 100,
    })) };
  shots.sync(snapshot);
  const [arrow, other, spear] = scene.children.slice(-3) as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>[];
  expect(other!.geometry).toBe(arrow!.geometry);
  expect(other!.material).toBe(arrow!.material);
  expect(spear!.geometry).not.toBe(arrow!.geometry);
  const height = (o: THREE.Mesh) => new THREE.Box3().setFromObject(o).getSize(new THREE.Vector3()).y;
  expect(height(spear!)).toBeGreaterThan(height(arrow!));
  expect([arrow!, spear!].every(m => masked.has(m.material))).toBe(true);
  const gone = vi.fn();
  arrow!.geometry.addEventListener('dispose', gone);
  visible = false;
  shots.sync({ ...snapshot, tick: 2 });
  expect(arrow!.parent).toBeNull();
  expect(gone).not.toHaveBeenCalled();
  shots.dispose();
  expect(gone).toHaveBeenCalledTimes(1);
  naval.dispose();
  fog.dispose();
});

it('retains the linked corpse material between deaths without sharing live opacity', () => {
  const pool = new SurfaceMaterialPool(), source = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide });
  const first = new THREE.Mesh(undefined, source), second = new THREE.Mesh(first.geometry, source);
  const a = new EntitySurface(first, pool), b = new EntitySurface(second, pool);
  a.prepareFade(() => {
    expect(first.material.transparent).toBe(true);
    expect(first.material.depthWrite).toBe(false);
    expect(source.transparent).toBe(false);
  });
  const linked = first.material, released = vi.fn();
  linked.addEventListener('dispose', released);
  expect(linked.transparent).toBe(false);
  expect(linked.depthWrite).toBe(true);
  a.fade(.3);
  b.fade(.8);
  expect(second.material).not.toBe(linked);
  expect(linked.opacity).toBe(.3);
  expect(second.material.opacity).toBe(.8);
  a.dispose();
  b.dispose();
  expect(first.material).toBe(source);
  expect(released).not.toHaveBeenCalled();
  const next = new EntitySurface(second, pool);
  next.prepareFade();
  expect(second.material).toBe(linked);
  expect(second.material.opacity).toBe(1);
  next.dispose();
  source.dispose();
  pool.dispose();
  expect(released).toHaveBeenCalledTimes(1);
  first.geometry.dispose();
});

it.each([1.42, 1.79, 2.04])('plays a %s-second death at native speed, holds the final pose and then sinks it', duration => {
  const scene = new THREE.Scene(), root = new THREE.Group(), model = new THREE.Group();
  scene.add(root); root.add(model); root.position.y = 4;
  const fx = new EntityDeathFx(), mixer = new THREE.AnimationMixer(model), surface = new EntitySurface(root);
  const track = new THREE.NumberKeyframeTrack('.rotation[z]', [0, duration], [0, 1.4]);
  const action = mixer.clipAction(new THREE.AnimationClip('death', duration, [track]));
  const cleanup = vi.fn(() => surface.dispose());
  fx.startUnit(root, model, mixer, action, surface, cleanup);
  const grid = new Uint8Array([FogState.VISIBLE]);
  fx.update(duration / 2, grid, 1);
  expect(model.rotation.z).toBeCloseTo(.7, 3);
  fx.update(duration / 2 + 1.58, grid, 1);
  expect(model.rotation.z).toBeCloseTo(1.4, 3);
  expect(root.position.y).toBe(4);
  fx.update(.4, grid, 1);
  expect(root.position.y).toBeLessThan(4);
  expect(root.parent).toBe(scene);
  fx.update(.44, grid, 1);
  expect(root.parent).toBeNull();
  expect(cleanup).toHaveBeenCalledOnce();
  fx.dispose();
});

it('banks a steering hull relative to a straight hull, damps a broadside and clears both on ice', () => {
  const map: MapDocument = { formatVersion: 1, id: 'sea', name: 'sea', seed: 1, templateId: 'naval_clash',
    width: 32, height: 32, elevation: Array(1024).fill(0), terrain: Array(1024).fill('deep_water'),
    playerStarts: [], placements: [], triggers: [] };
  const terrain = buildTerrainRig(map), fleet = new NavalVisuals(new THREE.Scene(), terrain, map);
  const hull = () => ({ entity: entity('militia', 0), root: new EntityGroup(), model: new THREE.Group(),
    fog: { state: FogState.VISIBLE }, inView: true, currentYaw: 0 });
  const straight = hull(), steering = hull();
  const bounds = new THREE.Box3(new THREE.Vector3(-.5, 0, -1), new THREE.Vector3(.5, 1, 1));
  for (const ship of [straight, steering]) fleet.track(ship, 'ship', bounds);
  const delta = () => steering.model.rotation.z - straight.model.rotation.z;
  let time = 0;
  const step = () => { time += 1/60; fleet.frame(time, 1/60); };
  step();
  for (let n = 0; n < 50; n++) {
    straight.root.position.x += .04; steering.root.position.x += .04;
    steering.currentYaw += .05;
    step();
  }
  expect(Math.abs(delta())).toBeGreaterThan(.01);
  expect(Math.abs(delta())).toBeLessThanOrEqual(.141);
  for (let n = 0; n < 120; n++) step();
  expect(Math.abs(delta())).toBeLessThan(.001);
  fleet.recoil(steering.root); step();
  expect(Math.abs(delta())).toBeGreaterThan(.001);
  for (let n = 0; n < 28; n++) step();
  expect(Math.abs(delta())).toBeLessThan(.001);
  fleet.recoil(steering.root);
  steering.entity.frozenLocked = true;
  step();
  expect(steering.model.rotation.z).toBe(0);
  fleet.dispose(); terrain.dispose();
});

it('suppresses the viewer’s own completion burst and animates production in the existing pennant batch', () => {
  const scene = new THREE.Scene(), fog = new THREE.DataTexture(), vfx = new VfxSystem(scene, fog);
  const flash = vi.spyOn(vfx, 'spawnBuildingComplete').mockImplementation(() => {});
  const root = new THREE.Group(), model = new THREE.Group(), surface = new EntitySurface(root);
  root.add(model);
  const e = entity('field_stakes', 3);
  const fx = new BuildingLifecycleFx(e, root, model, 1, new AssetManager(registry), vfx, surface);
  for (const ownerId of [3, 0]) {
    fx.sync({ ...e, ownerId, constructionProgress: .5 }, true, 3);
    fx.sync({ ...e, ownerId, constructionProgress: 1 }, true, 3);
    expect(flash).toHaveBeenCalledTimes(ownerId === 3 ? 0 : 1);
  }
  const flags = new FactionPennants(scene), house = entity('barracks', 3);
  flags.track({ root, model, entity: house, modelHeight: 2, inView: true,
    factionColorIndex: 3, fog: { state: FogState.VISIBLE } }, registry.getEntity('barracks'));
  const batch = scene.getObjectByName('Faction pennants') as THREE.InstancedMesh;
  const width = () => {
    const matrix = new THREE.Matrix4(); batch.getMatrixAt(0, matrix);
    return new THREE.Vector3().setFromMatrixColumn(matrix, 0).length();
  };
  flags.frame(0); const idle = width();
  house.productionQueue = [{ kind: 'tech', id: 'upgrade', totalTicks: 20, progressTicks: 1 }];
  flags.frame(1); expect(width()).toBeGreaterThan(idle);
  house.productionQueue = []; flags.frame(2); expect(width()).toBeCloseTo(idle);
  expect(batch.count).toBe(1);
  expect(scene.getObjectByName('Faction pennants')).toBe(batch);
  flags.dispose(); fx.dispose(); surface.dispose(); vfx.dispose(); fog.dispose();
});

it('round-trips a replay without seat zero and attributes it to the recorded viewer or surviving fallback', async () => {
  const archive = new MatchArchive();
  const seats = [1, 3, 5].map(playerId => ({ playerId, civId: 'civ-' + playerId, team: playerId,
    colorIndex: playerId, isAI: false, name: 'P' + playerId, defeated: playerId === 1 }));
  const data = { formatVersion: 1, seed: 1, mapTemplateId: 'open_plains', mapSizeTiles: 64,
    packIds: [], commandLog: [], checksums: [], players: seats };
  for (const [viewerPlayerId, expected] of [[5, 'civ-5'], [undefined, 'civ-3']] as const) {
    const replay = parseArchiveReplay(JSON.stringify({ ...data, viewerPlayerId }));
    const saved = await archive.save(replay, 'replay');
    expect((await archive.read(saved.id))?.playerCivId).toBe(expected);
    await archive.remove(saved.id);
  }
});

it('changes terrain for a different biome and locates every configured seat on the lobby map', () => {
  const config = NetRoomConfigSchema.parse({ seed: 139 });
  const seats: NetSeatState[] = [0, 1, 2, 3].map(seatIndex => ({ seatIndex, name: String(seatIndex),
    team: seatIndex % 2, occupant: 'human', civId: 'aegis_kingdom', aiDifficulty: 'standard', connected: true, ready: true }));
  const preview = (id: string) => terrainPreview(registry.mapTemplates.get(id)!, { ...config, templateId: id }, seats);
  const plains = preview('open_plains'), oasis = preview('golden_oasis');
  expect(plains).not.toBe(oasis);
  for (const map of [plains, oasis]) {
    expect(map).toContain('<svg');
    for (const seat of seats) expect(map).toContain('data-seat="' + seat.seatIndex + '"');
  }
});

it('sends chat outside the lockstep queue and expands recognised taunts without rewriting ordinary messages', async () => {
  const send = vi.fn(), onMessage = vi.fn();
  class Socket {
    static OPEN = 1;
    static CLOSING = 2;
    static current: Socket;
    readyState = Socket.OPEN;
    onopen?: () => void;
    onmessage?: (event: { data: string }) => void;
    constructor() { Socket.current = this; }
    send = send;
    close() { this.readyState = 3; }
  }
  vi.stubGlobal('WebSocket', Socket);
  const net = new LockstepClient({ onMessage, onLatency: vi.fn(), onDisconnect: vi.fn() });
  try {
    const opening = net.connect('ws://localhost:8787');
    Socket.current.onopen!(); await opening;
    const room = { roomCode: 'ABCDEF', hostClientId: 'host', phase: 'lobby', config: NetRoomConfigSchema.parse({ seed: 2 }),
      seats: [0, 1].map(seatIndex => ({ seatIndex, occupant: 'human', name: 'P' + seatIndex,
        civId: 'aegis_kingdom', team: seatIndex, aiDifficulty: 'standard', ready: true, connected: true })) };
    Socket.current.onmessage!({ data: JSON.stringify({ type: 'room_state', room, yourSeatIndex: 1 }) });
    expect(net.sendChat('在大厅')).toBe(true);
    room.phase = 'playing';
    Socket.current.onmessage!({ data: JSON.stringify({ type: 'match_started', room, yourSeatIndex: 1 }) });
    for (const [code, copy] of [['11', '哈哈哈哈！'], ['14', '快开始游戏吧！'], ['21', '全军总攻！'], ['30', '请求紧急支援！']] as const) {
      expect(net.sendChat(code)).toBe(true);
      expect(JSON.parse(send.mock.calls.at(-1)![0])).toEqual({ type: 'chat', text: code });
      const incoming = { type: 'chat', senderName: 'guest', seatIndex: 3, text: code };
      Socket.current.onmessage!({ data: JSON.stringify(incoming) });
      expect(onMessage).toHaveBeenLastCalledWith(incoming);
      expect(formatChatText(code)).toBe(code + ' · ' + copy);
    }
    expect(formatChatText('向东')).toBe('向东');
    expect(net.sendChat(' ')).toBe(false);
  } finally {
    net.close(); vi.unstubAllGlobals();
  }
});
