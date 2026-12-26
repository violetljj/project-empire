use super::{BoxBounds, CHUNK_SIZE, GateAccess, LAND, NavGrid, SHALLOW};
use crate::math::MILLI_TILE;
use crate::nav::winter::ice_mask;
use empire_contracts::map::MapBridge;
use std::collections::BTreeSet;

const NORTH: u8 = 1;
const WEST: u8 = 2;
const EAST: u8 = 4;
const SOUTH: u8 = 8;

impl NavGrid {
    pub(crate) fn reserve_passage(&mut self, x: i32, y: i32, w: i32, h: i32, delta: i32) {
        for ty in y..y + h {
            for tx in x..x + w {
                let cell = self.index(tx, ty);
                if delta > 0 {
                    self.covered.insert(cell);
                } else {
                    self.covered.remove(&cell);
                }
            }
        }
    }

    pub fn stamp_obstacle(
        &mut self,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        delta: i32,
        gate_team: Option<i32>,
    ) {
        debug_assert!(matches!(delta, -1 | 1));
        let version = self.revision + 1;
        for ty in y.max(0)..(y + height).min(self.height) {
            for tx in x.max(0)..(x + width).min(self.width) {
                let tile = self.index(tx, ty);
                let old = self.obstacles[tile];
                if let Some(team) = gate_team {
                    let teams = self.gate_count.entry(tile).or_default();
                    let next = teams.get(&team).copied().unwrap_or(0) + delta;
                    if next < 0 {
                        if teams.is_empty() {
                            self.gate_count.remove(&tile);
                        }
                        continue;
                    }
                    if next == 0 {
                        teams.remove(&team);
                    } else {
                        teams.insert(team, next);
                    }
                    if teams.is_empty() {
                        self.gate_count.remove(&tile);
                    }
                    self.gate_total[tile] += delta;
                } else if old == self.gate_total[tile] && delta < 0 {
                    continue;
                }
                let next = old + delta;
                self.obstacles[tile] = next;
                let chunk = self.tile_chunk(tx, ty);
                if old == 0 {
                    self.chunks[chunk].obstacles += 1;
                    self.refresh_quads(tx, ty);
                } else if next == 0 {
                    self.chunks[chunk].obstacles -= 1;
                    self.refresh_quads(tx, ty);
                }
                self.dirty_tile(tx, ty, version);
                self.revision = version;
            }
        }
    }

    pub fn set_gate_access(
        &mut self,
        tile: usize,
        locked: bool,
        owner_team: i32,
        allowed_teams: &BTreeSet<i32>,
        footprint: (i32, i32),
        lock_changed: bool,
    ) {
        let access = GateAccess {
            locked,
            owner_team,
            allowed_teams: allowed_teams.clone(),
        };
        let changed = self.gate_access.get(&tile) != Some(&access);
        if !changed && !lock_changed {
            return;
        }
        // Replay orders hash this epoch. Keep both historical refresh and lock bumps.
        let version = self.revision + 2 * u32::from(changed) + 2 * u32::from(lock_changed);
        let (left, top) = (tile as i32 % self.width, tile as i32 / self.width);
        for y in top..(top + footprint.1).min(self.height) {
            for x in left..(left + footprint.0).min(self.width) {
                let index = self.index(x, y);
                self.gate_access.insert(index, access.clone());
                if self.gate_total[index] != 0 {
                    self.dirty_tile(x, y, version);
                    self.revision = version;
                }
            }
        }
    }

    pub fn clear_gate_access(&mut self, tile: usize) {
        if self.gate_access.remove(&tile).is_some() && self.gate_total[tile] != 0 {
            self.revision += 1;
            self.dirty_tile(
                tile as i32 % self.width,
                tile as i32 / self.width,
                self.revision,
            );
        }
    }

    pub fn set_winter_freeze(&mut self, frozen: bool) {
        if self.water_frozen == frozen {
            return;
        }
        self.water_frozen = frozen;
        let ice = self.ice.get_or_insert_with(|| {
            ice_mask(&self.native, self.width as usize, self.height as usize)
        });
        let tiles: Vec<_> = ice
            .iter()
            .enumerate()
            .filter_map(|(i, &frozen)| frozen.then_some(i))
            .collect();
        self.update_land_access(tiles);
    }

    pub fn stamp_bridge(&mut self, x: i32, y: i32, width: i32, height: i32, delta: i32) {
        debug_assert!(matches!(delta, -1 | 1));
        let mut tiles = Vec::new();
        for ty in y.max(0)..(y + height).min(self.height) {
            for tx in x.max(0)..(x + width).min(self.width) {
                let tile = self.index(tx, ty);
                let old = self.bridges[tile];
                if old == 0 && delta < 0 {
                    continue;
                }
                let next = (i32::from(old) + delta) as u16;
                self.bridges[tile] = next;
                if old == 0 || next == 0 {
                    if next == 0 {
                        self.bridge_tiles.remove(&tile);
                    } else {
                        self.bridge_tiles.insert(tile);
                    }
                    tiles.push(tile);
                }
            }
        }
        self.update_land_access(tiles);
    }

