//! Long, walkable watersheds between the authored landmarks. Unlike rock
//! ribbons these are part of the playing surface, not movement blockers.
use super::{
    Board, Grid, Layout, noise_field,
    raster::{Point, ribbon},
};
use crate::math::SeededRng;
use empire_contracts::generated::{
    MapSkeletonDefBiome as Biome, SkeletonRegionKind as Region, SkeletonSiteKind as Site,
    TerrainType,
};

/// Centre, half-axis, transverse radius (all in thousandths of the map),
/// and elevation. Overlapping shoulders share a crest rather than adding.
struct Spur(Point, Point, i32, i32);

fn contours(biome: Biome, estuary: bool) -> &'static [Spur] {
    match biome {
        // Two corries descending to the pass, with the flanking trail
        // traversing the back of a much longer, lower spur.
        Biome::Forest => &[
            Spur((147, 376), (104, 79), 90, 5),
            Spur((261, 363), (68, 95), 64, 4),
            Spur((244, 485), (102, -86), 112, 4),
            Spur((375, 171), (90, 104), 89, 5),
            Spur((408, 282), (89, 12), 72, 4),
            Spur((494, 226), (100, -116), 104, 4),
            Spur((540, 339), (92, 68), 79, 5),
            Spur((292, 531), (63, 54), 66, 4),
            Spur((676, 202), (212, -83), 150, 5),
            Spur((774, 351), (87, 160), 107, 4),
        ],
        // The gold pan is a hollow in a tilted tableland; a split lip
        // stands above each entrance. Keep the low centre for the mines.
        Biome::GoldenHighland => &[
            Spur((155, 325), (110, 71), 103, 5),
            Spur((210, 641), (71, 142), 103, 5),
            Spur((393, 201), (191, -52), 144, 5),
            Spur((607, 249), (142, 78), 136, 5),
            Spur((734, 361), (96, 101), 88, 4),
            Spur((231, 149), (201, -109), 128, 5),
            Spur((109, 669), (34, -130), 86, 4),
            Spur((797, 137), (175, -76), 81, 3),
        ],
        // Long asymmetrical folds leave a diagonal galloping lane
        // between the springs. The western escarpment splits at its foot.
        Biome::Steppe => &[
            Spur((124, 389), (146, -56), 89, 4),
            Spur((355, 172), (154, -98), 106, 4),
            Spur((222, 581), (151, -53), 102, 5),
            Spur((443, 259), (106, -78), 87, 5),
            Spur((676, 265), (220, -86), 125, 5),
            Spur((466, 127), (227, -48), 87, 3),
            Spur((104, 766), (128, -116), 97, 3),
        ],
        // Wide valley around one axial river vs. a braided floodplain
        // between the two transverse arms.
        Biome::Riverlands if estuary => &[
            Spur((145, 314), (57, 108), 88, 5),
            Spur((250, 474), (99, 40), 85, 4),
            Spur((376, 401), (101, 95), 82, 5),
            Spur((318, 559), (32, -129), 67, 4),
            Spur((235, 629), (143, -49), 106, 5),
            Spur((312, 228), (-98, 69), 81, 5),
            Spur((170, 145), (201, -83), 79, 3),
            Spur((241, 789), (161, -34), 118, 4),
        ],
        Biome::Riverlands => &[
            Spur((134, 94), (118, 58), 96, 5),
            Spur((443, 96), (103, 98), 74, 4),
            Spur((248, 482), (150, 41), 96, 5),
            Spur((141, 408), (152, -21), 76, 4),
            Spur((618, 184), (179, 61), 107, 5),
            Spur((518, 215), (65, 89), 72, 4),
            Spur((874, 205), (107, 138), 112, 5),
        ],
        _ => &[],
    }
}

impl Spur {
    fn level(&self, p: Point, drift: i32) -> i32 {
        let &Spur((cx, cy), (ax, ay), radius, height) = self;
        let (x, y) = (p.0 - cx, p.1 - cy);
        let len2 = ax * ax + ay * ay;
        let along = (x * ax + y * ay) * 100 / len2;
        if along.abs() > 100 {
            return 1;
        }
        let cross = (x * ay - y * ax) * 100 / len2.isqrt();
        // Bend the tip and vary the windward flank without consuming
        // a single draw from the layout/forest stream.
        let side = (cross - drift * along - along * along / 3) / radius;
        // Broad summits, with the saddle carried along the axis and a
        // steeper lee side. Keep the ends tapered rather than pill-shaped.
        let d = along * along + side * side;
        if d >= 10000 {
            1
        } else {
            let fall = (d.isqrt() - 13).max(0);
            height - fall * (height - 1) / 87
        }
    }
}

