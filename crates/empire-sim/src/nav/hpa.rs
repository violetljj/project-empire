mod chunk;
#[cfg(test)]
mod tests;

use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, VecDeque};

use empire_contracts::generated::Vec2i;

use self::chunk::{ADJACENT, Chunk, STRIDE, local_distance};
use super::clearance::tile_center;
use super::{CHUNK_SIZE, NavGrid};
use crate::math::{MILLI_TILE, milli_to_tile};

type LayerKey = (i32, Option<i32>);
type RouteKey = (i32, i32, i32, i32, LayerKey, usize, bool);
type Frontier = BinaryHeap<(Reverse<i32>, i32, Reverse<usize>)>;
const ROUTE_LIMIT: usize = 256;
const NO_PARENT: usize = usize::MAX;

struct Route {
    points: Vec<Vec2i>,
    chunks: Vec<usize>,
    revision: u32,
}

struct TileComponent {
    revision: u32,
    groups: Vec<u32>,
    next_id: u32,
}

#[derive(Clone, Copy, Default)]
struct Visit {
    epoch: u32,
    cost: i32,
    parent: usize,
}

pub(super) struct HpaPathfinder {
    layers: BTreeMap<LayerKey, Vec<Option<Chunk>>>,
    routes: BTreeMap<RouteKey, Route>,
    route_order: VecDeque<RouteKey>,
    disconnected: BTreeMap<LayerKey, TileComponent>,
    search: Search,
}

struct Search {
    visits: Vec<Visit>,
    frontier: Frontier,
    watched: Watched,
    epoch: u32,
    goal_x: i32,
    goal_y: i32,
}

// A search revisits the same chunk through many portals. The cache only
// asks whether *any* of these chunks changed, never for a sorted traversal.
#[derive(Default)]
struct Watched {
    marked: Vec<bool>,
    ids: Vec<usize>,
}

impl Watched {
    fn begin(&mut self, count: usize) {
        for id in self.ids.drain(..) {
            self.marked[id] = false;
        }
        self.marked.resize(count, false);
    }

    #[inline]
    fn insert(&mut self, id: usize) {
        if !self.marked[id] {
            self.marked[id] = true;
            self.ids.push(id);
        }
    }
}

impl HpaPathfinder {
    pub fn new(tiles: usize) -> Self {
        Self {
            layers: BTreeMap::new(),
            routes: BTreeMap::new(),
            route_order: VecDeque::new(),
            disconnected: BTreeMap::new(),
            search: Search {
                visits: vec![Visit::default(); tiles],
                frontier: BinaryHeap::new(),
                watched: Watched::default(),
                epoch: 0,
                goal_x: 0,
                goal_y: 0,
            },
        }
    }

    pub fn find_path(
        &mut self,
        grid: &NavGrid,
        start: &Vec2i,
        request: &Vec2i,
        domain: LayerKey,
        limit: Option<usize>,
        smooth: bool,
    ) -> Vec<Vec2i> {
        let (mask, team) = domain;
        let Some(goal) = grid.resolve_goal(request, mask, team) else {
            return Vec::new();
        };
        let (sx, sy) = (milli_to_tile(start.x), milli_to_tile(start.y));
        if !grid.is_walkable(sx, sy, mask, team, None) {
            return Vec::new();
        }
        if smooth && grid.can_travel(start, &goal, grid.shortcut_mask(mask), team, None) {
            return vec![goal];
        }
        let source = grid.index(sx, sy);
        let target = grid.index(milli_to_tile(goal.x), milli_to_tile(goal.y));
        if self
            .disconnected
            .get(&domain)
            .is_some_and(|c| c.revision == grid.revision && c.groups[source] != c.groups[target])
        {
            return Vec::new();
        }
        let limit = limit.unwrap_or(self.search.visits.len());
        let key = (start.x, start.y, goal.x, goal.y, domain, limit, smooth);
        if let Some(route) = self.routes.get_mut(&key) {
            if route.revision == grid.revision
                || !grid.changed_chunks_since(&route.chunks, route.revision)
            {
                route.revision = grid.revision;
                return route.points.clone();
            }
            self.routes.remove(&key);
            self.route_order.retain(|&old| old != key);
        }
        self.search
            .begin(&goal, (grid.chunk_columns * grid.chunk_rows) as usize);
        let layer = self.layers.entry(domain).or_insert_with(|| {
            (0..grid.chunk_columns * grid.chunk_rows)
                .map(|_| None)
                .collect()
        });
        let endpoints = (source, target);
        let exhausted = self.search.advance(grid, layer, endpoints, domain, limit);
        let path = if self.search.visits[target].epoch == self.search.epoch {
            self.search
                .reconstruct(grid, layer, start, goal, endpoints, domain, smooth)
        } else {
            if exhausted {
                self.learn(grid, source, target, domain);
            }
            Vec::new()
        };
        if path.len() <= ROUTE_LIMIT {
            if self.routes.len() == ROUTE_LIMIT
                && let Some(old) = self.route_order.pop_front()
            {
                self.routes.remove(&old);
            }
            self.route_order.push_back(key);
            self.routes.insert(
                key,
                Route {
                    points: path.clone(),
                    revision: grid.revision,
                    chunks: self.search.watched.ids.clone(),
                },
            );
        }
        path
    }

