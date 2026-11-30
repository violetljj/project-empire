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
        let local_x = parent.x - x * MILLI_TILE;
        let local_y = parent.y - y * MILLI_TILE;
        let mut sweep = false;
        let mut blocked_node = false;
        for j in -pad..=pad {
            for i in -pad..=pad {
                if self.nav.is_walkable(
                    x + i,
                    y + j,
                    self.profile.mask,
                    self.profile.team,
                    self.profile.excluded_tiles,
                ) {
                    continue;
                }
                if pad != 1 || radius == 0 {
                    sweep = true;
                    break;
                }
                if !in_margin(local_x, i, margin) || !in_margin(local_y, j, margin) {
                    continue;
                }
                let left = (x + i) * MILLI_TILE;
                let top = (y + j) * MILLI_TILE;
                let reach = i64::from(radius).pow(2);
                if sq(
                    separation(next.x, next.x, left),
                    separation(next.y, next.y, top),
                ) < reach
                {
                    blocked_node = true;
                    break;
                }
                if sq(
                    separation(next.x.min(parent.x), next.x.max(parent.x), left),
                    separation(next.y.min(parent.y), next.y.max(parent.y), top),
                ) < reach
                {
                    sweep = true;
                }
            }
            if blocked_node || sweep && (pad != 1 || radius == 0) {
                break;
            }
        }
        if blocked_node {
            TerrainEdge::BlockedNode
        } else if sweep && !clear_sweep(self.nav, next, parent, self.profile) {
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
    use std::collections::BTreeMap;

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
        let buckets = BTreeMap::new();
        let area = ParkedArea {
            nav: &nav,
            profile,
            discs: &[],
            buckets: &buckets,
            bounds: (57000, 38000, 66000, 46000),
        };
        assert!(!area.clear(&next, &parent));
        assert!(matches!(
            area.lattice_edge(&next, &parent, 160),
            TerrainEdge::Clear
        ));
    }
}
