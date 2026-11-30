//! Occupancy for match setup and debug commands while movement is unregistered.

#[path = "formation.rs"]
mod formation;

use std::collections::BTreeSet;

pub use formation::{FormationMember, line_facing, plan_drawn_line, plan_formation};

use crate::math::milli_to_tile;
use empire_contracts::{
    generated::{EntityDefFootprintPlacementRule, Vec2i},
    map::{MapDocument, TerrainType},
};

pub const LAND: i32 = 1;
const SHALLOW: i32 = 2;
const WATER: i32 = 4;
const AIR: i32 = 8;

pub struct NavGrid {
    width: i32,
    height: i32,
    terrain: Vec<TerrainType>,
    elevation: Vec<i32>,
    obstacles: Vec<i32>,
    bridges: Vec<i32>,
    pub revision: u32,
    pub water_frozen: bool,
}

impl NavGrid {
    pub fn new(map: &MapDocument) -> Self {
        let mut grid = Self {
            width: map.width,
            height: map.height,
            terrain: map.terrain.clone(),
            elevation: map.elevation.clone(),
            obstacles: vec![0; map.terrain.len()],
            bridges: vec![0; map.terrain.len()],
            revision: 0,
            water_frozen: false,
        };
        for bridge in map.bridges.iter().flatten() {
            let horizontal = bridge.start_tile_y == bridge.end_tile_y;
            let lower = (bridge.width_tiles - 1).div_euclid(2);
            let upper = bridge.width_tiles - 1 - lower;
            let left =
                bridge.start_tile_x.min(bridge.end_tile_x) - if horizontal { 0 } else { lower };
            let right =
                bridge.start_tile_x.max(bridge.end_tile_x) + if horizontal { 0 } else { upper };
            let top =
                bridge.start_tile_y.min(bridge.end_tile_y) - if horizontal { lower } else { 0 };
            let bottom =
                bridge.start_tile_y.max(bridge.end_tile_y) + if horizontal { upper } else { 0 };
            grid.stamp_bridge(left, top, right - left + 1, bottom - top + 1, 1);
        }
        grid
    }

    pub fn in_bounds(&self, x: i32, y: i32) -> bool {
        (0..self.width).contains(&x) && (0..self.height).contains(&y)
    }

    fn footprint(
        &self,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
    ) -> impl Iterator<Item = usize> + use<> {
        let stride = self.width;
        (y.max(0)..(y + height).min(self.height)).flat_map(move |row| {
            (x.max(0)..(x + width).min(stride)).map(move |col| (row * stride + col) as usize)
        })
    }

    pub fn is_bridge_tile(&self, tile: usize) -> bool {
        self.bridges[tile] > 0
    }

    pub fn is_winter_ice(&self, _tile: usize) -> bool {
        false
    }

    fn mask(&self, tile: usize) -> i32 {
        if self.is_bridge_tile(tile) {
            return LAND;
        }
        match self.terrain[tile] {
            TerrainType::DeepWater => WATER,
            TerrainType::ShallowWater => SHALLOW,
            _ => LAND,
        }
    }

    pub fn is_walkable(
        &self,
        x: i32,
        y: i32,
        mask: i32,
        _team: Option<i32>,
        excluded: Option<&BTreeSet<usize>>,
    ) -> bool {
        if !self.in_bounds(x, y) {
            return false;
        }
        let index = (y * self.width + x) as usize;
        mask & AIR != 0
            || self.obstacles[index] == 0
                && mask & self.mask(index) != 0
                && excluded.is_none_or(|tiles| !tiles.contains(&index))
    }

    pub fn can_place_building(
        &self,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        rule: Option<EntityDefFootprintPlacementRule>,
    ) -> bool {
        let coastal = rule == Some(EntityDefFootprintPlacementRule::Coastal);
        let mask = if coastal {
            LAND | SHALLOW | WATER
        } else {
            LAND
        };
        let (mut low, mut high) = (i32::MAX, i32::MIN);
        for row in y..y + height {
            for col in x..x + width {
                if !self.is_walkable(col, row, mask, None, None) {
                    return false;
                }
                let level = self.elevation[(row * self.width + col) as usize];
                low = low.min(level);
                high = high.max(level);
            }
        }
        high - low <= 1
    }

    pub fn stamp_obstacle(
        &mut self,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        delta: i32,
        _gate: Option<i32>,
    ) {
        for tile in self.footprint(x, y, width, height) {
            self.obstacles[tile] = (self.obstacles[tile] + delta).max(0);
        }
        self.revision += 1;
    }

    pub fn stamp_bridge(&mut self, x: i32, y: i32, width: i32, height: i32, delta: i32) {
        for tile in self.footprint(x, y, width, height) {
            self.bridges[tile] = (self.bridges[tile] + delta).max(0);
        }
        self.revision += 1;
    }

    pub fn can_travel(
        &self,
        start: &Vec2i,
        goal: &Vec2i,
        mask: i32,
        team: Option<i32>,
        excluded: Option<&BTreeSet<usize>>,
    ) -> bool {
        [start, goal].into_iter().all(|point| {
            self.is_walkable(
                milli_to_tile(point.x),
                milli_to_tile(point.y),
                mask,
                team,
                excluded,
            )
        })
    }
}

pub fn is_bridge_prop(def_id: &str) -> bool {
    matches!(def_id, "prop_bridge_wood" | "prop_bridge_stone")
}

#[derive(Clone, Copy)]
pub struct TravelProfile<'a> {
    pub mask: i32,
    pub team: Option<i32>,
    pub radius: i32,
    pub excluded_tiles: Option<&'a BTreeSet<usize>>,
}

pub fn clear_sweep(nav: &NavGrid, start: &Vec2i, goal: &Vec2i, profile: TravelProfile<'_>) -> bool {
    nav.can_travel(
        start,
        goal,
        profile.mask,
        profile.team,
        profile.excluded_tiles,
    )
}

pub fn standing_point(nav: &NavGrid, point: &Vec2i, profile: TravelProfile<'_>) -> Option<Vec2i> {
    clear_sweep(nav, point, point, profile).then(|| point.clone())
}

pub fn plan_route(
    _nav: &NavGrid,
    _start: &Vec2i,
    _goal: &Vec2i,
    _profile: TravelProfile<'_>,
    _field: Option<()>,
) -> Vec<Vec2i> {
    Vec::new()
}