    fn learn(&mut self, grid: &NavGrid, from: usize, to: usize, (mask, team): LayerKey) {
        let layer = self
            .disconnected
            .entry((mask, team))
            .or_insert_with(|| TileComponent {
                revision: grid.revision,
                groups: vec![0; self.search.visits.len()],
                next_id: 1,
            });
        if layer.revision != grid.revision {
            layer.revision = grid.revision;
            layer.groups.fill(0);
            layer.next_id = 1;
        }
        if layer.groups[from] != 0 || layer.groups[to] != 0 {
            return;
        }
        let id = layer.next_id;
        layer.next_id += 1;
        layer.groups[to] = id;
        let mut queue = VecDeque::from([to]);
        while let Some(tile) = queue.pop_front() {
            let (x, y) = (tile as i32 % grid.width, tile as i32 / grid.width);
            for (nx, ny) in [(x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)] {
                if !grid.in_bounds(nx, ny) {
                    continue;
                }
                let i = grid.index(nx, ny);
                if layer.groups[i] == 0
                    && !grid.is_step_blocked_by_railing(x, y, nx, ny)
                    && grid.is_walkable(nx, ny, mask, team, None)
                {
                    layer.groups[i] = id;
                    queue.push_back(i);
                }
            }
        }
    }
}

fn lookup<'a>(
    grid: &NavGrid,
    layer: &'a mut [Option<Chunk>],
    watched: &mut Watched,
    tile: usize,
    (mask, team): LayerKey,
) -> &'a mut Chunk {
    let (x, y) = (
        (tile as i32 % grid.width) >> 4,
        (tile as i32 / grid.width) >> 4,
    );
    let id = (y * grid.chunk_columns + x) as usize;
    watched.insert(id);
    let version = grid.chunk_version(x, y);
    let slot = &mut layer[id];
    if slot.as_ref().is_some_and(|chunk| chunk.version != version) {
        *slot = None;
    }
    slot.get_or_insert_with(|| Chunk::new(grid, id, version, mask, team))
}

impl Search {
    fn begin(&mut self, goal: &Vec2i, chunks: usize) {
        self.frontier.clear();
        self.watched.begin(chunks);
        self.epoch = self.epoch.wrapping_add(1).max(1);
        if self.epoch == 1 {
            self.visits.fill(Visit::default());
        }
        self.goal_x = milli_to_tile(goal.x);
        self.goal_y = milli_to_tile(goal.y);
    }

    fn visit(&mut self, tile: usize, cost: i32, parent: usize, width: i32) {
        let previous = self.visits[tile];
        if previous.epoch == self.epoch && previous.cost <= cost {
            return;
        }
        self.visits[tile] = Visit {
            epoch: self.epoch,
            cost,
            parent,
        };
        let h =
            (tile as i32 % width - self.goal_x).abs() + (tile as i32 / width - self.goal_y).abs();
        self.frontier.push((Reverse(cost + h), cost, Reverse(tile)));
    }

    fn advance(
        &mut self,
        grid: &NavGrid,
        layer: &mut [Option<Chunk>],
        (source, target): (usize, usize),
        domain: LayerKey,
        limit: usize,
    ) -> bool {
        let (mask, _) = domain;
        let shortcut = grid.shortcut_mask(mask);
        lookup(grid, layer, &mut self.watched, source, domain);
        let goal = lookup(grid, layer, &mut self.watched, target, domain);
        let (goal_id, goal_local) = (goal.id, goal.local(target, grid.width));
        // The goal field outlives mutable layer lookups; expansion fields
        // below are borrowed only for the duration of one chunk visit.
        let goal_distances = goal.distances(goal_local).copied();
        self.visit(source, 0, NO_PARENT, grid.width);
        let mut expansions = 0;
        while let Some((_, cost, Reverse(tile))) = self.frontier.pop() {
            if expansions >= limit {
                break;
            }
            if self.visits[tile].cost != cost {
                continue;
            }
            if tile == target {
                break;
            }
            expansions += 1;
            let chunk = lookup(grid, layer, &mut self.watched, tile, domain);
            let from = chunk.portal(tile);
            if tile == source
                || from.is_some_and(|p| p.crossings.contains(&self.visits[tile].parent))
            {
                let local = from.map_or_else(|| chunk.local(tile, grid.width), |p| p.local);
                let distances = chunk.distances(local);
                if chunk.id == goal_id {
                    let distance = local_distance(goal_local, local, goal_distances.as_ref());
                    if distance >= 0 {
                        self.visit(target, cost + distance, tile, grid.width);
                    }
                }
                for p in &chunk.portals {
                    if p.tile != tile {
                        let distance = local_distance(local, p.local, distances);
                        if distance >= 0 {
                            self.visit(p.tile, cost + distance, tile, grid.width);
                        }
                    }
                }
            }
            if let Some(from) = from {
                for &other in &from.crossings {
                    let wet = mask != shortcut
                        && (grid.is_unfrozen_shallows(tile) || grid.is_unfrozen_shallows(other));
                    self.visit(other, cost + 1 + i32::from(wet), tile, grid.width);
                }
            }
        }
        expansions < limit
    }

