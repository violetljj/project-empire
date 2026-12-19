import { readFileSync } from 'node:fs';
import { FogState, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { Vector3 } from 'three';
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BattlefieldCursorContext, BattlefieldCursorKey } from '../src/ui/battlefield-cursors.js';
import type { WorldRenderer } from '../src/render/world-renderer.js';
import type { DevDrawer } from '../src/ui/dev-drawer.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const viewerId = 3;
function player(playerId: number, team: number): PlayerHudState {
  return { playerId, team, name: String(playerId), civId: 'aegis_kingdom', archStyle: 'generic',
    colorIndex: playerId, age: 'feudal', resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: 0,
    populationCap: 10, idleVillagerIds: [], researchedTechIds: [], score: 0, defeated: false };
}
const players = [player(viewerId, 0), player(1, 1), player(2, 0)];
let nextId = 1;
function entity(defId: string, ownerId = viewerId, state: Partial<EntityRenderState> = {}): EntityRenderState {
  return { id: nextId++, defId, kind: registry.getEntity(defId).kind, ownerId, archStyle: 'generic', age: 'feudal',
    x: 1000, y: 1000, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle', ...state };
}

const rect = { left: 0, top: 0, width: 800, height: 600 } as DOMRect;
const canvas = {
  style: { setProperty: vi.fn() }, getBoundingClientRect: vi.fn(() => { throw Error('Unexpected layout read'); }),
  setPointerCapture: vi.fn(), hasPointerCapture: vi.fn(() => true), releasePointerCapture: vi.fn(),
};
const camera = {
  panByScreenDelta: vi.fn(), screenToWorld: (x: number, y: number) => ({ x: x/10, y: 0, z: y/10 }),
  screenToMilli: vi.fn((x: number, y: number) => ({ x: x*100, y: y*100 })),
  projectWorldToScreen: vi.fn((p: Vector3, bounds: DOMRect, out: {x: number; y: number}) => {
    out.x = bounds.left + p.x*10;
    out.y = bounds.top + p.z*10;
    return out;
  }),
};
const entityNodes = new Map<number, { root: {visible: boolean; position: Vector3}; targetPos: Vector3; fog: {state: number} }>();
function track(e: EntityRenderState, visible = true, state: number = FogState.VISIBLE) {
  const position = new Vector3(e.x/1000, 0, e.y/1000);
  entityNodes.set(e.id, { root: {visible, position}, targetPos: position, fog: {state} });
}
const render = {
  entityNodes,
  cameraRig: camera, terrain: { getHeightAtWorld: () => 0, getWaterHeightAtWorld: () => 0 },
  setHoveredEntity: vi.fn(), updateFormationPreview: vi.fn(), spawnOrderPulse: vi.fn(),
};
const world = render as unknown as WorldRenderer;
const game = {
  world, localPlayerId: viewerId, selectedIds: new Set<number>(), readOnly: false, matchEnded: false,
  currentMap: {width: 64, height: 64}, attackOrder: null as BattlefieldCursorContext['order'], attackMoveMode: false,
  pendingBuildDefId: null, flareMode: false, currentHoverBadge: null,
  latestSnapshot: { entities: [] as EntityRenderState[], players, viewerPlayerId: viewerId, tick: 0,
    mapWidth: 64, mapHeight: 64, fogGrid: new Uint8Array(64*64).fill(FogState.VISIBLE) },
};
const sendCommand = vi.fn(), playUnitOrderSound = vi.fn();
const setAttackOrder = vi.fn((value: BattlefieldCursorContext['order']) => { game.attackOrder = value; });
vi.mock('../src/app/game-state.js', () => ({
  canvas, game, registry, sendCommand, playUnitOrderSound, setAttackOrder, sound: { playFormationDeploy: vi.fn() },
  getSelectedEntities: () => game.latestSnapshot.entities.filter(e => game.selectedIds.has(e.id)),
}));
vi.mock('../src/app/hud-controller.js', () => ({ invalidateCommands: vi.fn(), updateHud: vi.fn() }));
vi.mock('../src/ui/age-branch-modal.js', () => ({ ageAdvanceIssue: vi.fn() }));

let cursor: typeof import('../src/ui/battlefield-cursors.js');
let gesture: typeof import('../src/app/formation-drag.js');
let orders: typeof import('../src/app/battlefield-orders.js');
let picking: typeof import('../src/app/battlefield-picking.js');
beforeAll(async () => {
  cursor = await import('../src/ui/battlefield-cursors.js');
  gesture = await import('../src/app/formation-drag.js');
  orders = await import('../src/app/battlefield-orders.js');
  picking = await import('../src/app/battlefield-picking.js');
});
beforeEach(() => {
  vi.clearAllMocks();
  game.latestSnapshot.entities = [];
  game.latestSnapshot.tick++;
  entityNodes.clear();
  game.selectedIds.clear();
  game.attackOrder = null;
});
function select(...units: EntityRenderState[]) {
  game.latestSnapshot.entities = [...units];
  game.selectedIds = new Set(units.map(e => e.id));
  units.forEach(unit => track(unit));
}
function pointer(x: number, y: number, flags: Partial<PointerEvent> = {}): PointerEvent {
  return { clientX: x, clientY: y, pointerId: 7, button: 2, buttons: 2, shiftKey: false, altKey: false, ...flags } as PointerEvent;
}

describe('right button ownership', () => {
  it('issues the original short click on release and never pans within 6 CSS pixels', () => {
    const click = vi.fn(), drag = gesture.rightButtonDrag(click);
    select(entity('militia'));
    const down = pointer(20, 20);
    drag.begin(down, world, rect, false, 'pan');
    drag.update(pointer(24, 23), rect, false);
    expect(click).not.toHaveBeenCalled();
    drag.update(pointer(24, 23, { buttons: 0 }), rect, true);
    expect(click.mock.calls).toEqual([[down]]);
    expect(camera.panByScreenDelta).not.toHaveBeenCalled();
    expect(sendCommand).not.toHaveBeenCalled();
    expect(drag.active).toBe(false);
  });

  it('owns the gesture at exactly 6px, pans by deltas and suppresses the return-to-origin click', () => {
    const click = vi.fn(), drag = gesture.rightButtonDrag(click);
    select(entity('militia'));
    drag.begin(pointer(20, 20), world, rect, false, 'pan');
    drag.update(pointer(26, 20), rect, false);
    expect(drag.panning).toBe(true);
    drag.update(pointer(29, 24), rect, false);
    drag.update(pointer(20, 20, { buttons: 0 }), rect, true);
    expect(camera.panByScreenDelta.mock.calls).toEqual([[6,0,600],[3,4,600],[-9,-4,600]]);
    expect(drag.active).toBe(false);
    expect(click).not.toHaveBeenCalled();
    expect(sendCommand).not.toHaveBeenCalled();
  });

  it.each([['pan',true,false],['pan',false,true],['formation',false,false]] as const)(
    'draws a military line in %s mode with shift=%s alt=%s', (pref, shiftKey, altKey) => {
      const click = vi.fn(), drag = gesture.rightButtonDrag(click);
      const infantry = entity('militia');
      select(infantry, entity('villager'), entity('archer', 1));
      const flags = {shiftKey, altKey};
      drag.begin(pointer(20,20,flags),world,rect,false,pref);
      drag.update(pointer(50,20,flags),rect,false);
      expect(render.updateFormationPreview).toHaveBeenCalledWith({x:2,z:2},{x:5,z:2},1);
      drag.update(pointer(50,20,{...flags,buttons:0}),rect,true);
      expect(sendCommand.mock.calls).toEqual([[{ type: 'move', playerId: viewerId, entityIds: [infantry.id],
        target: { x:2000, y:2000 }, lineEnd: { x:5000, y:2000 }, facingMilliDeg: 90000, queued: shiftKey }]]);
      expect(camera.panByScreenDelta).not.toHaveBeenCalled();
      expect(click).not.toHaveBeenCalled();
    });

  it.each([null,'villager','barracks'])('pans in formation mode for selection %s', defId => {
    const click = vi.fn(), drag = gesture.rightButtonDrag(click);
    if (defId) select(entity(defId));
    drag.begin(pointer(20,20),world,rect,false,'formation');
    drag.update(pointer(28,20,{buttons:0}),rect,true);
    expect(camera.panByScreenDelta).toHaveBeenCalledWith(8,0,600);
    expect(click).not.toHaveBeenCalled();
  });

  it('cancels a targeting mode on press and releases capture without dispatching a second order', () => {
    const click = vi.fn(), drag = gesture.rightButtonDrag(click);
    select(entity('militia'));
    const down = pointer(20,20,{shiftKey:true});
    drag.begin(down,world,rect,true,'formation');
    expect(click.mock.calls).toEqual([[down]]);
    drag.update(pointer(40,20),rect,false);
    expect(drag.panning).toBe(true);
    drag.cancel();
    expect(drag.update(pointer(40,20,{buttons:0}),rect,true)).toBe(false);
    expect(canvas.releasePointerCapture).toHaveBeenCalledWith(7);
    expect(click).toHaveBeenCalledTimes(1);
    expect(sendCommand).not.toHaveBeenCalled();
  });
});

function preview(selected: EntityRenderState[], hit: EntityRenderState | null,
  mode: Partial<BattlefieldCursorContext> = {}): BattlefieldCursorKey {
  return cursor.resolveBattlefieldCursor({ selected, hit, players, viewerId, defs: registry.entities, ...mode });
}

describe('battlefield cursors', () => {
  it('supplies distinct transparent 32px PNGs with the original hotspots and native fallbacks', () => {
    const entries = Object.entries(cursor.BATTLEFIELD_CURSORS);
    const centered = new Set(['pan', 'attack', 'counterAttack', 'invalid', 'flare']);
    const fallbacks: Partial<Record<BattlefieldCursorKey, string>> = {
      default: 'default', pan: 'grabbing', attack: 'crosshair', counterAttack: 'crosshair',
      rally: 'crosshair', invalid: 'not-allowed', flare: 'crosshair',
    };
    expect(entries.length).toBe(21);
    expect(new Set(entries.map(([, style]) => style)).size).toBe(entries.length);
    for (const [key, style] of entries) {
      const url = `/assets/ui/generated/cursors/${key}.png`;
      const hotspot = centered.has(key) ? '16 16' : '2 2';
      expect(style).toBe(`url("${url}") ${hotspot}, ${fallbacks[key as BattlefieldCursorKey] ?? 'pointer'}`);
      const png = readFileSync(new URL(`../../assets-gen/interface${url}`, import.meta.url));
      expect(png.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a');
      expect([png.readUInt32BE(16), png.readUInt32BE(20), png[25]]).toEqual([32, 32, 6]);
    }
  });

  it.each([
    ['militia','archer',1,'attack'], ['militia','gray_wolf',-1,'attack'],
    ['villager','pine_tree',-1,'chop'], ['villager','bamboo_grove',-1,'chop'], ['villager','sakura_tree',-1,'chop'],
    ['villager','gold_mine',-1,'mine'], ['villager','rich_stone_mine',-1,'mine'],
    ['villager','berry_bush',-1,'gather'], ['villager','farm',viewerId,'gather'], ['villager','sheep',-1,'gather'],
    ['villager','deer',-1,'gather'], ['villager','wild_boar',-1,'gather'],
    ['villager','shore_fish',-1,'fish'], ['fishing_boat','deep_fish',-1,'fish'],
    ['archer','stone_wall',viewerId,'garrison'], ['militia','transport_ship',viewerId,'garrison'],
    ['trade_cart','trade_waystation',-1,'trade'], ['trade_cart','market',2,'trade'],
    ['trade_cart','landmark_imperial_eco',viewerId,'trade'], ['monk','militia',1,'convert'], ['monk','relic',-1,'convert'],
  ] as const)('%s over %s owned by %s previews %s', (actor, target, owner, expected) => {
    expect(preview([entity(actor)], entity(target,owner,{resourceRemaining:300}))).toBe(expected);
  });

  it('respects activity, capacity, ownership, diplomacy and shore versus deep-sea eligibility', () => {
    const vil = entity('villager'), archer = entity('archer'), boat = entity('fishing_boat');
    const monk = entity('monk');
    expect(preview([vil], entity('house',viewerId,{constructionProgress:.3}))).toBe('build');
    expect(preview([vil], entity('house',2,{hp:60}))).toBe('repair');
    expect(preview([monk], entity('militia',viewerId,{hp:45}))).toBe('heal');
    expect(preview([archer],entity('stone_wall',viewerId,{garrisonCount:2}),{capacity:2})).toBe('invalid');
    expect(preview([entity('cavalry_archer')],entity('stone_wall'))).not.toBe('garrison');
    expect(preview([vil],entity('deep_fish',-1))).not.toBe('fish');
    expect(preview([boat],entity('pine_tree',-1))).not.toBe('chop');
    expect(preview([archer],entity('archer',2))).not.toBe('attack');
    expect(preview([entity('archer',1)],null)).toBe('default');
    expect(preview([vil],entity('gold_mine',-1,{resourceRemaining:0}))).not.toBe('mine');
    expect(preview([entity('fishing_boat',viewerId,{carryType:'food',carryAmount:5})],entity('dock'))).toBe('deposit');
  });

  it('gives active command modes precedence over targets and ordinary marching', () => {
    const selection = [entity('militia')], hostile = entity('militia',1);
    expect(preview([],null)).toBe('default');
    expect(preview(selection,null)).toBe('move');
    expect(preview([entity('barracks')],null)).toBe('rally');
    for (const order of ['attack_move','attack_ground'] as const)
      expect(preview(selection,null,{order})).toBe('attack');
    expect(preview(selection,hostile,{order:'set_rally'})).toBe('rally');
    expect(preview(selection,hostile,{placementValid:false})).toBe('invalid');
    expect(preview([entity('villager')],null,{placementValid:true})).toBe('build');
    expect(preview(selection,hostile,{pan:true})).toBe('pan');
    expect(preview(selection,null,{flare:true})).toBe('flare');
    const ship=[entity('transport_ship',viewerId,{garrisonCount:1})];
    expect(preview(ship,null,{order:'land_transport',landingValid:false})).toBe('invalid');
    expect(preview(ship,null,{order:'land_transport',landingValid:true})).toBe('land');
  });
});

describe('left-click rally point', () => {
  it.each([false,true])('uses the picked resource, all own complete producers and Shift=%s', shiftKey => {
    const town=entity('town_center'), barracks=entity('barracks'), mine=entity('gold_mine',-1,{x:5000,y:4000});
    select(town,entity('villager'),entity('barracks',viewerId,{constructionProgress:.5}),barracks,
      entity('barracks',1),entity('house'));
    game.latestSnapshot.entities.push(mine);
    track(mine);
    game.attackOrder='set_rally';
    expect(orders.issuePrimaryOrder(pointer(50,40,{button:0,buttons:1,shiftKey}),rect,world,{} as DevDrawer)).toBe(true);
    expect(sendCommand.mock.calls).toEqual([[{type:'set_rally',playerId:viewerId,buildingIds:[town.id,barracks.id],
      target:{x:5000,y:4000}, targetEntityId:mine.id}]]);
    expect(render.spawnOrderPulse).toHaveBeenCalledWith(5,4,0xf6e05e);
    expect(playUnitOrderSound).toHaveBeenCalledWith(town,'move');
    expect(game.attackOrder).toBe(shiftKey ? 'set_rally' : null);
  });

  it('does not accept a point beyond the current map', () => {
    select(entity('barracks'));
    game.attackOrder='set_rally';
    orders.issuePrimaryOrder(pointer(-200,-200),rect,world,{} as DevDrawer);
    expect(sendCommand).not.toHaveBeenCalled();
    expect(game.attackOrder).toBe('set_rally');
  });
});

describe('screen-space picking', () => {
  it('writes a native cursor once per key change even across repeated pointer samples', () => {
    const villager=entity('villager'), mine=entity('rich_gold_mine',-1,{x:25000,y:25000,resourceRemaining:99});
    select(villager);
    game.latestSnapshot.entities.push(mine);
    track(mine);
    for (let i=0; i<30; i++) picking.updateHoverFeedback(250+i%3,250,rect,false);
    expect(canvas.style.setProperty.mock.calls).toEqual([['cursor',cursor.BATTLEFIELD_CURSORS.mine,'important']]);
    picking.updateHoverFeedback(600,500,rect,false);
    expect(canvas.style.setProperty.mock.calls.at(-1)).toEqual(['cursor',cursor.BATTLEFIELD_CURSORS.move,'important']);
    expect(canvas.getBoundingClientRect).not.toHaveBeenCalled();
  });
  it('uses rendered positions and the cached bounds, skipping black fog with shared projection scratch', () => {
    const visible=entity('pine_tree',-1,{x:26000,y:3000}), hidden=entity('barracks',1,{x:5200,y:3000});
    game.latestSnapshot.entities=[hidden,visible];
    track(hidden,false,FogState.UNEXPLORED);
    track(visible);
    const root=entityNodes.get(visible.id)!.root.position;
    root.set(5.2,1.9,3); // Between authoritative snapshots the actor occupies its interpolated position.
    expect(picking.pickEntityAtScreen(52,30,rect)?.id).toBe(visible.id);
    expect(picking.pickEntityAtScreen(52,30,rect)?.id).toBe(visible.id);
    expect(root.toArray()).toEqual([5.2,1.9,3]);
    expect(canvas.getBoundingClientRect).not.toHaveBeenCalled();
    const calls=camera.projectWorldToScreen.mock.calls;
    expect(calls.length).toBeGreaterThan(1);
    expect(calls.every(([pos,bounds,out]) => pos===calls[0]![0] && bounds===rect && out===calls[0]![2])).toBe(true);
  });
});
