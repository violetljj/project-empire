use super::super::{CHUNK_SIZE, NavGrid};
use std::collections::{BTreeMap, VecDeque};

pub(super) const STRIDE: usize = CHUNK_SIZE as usize + 2;
pub(super) const CELLS: usize = STRIDE * STRIDE;
pub(super) const ADJACENT: [isize; 4] = [-(STRIDE as isize), -1, 1, STRIDE as isize];

pub(super) struct Portal {
    pub tile: usize,
    pub local: usize,
    pub crossings: Vec<usize>,
    distances: Option<Box<[i16; CELLS]>>,
}

pub(super) struct Chunk {
    pub id: usize,
    pub version: u32,
    pub x: i32,
    pub y: i32,
    pub clear: bool,
    pub open: [u8; CELLS],
    pub edges: [u8; CELLS],
    weighted: bool,
    pub portals: Vec<Portal>,
    indices: BTreeMap<usize, usize>,
}

impl Chunk {
    pub fn new(grid: &NavGrid, id: usize, version: u32, mask: i32, team: Option<i32>) -> Self {
        let x = (id as i32 % grid.chunk_columns) * CHUNK_SIZE;
        let y = (id as i32 / grid.chunk_columns) * CHUNK_SIZE;
        let width = CHUNK_SIZE.min(grid.width - x);
        let height = CHUNK_SIZE.min(grid.height - y);
        let wades = grid.shortcut_mask(mask) != mask;
        let has_rail = grid.has_bridge_railings_in_chunk(x >> 4, y >> 4);
        let uniform = |cx, cy| {
            grid.open_chunk(cx, cy, mask)
                && !(wades && grid.has_shallows_in_chunk(cx, cy))
                && !grid.has_bridge_railings_in_chunk(cx, cy)
        };
        let known_open = uniform(x >> 4, y >> 4);
        let mut chunk = Self {
            id,
            version,
            x,
            y,
            clear: !has_rail,
            open: [0; CELLS],
            edges: [0; CELLS],
            weighted: false,
            portals: Vec::new(),
            indices: BTreeMap::new(),
        };
        if !known_open {
            for dy in 0..height {
                for dx in 0..width {
                    let (tx, ty) = (x + dx, y + dy);
                    let local = (dy as usize + 1) * STRIDE + dx as usize + 1;
                    if has_rail {
                        chunk.edges[local] = grid.edge_block_mask(tx, ty);
                    }
                    if !grid.is_walkable(tx, ty, mask, team, None) {
                        chunk.clear = false;
                        continue;
                    }
                    let wet = wades && grid.is_unfrozen_shallows(grid.index(tx, ty));
                    chunk.open[local] = if wet { 2 } else { 1 };
                    if wet {
                        chunk.clear = false;
                        chunk.weighted = true;
                    }
                }
            }
        }
        let mut scan = |sx: i32, sy: i32, ax: i32, ay: i32, nx: i32, ny: i32, count: i32| {
            let adjacent = ((sx + nx) >> 4, (sy + ny) >> 4);
            let wet_edge = wades
                && (grid.has_shallows_in_chunk(x >> 4, y >> 4)
                    || grid.has_shallows_in_chunk(adjacent.0, adjacent.1));
            let clear = chunk.clear;
            let mut add_run = |first: i32, end: i32| {
                let mut offsets = [(first + end - 1) / 2, -1, -1];
                if wet_edge && end - first >= 3 {
                    offsets[1] = first;
                    offsets[2] = end - 1;
                }
                for offset in offsets.into_iter().take_while(|&offset| offset >= 0) {
                    let (px, py) = (sx + ax * offset, sy + ay * offset);
                    let tile = grid.index(px, py);
                    let index = *chunk.indices.entry(tile).or_insert_with(|| {
                        let local = (py - y + 1) as usize * STRIDE + (px - x + 1) as usize;
                        chunk.portals.push(Portal {
                            tile,
                            local,
                            crossings: Vec::new(),
                            distances: None,
                        });
                        chunk.portals.len() - 1
                    });
                    chunk.portals[index]
                        .crossings
                        .push(grid.index(px + nx, py + ny));
                }
            };
            if clear && uniform(adjacent.0, adjacent.1) {
                add_run(0, count);
                return;
            }
            // At a bridge landing every tile may cross the chunk boundary, yet
            // rails can disconnect the deck from either bank *along* it. Both
            // chunks must split at the same cuts or their portals won't pair.
            let split_landings = grid.street_traffic
                && (has_rail || grid.has_bridge_railings_in_chunk(adjacent.0, adjacent.1));
            let (mut first, mut previous) = (0, 0);
            for i in 0..=count {
                let (tx, ty) = (sx + ax * i, sy + ay * i);
                let available = i < count
                    && !grid.is_step_blocked_by_railing(tx, ty, tx + nx, ty + ny)
                    && grid.is_walkable(tx, ty, mask, team, None)
                    && grid.is_walkable(tx + nx, ty + ny, mask, team, None);
                let wet = available
                    && wades
                    && (grid.is_unfrozen_shallows(grid.index(tx, ty))
                        || grid.is_unfrozen_shallows(grid.index(tx + nx, ty + ny)));
                let cost = if available { 1 + i32::from(wet) } else { 0 };
                let cut = split_landings
                    && previous != 0
                    && available
                    && (grid.is_step_blocked_by_railing(tx - ax, ty - ay, tx, ty)
                        || grid.is_step_blocked_by_railing(
                            tx + nx - ax,
                            ty + ny - ay,
                            tx + nx,
                            ty + ny,
                        ));
                if cost != previous || cut {
                    if previous != 0 {
                        add_run(first, i);
                    }
                    (first, previous) = (i, cost);
                }
            }
        };
        if x > 0 {
            scan(x, y, 0, 1, -1, 0, height);
        }
        if x + width < grid.width {
            scan(x + width - 1, y, 0, 1, 1, 0, height);
        }
        if y > 0 {
            scan(x, y, 1, 0, 0, -1, width);
        }
        if y + height < grid.height {
            scan(x, y + height - 1, 1, 0, 0, 1, width);
        }
        chunk
    }