    #[allow(
        clippy::too_many_arguments,
        reason = "Path reconstruction consumes the resolved search and its original query context"
    )]
    fn reconstruct(
        &mut self,
        grid: &NavGrid,
        layer: &mut [Option<Chunk>],
        start: &Vec2i,
        goal: Vec2i,
        (source, target): (usize, usize),
        domain: LayerKey,
        smooth: bool,
    ) -> Vec<Vec2i> {
        let (mask, team) = domain;
        let shortcut = grid.shortcut_mask(mask);
        let center = |tile| tile_center(tile as i32 % grid.width, tile as i32 / grid.width);
        let mut chain = Vec::new();
        let mut tile = target;
        while tile != source {
            chain.push(tile);
            tile = self.visits[tile].parent;
        }
        let mut points = vec![center(source)];
        let mut previous = source;
        for tile in chain.into_iter().rev() {
            let previous_id = lookup(grid, layer, &mut self.watched, previous, domain).id;
            let chunk = lookup(grid, layer, &mut self.watched, tile, domain);
            let end = center(tile);
            let last = &points[points.len() - 1];
            if previous_id == chunk.id
                && !chunk.clear
                && !grid.can_travel(last, &end, shortcut, team, None)
            {
                let Some(distances) = chunk.distances(chunk.local(tile, grid.width)) else {
                    return Vec::new();
                };
                let mut local = chunk.local(previous, grid.width);
                while distances[local] > 0 {
                    let next = ADJACENT.into_iter().enumerate().find_map(|(dir, step)| {
                        let next = local.wrapping_add_signed(step);
                        let edge = i16::from(chunk.open[local].max(chunk.open[next]));
                        (chunk.edges[local] & (1 << dir) == 0
                            && distances[next] >= 0
                            && distances[next] == distances[local] - edge)
                            .then_some(next)
                    });
                    let Some(next) = next else { return Vec::new() };
                    local = next;
                    points.push(tile_center(
                        chunk.x + (local % STRIDE) as i32 - 1,
                        chunk.y + (local / STRIDE) as i32 - 1,
                    ));
                }
            } else if smooth {
                points.push(end);
            } else {
                let first = last.clone();
                trace_segment(&first, &end, MILLI_TILE, |x, y| {
                    points.push(tile_center(x, y))
                });
            }
            previous = tile;
        }
        if points.last() != Some(&goal) {
            points.push(goal.clone());
        }
        if !smooth {
            if points.len() > 1 && points.first() == Some(start) {
                points.remove(0);
            }
            return points;
        }
        let mut pulled = Vec::new();
        let mut anchor = start;
        for i in 1..points.len() {
            trace_segment(anchor, &points[i], CHUNK_SIZE * MILLI_TILE, |x, y| {
                self.watched.insert((y * grid.chunk_columns + x) as usize);
            });
            if !grid.can_travel(anchor, &points[i], shortcut, team, None) {
                anchor = &points[i - 1];
                pulled.push(anchor.clone());
            }
        }
        pulled.push(goal);
        pulled
    }
}

fn trace_segment(from: &Vec2i, to: &Vec2i, span: i32, mut visit: impl FnMut(i32, i32)) {
    let (mut x, mut y) = (from.x.div_euclid(span), from.y.div_euclid(span));
    let (ex, ey) = (to.x.div_euclid(span), to.y.div_euclid(span));
    let (dx, dy) = (i64::from(to.x - from.x), i64::from(to.y - from.y));
    let (sx, sy) = (dx.signum() as i32, dy.signum() as i32);
    let mut cross_x = i64::from(((x + i32::from(sx > 0)) * span - from.x).abs()) * dy.abs();
    let mut cross_y = i64::from(((y + i32::from(sy > 0)) * span - from.y).abs()) * dx.abs();
    while (x, y) != (ex, ey) {
        let move_x = x != ex && (y == ey || cross_x <= cross_y);
        let move_y = y != ey && (x == ex || cross_y <= cross_x);
        if move_x && move_y && span > MILLI_TILE {
            visit(x + sx, y);
            visit(x, y + sy);
        }
        if move_x {
            x += sx;
            cross_x += i64::from(span) * dy.abs();
        }
        if move_y {
            y += sy;
            cross_y += i64::from(span) * dx.abs();
        }
        visit(x, y);
    }
}
