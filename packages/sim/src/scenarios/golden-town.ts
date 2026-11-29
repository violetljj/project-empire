import { GAIA_PLAYER_ID, type MapDocument, type SimCommand } from '@empire/contracts';
import { SeededRng } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { SimEntity } from '../types.js';

type Tile = readonly [number, number];
type GateOpening = readonly [x: number, y: number, width?: number, height?: number];
// The castle ward looks down over the market street and the mill fields.
const buildings = [
  ['town_center', 28, 24, 0], ['monastery', 26, 20, 90000], ['market', 33, 30, 270000],
  ['barracks', 18, 20, 0], ['archery_range', 29, 16, 90000], ['blacksmith', 33, 16, 270000],
  ['mill', 26, 33, 270000], ['lumber_camp', 11, 22, 0], ['mining_camp', 23, 11, 180000],
] as const;
const houses = [
  [18, 17, 90000], [21, 18, 270000], [23, 16, 90000],
  [18, 24, 180000], [21, 23, 90000], [21, 26, 180000],
  [36, 17, 0], [36, 23, 180000], [31, 20, 0], [33, 20, 270000], [35, 35, 180000],
] as const;
const farms: readonly Tile[] = [[18, 30], [22, 30], [18, 34], [22, 34]];
const mines = [['gold_mine', 27, 11], ['gold_mine', 28, 9], ['stone_mine', 22, 8], ['stone_mine', 24, 7]] as const;
const jobs = [
  ['farm', 19, 31], ['farm', 23, 31], ['farm', 19, 35], ['farm', 23, 35],
  ['oak_tree', 10, 22], ['pine_tree', 10, 24], ['oak_tree', 12, 19],
  ['gold_mine', 26, 12], ['gold_mine', 27, 9], ['stone_mine', 22, 10], ['berry_bush', 14, 26],
] as const;
const battlements: readonly Tile[] = [[25, 26], [35, 26], [25, 38], [28, 38], [33, 38], [37, 38]];
const patrol = [
  ['shield_swordsman', 40], ['spearman', 41], ['knight', 42],
] as const;

function place(map: MapDocument, id: string, x: number, y: number, owner = 0, facing = 0): void {
  map.placements.push({ defId: id, ownerId: owner, tileX: x, tileY: y, facingMilliDeg: facing });
}

function ward(map: MapDocument, x0: number, y0: number, x1: number, y1: number,
  gates: readonly GateOpening[], towers: readonly Tile[]): void {
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
    if (x !== x0 && x !== x1 && y !== y0 && y !== y1) continue;
    const gate = gates.find(([gx, gy, w = 1, h = 1]) => x >= gx && x < gx + w && y >= gy && y < gy + h);
    if (gate) {
      if (x === gate[0] && y === gate[1]) {
        const [, , w = 1, h = 1] = gate;
        map.placements.push({ defId: 'stone_gate', ownerId: 0, tileX: x, tileY: y,
          facingMilliDeg: h > w ? 90000 : 0, ...(w > 1 || h > 1 ? { footprintTilesX: w, footprintTilesY: h } : {}) });
      }
    } else {
      place(map, towers.some(([a, b]) => x === a && y === b) ? 'watch_tower' : 'stone_wall', x, y);
    }
  }
}

function riverX(y: number): number {
  // Long shallow bends leave a dry strip along the eastern curtain wall.
  return 46 + Math.trunc((8 - Math.abs(y % 32 - 16)) / 3);
}

