//! Long, walkable watersheds between the authored landmarks. Unlike rock
//! ribbons these are part of the playing surface, not movement blockers.
use super::{
    Board, Grid, Layout, noise_field,
    raster::{Point, ribbon, squared},
};
use crate::math::SeededRng;
use empire_contracts::generated::{
    MapSkeletonDefBiome as Biome, SkeletonGapKind as Gap, SkeletonLineKind as Line,
    SkeletonRegionKind as Region, SkeletonSiteKind as Site, TerrainType,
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

// Distance along each wall (percent from the outer tip to the pass),
// and half-breadth in quarter tiles. The front and back have different
// watersheds. Their ribs lean away from the notches between them.
fn escarpment(flank: usize, front: bool, t: i32, depth: i32) -> bool {
    let (knots, lean): (&[(i32, i32)], i32) = match (flank, front) {
        (0, true) => (
            &[
                (0, 8),
                (18, 21),
                (25, 20),
                (39, 4),
                (46, 4),
                (63, 16),
                (76, 8),
            ],
            1,
        ),
        (1, true) => (
            &[
                (0, 8),
                (15, 5),
                (31, 15),
                (42, 21),
                (50, 19),
                (64, 4),
                (76, 8),
            ],
            -1,
        ),
        (0, false) => (
            &[
                (0, 8),
                (18, 4),
                (32, 9),
                (40, 17),
                (48, 16),
                (66, 4),
                (76, 8),
            ],
            -1,
        ),
        _ => (
            &[
                (0, 8),
                (16, 15),
                (25, 14),
                (38, 4),
                (49, 5),
                (59, 15),
                (76, 8),
            ],
            1,
        ),
    };
    let u = (t - lean * (depth - 8).max(0)).clamp(0, 76);
    for pair in knots.windows(2) {
        let ((a, left), (z, right)) = (pair[0], pair[1]);
        if u <= z {
            return depth * (z - a) <= left * (z - u) + right * (u - a);
        }
    }
    false
}

// A boundary tile may switch sides only when both rock and open ground
// still form one cardinally connected arc around it. In particular this
// cannot cut the wall, join its two arms or close a pocket in a valley.
fn simple_edge(b: &Board, i: i32) -> bool {
    let w = b.w;
    let rock =
        [1, 1 + w, w, w - 1, -1, -1 - w, -w, 1 - w].map(|d| b.terrain[i + d] == TerrainType::Rock);
    let mut changes = 0;
    for j in 0..8 {
        changes += i32::from(rock[j] != rock[(j + 1) % 8]);
    }
    let sides = [rock[0], rock[2], rock[4], rock[6]];
    changes == 2 && sides.contains(&true) && sides.contains(&false)
}

fn shape_pass(b: &mut Board, layout: &Layout, orbit: &Grid<i32>) {
    // A paired, open-ended ridge with one central gateway. Closed rings,
    // other symmetries and any more complicated authored barriers stay put.
    let Some(wall) = layout
        .lines
        .iter()
        .find(|l| l.kind == Line::Ridge && l.cell == 0)
    else {
        return;
    };
    let (&[a, mid, z], [gate]) = (wall.points.as_slice(), wall.gaps.as_slice()) else {
        return;
    };
    if layout.cells != 2
        || wall.width != 4
        || gate.kind != Gap::Pass
        || squared(mid, gate.centre) > 4
    {
        return;
    }
    let n = b.w * b.h;
    let mut keep = Grid::new(n, false);
    for start in &layout.starts {
        let p = (start.tile_x, start.tile_y);
        // Outermost starting mine plus its harvesting apron.
        ribbon(b.w, p, p, 48, |i| keep[orbit[i]] = true);
    }
    for site in &layout.sites {
        ribbon(b.w, site.point, site.point, 2 * site.radius + 2, |i| {
            keep[orbit[i]] = true;
        });
    }
    for line in &layout.lines {
        if line.kind != Line::Ridge {
            for e in line.points.windows(2) {
                ribbon(b.w, e[0], e[1], line.width + 3, |i| keep[orbit[i]] = true);
            }
        }
        for gap in &line.gaps {
            ribbon(b.w, gap.centre, gap.centre, gap.width + 5, |i| {
                keep[orbit[i]] = true
            });
        }
    }
    let mut edits = Vec::new();
    for (flank, tip) in [a, z].into_iter().enumerate() {
        let (dx, dy) = (mid.0 - tip.0, mid.1 - tip.1);
        let len2 = squared(tip, mid);
        if len2 < 12 * 12 {
            continue;
        }
        let len = len2.isqrt();
        for i in 0..n {
            let p = (i % b.w, i / b.w);
            let (x, y) = (p.0 - tip.0, p.1 - tip.1);
            let t = (x * dx + y * dy) * 100 / len2;
            let cross = y * dx - x * dy;
            let depth = (4 * cross.abs() + len / 2) / len;
            if !(1..76).contains(&t) || !(5..=21).contains(&depth) {
                continue;
            }
            let j = n - 1 - i;
            if orbit[i] != orbit[j]
                || keep[orbit[i]]
                || p.0 == 0
                || p.0 == b.w - 1
                || p.1 == 0
                || p.1 == b.h - 1
            {
                continue;
            }
            let solid = escarpment(flank, (cross > 0) == (flank == 0), t, depth);
            let eligible = |k| match (b.terrain[k], b.elevation[k]) {
                (TerrainType::Grass | TerrainType::Meadow, 1) => solid,
                (TerrainType::Rock, 4) => !solid,
                _ => false,
            };
            if eligible(i) && eligible(j) {
                edits.push((i, j, solid));
            }
        }
    }
    // Grow from the continuous spine; never leave detached rock at a toe.
    loop {
        let count = edits.len();
        edits.retain(|&(i, j, solid)| {
            if !simple_edge(b, i) || !simple_edge(b, j) {
                return true;
            }
            for k in [i, j] {
                b.terrain[k] = if solid {
                    TerrainType::Rock
                } else {
                    TerrainType::Grass
                };
                b.elevation[k] = if solid { 4 } else { 1 };
            }
            false
        });
        if edits.len() == count {
            break;
        }
    }
}

pub(super) fn raise(b: &mut Board, biome: Biome, layout: &Layout, orbit: &Grid<i32>) {
    if biome == Biome::Forest {
        shape_pass(b, layout, orbit);
    }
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
