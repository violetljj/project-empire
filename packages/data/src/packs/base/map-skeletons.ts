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
  forestCover: 92,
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

// 双河渡口 (MAPS.md §5.2). Cell 0 is the northern outer bank and its two bays.
// Larger teams have space along the northern bank around (0.46, 0.12) and (0.88, 0.17).
const TWIN_RIVER_CROSSINGS = MapSkeletonDefSchema.parse({
  id: 'twin_river_crossings',
  displayName: '双河渡口',
  question: '两条河把地图分成三条带，渡口就是一切。',
  biome: 'riverlands',
  lightPreset: 'dawn',
  sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128 }],
  symmetry: { kind: 'rotate', order: 2 },
  minSpawnPathTiles: 66,
  forestCover: 18,
  regions: [
    { id: 'home', kind: 'home', territoryNames: ['北堤庄', '南堤庄'], centre: { x: 0.30, y: 0.12 }, radiusTiles: 10, seatSlot: 0, seatCounts: [2] },
    { id: 'home_west', kind: 'home', territoryNames: ['上游北堤', '下游南堤'], centre: { x: 0.19, y: 0.12 }, radiusTiles: 11, seatSlot: 0, seatCounts: [4] },
    { id: 'home_east', kind: 'home', territoryNames: ['下游北堤', '上游南堤'], centre: { x: 0.73, y: 0.16 }, radiusTiles: 11, seatSlot: 1, seatCounts: [4] },
    {
      id: 'alluvial_plain', kind: 'midfield', territoryNames: ['两水沃野'],
      outline: [{ x: 0.10, y: 0.37 }, { x: 0.88, y: 0.50 }, { x: 0.90, y: 0.63 }, { x: 0.12, y: 0.50 }],
    },
    { id: 'upper_bay', kind: 'lake', territoryNames: ['荷叶湾', '白鹭湾'], centre: { x: 0.36, y: 0.288 }, radiusTiles: 7, jitterTiles: 1 },
    { id: 'lower_bay', kind: 'lake', territoryNames: ['北柳湾', '南柳湾'], centre: { x: 0.66, y: 0.359 }, radiusTiles: 7, jitterTiles: 1 },
  ],
  lines: [
    {
      id: 'river', kind: 'river', widthTiles: 9, swayTiles: 1,
      points: [{ x: 0, y: 0.23 }, { x: 0.19, y: 0.272 }, { x: 0.36, y: 0.321 }, { x: 0.50, y: 0.345 }, { x: 0.67, y: 0.389 }, { x: 0.83, y: 0.414 }, { x: 1, y: 0.46 }],
      gaps: [
        { at: 0.20, kind: 'ford', widthTiles: 7, slideTiles: 2 },
        { at: 0.50, kind: 'bridge', widthTiles: 3 },
        { at: 0.80, kind: 'ford', widthTiles: 7, slideTiles: 2 },
      ],
    },
    { id: 'bridge_road', kind: 'road', widthTiles: 3, points: [{ x: 0.50, y: 0.17 }, { x: 0.50, y: 0.46 }] },
    { id: 'upper_ford_road', kind: 'trail', widthTiles: 2, points: [{ x: 0.19, y: 0.19 }, { x: 0.20, y: 0.37 }] },
    { id: 'lower_ford_road', kind: 'trail', widthTiles: 2, points: [{ x: 0.80, y: 0.28 }, { x: 0.80, y: 0.50 }] },
  ],
  sites: [
    { id: 'start', kind: 'start', candidates: [{ x: 0.30, y: 0.12 }], seatSlot: 0, seatCounts: [2] },
    { id: 'start_west', kind: 'start', candidates: [{ x: 0.19, y: 0.12 }], seatSlot: 0, seatCounts: [4] },
    { id: 'start_east', kind: 'start', candidates: [{ x: 0.73, y: 0.16 }], seatSlot: 1, seatCounts: [4] },
    {
      id: 'upper_ford', kind: 'ford', candidates: [{ x: 0.20, y: 0.275 }], radiusTiles: 5,
      contents: [{ defId: 'shore_fish', count: { min: 3, max: 5 } }],
    },
    {
      id: 'lower_ford', kind: 'ford', candidates: [{ x: 0.80, y: 0.411 }], radiusTiles: 5,
      contents: [{ defId: 'shore_fish', count: { min: 3, max: 5 } }],
    },
    { id: 'upper_harbour', kind: 'harbour', candidates: [{ x: 0.36, y: 0.208 }], radiusTiles: 6, regionValue: 'trade_chokepoint' },
    { id: 'lower_harbour', kind: 'harbour', candidates: [{ x: 0.66, y: 0.282 }], radiusTiles: 6, regionValue: 'trade_chokepoint' },
    {
      id: 'plain_gold', kind: 'gold_basin', radiusTiles: 3, regionValue: 'rich_mine',
      candidates: [{ x: 0.36, y: 0.45 }, { x: 0.41, y: 0.49 }],
      contents: [{ defId: 'rich_gold_mine', count: { min: 1, max: 1 } }],
    },
    {
      id: 'river_market', kind: 'market', candidates: [{ x: 0.50, y: 0.50 }], radiusTiles: 0,
      regionValue: 'neutral_city', contents: [{ defId: 'neutral_market', count: { min: 1, max: 1 } }],
    },
    {
      id: 'ford_shrine', kind: 'sacred_site', candidates: [{ x: 0.52, y: 0.50 }], radiusTiles: 0,
      regionValue: 'sacred_site', contents: [{ defId: 'sacred_site', count: { min: 1, max: 1 } }],
    },
  ],
});