export function layOutGoldenTown(map: MapDocument): void {
  for (let y = 0; y < map.height; y++) for (let x = 0; x < map.width; x++) {
    const i = y * map.width + x;
    const bank = Math.abs(x - riverX(y));
    const hill = Math.max(Math.abs(x - 30) - 5, Math.abs(y - 24) - 5);
    const quarry = Math.max(Math.abs(x - 24), Math.abs(y - 9));
    const ford = y >= 42 && y <= 45;
    const road = (y >= 31 && y <= 32 && x >= 26 && x <= 52) ||
      (x === 31 && y >= 28 && y <= 42) || (y === 23 && x >= 10 && x < 25) ||
      (x === 24 && y >= 10 && y < 31) || (y === 39 && x >= 18 && x <= 39);
    map.elevation[i] = bank <= 2 ? 0 : bank <= 4 ? 1 :
      hill <= 0 || quarry <= 3 ? 3 : hill <= 3 || quarry <= 6 ? 2 : 1;
    map.terrain[i] = bank <= 1 ? (ford ? 'shallow_water' : 'deep_water') :
      bank === 2 ? 'shallow_water' : road ? 'dirt' : bank === 3 ? 'sand' :
      quarry <= 3 ? 'rock' : (x * 3 + y < 94 || (x - 22) ** 2 + (y - 34) ** 2 < 65) ? 'meadow' : 'grass';
  }
  const bridgeCentre = riverX(32);
  map.bridges = [{ id: 'market_bridge', style: 'stone', startTileX: bridgeCentre - 4, startTileY: 32,
    endTileX: bridgeCentre + 4, endTileY: 32, widthTiles: 2, deckHeightOffset: 0.5 }];
  for (const [id, x, y, facing] of buildings) place(map, id, x, y, 0, facing);
  for (const [x, y, facing] of houses) place(map, 'house', x, y, 0, facing);
  for (const [x, y] of farms) place(map, 'farm', x, y);
  ward(map, 16, 15, 39, 38, [[16, 23], [24, 15], [30, 38, 3, 1], [39, 31, 1, 3]], [[16, 15], [39, 15], [16, 38], [39, 38]]);
  ward(map, 25, 19, 35, 29, [[29, 29, 3, 1], [25, 23]], [[25, 19], [35, 19]]);
  place(map, 'neutral_market', 51, 31, GAIA_PLAYER_ID, 270000);
  for (const [id, x, y] of mines) place(map, id, x, y, GAIA_PLAYER_ID);
  for (const [x, y] of [[14, 27], [12, 28], [13, 29]] as const) place(map, 'berry_bush', x, y, GAIA_PLAYER_ID);
  place(map, 'oak_tree', 9, 22, GAIA_PLAYER_ID);
  place(map, 'pine_tree', 9, 24, GAIA_PLAYER_ID);
  place(map, 'oak_tree', 12, 18, GAIA_PLAYER_ID);
  const rng = new SeededRng(3203);
  for (const [cx, cy, radius] of [[8, 15, 5], [10, 38, 4], [36, 9, 3], [52, 22, 4], [53, 43, 4]] as const) {
    for (let y = cy - radius; y <= cy + radius; y++) for (let x = cx - radius; x <= cx + radius; x++) {
      if ((x - cx) ** 2 + (y - cy) ** 2 > radius ** 2 || rng.nextInt(0, 99) > 34 || (x === 12 && y >= 18)) continue;
      const species = rng.nextInt(0, 2) === 0 ? 'pine_tree' : 'oak_tree';
      const facing = rng.nextInt(0, 359) * 1000;
      const terrain = map.terrain[y * map.width + x];
      if (terrain === 'grass' || terrain === 'meadow') place(map, species, x, y, GAIA_PLAYER_ID, facing);
    }
  }
  for (const [, x, y] of jobs) place(map, 'villager', x, y);
  for (const [x, y] of [[36, 32], [49, 32]] as const) place(map, 'trade_cart', x, y);
  for (const [x, y] of battlements) place(map, 'archer', x + (y === 26 ? (x === 25 ? 1 : -1) : 0), y === 38 ? 37 : y);
  for (const [id, y] of patrol) for (const x of [22, 23, 24]) place(map, id, x, y);

  // Append the planted pockets after the residents to preserve unit and order target IDs.
  for (const [id, x, y, facing] of [
    ['berry_bush', 14, 32, 90000], ['berry_bush', 13, 33, 0],
    ['oak_tree', 42, 16, 270000], ['berry_bush', 43, 17, 0],
    ['oak_tree', 41, 36, 90000], ['berry_bush', 41, 37, 180000],
    // The western meadow opens out towards the farm hedge, north of the sentries' beat.
    ['oak_tree', 13, 35, 138000], ['berry_bush', 14, 36, 71000],
    // On the quarry shoulder, leave the camp-to-vein approach on the west side open.
    ['oak_tree', 31, 9, 224000], ['berry_bush', 30, 7, 32000], ['berry_bush', 32, 8, 157000],
    // Across the river, below the trading post and away from the stone bridge and ford.
    ['oak_tree', 51, 36, 58000], ['oak_tree', 53, 38, 201000], ['berry_bush', 50, 37, 109000],
  ] as const) place(map, id, x, y, GAIA_PLAYER_ID, facing);
}

export function goldenTownOrders(engine: SimEngine): SimCommand[] {
  const entities = [...engine.entities.values()].sort((a, b) => a.id - b.id);
  const byDef = (id: string) => entities.filter(e => e.defId === id);
  const orders: SimCommand[] = [{ type: 'debug_set_age', playerId: 0, age: 'castle' }];
  const distance = (a: SimEntity, b: SimEntity) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
  const workers = byDef('villager');
  for (const [i, [id]] of jobs.entries()) {
    const worker = workers[i]!;
    const node = byDef(id).sort((a, b) => distance(worker, a) - distance(worker, b) || a.id - b.id)[0]!;
    orders.push({ type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: node.id });
  }
  orders.push({ type: 'trade', playerId: 0, entityIds: byDef('trade_cart').map(e => e.id), targetMarketId: byDef('neutral_market')[0]!.id });
  const archers = byDef('archer');
  for (const [i, [x, y]] of battlements.entries()) {
    const wall = byDef('stone_wall').find(e => e.tileX === x && e.tileY === y)!;
    orders.push({ type: 'garrison', playerId: 0, buildingId: wall.id, entityIds: [archers[i]!.id] });
  }
  // Each sentry walks its own beat outside the south gate. A manual order away
  // from that beat is respected; only units idle at an endpoint turn around.
  const beats = new Map<number, { left: number; right: number; y: number }>();
  for (const [id] of patrol) for (const e of byDef(id)) {
    beats.set(e.id, { left: e.x, right: e.x + 13000, y: e.y });
    orders.push({ type: 'move', playerId: 0, entityIds: [e.id], target: { x: e.x + 13000, y: e.y } });
  }
  engine.setAIController(0, {
    id: 'golden_town_watch', difficulty: 'casual', shouldDecide: tick => tick > 0 && tick % 15 === 0,
    decide(view) {
      const next: SimCommand[] = [];
      for (const unit of view.ownEntities) {
        const beat = beats.get(unit.id);
        if (!beat || unit.action !== 'idle' || Math.abs(unit.y - beat.y) > 650) continue;
        const atLeft = Math.abs(unit.x - beat.left) <= 650;
        if (atLeft || Math.abs(unit.x - beat.right) <= 650) next.push({
          type: 'move', playerId: 0, entityIds: [unit.id], target: { x: atLeft ? beat.right : beat.left, y: beat.y },
        });
      }
      return next;
    },
  });
  return orders;
}
