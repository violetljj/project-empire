//! Long, walkable watersheds between the authored landmarks. Unlike rock
//! ribbons these are part of the playing surface, not movement blockers.
use super::{Board, Grid, Layout, raster::Point};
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
            Spur((258, 460), (148, -130), 114, 3),
            Spur((237, 357), (88, 161), 94, 3),
            Spur((475, 238), (75, -116), 112, 3),
            Spur((539, 342), (117, 84), 77, 3),
            Spur((676, 202), (212, -83), 150, 4),
            Spur((773, 296), (89, 131), 84, 3),
        ],
        // The gold pan is a hollow in a tilted tableland; a split lip
        // stands above each entrance. Keep the low centre for the mines.
        Biome::GoldenHighland => &[
            Spur((238, 439), (47, -227), 130, 4),
            Spur((393, 243), (203, -66), 127, 4),
            Spur((616, 250), (162, 78), 132, 4),
            Spur((711, 365), (88, 112), 81, 3),
            Spur((215, 186), (201, -109), 128, 4),
            Spur((797, 137), (175, -76), 81, 3),
        ],
        // Long asymmetrical folds leave a diagonal galloping lane
        // between the springs. The western escarpment splits at its foot.
        Biome::Steppe => &[
            Spur((293, 555), (203, -103), 106, 4),
            Spur((230, 494), (152, -111), 63, 3),
            Spur((425, 339), (132, -134), 69, 3),
            Spur((676, 265), (209, -81), 119, 4),
            Spur((466, 127), (227, -48), 87, 3),
            Spur((104, 766), (128, -116), 97, 3),
        ],
        // Wide valley around one axial river vs. a braided floodplain
        // between the two transverse arms.
        Biome::Riverlands if estuary => &[
            Spur((393, 447), (102, 38), 89, 4),
            Spur((337, 552), (26, -137), 65, 3),
            Spur((235, 629), (143, -49), 106, 4),
            Spur((314, 209), (-97, 78), 76, 3),
            Spur((170, 145), (201, -83), 79, 3),
            Spur((241, 789), (161, -34), 118, 4),
        ],
        Biome::Riverlands => &[
            Spur((344, 460), (154, 47), 96, 4),
            Spur((224, 404), (151, -13), 67, 3),
            Spur((646, 203), (181, 58), 95, 4),
            Spur((527, 174), (71, 106), 58, 3),
            Spur((883, 228), (107, 112), 77, 3),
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
        let d = along * along + side * side;
        if d >= 10000 {
            1
        } else {
            height - d.isqrt() * (height - 1) / 100
        }
    }
}

pub(super) fn raise(b: &mut Board, biome: Biome, layout: &Layout, orbit: &Grid<i32>) {
    let profile = contours(
        biome,
        layout.regions.iter().any(|r| r.kind == Region::Plateau),
    );
    if profile.is_empty() {
        return;
    }
    let n = b.w * b.h;
    let mut crests = Grid::new(n, 1);
    let mut locked = Grid::new(n, false);
    let drift = (b.seed.rem_euclid(39) as i32) - 19;
    for i in 0..n {
        let p = ((i % b.w * 1000 + 500) / b.w, (i / b.w * 1000 + 500) / b.h);
        let key = orbit[i];
        for s in profile {
            crests[key] = crests[key].max(s.level(p, drift));
        }
        locked[key] |= b.elevation[i] != 1
            || b.bridge_deck[i]
            || b.terrain[i] == TerrainType::Rock
            || b.blocked[i]
            || layout.regions.iter().any(|r| {
                (r.kind == Region::Home || r.elevation.is_some()) && r.contains((i % b.w, i / b.w))
            });
    }

    // An oasis is a level growing plot, including the one-cell collar
    // sampled by habitat_score. Market and shrine footprints stay level too.
    for site in &layout.sites {
        if matches!(
            site.kind,
            Site::Oasis | Site::Market | Site::SacredSite | Site::Harbour
        ) {
            super::raster::ribbon(b.w, site.point, site.point, 2 * (site.radius + 1), |i| {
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
    for level in 0..=2 {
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
