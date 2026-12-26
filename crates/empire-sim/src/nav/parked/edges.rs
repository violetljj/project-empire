mod residents;

use std::cell::Cell;

use empire_contracts::generated::Vec2i;

use super::{ParkedArea, clear_sweep, sq};
use crate::math::{MILLI_TILE, milli_to_tile};

#[derive(Debug, PartialEq, Eq)]
pub(super) enum TerrainEdge {
    Clear,
    Blocked,
    BlockedNode,
}

/// Terrain and resident checks common to all eight edges out of one node.
pub(super) struct Neighborhood {
    x: i32,
    y: i32,
    pub(super) blocked: u8,
    long: bool,
    tiles: u16,
    sweep: bool,
}

impl Neighborhood {
    #[inline]
    pub(super) fn terrain_open(&self) -> bool {
        self.tiles == 0 && !self.sweep && !self.long
    }
}

/// A search often checks just a few tiles. Reset their validity without
/// touching the entire map. A new area always starts a new generation,
/// even when only the caller's excluded tiles changed.
#[derive(Default)]
pub(super) struct TileMasks {
    entries: Vec<Cell<(u16, u16)>>,
    generation: u16,
}

impl TileMasks {
    pub(super) fn begin(&mut self, tiles: usize) {
        if self.entries.len() < tiles {
            self.entries.resize_with(tiles, Cell::default);
        }
        self.generation = self.generation.wrapping_add(1);
        if self.generation == 0 {
            self.entries.fill(Cell::default());
            self.generation = 1;
        }
    }

    #[inline]
    fn get(&self, index: usize, compute: impl FnOnce() -> u16) -> u16 {
        let entry = &self.entries[index];
        let (generation, mask) = entry.get();
        if generation == self.generation {
            return mask;
        }
        let value = compute();
        entry.set((self.generation, value));
        value
    }
}

impl ParkedArea<'_> {
    #[inline]
    pub(super) fn neighborhood(&self, parent: &Vec2i, step: i32) -> Neighborhood {
        let radius = self.profile.radius;
        let margin = radius + step;
        let (x, y) = (milli_to_tile(parent.x), milli_to_tile(parent.y));
        let local_x = parent.x - x * MILLI_TILE;
        let local_y = parent.y - y * MILLI_TILE;
        let long = step > super::LATTICE_HALO;
        let blocked = if long {
            0
        } else {
            self.bucket(self.nav.index(x, y))
                .map_or(0, |ids| residents::blocked(self.discs, ids, parent, step))
        };
        if margin > MILLI_TILE {
            let pad = (margin + MILLI_TILE - 1) / MILLI_TILE;
            return Neighborhood {
                x,
                y,
                tiles: 0,
                blocked,
                long,
                sweep: (-pad..=pad).any(|j| (-pad..=pad).any(|i| !self.walkable(x + i, y + j))),
            };
        }
        let mask = self.lattice_mask(x, y);
        Neighborhood {
            x,
            y,
            long,
            blocked,
            tiles: if mask != 0 && radius > 0 {
                nearby(mask, local_x, local_y, margin, MILLI_TILE - margin)
            } else {
                0
            },
            sweep: radius == 0 && mask != 0,
        }
    }

    #[cfg(test)]
    pub(super) fn lattice_edge(
        &self,
        next: &Vec2i,
        parent: &Vec2i,
        near: &Neighborhood,
    ) -> TerrainEdge {
        let direction = ((next.x - parent.x).signum(), (next.y - parent.y).signum());
        let bit = super::lattice::STEPS
            .iter()
            .position(|&d| d == direction)
            .unwrap();
        if near.blocked & (1 << bit) != 0 {
            return TerrainEdge::Blocked;
        }
        self.terrain_edge(next, parent, near)
    }

    // For a short edge the lattice has already discarded blocked residents.
    // The rarer 500-step lane probes use the full segment test instead.
    pub(super) fn terrain_edge(
        &self,
        next: &Vec2i,
        parent: &Vec2i,
        near: &Neighborhood,
    ) -> TerrainEdge {
        if near.long && !self.clears_people(next, parent) {
            return TerrainEdge::Blocked;
        }
        let reach = i64::from(self.profile.radius).pow(2);
        let mut blocked_tiles = near.tiles;
        let mut sweep = near.sweep;
        while blocked_tiles != 0 {
            let bit = blocked_tiles.trailing_zeros() as i32;
            blocked_tiles &= blocked_tiles - 1;
            let (i, j) = (bit % 3 - 1, bit / 3 - 1);
            let left = (near.x + i) * MILLI_TILE;
            let top = (near.y + j) * MILLI_TILE;
            if sq(
                separation(next.x, next.x, left),
                separation(next.y, next.y, top),
            ) < reach
            {
                return TerrainEdge::BlockedNode;
            }
            sweep |= sq(
                separation(next.x.min(parent.x), next.x.max(parent.x), left),
                separation(next.y.min(parent.y), next.y.max(parent.y), top),
            ) < reach;
        }
        self.sweep_edge(next, parent, sweep)
    }

    fn walkable(&self, x: i32, y: i32) -> bool {
        let p = self.profile;
        self.nav.is_walkable(x, y, p.mask, p.team, p.excluded_tiles)
    }

    #[inline]
    fn lattice_mask(&self, x: i32, y: i32) -> u16 {
        self.lattice_tile_masks
            .get(self.nav.index(x, y), || self.compute_mask(x, y))
    }

    #[inline(never)]
    fn compute_mask(&self, x: i32, y: i32) -> u16 {
        let mut mask = 0;
        for j in -1..=1 {
            for i in -1..=1 {
                let bit = 1 << ((j + 1) * 3 + i + 1);
                if !self.walkable(x + i, y + j) {
                    mask |= bit;
                }
            }
        }
        mask
    }

    fn sweep_edge(&self, next: &Vec2i, parent: &Vec2i, sweep: bool) -> TerrainEdge {
        if sweep && !clear_sweep(self.nav, next, parent, self.profile) {
            TerrainEdge::Blocked
        } else {
            // The TS lattice proves these small edges against the tile mask. Bridge rails
            // are tested by the normal sweep for uncertain edges and for pulled turns.
            TerrainEdge::Clear
        }
    }
}

