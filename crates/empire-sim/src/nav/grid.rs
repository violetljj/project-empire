mod quads;
mod rows;
mod topology;

use std::collections::{BTreeMap, BTreeSet};
use std::sync::{Arc, Mutex, PoisonError};

use empire_contracts::generated::{EntityDefFootprintPlacementRule, RulesetId, Vec2i};
use empire_contracts::map::MapDocument;

use super::clearance_path::RepairCache;
use super::hpa::HpaPathfinder;
use super::{AIR, GROUND, LAND, SHALLOW, WATER, terrain_passability};
use crate::math::{MILLI_TILE, clamp_int, milli_to_tile, tile_to_milli_center};

pub const CHUNK_SIZE: i32 = 16;

#[derive(Clone, PartialEq, Eq)]
struct GateAccess {
    locked: bool,
    owner_team: i32,
    allowed_teams: BTreeSet<i32>,
}

#[derive(Default)]
struct Chunk {
    domains: i32,
    obstacles: usize,
    railings: bool,
    version: u32,
}

#[derive(Clone, Copy)]
pub(crate) struct BoxBounds {
    pub left: i32,
    pub top: i32,
    pub right: i32,
    pub bottom: i32,
}

pub struct NavGrid {
    // Revision counters are local to one grid, not a map identity.
    pub(super) lineage: Arc<()>,
    pub width: i32,
    pub height: i32,
    pub revision: u32,
    pub water_frozen: bool,
    pub has_shallows: bool,
    /// Street manoeuvres alter authoritative velocities and paths. A legacy
    /// match must retain its own rules even on a map with modern bridges.
    pub(super) street_traffic: bool,
    bridge_routes: bool,
    native: Vec<i32>,
    masks: Vec<i32>,
    quads: Vec<u16>,
    rows: rows::Rows,
    elevation: Vec<i32>,
    ice: Option<Vec<bool>>,
    bridges: Vec<u16>,
    bridge_tiles: BTreeSet<usize>,
    edges: Vec<u8>,
    railings: Vec<BoxBounds>,
    obstacles: Vec<i32>,
    // A road below a roof is passable but not available as building land.
    covered: std::collections::BTreeSet<usize>,
    gate_total: Vec<i32>,
    gate_count: BTreeMap<usize, BTreeMap<i32, i32>>,
    gate_access: BTreeMap<usize, GateAccess>,
    chunks: Vec<Chunk>,
    pub(crate) chunk_columns: i32,
    pub(crate) chunk_rows: i32,
    pathfinder: Mutex<HpaPathfinder>,
    pub(super) repairs: Mutex<RepairCache>,
}

impl NavGrid {
    pub(crate) fn save_generations(&self) -> Vec<u32> {
        self.chunks.iter().map(|chunk| chunk.version).collect()
    }

    pub(crate) fn restore_generations(&mut self, revision: u32, versions: Vec<u32>) -> bool {
        if self.chunks.len() != versions.len() {
            return false;
        }
        self.lineage = Arc::new(());
        self.revision = revision;
        for (chunk, version) in self.chunks.iter_mut().zip(versions) {
            chunk.version = version;
        }
        true
    }

    pub fn new(map: &MapDocument) -> Self {
        Self::for_ruleset(map, None)
    }

    pub(crate) fn for_ruleset(map: &MapDocument, ruleset: Option<RulesetId>) -> Self {
        let (width, height) = (map.width, map.height);
        let total = (width * height) as usize;
        let chunk_columns = (width + CHUNK_SIZE - 1) / CHUNK_SIZE;
        let chunk_rows = (height + CHUNK_SIZE - 1) / CHUNK_SIZE;
        let native: Vec<i32> = map
            .terrain
            .iter()
            .copied()
            .map(terrain_passability)
            .collect();
        let mut grid = Self {
            lineage: Arc::new(()),
            width,
            height,
            revision: 0,
            street_traffic: ruleset == Some(RulesetId::DesktopV1),
            water_frozen: false,
            has_shallows: native.contains(&SHALLOW),
            bridge_routes: map.bridges.is_some(),
            masks: native.clone(),
            quads: vec![0x8888; total],
            rows: rows::Rows::new(width, height),
            native,
            elevation: map.elevation.clone(),
            ice: None,
            bridges: vec![0; total],
            bridge_tiles: BTreeSet::new(),
            edges: Vec::new(),
            railings: Vec::new(),
            obstacles: vec![0; total],
            covered: std::collections::BTreeSet::new(),
            gate_total: vec![0; total],
            gate_count: BTreeMap::new(),
            gate_access: BTreeMap::new(),
            chunks: (0..chunk_columns * chunk_rows)
                .map(|_| Chunk::default())
                .collect(),
            chunk_columns,
            chunk_rows,
            pathfinder: Mutex::new(HpaPathfinder::new(total)),
            repairs: Mutex::new(RepairCache::default()),
        };
        for y in 0..height {
            for x in 0..width {
                let chunk = grid.tile_chunk(x, y);
                grid.chunks[chunk].domains |= grid.masks[grid.index(x, y)];
                grid.refresh_quads(x, y);
            }
        }
        for bridge in map.bridges.iter().flatten() {
            grid.add_map_bridge(bridge);
        }
        crate::mapgen::skeleton::stamp_cliffs(map, &mut grid);
        grid
    }

