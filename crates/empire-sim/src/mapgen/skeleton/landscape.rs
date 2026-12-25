//! Draw the skeleton before planting. The reserved corridors belong to the
//! terrain, so resource placement cannot close a narrow pass afterwards.
mod blackwood;
mod cliffs;
mod dressing;
mod raster;
mod relief;
mod routes;
mod terrain;
#[cfg(test)]
mod tests;
#[cfg(test)]
pub(super) use tests::assert_cliff_and_dressing;

use super::super::{Board, Grid, MapError, noise_field, roads::paint_road_tile};
use super::layout::{Layout, transform_tile};
use crate::math::SeededRng;
pub(crate) use cliffs::stamp_cliffs;
pub use dressing::{Decoration, DecorationKind, decorations};
use empire_contracts::generated::{MapSkeletonDef, TerrainType::*};
use std::cmp::Reverse;

pub(super) struct Landscape {
    claimed: Grid<bool>,
    roads: Grid<bool>,
    ridge: Grid<bool>,
    wall: Grid<bool>,
    belt: Grid<bool>,
    orbit: Grid<i32>,
}

pub(super) fn prepare(
    b: &mut Board,
    def: &MapSkeletonDef,
    layout: &mut Layout,
    competitive: bool,
    rng: &mut SeededRng,
) -> Result<Landscape, MapError> {
    let n = b.w * b.h;
    let mut terrain = Landscape {
        claimed: Grid::new(n, false),
        roads: Grid::new(n, false),
        ridge: Grid::new(n, false),
        wall: Grid::new(n, false),
        belt: Grid::new(n, false),
        orbit: Grid::new(n, 0),
    };
    for i in 0..n {
        terrain.orbit[i] = (0..layout.cells)
            .map(|c| transform_tile(def.symmetry.kind, layout.cells, c, b.w, (i % b.w, i / b.w)))
            .filter(|&(x, y)| (0..b.w).contains(&x) && (0..b.h).contains(&y))
            .map(|(x, y)| y * b.w + x)
            .min()
            .unwrap_or(i);
    }
    terrain.paint_regions(b, layout);
    let habitat = if def.id == "blackwood_pass" {
        if layout.cells != 2
            || def.symmetry.kind != empire_contracts::generated::MapSkeletonDefSymmetryKind::Rotate
        {
            return Err(MapError::Invalid(
                "Blackwood needs two opposed cells".into(),
            ));
        }
        Some(blackwood::generate(b, layout, &mut terrain, rng)?)
    } else {
        terrain.paint_lines(b, layout)?;
        relief::raise(b, def.biome, layout, &terrain.orbit);
        None
    };
    terrain.ridge = cliffs::cliff_tiles(b.w, b.h, &b.terrain.0, &b.elevation.0);
    for i in 0..n {
        if terrain.ridge[i] {
            if b.blocked[i] {
                return Err(MapError::Layout(
                    "cliff intersects a town centre footprint".into(),
                ));
            }
            b.blocked[i] = true;
            b.protected[i] = true;
        }
    }
    terrain.reserve_routes(b, layout)?;
    terrain.plant(b, def.forest_cover, competitive, habitat.as_ref(), rng)?;
    Ok(terrain)
}

impl Landscape {
    fn plant(
        &self,
        b: &mut Board,
        cover: i32,
        competitive: bool,
        habitat: Option<&blackwood::Habitat>,
        rng: &mut SeededRng,
    ) -> Result<(), MapError> {
        let n = b.w * b.h;
        let coarse = noise_field(b.w, b.h, 8, rng);
        let detail = noise_field(b.w, b.h, 3, rng);
        let mut eligible = Grid::new(n, true);
        let mut soil = Vec::with_capacity(n as usize);
        for i in 0..n {
            let free = !self.claimed[i]
                && !b.reserved[i]
                && !b.occupied[i]
                && !b.blocked[i]
                && matches!(b.terrain[i], Grass | Meadow | Snow)
                && b.habitat_score("pine_tree", i) >= 0;
            if !free {
                eligible[if competitive { self.orbit[i] } else { i }] = false;
            }
        }
        for i in 0..n {
            if self.wall[i] && !self.ridge[i] && !self.roads[i] && !b.bridge_deck[i] {
                let placed = b.place("pine_tree", i % b.w, i / b.w, true, false);
                if !placed {
                    return Err(MapError::Layout(format!(
                        "forest wall intersects a reserved footprint at {:?}",
                        (i % b.w, i / b.w)
                    )));
                }
                b.woodland[i] = 1;
                continue;
            }
            if !eligible[if competitive { self.orbit[i] } else { i }] {
                continue;
            }
            let k = self.orbit[i];
            let score = habitat.map_or(3 * coarse[k], |h| 2 * coarse[k] + h.stand(k, detail[k]).0)
                + detail[k]
                + if self.belt[i] { 1200 } else { 0 };
            soil.push((Reverse(score), k, i));
        }
        soil.sort_unstable();
        let goal = (soil.len() * cover as usize + 50) / 100;
        // A tie at the cut is a single symmetry orbit (usually two tiles).
        let cutoff = goal
            .checked_sub(1)
            .and_then(|n| soil.get(n))
            .map(|a| (a.0, a.1));
        for (rank, k, i) in soil {
            if cutoff.is_none_or(|cutoff| (rank, k) > cutoff) {
                break;
            }
            let (kind, tree) = if habitat.map_or(detail[k] > 156, |h| h.stand(k, detail[k]).1) {
                (2, "oak_tree")
            } else {
                (1, "pine_tree")
            };
            if b.place(tree, i % b.w, i / b.w, false, false) {
                b.woodland[i] = kind;
            }
        }
        Ok(())
    }

    pub(super) fn finish_routes(&self, b: &mut Board) -> Result<(), MapError> {
        for i in 0..b.w * b.h {
            if self.roads[i] && !b.blocked[i] {
                paint_road_tile(b, i);
            } else if self.roads[i] && b.occupied[i] {
                return Err(MapError::Layout(format!(
                    "blocked road at ({},{})",
                    i % b.w,
                    i / b.w
                )));
            }
        }
        Ok(())
    }

    pub(super) fn decorate(&self, b: &mut Board, rng: &mut SeededRng) {
        // Base content has no freestanding cosmetic prop entities. Rock flecks and
        // sunlit meadow at the forest edge use existing renderable ground materials.
        let flecks = noise_field(b.w, b.h, 3, rng);
        for i in 0..b.w * b.h {
            if self.claimed[i] || b.occupied[i] || b.reserved[i] || b.terrain[i] != Grass {
                continue;
            }
            let fleck = flecks[self.orbit[i]];
            if fleck > 204 && b.neighbors(i).any(|n| b.woodland[n] > 0) {
                b.terrain[i] = Meadow;
            } else if fleck < 54 && b.neighbors(i).any(|n| self.ridge[n] || self.wall[n]) {
                b.terrain[i] = Rock;
            }
        }
    }
}