// Remove rows and columns outside the probe without reordering any bits.
// A point on a positive edge belongs to the next bucket; a tangent disc
// on the same edge doesn't penetrate the tile.
fn nearby(mut mask: u16, x: i32, y: i32, lo: i32, hi: i32) -> u16 {
    if x >= lo {
        mask &= !0b001_001_001;
    }
    if x <= hi {
        mask &= !0b100_100_100;
    }
    if y >= lo {
        mask &= !0b000_000_111;
    }
    if y <= hi {
        mask &= !0b111_000_000;
    }
    mask
}

fn separation(first: i32, last: i32, tile: i32) -> i32 {
    0.max(tile - last).max(first - tile - MILLI_TILE)
}

#[cfg(test)]
mod tests {
    use empire_contracts::{
        generated::MapBridgeStyle,
        map::{MapBridge, MapDocument, TerrainType},
    };

    use super::*;
    use crate::nav::{LAND, NavGrid, TravelProfile};

    #[test]
    fn tile_masks_never_survive_an_area_change_or_generation_wrap() {
        let mut masks = TileMasks::default();
        masks.begin(5);
        assert_eq!(masks.get(4, || 511), 511);
        assert_eq!(masks.get(4, || 0), 511);
        masks.begin(8);
        assert_eq!(masks.get(7, || 64), 64);
        assert_eq!(masks.get(4, || 1), 1);
        masks.generation = u16::MAX;
        masks.begin(2);
        assert_eq!(masks.get(1, || 2), 2);
        masks.begin(8);
        assert_eq!(masks.get(7, || 0), 0);
    }

    fn bridge() -> NavGrid {
        NavGrid::new(&MapDocument {
            format_version: 1,
            id: "parked-bridge".into(),
            name: "Parked bridge passage".into(),
            template_id: "open_plains".into(),
            seed: 216001,
            width: 80,
            height: 80,
            elevation: vec![0; 6400],
            terrain: vec![TerrainType::Grass; 6400],
            player_starts: Vec::new(),
            placements: Vec::new(),
            territory: None,
            bridges: Some(vec![MapBridge {
                id: "bridge_y_38_58".into(),
                style: MapBridgeStyle::Wood,
                start_tile_x: 58,
                start_tile_y: 38,
                end_tile_x: 58,
                end_tile_y: 44,
                width_tiles: 3,
                deck_height_offset: 0.0,
            }]),
            triggers: Vec::new(),
        })
    }