// 金盆高地 (MAPS.md §5.3). The northern semicircle and its two passes repeat on the south.
// The high shoulder around (0.23, 0.23) can hold a third team seat on the 144-tile board.
const GOLDEN_BASIN_HIGHLANDS = MapSkeletonDefSchema.parse({
  id: 'golden_basin_highlands',
  displayName: '金盆高地',
  question: '先下金盆占矿，还是扼住通往高地的山口？',
  biome: 'golden_highland',
  lightPreset: 'noon',
  sizes: [{ seats: 2, sizeTiles: 112 }, { seats: 4, sizeTiles: 128 }],
  symmetry: { kind: 'rotate', order: 2 },
  minSpawnPathTiles: 53,
  forestCover: 12,
  regions: [
    { id: 'home_west', kind: 'home', territoryNames: ['西风台', '东照台'], centre: { x: 0.142, y: 0.49 }, elevation: 3, radiusTiles: 11, seatSlot: 0 },
    { id: 'home_north', kind: 'home', territoryNames: ['北望台', '南望台'], centre: { x: 0.51, y: 0.14 }, elevation: 3, radiusTiles: 11, seatSlot: 1, seatCounts: [4] },
    {
      id: 'basin', kind: 'basin', territoryNames: ['金盏盆地'],
      outline: [{ x: 0.50, y: 0.29 }, { x: 0.65, y: 0.35 }, { x: 0.71, y: 0.50 }, { x: 0.65, y: 0.65 },
        { x: 0.50, y: 0.71 }, { x: 0.35, y: 0.65 }, { x: 0.29, y: 0.50 }, { x: 0.35, y: 0.35 }],
    },
    { id: 'west_gate', kind: 'hinterland', territoryNames: ['西北羊角口', '东南羊角口'], centre: { x: 0.335, y: 0.335 }, radiusTiles: 3 },
    { id: 'east_gate', kind: 'hinterland', territoryNames: ['东北鹰背口', '西南鹰背口'], centre: { x: 0.665, y: 0.335 }, radiusTiles: 3 },
  ],
  lines: [
    {
      id: 'ring_ridge', kind: 'ridge', widthTiles: 5,
      points: [{ x: 0.265, y: 0.50 }, { x: 0.283, y: 0.410 }, { x: 0.335, y: 0.335 }, { x: 0.410, y: 0.283 }, { x: 0.50, y: 0.265 },
        { x: 0.590, y: 0.283 }, { x: 0.665, y: 0.335 }, { x: 0.717, y: 0.410 }, { x: 0.735, y: 0.50 }],
      gaps: [{ at: 0.25, kind: 'pass', widthTiles: 8 }, { at: 0.75, kind: 'pass', widthTiles: 8 }],
    },
    {
      id: 'outer_ring', kind: 'road', widthTiles: 3,
      points: [{ x: 0.14, y: 0.68 }, { x: 0.116, y: 0.50 }, { x: 0.15, y: 0.32 }, { x: 0.255, y: 0.22 },
        { x: 0.37, y: 0.145 }, { x: 0.50, y: 0.114 }, { x: 0.68, y: 0.15 }, { x: 0.75, y: 0.22 }, { x: 0.86, y: 0.32 }],
    },
    { id: 'west_descent', kind: 'trail', widthTiles: 2, points: [{ x: 0.255, y: 0.22 }, { x: 0.335, y: 0.335 }, { x: 0.50, y: 0.50 }] },
    { id: 'east_descent', kind: 'trail', widthTiles: 2, points: [{ x: 0.75, y: 0.22 }, { x: 0.665, y: 0.335 }, { x: 0.50, y: 0.50 }] },
  ],
  sites: [
    { id: 'start_west', kind: 'start', candidates: [{ x: 0.142, y: 0.49 }], seatSlot: 0 },
    { id: 'start_north', kind: 'start', candidates: [{ x: 0.51, y: 0.14 }], seatSlot: 1, seatCounts: [4] },
    { id: 'west_pass', kind: 'pass', candidates: [{ x: 0.335, y: 0.335 }], radiusTiles: 2, regionValue: 'strategic_pass' },
    { id: 'east_pass', kind: 'pass', candidates: [{ x: 0.665, y: 0.335 }], radiusTiles: 2, regionValue: 'strategic_pass' },
    {
      id: 'basin_gold', kind: 'gold_basin', radiusTiles: 3, regionValue: 'rich_mine',
      candidates: [{ x: 0.42, y: 0.47 }, { x: 0.44, y: 0.52 }],
      contents: [{ defId: 'rich_gold_mine', count: { min: 1, max: 1 } }],
    },
    {
      id: 'basin_stone', kind: 'stone', candidates: [{ x: 0.39, y: 0.54 }], radiusTiles: 3,
      contents: [{ defId: 'rich_stone_mine', count: { min: 1, max: 1 } }],
    },
    {
      id: 'basin_relic', kind: 'relic', radiusTiles: 2,
      candidates: [{ x: 0.49, y: 0.40 }, { x: 0.52, y: 0.44 }],
      contents: [{ defId: 'relic', count: { min: 1, max: 1 } }],
    },
    {
      id: 'basin_shrine', kind: 'sacred_site', candidates: [{ x: 0.50, y: 0.50 }], radiusTiles: 1,
      regionValue: 'sacred_site', contents: [{ defId: 'sacred_site', count: { min: 1, max: 1 } }],
    },
  ],
});

