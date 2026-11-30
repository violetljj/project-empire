use std::collections::VecDeque;

use empire_contracts::generated::Vec2i;

use super::clearance::tile_center;
use super::{CHUNK_SIZE, NavGrid};
use crate::math::milli_to_tile;

const STEPS: [(i32, i32, i32); 8] = [
    (0, -1, 10),
    (1, 0, 10),
    (0, 1, 10),
    (-1, 0, 10),
    (1, -1, 14),
    (1, 1, 14),
    (-1, 1, 14),
    (-1, -1, 14),
];
const BUCKETS: usize = 29;
const UNVISITED: i32 = i32::MAX;

struct FlowBuffers {
    costs: Vec<i32>,
    settled: Vec<bool>,
    wading: Vec<bool>,
    loaded: Vec<bool>,
    expanded: Vec<usize>,
    buckets: [Vec<usize>; BUCKETS],
}

impl FlowBuffers {
    fn new(nav: &NavGrid) -> Self {
        let cells = ((nav.width + 2) * (nav.height + 2)) as usize;
        Self {
            costs: vec![-1; cells],
            settled: vec![false; cells],
            wading: vec![false; cells],
            loaded: vec![false; (nav.chunk_columns * nav.chunk_rows) as usize],
            expanded: Vec::new(),
            buckets: std::array::from_fn(|_| Vec::new()),
        }
    }

    fn reset(&mut self) {
        self.loaded.fill(false);
        self.expanded.clear();
        for bucket in &mut self.buckets {
            bucket.clear();
        }
    }
}

/// Reverse Dijkstra with a shared incremental wave for queries to the same goal.
pub struct FlowField {
    pub goal_tile: usize,
    pub mask: i32,
    pub team: Option<i32>,
    pub revision: u32,
    checked_at: u32,
    stale: bool,
    chunks: Vec<usize>,
    stride: usize,
    cursor: i32,
    pending: usize,
    work: Option<FlowBuffers>,
}

impl FlowField {
    pub fn new(nav: &NavGrid, goal_tile: usize, mask: i32, team: Option<i32>) -> Self {
        let (gx, gy) = (goal_tile as i32 % nav.width, goal_tile as i32 / nav.width);
        Self {
            goal_tile,
            mask,
            team,
            revision: nav.revision,
            checked_at: nav.revision,
            stale: false,
            chunks: vec![((gy >> 4) * nav.chunk_columns + (gx >> 4)) as usize],
            stride: nav.width as usize + 2,
            cursor: 0,
            pending: 1,
            work: None,
        }
    }

    pub fn is_current(&mut self, nav: &NavGrid) -> bool {
        if self.checked_at != nav.revision && !self.stale {
            self.stale = nav.changed_chunks_since(&self.chunks, self.checked_at);
            if !self.stale {
                self.checked_at = nav.revision;
            }
        }
        !self.stale
    }

    fn repair(&mut self, nav: &NavGrid, pool: &mut Vec<FlowBuffers>) -> Self {
        let mut next = Self::new(nav, self.goal_tile, self.mask, self.team);
        let Some(mut work) = self.work.take() else {
            return next;
        };
        let (gx, gy) = (
            self.goal_tile as i32 % nav.width,
            self.goal_tile as i32 / nav.width,
        );
        let mut cut = self.cursor + 1;
        let mut dirty = Vec::new();
        for &id in &self.chunks {
            let (cx, cy) = (id as i32 % nav.chunk_columns, id as i32 / nav.chunk_columns);
            if nav.chunk_version(cx, cy) <= self.checked_at {
                continue;
            }
            dirty.push(id);
            let dx = 0
                .max(cx * CHUNK_SIZE - 1 - gx)
                .max(gx - (cx + 1) * CHUNK_SIZE);
            let dy = 0
                .max(cy * CHUNK_SIZE - 1 - gy)
                .max(gy - (cy + 1) * CHUNK_SIZE);
            cut = cut.min(10 * dx.max(dy) + 4 * dx.min(dy));
        }
        if cut <= 28 {
            if pool.len() < 2 {
                pool.push(work);
            }
            return next;
        }
        // Reuse the proven inner wave and rewind at least one wet diagonal.
        for bucket in &mut work.buckets {
            for id in bucket.drain(..) {
                if !work.settled[id] {
                    work.costs[id] = UNVISITED;
                }
            }
        }
        next.pending = 0;
        next.cursor = cut;
        while let Some(&id) = work.expanded.last() {
            let score = work.costs[id];
            if score < cut - 28 {
                break;
            }
            work.expanded.pop();
            work.settled[id] = false;
            if score >= cut {
                work.costs[id] = UNVISITED;
            } else {
                work.buckets[score as usize % BUCKETS].push(id);
                next.cursor = score;
                next.pending += 1;
            }
        }
        next.chunks.clear();
        for &id in &dirty {
            work.loaded[id] = false;
        }
        next.chunks
            .extend(self.chunks.iter().copied().filter(|&i| work.loaded[i]));
        for id in dirty {
            next.load_chunk(
                nav,
                id as i32 % nav.chunk_columns,
                id as i32 / nav.chunk_columns,
                &mut work,
            );
        }
        next.work = Some(work);
        next
    }

