import { z } from 'zod';
import { RegionBlockerKindSchema, RegionValueKindSchema } from './primitives.js';

/**
 * Desktop map skeletons (docs/MAPS.md §2): a designed layout of regions, lines and sites that the
 * generator fills in. Coordinates are fractions of the map side (x right, y down), so one skeleton
 * serves every size it lists. Features are authored for one symmetry cell; the generator repeats them
 * by `symmetry`, and a feature the symmetry maps onto itself (the centre under `rotate`) exists once.
 * Luck lives in `candidates`/`pick` and count ranges, drawn independently per cell, so two sides can
 * be dealt different luck; the lobby's competitive option copies cell 0's draw to every cell instead.
 * `seatCounts` limits an element to those seat counts (absent: every size); a cell uses seat slots
 * 0..(seats / cells - 1).
 */
const Fraction = z.number().min(0).max(1);
const Tiles = z.number().min(0).max(64);

export const SkeletonPointSchema = z.object({ x: Fraction, y: Fraction });
export type SkeletonPoint = z.infer<typeof SkeletonPointSchema>;

/** A whole-number range, inclusive; `min == max` fixes it. */
export const SkeletonCountSchema = z.object({
  min: z.number().int().min(0),
  max: z.number().int().min(0),
}).refine(c => c.max >= c.min, 'max must not be below min');
export type SkeletonCount = z.infer<typeof SkeletonCountSchema>;

export const SkeletonRegionSchema = z.object({
  id: z.string().min(1),
  kind: z.enum(['home', 'midfield', 'hinterland', 'clearing', 'plateau', 'basin', 'sea', 'lake']),
  /** Names of the capturable region by symmetry cell, e.g. ['西岸', '东岸']. A shared region uses only cell 0. */
  territoryNames: z.array(z.string().min(1)).min(1).max(8).optional(),
  /** Outline, clockwise; a region is either a polygon or a circle. */
  outline: z.array(SkeletonPointSchema).min(3).optional(),
  centre: SkeletonPointSchema.optional(),
  radiusTiles: Tiles.optional(),
  /** Target elevation band 0..5 (1 band = 0.75 m); omitted follows the surroundings. */
  elevation: z.number().int().min(0).max(5).optional(),
  /** Home regions: the seat slot inside this cell, and how many ways out it must keep. */
  seatSlot: z.number().int().min(0).max(3).optional(),
  exits: z.number().int().min(1).max(6).optional(),
  /** How far the outline may move or swell per game, in tiles. */
  jitterTiles: Tiles.default(0),
  seatCounts: z.array(z.number().int().min(2).max(8)).optional(),
}).refine(r => (r.outline !== undefined) !== (r.centre !== undefined && r.radiusTiles !== undefined),
  'A region is a polygon or a circle');
export type SkeletonRegion = z.infer<typeof SkeletonRegionSchema>;

export const SkeletonGapSchema = z.object({
  /** Position along the line, 0 at its first point and 1 at its last. */
  at: Fraction,
  kind: z.enum(['ford', 'bridge', 'pass', 'opening']),
  widthTiles: Tiles,
  /** Luck: the gap may slide this far along the line per game. */
  slideTiles: Tiles.default(0),
});
export type SkeletonGap = z.infer<typeof SkeletonGapSchema>;

export const SkeletonLineSchema = z.object({
  id: z.string().min(1),
  kind: z.enum(['river', 'ridge', 'forest_wall', 'road', 'trail', 'coast']),
  points: z.array(SkeletonPointSchema).min(2),
  widthTiles: Tiles,
  /** Sideways wander per game, in tiles; 0 keeps the drawn course. */
  swayTiles: Tiles.default(0),
  gaps: z.array(SkeletonGapSchema).default([]),
});
export type SkeletonLine = z.infer<typeof SkeletonLineSchema>;

export const SkeletonSiteSchema = z.object({
  id: z.string().min(1),
  kind: z.enum([
    'start', 'pass', 'ford', 'high_ground', 'gold_basin', 'extra_gold', 'stone',
    'relic', 'sacred_site', 'market', 'hunt', 'pasture', 'oasis', 'harbour', 'grove',
  ]),
  /** Where it may appear; luck picks `pick` of them per game (one candidate fixes it). */
  candidates: z.array(SkeletonPointSchema).min(1),
  /** How many candidates hold it this game; omitted means exactly one. */
  pick: SkeletonCountSchema.optional(),
  radiusTiles: Tiles.default(3),
  /** What it holds: entity definitions and how many of each per site. */
  contents: z.array(z.object({ defId: z.string().min(1), count: SkeletonCountSchema })).default([]),
  /** Territory metadata for resolved site placements on maps using limited-war rules. */
  regionValue: RegionValueKindSchema.optional(),
  regionBlocker: RegionBlockerKindSchema.optional(),
  /** Start sites: the seat slot within this cell. */
  seatSlot: z.number().int().min(0).max(3).optional(),
  seatCounts: z.array(z.number().int().min(2).max(8)).optional(),
});
export type SkeletonSite = z.infer<typeof SkeletonSiteSchema>;

export const MapSkeletonDefSchema = z.object({
  id: z.string().min(1),
  displayName: z.string().min(1),
  /** The one question this map asks (docs/MAPS.md §1). */
  question: z.string().min(1),
  biome: z.enum(['forest', 'temperate', 'riverlands', 'golden_highland', 'steppe', 'coastal']),
  lightPreset: z.enum(['golden', 'dawn', 'noon', 'dusk', 'winter']),
  /** Supported seat counts and the square size for each. */
  sizes: z.array(z.object({
    seats: z.number().int().min(2).max(8),
    sizeTiles: z.number().int().min(48).max(256),
    /** One empire per team at launch, even when several homes share a symmetry cell. */
    freeForAll: z.boolean().optional(),
  })).min(1),
  /** How the authored cell repeats: point symmetry (`rotate`, order = cells), mirrors, or none. */
  symmetry: z.object({
    kind: z.enum(['rotate', 'mirror_x', 'mirror_y', 'mirror_diagonal', 'free']),
    order: z.number().int().min(1).max(8).default(2),
  }),
  /** Floor (docs/MAPS.md §4.2): spawns never closer than this along the walking path. */
  minSpawnPathTiles: z.number().int().min(0).max(512),
  /** Share of land no region, line or site claims that grows forest, in percent. */
  forestCover: z.number().int().min(0).max(100),
  regions: z.array(SkeletonRegionSchema).default([]),
  lines: z.array(SkeletonLineSchema).default([]),
  sites: z.array(SkeletonSiteSchema).default([]),
});
export type MapSkeletonDef = z.infer<typeof MapSkeletonDefSchema>;