// 草海 (MAPS.md §5.4). Half a ring, mirrored through the shrine. Each of the six
// independent capitals has a near grove before the contested inland timber belt.
const GRASS_RING = [
  { id: 'sunset', names: ['落霞坡', '朝晖坡'], centre: { x: 0.12, y: 0.28 }, wood: { x: 0.19, y: 0.33 } },
  { id: 'ridge', names: ['朔风岭', '熏风岭'], centre: { x: 0.50, y: 0.08 }, wood: { x: 0.42, y: 0.11 } },
  { id: 'falcon', names: ['鹰回原', '雁归原'], centre: { x: 0.88, y: 0.28 }, wood: { x: 0.81, y: 0.33 } },
];
const GRASS_SEA = MapSkeletonDefSchema.parse({
  id: 'grass_sea',
  displayName: '草海',
  question: '草海好纵马。先绕袭敌城，还是护住自家的工场？',
  biome: 'steppe',
  lightPreset: 'dusk',
  sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128 }, { seats: 6, sizeTiles: 160, freeForAll: true }],
  symmetry: { kind: 'rotate', order: 2 },
  minSpawnPathTiles: 66,
  forestCover: 0,
  regions: [
    { id: 'home', kind: 'home', territoryNames: ['西风原', '东风原'], centre: { x: 0.18, y: 0.22 }, radiusTiles: 11, seatSlot: 0, seatCounts: [2] },
    { id: 'home_west', kind: 'home', territoryNames: ['西草甸', '东草甸'], centre: { x: 0.16, y: 0.33 }, radiusTiles: 11, seatSlot: 0, seatCounts: [4] },
    { id: 'home_north', kind: 'home', territoryNames: ['北马原', '南马原'], centre: { x: 0.36, y: 0.155 }, radiusTiles: 11, seatSlot: 1, seatCounts: [4] },
    ...GRASS_RING.map(({ id, names, centre }, seatSlot) => ({
      id: `home_${id}`, kind: 'home', territoryNames: names, centre, radiusTiles: 11, seatSlot, seatCounts: [6],
    })),
    { id: 'oak_wood', kind: 'hinterland', territoryNames: ['西橡林', '东橡林'], centre: { x: 0.30, y: 0.22 }, radiusTiles: 2, seatCounts: [6] },
    { id: 'steppe', kind: 'midfield', territoryNames: ['逐鹿原'], centre: { x: 0.50, y: 0.50 }, radiusTiles: 12 },
    { id: 'west_spring', kind: 'lake', territoryNames: ['雁栖泉', '沙鸥泉'], centre: { x: 0.34, y: 0.44 }, radiusTiles: 4, jitterTiles: 1 },
    { id: 'north_spring', kind: 'lake', territoryNames: ['月牙泉', '星落泉'], centre: { x: 0.58, y: 0.26 }, radiusTiles: 4, jitterTiles: 1 },
    { id: 'west_wood', kind: 'hinterland', territoryNames: ['西榆岛', '东榆岛'], centre: { x: 0.21, y: 0.58 }, radiusTiles: 2 },
    { id: 'north_wood', kind: 'hinterland', territoryNames: ['北桦岛', '南桦岛'], centre: { x: 0.42, y: 0.31 }, radiusTiles: 2 },
  ],
  sites: [
    { id: 'start', kind: 'start', candidates: [{ x: 0.18, y: 0.22 }], seatSlot: 0, seatCounts: [2] },
    { id: 'start_west', kind: 'start', candidates: [{ x: 0.16, y: 0.33 }], seatSlot: 0, seatCounts: [4] },
    { id: 'start_north', kind: 'start', candidates: [{ x: 0.36, y: 0.155 }], seatSlot: 1, seatCounts: [4] },
    ...GRASS_RING.flatMap(({ id, centre, wood }, seatSlot) => [
      { id: `start_${id}`, kind: 'start', candidates: [centre], seatSlot, seatCounts: [6] },
      { id: `home_wood_${id}`, kind: 'grove', candidates: [wood], radiusTiles: 5, seatCounts: [6],
        contents: [{ defId: 'oak_tree', count: { min: 8, max: 10 } }] },
    ]),
    {
      id: 'oak_wood', kind: 'grove', candidates: [{ x: 0.30, y: 0.22 }], radiusTiles: 6, seatCounts: [6],
      regionValue: 'core_resource', contents: [{ defId: 'oak_tree', count: { min: 12, max: 17 } }],
    },
    { id: 'home_wood', kind: 'grove', candidates: [{ x: 0.275, y: 0.14 }], radiusTiles: 5, seatCounts: [2], contents: [{ defId: 'oak_tree', count: { min: 7, max: 9 } }] },
    { id: 'home_wood_west', kind: 'grove', candidates: [{ x: 0.13, y: 0.20 }], radiusTiles: 6, seatCounts: [4], contents: [{ defId: 'oak_tree', count: { min: 8, max: 10 } }] },
    { id: 'home_wood_north', kind: 'grove', candidates: [{ x: 0.43, y: 0.12 }], radiusTiles: 6, seatCounts: [4], contents: [{ defId: 'oak_tree', count: { min: 8, max: 10 } }] },
    {
      id: 'west_wood', kind: 'grove', candidates: [{ x: 0.21, y: 0.58 }], radiusTiles: 7,
      regionValue: 'core_resource', contents: [{ defId: 'oak_tree', count: { min: 14, max: 18 } }],
    },
    {
      id: 'north_wood', kind: 'grove', radiusTiles: 6, regionValue: 'core_resource',
      candidates: [{ x: 0.42, y: 0.31 }, { x: 0.44, y: 0.30 }], contents: [{ defId: 'oak_tree', count: { min: 12, max: 17 } }],
    },
    {
      id: 'west_oasis', kind: 'oasis', candidates: [{ x: 0.34, y: 0.385 }], radiusTiles: 3,
      regionValue: 'core_resource', contents: [{ defId: 'berry_bush', count: { min: 4, max: 6 } }],
    },
    {
      id: 'north_oasis', kind: 'oasis', candidates: [{ x: 0.54, y: 0.277 }], radiusTiles: 3,
      regionValue: 'core_resource', contents: [{ defId: 'berry_bush', count: { min: 4, max: 6 } }],
    },
    {
      id: 'steppe_shrine', kind: 'sacred_site', candidates: [{ x: 0.50, y: 0.50 }], radiusTiles: 0,
      regionValue: 'sacred_site', contents: [{ defId: 'sacred_site', count: { min: 1, max: 1 } }],
    },
    {
      id: 'midfield_deer', kind: 'hunt', radiusTiles: 3, regionValue: 'core_resource',
      candidates: [{ x: 0.46, y: 0.45 }, { x: 0.49, y: 0.48 }, { x: 0.52, y: 0.43 }],
      contents: [{ defId: 'deer', count: { min: 4, max: 6 } }],
    },
    // The shared catalogue has roaming sheep and deer; desktop pasture horses are trained livestock.
    {
      id: 'midfield_flock', kind: 'pasture', radiusTiles: 3,
      candidates: [{ x: 0.37, y: 0.53 }, { x: 0.43, y: 0.59 }, { x: 0.46, y: 0.37 }],
      contents: [{ defId: 'wild_horse', count: { min: 3, max: 5 } }],
    },
  ],
});

