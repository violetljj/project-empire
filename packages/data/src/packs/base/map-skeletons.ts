import { MapSkeletonDefSchema, type MapSkeletonDef } from '@empire/contracts';

/**
 * Desktop map skeletons (docs/MAPS.md). Each is authored for one symmetry cell; the generator repeats
 * it, fills forest, terrain and standard start resources, and deals the luck written here.
 */

/**
 * 黑林隘道 (MAPS.md §5.1): homes in forest clearings at opposite corners; an old road through a stone
 * pass is the fast, narrow way to the central clearing, two forest trails are the slow ways round, and
 * every forest wall is wood that can be cut into a new route. Cell 0 is the north-west half.
 */
const BLACKWOOD_PASS = MapSkeletonDefSchema.parse({
  id: 'blackwood_pass',
  displayName: '黑林隘道',
  question: '林墙把世界切成几条路，你要决定守哪条、开哪条。',
  biome: 'forest',
  lightPreset: 'golden',
  sizes: [{ seats: 2, sizeTiles: 88 }, { seats: 4, sizeTiles: 112 }],
  symmetry: { kind: 'rotate', order: 2 },
  minSpawnPathTiles: 70,
  forestCover: 78,
  regions: [
    // 1v1: one home in the north-west corner clearing, three ways out (road and two trails).
    { id: 'home', kind: 'home', centre: { x: 0.17, y: 0.17 }, radiusTiles: 11, seatSlot: 0, exits: 3, jitterTiles: 2, seatCounts: [2] },
    // 2v2: teammates split along the two edges of the corner, each with its own clearing.
    { id: 'home_west', kind: 'home', centre: { x: 0.12, y: 0.33 }, radiusTiles: 9, seatSlot: 0, exits: 2, jitterTiles: 2, seatCounts: [4] },
    { id: 'home_north', kind: 'home', centre: { x: 0.33, y: 0.12 }, radiusTiles: 9, seatSlot: 1, exits: 2, jitterTiles: 2, seatCounts: [4] },
    // A meadow behind each side for herds and a moved camp (the steppe's way to live in the forest).
    { id: 'back_meadow', kind: 'clearing', centre: { x: 0.07, y: 0.55 }, radiusTiles: 5, jitterTiles: 2 },
    // The central clearing: gold, the sacred site, and the place the armies meet.
    { id: 'centre', kind: 'midfield', centre: { x: 0.5, y: 0.5 }, radiusTiles: 12, jitterTiles: 1 },
  ],
  lines: [
    // The old road from the home to the centre, through the stone pass.
    {
      id: 'old_road', kind: 'road', widthTiles: 3, swayTiles: 1,
      points: [{ x: 0.21, y: 0.21 }, { x: 0.31, y: 0.29 }, { x: 0.41, y: 0.41 }, { x: 0.5, y: 0.5 }],
    },
    // A short rock ridge across the road: the pass is the only way through it.
    {
      id: 'pass_ridge', kind: 'ridge', widthTiles: 4,
      points: [{ x: 0.27, y: 0.52 }, { x: 0.39, y: 0.39 }, { x: 0.52, y: 0.27 }],
      gaps: [{ at: 0.5, kind: 'pass', widthTiles: 4 }],
    },
    // Forest trails round both flanks of the ridge, narrow and winding; their mouths move a little.
    {
      id: 'west_trail', kind: 'trail', widthTiles: 2, swayTiles: 2,
      points: [{ x: 0.12, y: 0.27 }, { x: 0.17, y: 0.48 }, { x: 0.29, y: 0.62 }, { x: 0.41, y: 0.58 }],
      gaps: [{ at: 0.0, kind: 'opening', widthTiles: 2, slideTiles: 3 }],
    },
    {
      id: 'north_trail', kind: 'trail', widthTiles: 2, swayTiles: 2,
      points: [{ x: 0.27, y: 0.12 }, { x: 0.48, y: 0.17 }, { x: 0.62, y: 0.29 }, { x: 0.58, y: 0.41 }],
      gaps: [{ at: 0.0, kind: 'opening', widthTiles: 2, slideTiles: 3 }],
    },
  ],
  sites: [
    { id: 'start', kind: 'start', candidates: [{ x: 0.17, y: 0.17 }], seatSlot: 0, seatCounts: [2] },
    { id: 'start_west', kind: 'start', candidates: [{ x: 0.12, y: 0.33 }], seatSlot: 0, seatCounts: [4] },
    { id: 'start_north', kind: 'start', candidates: [{ x: 0.33, y: 0.12 }], seatSlot: 1, seatCounts: [4] },
    { id: 'stone_pass', kind: 'pass', candidates: [{ x: 0.39, y: 0.39 }], radiusTiles: 2 },
    // Gold in the central clearing, one patch per side of the centre.
    {
      id: 'centre_gold', kind: 'gold_basin', candidates: [{ x: 0.46, y: 0.55 }], radiusTiles: 3,
      contents: [{ defId: 'gold_mine', count: { min: 2, max: 3 } }],
    },
    // One sacred site at the very centre (the rotation maps it onto itself, so there is one).
    { id: 'sacred_centre', kind: 'sacred_site', candidates: [{ x: 0.5, y: 0.5 }], radiusTiles: 2, contents: [{ defId: 'sacred_site', count: { min: 1, max: 1 } }] },
    // Luck: a relic hidden in one of three forest pockets on this side.
    {
      id: 'forest_relic', kind: 'relic', radiusTiles: 2,
      candidates: [{ x: 0.30, y: 0.66 }, { x: 0.66, y: 0.30 }, { x: 0.08, y: 0.72 }],
      contents: [{ defId: 'relic', count: { min: 1, max: 1 } }],
    },
    // Luck: deer in one or two of four glades around the home; some games they graze at the door.
    {
      id: 'deer_glades', kind: 'hunt', radiusTiles: 3,
      candidates: [{ x: 0.28, y: 0.11 }, { x: 0.11, y: 0.28 }, { x: 0.33, y: 0.22 }, { x: 0.22, y: 0.33 }],
      pick: { min: 1, max: 2 },
      contents: [{ defId: 'deer', count: { min: 3, max: 5 } }],
    },
    // Luck: a boar somewhere along the trails.
    {
      id: 'trail_boar', kind: 'hunt', radiusTiles: 2,
      candidates: [{ x: 0.18, y: 0.52 }, { x: 0.52, y: 0.18 }],
      pick: { min: 0, max: 1 },
      contents: [{ defId: 'wild_boar', count: { min: 1, max: 1 } }],
    },
    // Luck: an extra gold vein deep in the forest, not promised to anyone.
    {
      id: 'deep_gold', kind: 'extra_gold', radiusTiles: 2,
      candidates: [{ x: 0.06, y: 0.06 }, { x: 0.24, y: 0.45 }, { x: 0.45, y: 0.24 }, { x: 0.10, y: 0.66 }],
      pick: { min: 0, max: 1 },
      contents: [{ defId: 'gold_mine', count: { min: 1, max: 2 } }],
    },
    { id: 'meadow_sheep', kind: 'pasture', candidates: [{ x: 0.07, y: 0.55 }], radiusTiles: 3, contents: [{ defId: 'sheep', count: { min: 2, max: 4 } }] },
  ],
});

export const BASE_MAP_SKELETONS: MapSkeletonDef[] = [BLACKWOOD_PASS];