    fn start(&mut self, nav: &NavGrid, mut work: FlowBuffers) -> FlowBuffers {
        work.reset();
        self.chunks.clear();
        let (x, y) = (
            self.goal_tile as i32 % nav.width,
            self.goal_tile as i32 / nav.width,
        );
        self.load_chunk(nav, x >> 4, y >> 4, &mut work);
        let goal = self.padded(x, y);
        work.costs[goal] = 0;
        work.buckets[0].push(goal);
        self.cursor = 0;
        self.pending = 1;
        work
    }

    fn load_chunk(&mut self, nav: &NavGrid, cx: i32, cy: i32, work: &mut FlowBuffers) {
        let id = (cy * nav.chunk_columns + cx) as usize;
        if work.loaded[id] {
            return;
        }
        work.loaded[id] = true;
        self.chunks.push(id);
        let (left, top) = (cx * CHUNK_SIZE, cy * CHUNK_SIZE);
        let (right, bottom) = (
            (left + CHUNK_SIZE).min(nav.width),
            (top + CHUNK_SIZE).min(nav.height),
        );
        let free = nav.open_chunk(cx, cy, self.mask);
        let wet_chunk = nav.has_shallows
            && nav.shortcut_mask(self.mask) != self.mask
            && nav.has_shallows_in_chunk(cx, cy);
        for y in top..bottom {
            for x in left..right {
                let cell = self.padded(x, y);
                work.settled[cell] = false;
                work.wading[cell] = wet_chunk && nav.is_unfrozen_shallows(nav.index(x, y));
                work.costs[cell] = if free || nav.is_walkable(x, y, self.mask, self.team, None) {
                    UNVISITED
                } else {
                    -1
                };
            }
        }
    }

    fn padded(&self, x: i32, y: i32) -> usize {
        (y + 1) as usize * self.stride + (x + 1) as usize
    }

    // An evicted field leaves reusable memory with the cache, never with another live field.
    fn prime(&mut self, nav: &NavGrid, pool: &mut Vec<FlowBuffers>) {
        if self.work.is_none() {
            let work = pool.pop().unwrap_or_else(|| FlowBuffers::new(nav));
            self.work = Some(self.start(nav, work));
        }
    }

    pub fn distance(&mut self, nav: &NavGrid, from: &Vec2i) -> i32 {
        let (x, y) = (milli_to_tile(from.x), milli_to_tile(from.y));
        if !self.is_current(nav) || !nav.in_bounds(x, y) {
            return -1;
        }
        let tile = self.padded(x, y);
        let mut work = match self.work.take() {
            Some(work) => work,
            None => self.start(nav, FlowBuffers::new(nav)),
        };
        self.load_chunk(nav, x >> 4, y >> 4, &mut work);
        if work.costs[tile] >= 0 {
            self.advance(nav, tile, &mut work);
        }
        let distance = if work.settled[tile] {
            work.costs[tile]
        } else {
            -1
        };
        self.work = Some(work);
        distance
    }

    fn advance(&mut self, nav: &NavGrid, tile: usize, work: &mut FlowBuffers) {
        while self.pending > 0 && !work.settled[tile] {
            let score = self.cursor;
            while let Some(id) = work.buckets[score as usize % BUCKETS].pop() {
                self.pending -= 1;
                if work.costs[id] != score {
                    continue;
                }
                work.settled[id] = true;
                work.expanded.push(id);
                let x = (id % self.stride) as i32 - 1;
                let y = (id / self.stride) as i32 - 1;
                let (cx, cy) = (x >> 4, y >> 4);
                let adj_x = adjacent_chunk(x, nav.width);
                let adj_y = adjacent_chunk(y, nav.height);
                if adj_x != 0 {
                    self.load_chunk(nav, cx + adj_x, cy, work);
                }
                if adj_y != 0 {
                    self.load_chunk(nav, cx, cy + adj_y, work);
                }
                if adj_x != 0 && adj_y != 0 {
                    self.load_chunk(nav, cx + adj_x, cy + adj_y, work);
                }
                for (dx, dy, weight) in STEPS {
                    let x_step = id.wrapping_add_signed(dx as isize);
                    let y_step = id.wrapping_add_signed(dy as isize * self.stride as isize);
                    let neighbor = self.padded(x + dx, y + dy);
                    if work.costs[neighbor] < 0
                        || nav.is_step_blocked_by_railing(x, y, x + dx, y + dy)
                        || dx != 0 && dy != 0 && (work.costs[x_step] < 0 || work.costs[y_step] < 0)
                    {
                        continue;
                    }
                    // The forward traveler pays for entering this tile, hence the weight at id.
                    let cost = score + weight * if work.wading[id] { 2 } else { 1 };
                    if cost < work.costs[neighbor] {
                        work.costs[neighbor] = cost;
                        work.buckets[cost as usize % BUCKETS].push(neighbor);
                        self.pending += 1;
                    }
                }
                if id == tile {
                    return;
                }
            }
            self.cursor += 1;
        }
    }