// 长川王畿 (MAPS.md §5.5). The board grows across the march, not along it:
// a pair of seats at (36,48)/(108,96) keep a similar direct separation to Blackwood.
// The broad loop through pasture, market bank and grange is also buildable land.
const LONGWATER_DEMESNE = MapSkeletonDefSchema.parse({
  id: 'longwater_demesne',
  displayName: '长川王畿',
  question: '沿河经营第二座城，还是把兵力都压在王桥？',
  biome: 'riverlands',
  lightPreset: 'golden',
  sizes: [{ seats: 2, sizeTiles: 144 }],
  symmetry: { kind: 'rotate', order: 2 },
  minSpawnPathTiles: 80,
  forestCover: 26,
  regions: [
    { id: 'capital', kind: 'home', territoryNames: ['西京畿', '东京畿'], centre: { x: 0.25, y: 0.333 }, radiusTiles: 17, seatSlot: 0, exits: 3 },
    // Overlap the home belt instead of isolating each meadow behind an annulus of trees.
    { id: 'weald', kind: 'clearing', centre: { x: 0.124, y: 0.27 }, radiusTiles: 10, jitterTiles: 1 },
    { id: 'grange', kind: 'clearing', centre: { x: 0.204, y: 0.477 }, radiusTiles: 12, jitterTiles: 1 },
    { id: 'strand', kind: 'clearing', centre: { x: 0.376, y: 0.367 }, radiusTiles: 11 },
    { id: 'pasture', kind: 'clearing', territoryNames: ['鹿鸣原', '白草原'], centre: { x: 0.246, y: 0.14 }, radiusTiles: 13 },
    { id: 'wharf', kind: 'clearing', territoryNames: ['白帆埠', '风铃埠'], centre: { x: 0.384, y: 0.538 }, radiusTiles: 13 },
    { id: 'crown', kind: 'midfield', territoryNames: ['王桥'], centre: { x: 0.5, y: 0.5 }, radiusTiles: 14 },
    { id: 'headland', kind: 'plateau', centre: { x: 0.139, y: 0.659 }, radiusTiles: 9 },
    { id: 'backwater', kind: 'lake', centre: { x: 0.431, y: 0.294 }, radiusTiles: 6 },
  ],
  lines: [
    {
      id: 'longwater', kind: 'river', widthTiles: 7,
      points: [
        { x: 0.498, y: 0 }, { x: 0.43, y: 0.106 }, { x: 0.43, y: 0.239 }, { x: 0.46, y: 0.335 },
        { x: 0.5, y: 0.434 }, { x: 0.5, y: 0.566 },
        { x: 0.54, y: 0.665 }, { x: 0.57, y: 0.761 }, { x: 0.57, y: 0.894 }, { x: 0.502, y: 1 },
      ],
      gaps: [
        { at: 0.18, kind: 'ford', widthTiles: 9 },
        { at: 0.5, kind: 'bridge', widthTiles: 5 },
        { at: 0.82, kind: 'ford', widthTiles: 9 },
      ],
    },
    {
      id: 'royal_way', kind: 'road', widthTiles: 3,
      points: [{ x: 0.249, y: 0.356 }, { x: 0.348, y: 0.373 }, { x: 0.426, y: 0.50 }, { x: 0.50, y: 0.50 }],
    },
    {
      id: 'county_loop', kind: 'trail', widthTiles: 2, swayTiles: 1,
      points: [{ x: 0.244, y: 0.136 }, { x: 0.119, y: 0.278 }, { x: 0.202, y: 0.473 },
        { x: 0.362, y: 0.538 }, { x: 0.426, y: 0.5 }],
    },
    {
      id: 'drove', kind: 'trail', widthTiles: 2,
      points: [{ x: 0.25, y: 0.32 }, { x: 0.244, y: 0.136 }, { x: 0.37, y: 0.175 },
        { x: 0.517, y: 0.175 }, { x: 0.655, y: 0.316 }, { x: 0.648, y: 0.456 }],
    },
    { id: 'orchard_road', kind: 'trail', widthTiles: 2, points: [{ x: 0.249, y: 0.356 }, { x: 0.202, y: 0.473 }] },
  ],
  sites: [
    { id: 'seat', kind: 'start', candidates: [{ x: 0.25, y: 0.333 }], seatSlot: 0 },
    { id: 'drove_ford', kind: 'ford', candidates: [{ x: 0.43, y: 0.175 }], radiusTiles: 4, regionValue: 'trade_chokepoint' },
    { id: 'crown_gate', kind: 'pass', candidates: [{ x: 0.50, y: 0.50 }], radiusTiles: 0, regionValue: 'trade_chokepoint' },
    {
      id: 'factor', kind: 'market', candidates: [{ x: 0.394, y: 0.566 }], radiusTiles: 4, regionValue: 'neutral_city',
      contents: [{ defId: 'neutral_market', count: { min: 1, max: 1 } }],
    },
    {
      id: 'river_gold', kind: 'extra_gold', candidates: [{ x: 0.338, y: 0.10 }, { x: 0.175, y: 0.14 }],
      radiusTiles: 4, regionValue: 'rich_mine', contents: [{ defId: 'rich_gold_mine', count: { min: 1, max: 1 } }],
    },
    {
      id: 'cattle', kind: 'pasture', candidates: [{ x: 0.117, y: 0.461 }, { x: 0.252, y: 0.564 }],
      radiusTiles: 3, contents: [{ defId: 'sheep', count: { min: 2, max: 4 } }],
    },
    {
      id: 'old_shrine', kind: 'sacred_site', candidates: [{ x: 0.446, y: 0.456 }], radiusTiles: 2,
      regionValue: 'sacred_site', contents: [{ defId: 'sacred_site', count: { min: 1, max: 1 } }],
    },
  ],
});

