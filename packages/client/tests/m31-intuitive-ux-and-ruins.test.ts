import { FogState, SIM_TPS, type EntityRenderState, type FogStateValue, type MapDocument, type PlayerHudState, type RenderSnapshot, type SimEvent } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { Vector3 } from 'three';
import { beforeEach, expect, it, vi } from 'vitest';
import type { HoverBadgeInfo, WorldRenderer } from '../src/render/world-renderer.js';
import type { DevDrawer } from '../src/ui/dev-drawer.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const playerId = 3;
const player: PlayerHudState = { playerId, team: 0, name: '蓝', colorIndex: 0, civId: 'aegis_kingdom', archStyle: 'west_europe',
  age: 'imperial', population: 4, populationCap: 20, score: 0, resources: { food: 1000, wood: 1000, gold: 1000, stone: 1000 },
  idleVillagerIds: [], researchedTechIds: [], defeated: false };
const map: MapDocument = { formatVersion: 1, id: 'ruins', name: '旧城', templateId: 'open_plains', seed: 31, width: 64, height: 64,
  elevation: Array(4096).fill(0), terrain: Array(4096).fill('grass'), placements: [], playerStarts: [], triggers: [] };
const canvas = { style: { setProperty: vi.fn() }, classList: { toggle: vi.fn() }, dataset: {} };
const nodes = new Map<number, { fog: { state: FogStateValue }; root: { visible: boolean; position: Vector3 } }>();
const world = {
  entityNodes: nodes, spawnOrderPulse: vi.fn(), setHoveredEntity: vi.fn(),
  cameraRig: { screenToMilli: vi.fn(() => ({ x: 10000, y: 12000 })),
    projectWorldToScreen: (p: Vector3, _r: DOMRect, out: {x:number; y:number}) => Object.assign(out,{x:p.x,y:p.z}) },
};
const game = { localPlayerId: playerId, currentMap: map, worker: {}, world, readOnly: false, matchEnded: false,
  latestSnapshot: null as RenderSnapshot | null, selectedIds: new Set<number>(), controlGroups: new Map<number,number[]>(),
  currentHoverBadge: null as HoverBadgeInfo | null, pendingBuildDefId: null, flareMode: false, attackOrder: null };
const sendCommand = vi.fn(), showToast = vi.fn();
vi.mock('../src/app/game-state.js', () => ({ get registry() { return registry; }, get game() { return game; }, get canvas() { return canvas; },
  get sendCommand() { return sendCommand; }, get showToast() { return showToast; }, playUnitOrderSound: vi.fn(),
  canPlaceBuildingPreview: () => true, buildingPlacementIssue: () => undefined, canBuildWith: (e: EntityRenderState) => e.defId === 'villager',
  getSelectedEntities: () => game.latestSnapshot?.entities.filter(e => game.selectedIds.has(e.id)) ?? [],
  sound: { playBuildPlace: vi.fn(), playError: vi.fn() } }));
vi.mock('../src/app/hud-controller.js', () => ({ invalidateCommands: vi.fn(), updateHud: vi.fn() }));
const { recordBuildingRuins: remember, clearBuildingRuins, getActiveBuildingRuins: ruins,
  rebuildAllRuins, syncReinforcementControlGroups: syncGroups } = await import('../src/app/building-ruins.js');
const { issueContextOrder } = await import('../src/app/battlefield-orders.js');
const { updateHoverFeedback } = await import('../src/app/battlefield-picking.js');
const { armyComposition, shelterVacancy } = await import('../src/app/selection-tactics.js');

const rect = { left: 0, top: 0, width: 800, height: 600 } as DOMRect;
const drawer = { getBrush: () => ({ active: false }) } as unknown as DevDrawer;
function entity(id: number, defId: string, extra: Partial<EntityRenderState> = {}): EntityRenderState {
  return { id, defId, ownerId: playerId, archStyle: 'west_europe', age: 'imperial', kind: registry.getEntity(defId).kind,
    action: 'idle', facingMilliDeg: 0, x: 11000, y: 13000, z: 0, hp: 100, maxHp: 100, ...extra };
}
function frame(tick: number, entities: EntityRenderState[], events: SimEvent[] = []) {
  const snapshot: RenderSnapshot = { tick, entities, events, projectiles: [], viewerPlayerId: playerId, stateHash: 0,
    players: [player, { ...player, playerId: 1 }, { ...player, playerId: 2, team: 1 }], mapWidth: 64, mapHeight: 64,
    fogGrid: new Uint8Array(4096).fill(FogState.VISIBLE) };
  game.latestSnapshot = snapshot;
  return snapshot;
}
function death(e: EntityRenderState, tick: number): SimEvent {
  return { type:'entity_died', entityId:e.id, defId:e.defId, tick, ownerId:e.ownerId, x:e.x, y:e.y };
}
function aimAt(actors: EntityRenderState[], hit?: EntityRenderState) {
  game.selectedIds = new Set(actors.map(e => e.id));
  nodes.clear();
  if (hit) nodes.set(hit.id, { root: { visible:true, position:new Vector3(100,0,100) }, fog: { state:FogState.VISIBLE } });
}
function rightClick() {
  issueContextOrder({clientX:100,clientY:100,shiftKey:false} as PointerEvent,rect,world as unknown as WorldRenderer,drawer);
}
function hover() {
  updateHoverFeedback(100,100,rect);
  return game.currentHoverBadge;
}
beforeEach(() => {
  vi.clearAllMocks(); clearBuildingRuins(); nodes.clear(); game.selectedIds.clear(); game.controlGroups.clear();
  game.currentHoverBadge = null; game.latestSnapshot = null; game.readOnly = false;
  player.resources = { food:1000, wood:1000, gold:1000, stone:1000 }; player.idleVillagerIds = [];
});