    pub fn local(&self, tile: usize, width: i32) -> usize {
        let (x, y) = (tile as i32 % width, tile as i32 / width);
        (y - self.y + 1) as usize * STRIDE + (x - self.x + 1) as usize
    }

    pub fn portal(&self, tile: usize) -> Option<&Portal> {
        self.indices.get(&tile).map(|&i| &self.portals[i])
    }

    pub fn distances(&mut self, source: usize, tile: usize) -> Option<[i16; CELLS]> {
        if self.clear {
            return None;
        }
        let index = self.indices.get(&tile).copied();
        if let Some(result) = index.and_then(|i| self.portals[i].distances.as_ref()) {
            return Some(**result);
        }
        let result = self.flood(source);
        if let Some(index) = index {
            self.portals[index].distances = Some(Box::new(result));
        }
        Some(result)
    }

    fn flood(&self, source: usize) -> [i16; CELLS] {
        let mut distance = [-1; CELLS];
        distance[source] = 0;
        if !self.weighted {
            let mut queue = VecDeque::from([source]);
            while let Some(tile) = queue.pop_front() {
                for (dir, offset) in ADJACENT.into_iter().enumerate() {
                    let next = tile.wrapping_add_signed(offset);
                    if self.edges[tile] & (1 << dir) == 0
                        && self.open[next] == 1
                        && distance[next] == -1
                    {
                        distance[next] = distance[tile] + 1;
                        queue.push_back(next);
                    }
                }
            }
            return distance;
        }
        let mut buckets = [vec![source], Vec::new(), Vec::new()];
        let (mut cost, mut pending) = (0i16, 1);
        while pending > 0 {
            while let Some(tile) = buckets[cost as usize % 3].pop() {
                pending -= 1;
                if distance[tile] != cost {
                    continue;
                }
                for (dir, offset) in ADJACENT.into_iter().enumerate() {
                    let next = tile.wrapping_add_signed(offset);
                    if self.edges[tile] & (1 << dir) != 0 || self.open[next] == 0 {
                        continue;
                    }
                    let candidate = cost + i16::from(self.open[tile].max(self.open[next]));
                    if distance[next] < 0 || candidate < distance[next] {
                        distance[next] = candidate;
                        buckets[candidate as usize % 3].push(next);
                        pending += 1;
                    }
                }
            }
            cost += 1;
        }
        distance
    }
}

pub(super) fn local_distance(a: usize, b: usize, distances: Option<&[i16; CELLS]>) -> i32 {
    distances.map_or_else(
        || ((a % STRIDE).abs_diff(b % STRIDE) + (a / STRIDE).abs_diff(b / STRIDE)) as i32,
        |distance| i32::from(distance[b]),
    )
}
