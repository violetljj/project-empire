//! Blackwood: build the catchment first, then find routes through it.
//! The common skeleton supplies the land grants and gateway, NOT the
//! alignment of the ridges or the paths between the grants.
mod divide;
mod survey;

use super::{
    Board, Grid, Landscape, Layout, MapError, SeededRng, noise_field,
    raster::{Point, ribbon, squared},
    relief,
};
use empire_contracts::generated::{
    SkeletonGapKind as Gap, SkeletonLineKind as Line, SkeletonRegionKind as Region,
    TerrainType::{Grass, Meadow, Rock},
};

pub(super) struct Habitat {
    moisture: Grid<i32>,
    exposure: Grid<i32>,
}

impl Habitat {
    pub(super) fn stand(&self, i: i32, grain: i32) -> (i32, bool) {
        let wet = self.moisture[i];
        let exposed = self.exposure[i];
        // Coherent broadleaf stands on moist valley floors; rough, thin
        // ground at the tree line carries smaller islands of pine.
        (wet - 2 * exposed, wet + grain - exposed > 257)
    }
}

// Keep grants and opening aprons on both sides, including in casual
// play where only one player may actually have drawn the resource.
fn grants(b: &Board, layout: &Layout, orbit: &Grid<i32>) -> Grid<bool> {
    let mut keep = Grid::new(b.w * b.h, false);
    let mut protect = |p, r| ribbon(b.w, p, p, 2 * r, |i| keep[orbit[i]] = true);
    for start in &layout.starts {
        protect((start.tile_x, start.tile_y), 16);
    }
    for site in &layout.sites {
        protect(site.point, site.radius + 1);
    }
    for region in &layout.regions {
        if region.kind == Region::Home || region.kind == Region::Clearing {
            protect(region.centre, region.radius + 1);
        }
    }
    for l in &layout.lines {
        if matches!(l.kind, Line::Road | Line::Trail) {
            protect(l.points[0], 2);
            protect(*l.points.last().expect("resolved line"), 2);
            for g in &l.gaps {
                protect(g.centre, 2);
            }
        }
    }
    keep
}

// A cut through a spur can leave single-cell skerries. Discard them before
// defining movement obstacles; never make the renderer guess what blocks.
fn bedrock(b: &mut Board, mut mask: Grid<bool>) {
    for i in 0..b.w * b.h {
        if !mask[i] {
            continue;
        }
        let mut cells = vec![i];
        mask[i] = false;
        let mut cursor = 0;
        while let Some(&j) = cells.get(cursor) {
            for k in b.neighbors(j) {
                if mask[k] {
                    mask[k] = false;
                    cells.push(k);
                }
            }
            cursor += 1;
        }
        if cells.len() >= 16 {
            for k in cells {
                b.terrain[k] = Rock;
                b.elevation[k] = 4;
            }
        }
    }
}

pub(super) fn generate(
    b: &mut Board,
    layout: &mut Layout,
    land: &mut Landscape,
    rng: &mut SeededRng,
) -> Result<Habitat, MapError> {
    let n = b.w;
    let area = n * n;
    let orbit = &land.orbit;
    let (pass, breadth) = layout
        .lines
        .iter()
        .filter(|l| l.cell == 0 && l.kind == Line::Ridge)
        .find_map(|l| {
            l.gaps
                .iter()
                .find(|g| g.kind == Gap::Pass)
                .map(|g| (g, l.width))
        })
        .ok_or_else(|| MapError::Invalid("Blackwood needs a stone pass".into()))?;
    let gate = pass.centre;
    let outer = layout
        .lines
        .iter()
        .filter(|l| l.cell == 0 && l.kind == Line::Trail)
        .count()
        >= 2;
    let unit = |a: i32| (a * 1000 + 500) / n;
    let mut geology = rng.fork(83);
    let divide = divide::Divide::grow(&mut geology, (unit(gate.0), unit(gate.1)), outer);
    let warp = noise_field(n, n, 6, &mut geology);
    let shear = noise_field(n, n, 8, &mut geology);
    let grit = noise_field(n, n, 3, &mut geology);
    let mut rain = noise_field(n, n, 9, &mut geology);
    let keep = grants(b, layout, orbit);
    let mut mask = Grid::new(area, false);
    let mut depth = Grid::new(area, -1000);
    let mut heights = Grid::new(area, 1);
    let mut locked = Grid::new(area, false);
    let mut exposure = Grid::new(area, 0);
    for i in 0..area {
        let k = orbit[i];
        if k != i {
            continue;
        }
        let j = area - 1 - i;
        let (x, y) = (i % n, i / n);
        // Odd displacement, even rainfall: no crease where the orbit
        // representative switches from the north to the south.
        let p = (
            unit(x) + (warp[i] - warp[j]) / 10,
            unit(y) + (shear[i] - shear[j]) / 10,
        );
        rain[k] = (rain[i] + rain[j]) / 2;
        let grit_delta = (grit[i] + grit[j] - 256) / 2;
        let d = divide.depth(p).max(divide.depth((1000 - p.0, 1000 - p.1)))
            + grit_delta / 10
            + 5 * (breadth - 4);
        let middle = squared((unit(x), unit(y)), (500, 500)).isqrt();
        let channel = (x - y - gate.0 + gate.1).abs();
        let open = 2 * channel * channel <= pass.width.pow(2);
        let floor = middle < 82 || open && squared((x, y), gate) < 64;
        let rock = d >= 0 && !keep[k] && !open && middle > 107;
        let drift = (rain[k] - 128) / 2 + grit_delta / 6;
        // The high bench lies some distance below the ice. The inner
        // trough is filled by scree, the outer one drains to meadow.
        let bench = (146 - (d + 42).abs() + drift).clamp(0, 144);
        let high = 1 + bench / 34;
        for t in [i, j] {
            depth[t] = d;
            heights[t] = high;
            mask[t] = rock;
        }
        exposure[k] = (d + 73).clamp(0, 95) + high * 8;
        locked[k] = floor
            || b.elevation[i] != 1
            || b.elevation[j] != 1
            || layout.regions.iter().any(|r| {
                r.kind == Region::Home && (r.contains((x, y)) || r.contains((n - 1 - x, n - 1 - y)))
            });
    }
    bedrock(b, mask);
    survey::chart(b, layout, gate, &depth, &heights, &mut rng.fork(84))?;
    for i in 0..area {
        if b.terrain[i] == Rock {
            locked[orbit[i]] = true;
            land.claimed[i] = true;
        }
    }
    // Cut a low winding thalweg along the survey, with a broken shoulder
    // outside the reserved road rather than a second parallel dirt stroke.
    for l in layout
        .lines
        .iter()
        .filter(|l| l.cell == 0 && matches!(l.kind, Line::Road | Line::Trail))
    {
        let road = l.kind == Line::Road;
        for pair in l.points.windows(2) {
            ribbon(n, pair[0], pair[1], l.width + 4, |i| {
                let k = orbit[i];
                heights[k] = heights[k].min(if road { 2 } else { 3 });
                if rain[k] + grit[k] > 246 {
                    for t in [k, area - 1 - k] {
                        if b.terrain[t] == Grass {
                            b.terrain[t] = Meadow;
                            land.claimed[t] = true;
                        }
                    }
                }
            });
            ribbon(n, pair[0], pair[1], l.width, |i| {
                let k = orbit[i];
                heights[k] = heights[k].min(if road { 1 } else { 2 });
            });
        }
    }
    relief::grade(b, layout, orbit, heights, locked);
    Ok(Habitat {
        moisture: rain,
        exposure,
    })
}