pub(super) fn raise(b: &mut Board, biome: Biome, layout: &Layout, orbit: &Grid<i32>) {
    let estuary = layout.regions.iter().any(|r| r.kind == Region::Plateau);
    let profile = contours(biome, estuary);
    // Reserve *connected* manoeuvre space before capping the shoulders.
    // Grass Sea has an open central ride between the four springs; the
    // pass has a level muster field and Twin Rivers a low alluvial bar.
    // The basin floor and the estuary already have large authored flats.
    let plain: Option<(i32, i32, i32)> = match biome {
        Biome::Steppe => Some((205, -86, 130)),
        Biome::Forest => Some((98, -101, 77)),
        Biome::Riverlands if !estuary => Some((158, 23, 92)),
        _ => None,
    };
    if profile.is_empty() {
        return;
    }
    let n = b.w * b.h;
    let mut crests = Grid::new(n, 1);
    let mut locked = Grid::new(n, false);
    let drift = (b.seed.rem_euclid(39) as i32) - 19;
    // Distort the drainage lines, not the altitude. A separate stream
    // leaves the placement draws alone; the orbit reduction mirrors the
    // entire shoulder, including each bend, on the rival side.
    let mut weather = SeededRng::new(b.seed as u32).fork(37);
    let east = noise_field(b.w, b.h, 7, &mut weather);
    let south = noise_field(b.w, b.h, 9, &mut weather);
    for i in 0..n {
        let tile = (i % b.w, i / b.w);
        let p = (
            (tile.0 * 1000 + 500) / b.w + (east[i] - 128) / 5,
            (tile.1 * 1000 + 500) / b.h + (south[i] - 128) / 5,
        );
        let key = orbit[i];
        for s in profile {
            crests[key] = crests[key].max(s.level(p, drift));
        }
        let flat = plain.is_some_and(|(dx, dy, radius)| {
            let (x, y) = (p.0 - 500, p.1 - 500);
            let along = (x * dx + y * dy) * 100 / (dx * dx + dy * dy);
            let cross = (x * dy - y * dx) * 100 / ((dx * dx + dy * dy).isqrt() * radius);
            along * along + cross * cross <= 10000
        });
        locked[key] |= flat
            || b.elevation[i] != 1
            || b.bridge_deck[i]
            || b.terrain[i] == TerrainType::Rock
            || b.blocked[i]
            || layout.regions.iter().any(|r| {
                // Keep the full authored catchment: the outer stone and
                // herd plots each need a flat harvesting apron as well.
                (r.kind == Region::Home || r.elevation.is_some()) && r.contains(tile)
            });
    }

    grade(b, layout, orbit, crests, locked);
}

pub(super) fn grade(
    b: &mut Board,
    layout: &Layout,
    orbit: &Grid<i32>,
    mut crests: Grid<i32>,
    mut locked: Grid<bool>,
) {
    let n = b.w * b.h;
    // An oasis is a level growing plot, including the one-cell collar
    // sampled by habitat_score. Market and shrine footprints stay level too.
    for site in &layout.sites {
        if matches!(
            site.kind,
            Site::Oasis | Site::Market | Site::SacredSite | Site::Harbour
        ) {
            ribbon(b.w, site.point, site.point, 2 * (site.radius + 1), |i| {
                locked[orbit[i]] = true;
            });
        }
    }

    // Keep one flat tile along every waterline and through the bridgeheads.
    // Apply the same exclusion to all images even on a jittered draw.
    for i in 0..n {
        // Cliff detection uses the original two-band drop, not a tile
        // flag. Never let a new shoulder turn solid rock into a shortcut.
        if b.terrain[i] == TerrainType::Rock {
            for j in b.neighbors(i) {
                if b.elevation[i] - b.elevation[j] >= 2 {
                    let limit = &mut crests[orbit[j]];
                    *limit = (*limit).min(b.elevation[i] - 2);
                }
            }
        }
        if matches!(
            b.terrain[i],
            TerrainType::DeepWater | TerrainType::ShallowWater
        ) || b.bridge_deck[i]
        {
            for j in ring(b.w, b.h, i) {
                locked[orbit[j]] = true;
            }
        }
    }

    // Intersect the proposed contours with the approach from every lower
    // neighbour, including diagonals. The ascending sweep only propagates
    // completed lower levels; neither scan order nor side gets priority.
    let mut raised = b.elevation.0.clone();
    for i in 0..n {
        if !locked[orbit[i]] {
            raised[i as usize] = crests[orbit[i]];
        }
    }
    for level in 0..=3 {
        for i in 0..n {
            if raised[i as usize] == level {
                for j in ring(b.w, b.h, i) {
                    let top = &mut raised[j as usize];
                    *top = (*top).min((level + 1).max(b.elevation[j]));
                }
            }
        }
    }
    b.elevation.0 = raised;
}

fn ring(w: i32, h: i32, tile: i32) -> impl Iterator<Item = i32> {
    let (x, y) = (tile % w, tile / w);
    ((y - 1).max(0)..=(y + 1).min(h - 1))
        .flat_map(move |v| ((x - 1).max(0)..=(x + 1).min(w - 1)).map(move |u| v * w + u))
}
