use empire_contracts::generated::Vec2i;

use super::{ParkedArea, clear_sweep, sq};
use crate::math::{MILLI_TILE, milli_to_tile};

pub(super) enum TerrainEdge {
    Clear,
    Blocked,
    BlockedNode,
}

impl ParkedArea<'_> {
    pub(super) fn lattice_edge(&self, next: &Vec2i, parent: &Vec2i, step: i32) -> TerrainEdge {
        if !self.clears_people(next, parent) {
            return TerrainEdge::Blocked;
        }
        let radius = self.profile.radius;
        let margin = radius + step;
        let pad = (margin + MILLI_TILE - 1) / MILLI_TILE;
        let (x, y) = (milli_to_tile(parent.x), milli_to_tile(parent.y));
        if pad != 1 {
            let sweep = (-pad..=pad).any(|j| (-pad..=pad).any(|i| !self.walkable(x + i, y + j)));
            return self.sweep_edge(next, parent, sweep);
        }
        let mut blocked_tiles = self.lattice_mask(x, y);
        if radius == 0 {
            return self.sweep_edge(next, parent, blocked_tiles != 0);
        }
        let local_x = parent.x - x * MILLI_TILE;
        let local_y = parent.y - y * MILLI_TILE;
        let reach = i64::from(radius).pow(2);
        let mut sweep = false;
        while blocked_tiles != 0 {
            let bit = blocked_tiles.trailing_zeros() as i32;
            blocked_tiles &= blocked_tiles - 1;
            let (i, j) = (bit % 3 - 1, bit / 3 - 1);
            if !in_margin(local_x, i, margin) || !in_margin(local_y, j, margin) {
                continue;
            }
            let left = (x + i) * MILLI_TILE;
            let top = (y + j) * MILLI_TILE;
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

    fn lattice_mask(&self, x: i32, y: i32) -> u16 {
        let cached = &self.lattice_tile_masks[self.nav.index(x, y)];
        cached.get().unwrap_or_else(|| {
            let mut mask = 0;
            for j in -1..=1 {
                for i in -1..=1 {
                    if !self.walkable(x + i, y + j) {
                        mask |= 1 << ((j + 1) * 3 + i + 1);
                    }
                }
            }
            cached.set(Some(mask));
            mask
        })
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

fn in_margin(local: i32, offset: i32, margin: i32) -> bool {
    match offset {
        -1 => local < margin,
        1 => local > MILLI_TILE - margin,
        _ => true,
    }
}

fn separation(first: i32, last: i32, tile: i32) -> i32 {
    0.max(tile - last).max(first - tile - MILLI_TILE)
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;

    use empire_contracts::{
        generated::MapBridgeStyle,
        map::{MapBridge, MapDocument, TerrainType},
    };

    use super::*;
    use crate::nav::{LAND, NavGrid, TravelProfile};

    #[test]
    fn parked_lattice_uses_the_ts_tile_proof_beside_bridge_rails() {
        let nav = NavGrid::new(&MapDocument {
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
        });
        let profile = TravelProfile {
            mask: LAND,
            team: Some(3),
            radius: 280,
            excluded_tiles: None,
        };
        let parent = Vec2i { x: 60140, y: 42420 };
        let next = Vec2i { x: 59980, y: 42420 };
        let masks = vec![Cell::new(None); (nav.width * nav.height) as usize];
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
            area.lattice_edge(&next, &parent, 160),
            TerrainEdge::Clear
        ));
    }
}
