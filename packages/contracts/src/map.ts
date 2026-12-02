import { z } from 'zod';
import { TriggerDefSchema } from './content.js';
import { GAIA_PLAYER_ID, RegionBlockerKindSchema, RegionValueSchema, Vec2iSchema } from './primitives.js';

export const TerrainTypeSchema = z.enum([
  'grass',
  'meadow',
  'dirt',
  'sand',
  'rock',
  'shallow_water',
  'deep_water',
  'snow',
]);
export type TerrainType = z.infer<typeof TerrainTypeSchema>;

export const MapEntityPlacementSchema = z.object({
  defId: z.string(),
  ownerId: z.number().int(),
  tileX: z.number().int().min(0),
  tileY: z.number().int().min(0),
  facingMilliDeg: z.number().int().default(0),
  footprintTilesX: z.number().int().min(1).max(8).optional(),
  footprintTilesY: z.number().int().min(1).max(8).optional(),
});
export type MapEntityPlacement = z.infer<typeof MapEntityPlacementSchema>;

export const PlayerStartSlotSchema = z.object({
  playerIndex: z.number().int().min(0),
  tileX: z.number().int().min(0),
  tileY: z.number().int().min(0),
});
export type PlayerStartSlot = z.infer<typeof PlayerStartSlotSchema>;

const tileCoordinate = z.number().int().nonnegative();
export const MapBridgeSchema = z.object({
  id: z.string().min(1),
  style: z.enum(['stone', 'wood', 'east_asia']),
  startTileX: tileCoordinate,
  startTileY: tileCoordinate,
  endTileX: tileCoordinate,
  endTileY: tileCoordinate,
  widthTiles: z.number().int().positive(),
  /** Rise of the crown above the interpolated bank heights, in world meters. */
  deckHeightOffset: z.number().finite().nonnegative(),
}).refine(b => (b.startTileX === b.endTileX) !== (b.startTileY === b.endTileY),
  'Bridge abutments must be distinct and share one tile axis');
export type MapBridge = z.infer<typeof MapBridgeSchema>;

/** Inclusive bank-to-bank footprint. Even widths put the extra lane on the positive side. */
export function bridgeTileBounds(b: MapBridge) {
  const horizontal = b.startTileY === b.endTileY;
  const left = Math.floor((b.widthTiles - 1) / 2), right = b.widthTiles - 1 - left;
  return {
    minX: Math.min(b.startTileX, b.endTileX) - (horizontal ? 0 : left),
    maxX: Math.max(b.startTileX, b.endTileX) + (horizontal ? 0 : right),
    minY: Math.min(b.startTileY, b.endTileY) - (horizontal ? left : 0),
    maxY: Math.max(b.startTileY, b.endTileY) + (horizontal ? right : 0),
  };
}

export function bridgeContainsTile(b: MapBridge, x: number, y: number): boolean {
  const { minX, maxX, minY, maxY } = bridgeTileBounds(b);
  return x >= minX && x <= maxX && y >= minY && y <= maxY;
}

export const MapRegionSchema = z.object({
  id: z.string().min(1),
  name: z.string().min(1),
  /** The objective tile for capturing this region. */
  captureTile: Vec2iSchema,
  values: z.array(RegionValueSchema).min(1),
  blockers: z.array(z.object({
    kind: RegionBlockerKindSchema,
    /** Neutral entries of MapDocument.placements that must be cleared. */
    placementIndices: z.array(z.number().int().nonnegative()).min(1),
  })).optional(),
});
export type MapRegion = z.infer<typeof MapRegionSchema>;

export const MapTerritorySchema = z.object({
  regions: z.array(MapRegionSchema).min(1),
  /** One zero-based region index per tile in row-major order. Start tiles assign initial control. */
  tileRegionIndices: z.array(z.number().int().nonnegative()),
});
export type MapTerritory = z.infer<typeof MapTerritorySchema>;

export const MapDocumentSchema = z.object({
  formatVersion: z.literal(1),
  id: z.string(),
  name: z.string(),
  templateId: z.string(),
  seed: z.number().int(),
  width: z.number().int().min(32).max(256),
  height: z.number().int().min(32).max(256),
  /** Discrete elevation per tile in [0..5] (1 unit = 0.75 world meters) */
  elevation: z.array(z.number().int().min(0).max(5)),
  /** Terrain enum index or string per tile (length = width * height) */
  terrain: z.array(TerrainTypeSchema),
  playerStarts: z.array(PlayerStartSlotSchema),
  placements: z.array(MapEntityPlacementSchema),
  bridges: z.array(MapBridgeSchema).optional(),
  territory: MapTerritorySchema.optional(),
  triggers: z.array(TriggerDefSchema).default([]),
}).superRefine((map, ctx) => {
  map.bridges?.forEach((bridge, i) => {
    const { minX, maxX, minY, maxY } = bridgeTileBounds(bridge);
    if (minX < 0 || minY < 0 || maxX >= map.width || maxY >= map.height) {
      ctx.addIssue({ code: 'custom', path: ['bridges', i], message: 'Bridge footprint lies outside the map' });
    }
  });

  if (!map.territory) return;
  const { regions, tileRegionIndices } = map.territory;
  if (tileRegionIndices.length !== map.width * map.height || tileRegionIndices.some(index => index >= regions.length)) {
    ctx.addIssue({
      code: 'custom', path: ['territory', 'tileRegionIndices'], message: 'Expected one valid region index per map tile',
    });
    return;
  }
  const regionAt = (x: number, y: number) =>
    x < 0 || x >= map.width || y < 0 || y >= map.height ? undefined : tileRegionIndices[y * map.width + x];
  const homeRegions = map.playerStarts.map(start => regionAt(start.tileX, start.tileY));
  if (homeRegions.includes(undefined) || new Set(homeRegions).size !== homeRegions.length) {
    ctx.addIssue({ code: 'custom', path: ['playerStarts'], message: 'Each start must have a distinct home region' });
  }
  const ids = new Set<string>();
  regions.forEach((region, index) => {
    const path = ['territory', 'regions', index];
    if (ids.has(region.id)) {
      ctx.addIssue({ code: 'custom', path: [...path, 'id'], message: 'Region IDs must be unique' });
    }
    ids.add(region.id);
    const { x, y } = region.captureTile;
    if (regionAt(x, y) !== index) {
      ctx.addIssue({ code: 'custom', path: [...path, 'captureTile'], message: 'Capture tile must be in its region' });
    }
    region.values.forEach(({ tile }, i) => {
      if (regionAt(tile.x, tile.y) !== index) {
        ctx.addIssue({
          code: 'custom', path: [...path, 'values', i, 'tile'], message: 'Value tile must be in its region',
        });
      }
    });
    region.blockers?.forEach(({ placementIndices }, i) => {
      if (placementIndices.some(placementIndex => {
        const entity = map.placements[placementIndex];
        return !entity || entity.ownerId !== GAIA_PLAYER_ID || regionAt(entity.tileX, entity.tileY) !== index;
      })) {
        ctx.addIssue({
          code: 'custom', path: [...path, 'blockers', i, 'placementIndices'],
          message: 'Blockers must reference neutral placements within the region',
        });
      }
    });
  });
});
export type MapDocument = z.infer<typeof MapDocumentSchema>;

export const MapGeneratorConfigSchema = z.object({
  templateId: z.string(),
  seed: z.number().int(),
  width: z.number().int().min(48).max(256).default(80),
  height: z.number().int().min(48).max(256).default(80),
  playerCount: z.number().int().min(2).max(8).default(2),
});
export type MapGeneratorConfig = z.infer<typeof MapGeneratorConfigSchema>;