    fn downhill(&self, nav: &NavGrid, tile: usize, work: &FlowBuffers) -> usize {
        let (x, y) = (tile as i32 % nav.width, tile as i32 / nav.width);
        let (gx, gy) = (
            self.goal_tile as i32 % nav.width,
            self.goal_tile as i32 / nav.width,
        );
        let origin = self.padded(x, y);
        let (mut best, mut nearest) = (tile, i32::MAX);
        for (dx, dy, weight) in STEPS {
            let (nx, ny) = (x + dx, y + dy);
            if nav.is_step_blocked_by_railing(x, y, nx, ny) {
                continue;
            }
            let other = self.padded(nx, ny);
            if !work.settled[other] {
                continue;
            }
            let cost = weight * if work.wading[other] { 2 } else { 1 };
            if work.costs[other] + cost != work.costs[origin]
                || dx != 0
                    && dy != 0
                    && (work.costs[self.padded(nx, y)] < 0 || work.costs[self.padded(x, ny)] < 0)
            {
                continue;
            }
            let score = (gx - nx).pow(2) + (gy - ny).pow(2);
            if score < nearest {
                nearest = score;
                best = nav.index(nx, ny);
            }
        }
        best
    }

    pub fn next(&mut self, nav: &NavGrid, from: &Vec2i, look_ahead: bool) -> Option<Vec2i> {
        if self.distance(nav, from) <= 0 {
            return None;
        }
        let work = self.work.as_ref()?;
        let (ox, oy) = (milli_to_tile(from.x), milli_to_tile(from.y));
        let mut tile = nav.index(ox, oy);
        let mut waypoint = None;
        for i in 0..if look_ahead { 4 } else { 1 } {
            if tile == self.goal_tile {
                break;
            }
            let next = self.downhill(nav, tile, work);
            if next == tile {
                break;
            }
            let (x, y) = (next as i32 % nav.width, next as i32 / nav.width);
            let mut point = tile_center(x, y);
            if look_ahead && x == ox {
                point.x = from.x;
            }
            if look_ahead && y == oy {
                point.y = from.y;
            }
            let mask = if i == 0 {
                self.mask
            } else {
                nav.shortcut_mask(self.mask)
            };
            if !nav.can_travel(from, &point, mask, self.team, None) {
                break;
            }
            waypoint = Some(point);
            tile = next;
        }
        waypoint
    }
}

fn adjacent_chunk(coordinate: i32, limit: i32) -> i32 {
    if coordinate & 15 == 0 && coordinate > 0 {
        -1
    } else {
        i32::from(coordinate & 15 == 15 && coordinate + 1 < limit)
    }
}

pub struct FlowFieldCache {
    capacity: usize,
    entries: VecDeque<FlowField>,
    pool: Vec<FlowBuffers>,
}

impl Default for FlowFieldCache {
    fn default() -> Self {
        Self::new(8)
    }
}

impl FlowFieldCache {
    pub fn new(capacity: usize) -> Self {
        assert!(capacity > 0);
        Self {
            capacity,
            entries: VecDeque::new(),
            pool: Vec::new(),
        }
    }

    pub fn get(
        &mut self,
        nav: &NavGrid,
        goal: &Vec2i,
        mask: i32,
        team: Option<i32>,
    ) -> Option<&mut FlowField> {
        let resolved = nav.resolve_goal(goal, mask, team)?;
        let tile = nav.index(milli_to_tile(resolved.x), milli_to_tile(resolved.y));
        let index = self
            .entries
            .iter()
            .position(|f| f.goal_tile == tile && f.mask == mask && f.team == team);
        let mut field = if let Some(mut hit) = index.and_then(|index| self.entries.remove(index)) {
            if hit.is_current(nav) {
                hit
            } else {
                hit.repair(nav, &mut self.pool)
            }
        } else {
            FlowField::new(nav, tile, mask, team)
        };
        if self.entries.len() >= self.capacity
            && let Some(mut old) = self.entries.pop_front()
            && self.pool.len() < 2
            && let Some(work) = old.work.take()
        {
            self.pool.push(work);
        }
        // Reuse at most two detached worksets. An unqueried field needs no grid allocation.
        if field.work.is_none() && !self.pool.is_empty() {
            field.prime(nav, &mut self.pool);
        }
        self.entries.push_back(field);
        self.entries.back_mut()
    }
}