    #[test]
    fn parked_lattice_uses_the_ts_tile_proof_beside_bridge_rails() {
        let nav = bridge();
        let profile = TravelProfile {
            mask: LAND,
            team: Some(3),
            radius: 280,
            excluded_tiles: None,
        };
        let parent = Vec2i { x: 60140, y: 42420 };
        let next = Vec2i { x: 59980, y: 42420 };
        let mut masks = TileMasks::default();
        masks.begin((nav.width * nav.height) as usize);
        let area = ParkedArea {
            nav: &nav,
            profile,
            discs: &[],
            buckets: &[],
            lattice_tile_masks: &masks,
            bounds: (57000, 38000, 66000, 46000),
        };
        assert!(!area.clear(&next, &parent));
        assert!(matches!(
            area.lattice_edge(&next, &parent, &area.neighborhood(&parent, 160)),
            TerrainEdge::Clear
        ));
    }

    // Reproduce the previous per-edge margin checks, with no shortcut for
    // a common resident bucket. Blocked and BlockedNode are not equivalent.
    fn reference(area: &ParkedArea<'_>, parent: &Vec2i, step: i32) -> Neighborhood {
        let (x, y) = (milli_to_tile(parent.x), milli_to_tile(parent.y));
        let radius = area.profile.radius;
        let margin = radius + step;
        let pad = (margin + MILLI_TILE - 1) / MILLI_TILE;
        let mut old = Neighborhood {
            x,
            y,
            blocked: 0,
            long: true,
            tiles: 0,
            sweep: false,
        };
        let in_margin = |local: i32, offset: i32| match offset {
            -1 => local < margin,
            1 => local > MILLI_TILE - margin,
            _ => true,
        };
        for j in -pad..=pad {
            for i in -pad..=pad {
                if !area.walkable(x + i, y + j) {
                    if pad != 1 || radius == 0 {
                        old.sweep = true;
                    } else if in_margin(parent.x - x * MILLI_TILE, i)
                        && in_margin(parent.y - y * MILLI_TILE, j)
                    {
                        old.tiles |= 1 << ((j + 1) * 3 + i + 1);
                    }
                }
            }
        }
        old
    }

    #[test]
    fn all_eight_edges_match_independent_queries_on_tile_and_disc_boundaries() {
        use super::super::{Disc, ParkedPath};
        let mut nav = bridge();
        nav.stamp_obstacle(7, 8, 1, 2, 1, None);
        let excluded = std::collections::BTreeSet::from([nav.index(9, 7)]);
        let mut work = ParkedPath::default();
        work.discs.push(Disc {
            id: 2,
            x: 8750,
            y: 8700,
            radius: 420,
            radius_sq: 420 * 420,
            reachable_sq: 420 * 420,
        });
        let mut shortcuts = 0;
        for radius in [0, 280, 900] {
            work.index_discs(&nav);
            let area = ParkedArea {
                nav: &nav,
                profile: TravelProfile {
                    mask: LAND,
                    team: Some(1),
                    radius,
                    excluded_tiles: Some(&excluded),
                },
                discs: &work.discs,
                buckets: &work.buckets,
                lattice_tile_masks: &work.lattice_tile_masks,
                bounds: (0, 0, 79999, 79999),
            };
            for step in [40, 160, 500] {
                for x in [8000, 8039, 8040, 8160, 8320, 8440, 8700, 8840, 8999, 10500] {
                    for y in [8000, 8160, 8440, 8500, 8840, 8960, 8999] {
                        let parent = Vec2i { x, y };
                        let near = area.neighborhood(&parent, step);
                        let old = reference(&area, &parent, step);
                        for dx in -1..=1 {
                            for dy in -1..=1 {
                                if dx == 0 && dy == 0 {
                                    continue;
                                }
                                let next = Vec2i {
                                    x: x + dx * step,
                                    y: y + dy * step,
                                };
                                let edge = if near.blocked == 0 && near.terrain_open() {
                                    shortcuts += 1;
                                    TerrainEdge::Clear
                                } else {
                                    area.lattice_edge(&next, &parent, &near)
                                };
                                assert_eq!(edge, area.lattice_edge(&next, &parent, &old));
                            }
                        }
                    }
                }
            }
        }
        assert!(shortcuts > 0);
    }
}