// One crown per watershed, clockwise from the north. The ford towns sit off the
// outer road: claiming the next one means policing two banks, not just rushing
// the centre. The inner wheel crosses the same rivers by stone bridge instead.
const SIX_RIVERS = MapSkeletonDefSchema.parse({
  id: 'six_rivers',
  displayName: '六川原',
  question: '六水分境。先抢两岸商埠，还是越过内桥争中原？',
  biome: 'riverlands',
  lightPreset: 'dawn',
  sizes: [{ seats: 6, sizeTiles: 160, freeForAll: true }],
  symmetry: { kind: 'rotate', order: 6 },
  minSpawnPathTiles: 56,
  forestCover: 23,
  regions: [
    {
      // Keep an outer gold plot and its apron level in all six rotated copies.
      id: 'march', kind: 'home', centre: { x: 0.5, y: 0.123 }, seatSlot: 0, radiusTiles: 18, exits: 3,
      territoryNames: ['北辰原', '日出原', '青岚原', '朱明原', '落照原', '霜林原'],
    },
    {
      id: 'quay', kind: 'clearing', centre: { x: 0.635, y: 0.189 }, radiusTiles: 10,
      territoryNames: ['白芦渡', '东风埠', '鹭洲渡', '赤沙埠', '西津渡', '寒烟埠'],
    },
    { id: 'down', kind: 'hinterland', centre: { x: 0.465, y: 0.294 }, radiusTiles: 9 },
    { id: 'council', kind: 'midfield', centre: { x: 0.5, y: 0.5 }, radiusTiles: 15, territoryNames: ['会盟原'] },
  ],
  lines: [
    {
      id: 'tributary', kind: 'river', widthTiles: 6,
      points: [{ x: 0.55, y: 0.414 }, { x: 0.575, y: 0.361 }, { x: 0.631, y: 0.269 },
        { x: 0.669, y: 0.221 }, { x: 0.692, y: 0.158 }, { x: 0.746, y: 0.075 }],
      gaps: [{ at: 0.27, kind: 'bridge', widthTiles: 5 }, { at: 0.64, kind: 'ford', widthTiles: 8, slideTiles: 2 }],
    },
    {
      id: 'post_road', kind: 'road', widthTiles: 3,
      points: [{ x: 0.5, y: 0.158 }, { x: 0.487, y: 0.248 }, { x: 0.5, y: 0.272 }, { x: 0.5, y: 0.449 }],
    },
    {
      id: 'circuit', kind: 'road', widthTiles: 3,
      points: [{ x: 0.5, y: 0.272 }, { x: 0.554, y: 0.322 }, { x: 0.662, y: 0.322 }, { x: 0.697, y: 0.386 }],
    },
    {
      id: 'towpath', kind: 'trail', widthTiles: 3,
      points: [{ x: 0.53, y: 0.13 }, { x: 0.611, y: 0.218 }, { x: 0.628, y: 0.222 },
        { x: 0.719, y: 0.177 }, { x: 0.786, y: 0.282 }],
    },
  ],
  sites: [
    { id: 'seat', kind: 'start', candidates: [{ x: 0.5, y: 0.123 }], seatSlot: 0 },
    {
      id: 'quay_market', kind: 'market', candidates: [{ x: 0.623, y: 0.166 }], radiusTiles: 4,
      regionValue: 'neutral_city', contents: [{ defId: 'neutral_market', count: { min: 1, max: 1 } }],
    },
    {
      id: 'alluvial_gold', kind: 'extra_gold', candidates: [{ x: 0.463, y: 0.435 }, { x: 0.484, y: 0.423 }],
      radiusTiles: 3, regionValue: 'rich_mine', contents: [{ defId: 'rich_gold_mine', count: { min: 1, max: 1 } }],
    },
    {
      id: 'hill_herd', kind: 'pasture', candidates: [{ x: 0.456, y: 0.293 }, { x: 0.54, y: 0.273 }],
      radiusTiles: 3, contents: [{ defId: 'sheep', count: { min: 2, max: 4 } }],
    },
    {
      id: 'oath_stone', kind: 'sacred_site', candidates: [{ x: 0.5, y: 0.5 }], radiusTiles: 0,
      regionValue: 'sacred_site', contents: [{ defId: 'sacred_site', count: { min: 1, max: 1 } }],
    },
  ],
});

export const BASE_MAP_SKELETONS: MapSkeletonDef[] = [
  BLACKWOOD_PASS, TWIN_RIVER_CROSSINGS, GOLDEN_BASIN_HIGHLANDS, GRASS_SEA, LONGWATER_DEMESNE, SIX_RIVERS,
];