it('remembers completed friendly structures at their original footprint, ignores foundations and expires at 120s', () => {
  const house = entity(5,'house'), gate = entity(6,'stone_gate',{ x: 24500, y: 24500 });
  const unfinished = entity(7,'house',{ constructionProgress:.9, x:31000 });
  const hostile = entity(8,'house',{ ownerId:2, x:35000 });
  const buildings = [house,gate,unfinished,hostile];
  remember(frame(20,buildings)); remember(frame(21,[],buildings.map(e => death(e,21))));
  expect(ruins()).toHaveLength(2);
  expect(ruins()).toEqual(expect.arrayContaining([expect.objectContaining({
    defId:'house', label:registry.getEntity('house').displayName,tileX:10,tileY:12,tilesX:2,tilesY:2,isWall:false,destroyedTick:21 }),
    expect.objectContaining({ defId:'stone_gate',isWall:true })]));
  // Even a partly overlapping enemy foundation takes this former plot out of the list.
  remember(frame(22,[entity(9,'house',{ownerId:2,x:12000,y:14000,constructionProgress:.15})],[death(house,21)]));
  expect(ruins().map(r => r.defId)).toEqual(['stone_gate']);
  remember(frame(21+120*SIM_TPS,[])); expect(ruins()).toHaveLength(0);
});

it('sends the original construction anchor when a villager right-clicks the far tile of a 2×2 house', () => {
  const house=entity(12,'house'), worker=entity(13,'villager', {x:3500,y:2500});
  remember(frame(40,[house,worker])); remember(frame(41,[worker],[death(house,41)]));
  aimAt([worker]);
  world.cameraRig.screenToMilli.mockReturnValue({x:11500,y:13500});
  rightClick();
  expect(sendCommand).toHaveBeenCalledTimes(1);
  expect(sendCommand).toHaveBeenCalledWith(expect.objectContaining({
    type:'build', playerId, builderIds:[worker.id],buildingDefId:'house',tileX:10,tileY:12 }));
  rightClick(); // A second click before the authoritative foundation snapshot cannot place it again.
  expect(sendCommand).toHaveBeenCalledTimes(1);
});

it('retains at most 32 wall segments and forgets the former battlefield on a fresh session', () => {
  const walls=Array.from({length:34}, (_,i)=>entity(800+i,'stone_wall',{x:i*1000+500,y:15500}));
  remember(frame(90,walls)); remember(frame(91,[],walls.map(w=>death(w,91))));
  expect(ruins()).toHaveLength(32); expect(new Set(ruins().map(r=>r.tileX)).size).toBe(32);
  remember(frame(0,[])); expect(ruins()).toHaveLength(0);
});

it('one-click reconstruction uses idle villagers and cannot promise the same wood twice', () => {
  const worker=entity(14,'villager'), homes=[entity(15,'house'),entity(16,'house',{x:19000}),entity(17,'house',{x:25000})];
  player.idleVillagerIds=[worker.id]; player.resources.wood = registry.getEntity('house').cost!.wood * 2;
  remember(frame(60,[worker,...homes])); remember(frame(61,[worker],homes.map(h => death(h,61))));
  rebuildAllRuins();
  const commands=sendCommand.mock.calls.map(([c])=>c);
  expect(commands).toHaveLength(2);
  expect(commands.every(c => c.type === 'build' && c.builderIds.join(',') === String(worker.id))).toBe(true);
  expect(commands[1].queued).toBe(true);
  expect(new Set(commands.map(c=>c.tileX)).size).toBe(2);
  expect(showToast.mock.calls.flat().join('')).toMatch(/资源|木材|不足/);
});

