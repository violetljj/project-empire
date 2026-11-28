import { type MapDocument, type SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import type { SimEngine } from './engine.js';

// Two fortified towns face each other across a continuous river. Each army
// has one attacking wing and one counterattacking wing on the other bridge.
export const EPIC_WAR_SIZE = 96;
const BRIDGE_ROWS = [40, 56] as const;
const WEST_BANK = 43;
const EAST_BANK = EPIC_WAR_SIZE - 1 - WEST_BANK;

const townSites = [
  ['town_center', 36, 46], ['castle', 24, 46],
  ['castle', 30, 30], ['keep_tower', 30, 64],
  ['barracks', 20, 22], ['archery_range', 26, 22], ['stable', 20, 69],
  ['siege_workshop', 26, 69], ['blacksmith', 18, 45], ['monastery', 12, 45],
  ['market', 13, 52], ['mill', 13, 22],
] as const;

// Each rank fields eight soldiers. The artillery train alternates its engines
// with escorts so the larger siege hulls have room to turn at the bridgehead.
const ranks = [
  ['knight'], ['shield_swordsman'], ['pavise_warden'], ['halberdier'],
  ['heavy_crossbowman'], ['spearman'], ['carbine_dragoon'], ['heavy_crossbowman'],
  ['field_pioneer', 'shield_swordsman'], ['hospitaller_standard', 'hand_cannoneer'],
  ['mangonel', 'spearman', 'battering_ram', 'halberdier'], ['bombard_cannon', 'heavy_crossbowman', 'knight', 'spearman'],
] as const;

export function layOutEpicWar(map: MapDocument, registry: ContentRegistry): void {
  map.bridges = BRIDGE_ROWS.map(y => ({
    id: `imperial_bridge_${y}`, style: 'stone', widthTiles: 3, deckHeightOffset: 0.4,
    startTileX: WEST_BANK, startTileY: y, endTileX: EAST_BANK, endTileY: y,
  }));
  for (let y = 0; y < map.height; y++) {
    const fromBridge = Math.min(...BRIDGE_ROWS.map(row => Math.abs(y - row)));
    // The river opens into a broad reach upstream and downstream of the two narrows.
    const widening = Math.min(6, Math.floor(Math.max(0, fromBridge - 4) / 3));
    const west = WEST_BANK - widening, east = EAST_BANK + widening;
    for (let x = 0; x < map.width; x++) {
      const i = y * map.width + x;
      const inland = Math.max(west - x, x - east);
      map.elevation[i] = inland < 0 ? 0 : Math.min(3, 1 + Math.floor(inland / 12));
      if (inland < 0) map.terrain[i] = 'deep_water';
      else if (fromBridge <= 1 || x === 21 || x === map.width - 22) map.terrain[i] = 'dirt';
      else if (!inland) map.terrain[i] = 'sand';
      else if (inland > 12) map.terrain[i] = 'meadow';
    }
  }

  for (const ownerId of [0, 1]) {
    function place(defId: string, westX: number, tileY: number): void {
      const def = registry.getEntity(defId), width = def.footprint.tilesX ?? 1;
      const tileX = ownerId === 0 ? westX : map.width - westX - width;
      map.placements.push({ defId, ownerId, tileX, tileY, facingMilliDeg: ownerId === 0 ? 0 : 180000 });
      if (def.kind === 'building') {
        const level = map.elevation[tileY * map.width + tileX]!;
        for (let y = tileY; y < tileY + (def.footprint.tilesY ?? 1); y++) {
          map.elevation.fill(level, y * map.width + tileX, y * map.width + tileX + width);
        }
      }
    }
    for (const [id, x, y] of townSites) place(id, x, y);
    for (const y of [30, 62]) for (const x of [8, 12, 16, 20, 24]) place('house', x, y);
    for (const x of [12, 16, 20]) place('house', x, 82);
    for (const y of [16, 76]) for (const x of [12, 16, 20, 24]) place('farm', x, y);

    for (const [wing, row] of BRIDGE_ROWS.entries()) {
      const advance = wing === ownerId;
      const front = advance ? WEST_BANK : WEST_BANK - 10;
      for (const [rank, types] of ranks.entries()) {
        for (let file = 0; file < 8; file++) {
          // Three horsemen enter each bridge under fire from the far bank.
          // The main cavalry rank still has to cross from its own shore.
          const vanguard = advance && rank === 0 && file >= 3 && file <= 5;
          const forwardBattery = !advance && rank === ranks.length - 1 && file === 0;
          const x = forwardBattery ? WEST_BANK - 1 : vanguard ? front + 2 : front - rank;
          place(types[file % types.length]!, x, row + file - 4);
        }
      }
    }
  }
}

export function epicWarOrders(engine: SimEngine): SimCommand[] {
  const orders: SimCommand[] = [];
  for (const playerId of [0, 1]) {
    orders.push({ type: 'debug_set_age', playerId, age: 'imperial' });
    const units = engine.entities.roster.units.filter(e => e.ownerId === playerId);
    const midline = tileToMilliCenter((BRIDGE_ROWS[0] + BRIDGE_ROWS[1]) / 2);
    for (const [wing, y] of BRIDGE_ROWS.entries()) {
      const army = units.filter(e => wing === 0 ? e.y < midline : e.y >= midline);
      orders.push({ type: 'attack_move', playerId, entityIds: army.map(e => e.id),
        target: { x: tileToMilliCenter(playerId === 0 ? EAST_BANK + 8 : WEST_BANK - 8), y: tileToMilliCenter(y) } });
    }
  }
  return orders;
}