    pub fn in_bounds(&self, x: i32, y: i32) -> bool {
        x >= 0 && y >= 0 && x < self.width && y < self.height
    }

    pub fn index(&self, x: i32, y: i32) -> usize {
        (y * self.width + x) as usize
    }

    pub fn is_bridge_tile(&self, tile: usize) -> bool {
        self.bridges.get(tile).is_some_and(|&count| count != 0)
    }

    pub(crate) fn bridge_tiles(&self) -> impl Iterator<Item = usize> + '_ {
        self.bridge_tiles.iter().copied()
    }

    pub fn is_winter_ice(&self, tile: usize) -> bool {
        self.water_frozen
            && self
                .ice
                .as_ref()
                .and_then(|ice| ice.get(tile))
                .copied()
                .unwrap_or(false)
            && !self.is_bridge_tile(tile)
    }

    pub fn is_unfrozen_shallows(&self, tile: usize) -> bool {
        !self.water_frozen && self.masks.get(tile) == Some(&SHALLOW)
    }

    pub fn shortcut_mask(&self, mask: i32) -> i32 {
        if self.bridge_routes
            && self.has_shallows
            && !self.water_frozen
            && mask & LAND != 0
            && mask & AIR == 0
        {
            mask & !SHALLOW
        } else {
            mask
        }
    }

    #[inline]
    pub fn is_walkable(
        &self,
        x: i32,
        y: i32,
        mask: i32,
        team: Option<i32>,
        excluded: Option<&BTreeSet<usize>>,
    ) -> bool {
        self.in_bounds(x, y)
            && (mask & AIR != 0
                || self.walkable_index(self.index(x, y), mask & GROUND, team, excluded))
    }

    #[inline]
    fn walkable_index(
        &self,
        tile: usize,
        mask: i32,
        team: Option<i32>,
        excluded: Option<&BTreeSet<usize>>,
    ) -> bool {
        let flags = self.quads[tile];
        if flags & mask as u16 == 0 || excluded.is_some_and(|tiles| tiles.contains(&tile)) {
            return false;
        }
        flags & quads::OCCUPIED == 0 || self.can_pass_occupied(tile, team)
    }

    fn can_pass_occupied(&self, tile: usize, team: Option<i32>) -> bool {
        let Some(mut team) = team.filter(|_| self.gate_total[tile] != 0) else {
            return false;
        };
        if let Some(access) = self.gate_access.get(&tile) {
            if access.locked || !access.allowed_teams.contains(&team) {
                return false;
            }
            team = access.owner_team;
        }
        self.gate_count
            .get(&tile)
            .and_then(|teams| teams.get(&team))
            == Some(&self.obstacles[tile])
    }

    pub fn can_place_building(
        &self,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        rule: Option<EntityDefFootprintPlacementRule>,
    ) -> bool {
        use EntityDefFootprintPlacementRule::{Coastal, Land};
        if width <= 0
            || height <= 0
            || x < 0
            || y < 0
            || i64::from(x) + i64::from(width) > i64::from(self.width)
            || i64::from(y) + i64::from(height) > i64::from(self.height)
        {
            return false;
        }
        let coastal = rule == Some(Coastal);
        let water = SHALLOW | WATER;
        let mask = if coastal { LAND | water } else { LAND };
        let mut touches_land = false;
        let mut covers_water = false;
        let (mut lowest, mut highest) = (i32::MAX, i32::MIN);
        for ty in y..y + height {
            for tx in x..x + width {
                if !self.is_walkable(tx, ty, mask, None, None) {
                    return false;
                }
                let index = self.index(tx, ty);
                if self.covered.contains(&index)
                    || self.bridge_routes && self.is_bridge_tile(index)
                    || !coastal && self.is_winter_ice(index)
                {
                    return false;
                }
                let elevation = self.elevation[index];
                lowest = lowest.min(elevation);
                highest = highest.max(elevation);
                if highest - lowest > 1 || coastal && elevation > 1 {
                    return false;
                }
                if coastal {
                    touches_land |= self.native[index] == LAND;
                    covers_water |= self.native[index] != LAND;
                }
            }
        }
        if rule.unwrap_or(Land) == Land {
            return true;
        }
        if coastal && !covers_water {
            return false;
        }
        let margin = if coastal { 1 } else { 2 };
        let mut launch_water = false;
        for ty in y - margin..y + height + margin {
            for tx in x - margin..x + width + margin {
                if (x..x + width).contains(&tx) && (y..y + height).contains(&ty) {
                    continue;
                }
                if coastal {
                    touches_land |= self.is_walkable(tx, ty, LAND, None, None)
                        && self.native[self.index(tx, ty)] == LAND;
                    launch_water |= self.is_walkable(tx, ty, WATER, None, None);
                    if touches_land && launch_water {
                        return true;
                    }
                } else if self.is_walkable(tx, ty, water, None, None) {
                    return true;
                }
            }
        }
        false
    }

    pub fn find_nearest_walkable_tile(
        &self,
        x: i32,
        y: i32,
        mask: i32,
        max_radius: i32,
        team: Option<i32>,
    ) -> Option<Vec2i> {
        if self.is_walkable(x, y, mask, team, None) {
            return Some(Vec2i { x, y });
        }
        let mut best = None;
        let mut best_cost = i32::MAX;
        for r in 1..=max_radius {
            if r * r > best_cost {
                break;
            }
            for dy in -r..=r {
                for dx in -r..=r {
                    if dx.abs().max(dy.abs()) != r {
                        continue;
                    }
                    let cost = dx * dx + dy * dy;
                    if cost < best_cost && self.is_walkable(x + dx, y + dy, mask, team, None) {
                        best = Some(Vec2i {
                            x: x + dx,
                            y: y + dy,
                        });
                        best_cost = cost;
                    }
                }
            }
        }
        best
    }

    pub fn resolve_goal(&self, goal: &Vec2i, mask: i32, team: Option<i32>) -> Option<Vec2i> {
        let x = clamp_int(goal.x, 1, self.width * MILLI_TILE - 1);
        let y = clamp_int(goal.y, 1, self.height * MILLI_TILE - 1);
        let (tx, ty) = (milli_to_tile(x), milli_to_tile(y));
        if self.is_walkable(tx, ty, mask, team, None) {
            return Some(Vec2i { x, y });
        }
        self.find_nearest_walkable_tile(tx, ty, mask, 8, team)
            .map(|tile| Vec2i {
                x: tile_to_milli_center(tile.x) as i32,
                y: tile_to_milli_center(tile.y) as i32,
            })
    }

    /// Exact integer grid traversal. Both side tiles must be clear at a corner.
    pub fn can_travel(
        &self,
        from: &Vec2i,
        to: &Vec2i,
        mask: i32,
        team: Option<i32>,
        excluded: Option<&BTreeSet<usize>>,
    ) -> bool {
        let (mut x, mut y) = (milli_to_tile(from.x), milli_to_tile(from.y));
        let (ex, ey) = (milli_to_tile(to.x), milli_to_tile(to.y));
        if !self.in_bounds(x, y) || !self.in_bounds(ex, ey) {
            return false;
        }
        if mask & AIR != 0 {
            return true;
        }
        let walkable = |x, y| self.walkable_index(self.index(x, y), mask & GROUND, team, excluded);
        if (x, y) == (ex, ey) {
            return walkable(x, y);
        }
        if !walkable(x, y) || !walkable(ex, ey) {
            return false;
        }
        // A shared face crosses exactly one railing. A diagonal still
        // needs the continuous corner test (both adjoining tiles may matter).
        if x.abs_diff(ex) + y.abs_diff(ey) == 1 {
            return !self.is_step_blocked_by_railing(x, y, ex, ey);
        }
        let (dx, dy) = (
            i64::from(to.x) - i64::from(from.x),
            i64::from(to.y) - i64::from(from.y),
        );
        let (sx, sy) = (dx.signum() as i32, dy.signum() as i32);
        let mut cross_x =
            (i64::from(x + i32::from(sx > 0)) * i64::from(MILLI_TILE) - i64::from(from.x)).abs()
                * dy.abs();
        let mut cross_y =
            (i64::from(y + i32::from(sy > 0)) * i64::from(MILLI_TILE) - i64::from(from.y)).abs()
                * dx.abs();
        while (x, y) != (ex, ey) {
            let move_x = x != ex && (y == ey || cross_x <= cross_y);
            let move_y = y != ey && (x == ex || cross_y <= cross_x);
            let nx = x + if move_x { sx } else { 0 };
            let ny = y + if move_y { sy } else { 0 };
            if self.is_step_blocked_by_railing(x, y, nx, ny)
                || move_x && move_y && (!walkable(nx, y) || !walkable(x, ny))
                || !walkable(nx, ny)
            {
                return false;
            }
            (x, y) = (nx, ny);
            if move_x {
                cross_x += i64::from(MILLI_TILE) * dy.abs();
            }
            if move_y {
                cross_y += i64::from(MILLI_TILE) * dx.abs();
            }
        }
        true
    }

    fn tile_chunk(&self, x: i32, y: i32) -> usize {
        (y / CHUNK_SIZE * self.chunk_columns + x / CHUNK_SIZE) as usize
    }

    pub fn chunk_version(&self, x: i32, y: i32) -> u32 {
        self.chunks
            .get((y * self.chunk_columns + x) as usize)
            .map_or(0, |c| c.version)
    }

    pub fn area_revision(&self, left: i32, top: i32, right: i32, bottom: i32) -> u32 {
        let x0 = (milli_to_tile(left) >> 4).max(0);
        let y0 = (milli_to_tile(top) >> 4).max(0);
        let x1 = (milli_to_tile(right) >> 4).min(self.chunk_columns - 1);
        let y1 = (milli_to_tile(bottom) >> 4).min(self.chunk_rows - 1);
        let mut version = 0;
        for y in y0..=y1 {
            for x in x0..=x1 {
                version = version.max(self.chunk_version(x, y));
            }
        }
        version
    }

    pub fn find_path(
        &self,
        start: &Vec2i,
        goal: &Vec2i,
        mask: i32,
        max_expansions: Option<usize>,
        team: Option<i32>,
        smooth: bool,
    ) -> Vec<Vec2i> {
        self.pathfinder
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .find_path(self, start, goal, (mask, team), max_expansions, smooth)
    }

    pub fn changed_chunks_since(&self, chunks: &[usize], revision: u32) -> bool {
        chunks.iter().any(|&id| self.chunks[id].version > revision)
    }

    pub fn open_chunk(&self, x: i32, y: i32, mask: i32) -> bool {
        mask & AIR != 0
            || self
                .chunks
                .get((y * self.chunk_columns + x) as usize)
                .is_some_and(|c| c.obstacles == 0 && !c.railings && c.domains & !mask == 0)
    }

    pub fn has_shallows_in_chunk(&self, x: i32, y: i32) -> bool {
        self.chunks
            .get((y * self.chunk_columns + x) as usize)
            .is_some_and(|c| c.domains & SHALLOW != 0)
    }

    pub fn has_bridge_railings_in_chunk(&self, x: i32, y: i32) -> bool {
        self.chunks
            .get((y * self.chunk_columns + x) as usize)
            .is_some_and(|c| c.railings)
    }

    pub fn has_bridge_railings(&self) -> bool {
        !self.edges.is_empty()
    }

    pub(crate) fn railing_segments(&self) -> &[BoxBounds] {
        &self.railings
    }

    pub(crate) fn segment_touches_bridge_railing(&self, a: &Vec2i, b: &Vec2i) -> bool {
        let cx0 = (milli_to_tile(a.x.min(b.x) - 500) >> 4).max(0);
        let cx1 = (milli_to_tile(a.x.max(b.x) + 500) >> 4).min(self.chunk_columns - 1);
        let cy0 = (milli_to_tile(a.y.min(b.y) - 500) >> 4).max(0);
        let cy1 = (milli_to_tile(a.y.max(b.y) + 500) >> 4).min(self.chunk_rows - 1);
        (cy0..=cy1).any(|y| (cx0..=cx1).any(|x| self.has_bridge_railings_in_chunk(x, y)))
    }
}