it('assigns the last foundation when a surviving builder drains the 16-order queue', () => {
  const worker=entity(750,'villager'), walls=Array.from({length:18},(_,i)=>entity(760+i,'stone_wall',{x:i*1000+500,y:25500}));
  remember(frame(100,[worker,...walls]));
  remember(frame(101,[worker],walls.map(w=>death(w,101))));
  expect(rebuildAllRuins([worker])).toBe(18);
  const foundation={...walls[17]!,id:799,constructionProgress:.5};
  remember(frame(102,[worker,foundation]));
  player.idleVillagerIds=[worker.id];
  remember(frame(180,[worker,foundation]));
  expect(sendCommand).toHaveBeenLastCalledWith({
    type:'gather',playerId,entityIds:[worker.id],resourceEntityId:foundation.id,queued:true });
});

it('inherits the guarded leader’s group once and leaves enemy or previously assigned soldiers alone', () => {
  const leader=entity(30,'knight'), old=entity(31,'spearman');
  game.controlGroups.set(5,[leader.id]); game.controlGroups.set(1,[old.id]);
  syncGroups(frame(200,[leader,old]));
  const recruit=entity(32,'archer',{guardTargetId:leader.id}), hostile=entity(33,'archer',{ownerId:2,guardTargetId:leader.id});
  const next = frame(201,[leader,old,recruit,hostile]);
  syncGroups(next); syncGroups(next);
  expect(game.controlGroups.get(5)).toEqual([leader.id,recruit.id]); expect(game.controlGroups.get(1)).toEqual([old.id]);
  game.controlGroups.set(5,[leader.id]); syncGroups(frame(202,next.entities));
  expect(game.controlGroups.get(5)).toEqual([leader.id]);
});

it('counts each living friendly combatant once, omitting civilian and empty roles', () => {
  const troops=[entity(1,'spearman'),entity(2,'archer'),entity(3,'knight'),entity(4,'mangonel')];
  const def=(e: EntityRenderState) => registry.getEntity(e.defId);
  expect(armyComposition([...troops,entity(5,'villager'),entity(6,'archer',{ownerId:2}),entity(7,'knight',{hp:0})],playerId,def))
    .toBe('前排 1 · 远程 1 · 机动 1 · 攻城 1');
  expect(armyComposition(troops.slice(0,2),playerId,def)).toBe('前排 1 · 远程 1');
  expect(armyComposition(troops.slice(0,1),playerId,def)).toBe('');
});

it('re-evaluates an enemy spearman’s warning when the selected majority changes under the same pointer', () => {
  const target=entity(38,'spearman',{ownerId:2}), knights=[entity(39,'knight'),entity(40,'knight')], archer=entity(41,'archer');
  frame(500,[target,...knights,archer]); aimAt([...knights,archer],target);
  expect(hover()?.subtitle).toContain('对方克制我方主力');
  aimAt([knights[0]!,archer],target);
  expect(hover()?.subtitle).not.toContain('对方克制我方主力');
});

it('reports available shelter seats and highlights a full refuge, including hover without a selection', () => {
  const center=entity(50,'town_center',{garrisonCount:2}), def=registry.getEntity(center.defId);
  const max=def.garrison!.capacity;
  expect(shelterVacancy(center,def,max)).toMatchObject({label:`避难余量 ${max-2} / ${max}`,full:false});
  frame(510,[center]); aimAt([],center);
  const room=hover(); expect(room?.subtitle).toContain(`避难余量 ${max-2} / ${max}`);
  const priorColor=room?.accentColor;
  const full={...center,garrisonCount:max}; frame(511,[full]); aimAt([],full);
  expect(hover()?.subtitle).toContain(`避难余量 0 / ${max}`); expect(hover()?.accentColor).not.toBe(priorColor);
});

it('right-clicks a full wall with every eligible archer and an allied caravan with only selected combatants', () => {
  const wall=entity(60,'stone_wall',{garrisonCount:2}), archers=[61,62,63].map(id=>entity(id,'archer')), worker=entity(64,'villager');
  const nextWall=entity(66,'stone_wall',{x:wall.x+1000});
  frame(520,[wall,nextWall,...archers,worker]); aimAt([...archers,worker],wall);
  expect(hover()?.subtitle).toMatch(/登墙.*射程.*视野.*护甲/);
  rightClick();
  expect(sendCommand).toHaveBeenLastCalledWith(expect.objectContaining({type:'garrison',buildingId:wall.id,entityIds:archers.map(a=>a.id)}));
  const caravan=entity(65,'trade_cart',{ownerId:1});
  frame(521,[...archers,worker,caravan]); aimAt([...archers,worker],caravan);
  expect(hover()?.subtitle).toContain('右键护航商队');
  rightClick();
  expect(sendCommand).toHaveBeenLastCalledWith({type:'guard',playerId,entityIds:archers.map(a=>a.id),targetEntityId:caravan.id});
  expect(showToast.mock.calls.flat().join('')).toContain('护航商队');
});