    fn update_land_access(&mut self, tiles: Vec<usize>) {
        let version = self.revision + 1;
        let mut chunks = BTreeSet::new();
        for tile in tiles {
            let next = if self.is_winter_ice(tile) || self.is_bridge_tile(tile) {
                LAND
            } else {
                self.native[tile]
            };
            if self.masks[tile] == next {
                continue;
            }
            self.masks[tile] = next;
            let (x, y) = (tile as i32 % self.width, tile as i32 / self.width);
            self.refresh_quads(x, y);
            chunks.insert(self.tile_chunk(x, y));
            self.dirty_tile(x, y, version);
        }
        if chunks.is_empty() {
            return;
        }
        for chunk in chunks {
            let x0 = chunk as i32 % self.chunk_columns * CHUNK_SIZE;
            let y0 = chunk as i32 / self.chunk_columns * CHUNK_SIZE;
            let mut domains = 0;
            for y in y0..(y0 + CHUNK_SIZE).min(self.height) {
                for x in x0..(x0 + CHUNK_SIZE).min(self.width) {
                    domains |= self.masks[self.index(x, y)];
                }
            }
            if (domains ^ self.chunks[chunk].domains) & SHALLOW != 0 {
                self.dirty_chunk_neighbors(
                    chunk,
                    x0 > 0,
                    x0 + CHUNK_SIZE < self.width,
                    y0 > 0,
                    y0 + CHUNK_SIZE < self.height,
                    version,
                );
            }
            self.chunks[chunk].domains = domains;
        }
        self.revision = version;
    }

    fn dirty_chunk_neighbors(
        &mut self,
        chunk: usize,
        west: bool,
        east: bool,
        north: bool,
        south: bool,
        version: u32,
    ) {
        if west {
            self.chunks[chunk - 1].version = version;
        }
        if east {
            self.chunks[chunk + 1].version = version;
        }
        let stride = self.chunk_columns as usize;
        if north {
            self.chunks[chunk - stride].version = version;
        }
        if south {
            self.chunks[chunk + stride].version = version;
        }
    }

    fn dirty_tile(&mut self, x: i32, y: i32, version: u32) {
        let chunk = self.tile_chunk(x, y);
        self.chunks[chunk].version = version;
        self.dirty_chunk_neighbors(
            chunk,
            x % CHUNK_SIZE == 0 && x > 0,
            x % CHUNK_SIZE == CHUNK_SIZE - 1 && x + 1 < self.width,
            y % CHUNK_SIZE == 0 && y > 0,
            y % CHUNK_SIZE == CHUNK_SIZE - 1 && y + 1 < self.height,
            version,
        );
    }

    pub(super) fn add_map_bridge(&mut self, bridge: &MapBridge) {
        let horizontal = bridge.start_tile_y == bridge.end_tile_y;
        let lower = (bridge.width_tiles - 1).div_euclid(2);
        let upper = bridge.width_tiles - 1 - lower;
        let left = bridge.start_tile_x.min(bridge.end_tile_x) - if horizontal { 0 } else { lower };
        let right = bridge.start_tile_x.max(bridge.end_tile_x) + if horizontal { 0 } else { upper };
        let top = bridge.start_tile_y.min(bridge.end_tile_y) - if horizontal { lower } else { 0 };
        let bottom =
            bridge.start_tile_y.max(bridge.end_tile_y) + if horizontal { upper } else { 0 };
        self.stamp_bridge(left, top, right - left + 1, bottom - top + 1, 1);
        if self.edges.is_empty() {
            self.edges.resize(self.native.len(), 0);
        }
        let (x0, x1, y0, y1) = (
            left * MILLI_TILE,
            (right + 1) * MILLI_TILE,
            top * MILLI_TILE,
            (bottom + 1) * MILLI_TILE,
        );
        if horizontal {
            for x in left..=right {
                self.block_edge(x, top, NORTH);
                self.block_edge(x, top - 1, SOUTH);
                self.block_edge(x, bottom, SOUTH);
                self.block_edge(x, bottom + 1, NORTH);
            }
            for y in [y0, y1] {
                self.railings.push(BoxBounds {
                    left: x0,
                    top: y,
                    right: x1,
                    bottom: y,
                });
            }
        } else {
            for y in top..=bottom {
                self.block_edge(left, y, WEST);
                self.block_edge(left - 1, y, EAST);
                self.block_edge(right, y, EAST);
                self.block_edge(right + 1, y, WEST);
            }
            for x in [x0, x1] {
                self.railings.push(BoxBounds {
                    left: x,
                    top: y0,
                    right: x,
                    bottom: y1,
                });
            }
        }
    }

    fn block_edge(&mut self, x: i32, y: i32, bit: u8) {
        if self.in_bounds(x, y) {
            let tile = self.index(x, y);
            let chunk = self.tile_chunk(x, y);
            self.edges[tile] |= bit;
            self.chunks[chunk].railings = true;
        }
    }

    pub fn edge_block_mask(&self, x: i32, y: i32) -> u8 {
        if self.edges.is_empty() || !self.in_bounds(x, y) {
            0
        } else {
            self.edges[self.index(x, y)]
        }
    }

    pub fn is_step_blocked_by_railing(&self, ax: i32, ay: i32, bx: i32, by: i32) -> bool {
        if self.edges.is_empty() {
            return false;
        }
        let (dx, dy) = (bx - ax, by - ay);
        let bit_x = if dx < 0 { WEST } else { EAST };
        let bit_y = if dy < 0 { NORTH } else { SOUTH };
        let edges = self.edge_block_mask(ax, ay);
        (dx != 0 && edges & bit_x != 0)
            || (dy != 0 && edges & bit_y != 0)
            || (dx != 0
                && dy != 0
                && (self.edge_block_mask(bx, ay) & bit_y != 0
                    || self.edge_block_mask(ax, by) & bit_x != 0))
    }
}
