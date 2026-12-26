mod half_step;

use std::collections::{BTreeMap, VecDeque};
use std::sync::PoisonError;

use empire_contracts::generated::Vec2i;

use super::frontier::Frontier;
use super::{
    CHUNK_SIZE, FlowField, NavGrid, TravelProfile, clear_shortcut, clear_sweep, standing_point,
};
use crate::math::MILLI_TILE;

const HALF_TILE: i32 = MILLI_TILE / 2;
const MOVES: [(i32, i32, i32); 8] = [
    (1, 0, 10),
    (-1, 0, 10),
    (0, 1, 10),
    (0, -1, 10),
    (1, 1, 14),
    (1, -1, 14),
    (-1, 1, 14),
    (-1, -1, 14),
];
type RepairKey = (i32, i32, i32, i32, i32, i32, Option<i32>);

#[derive(Default)]
pub(super) struct RepairCache {
    revision: u32,
    paths: BTreeMap<RepairKey, Vec<Vec2i>>,
    order: VecDeque<RepairKey>,
    lattice: Lattice,
}

const NO_PARENT: usize = usize::MAX;
const UNREACHED: i32 = 0x3fff_ffff;
const CLOSED: i32 = -1;

#[derive(Clone, Copy, Default)]
struct Visit {
    epoch: u32,
    cost: i32,
    parent: usize,
}

#[derive(Default)]
struct Lattice {
    left: i32,
    top: i32,
    width: i32,
    height: i32,
    goal_x: i32,
    goal_y: i32,
    visits: Vec<Visit>,
    epoch: u32,
    frontier: Frontier,
}

impl Lattice {
    fn begin(&mut self, nav: &NavGrid, start: &Vec2i, end: &Vec2i, local: bool) {
        let (ax, ay) = (start.x.div_euclid(HALF_TILE), start.y.div_euclid(HALF_TILE));
        let (bx, by) = (end.x.div_euclid(HALF_TILE), end.y.div_euclid(HALF_TILE));
        let (left, top, right, bottom) = if local {
            (
                (ax.min(bx) - 4).max(0),
                (ay.min(by) - 4).max(0),
                (ax.max(bx) + 5).min(2 * nav.width),
                (ay.max(by) + 5).min(2 * nav.height),
            )
        } else {
            (0, 0, 2 * nav.width, 2 * nav.height)
        };
        let (width, height) = (right - left + 1, bottom - top + 1);
        let cells = (width * height) as usize;
        self.left = left;
        self.top = top;
        self.width = width;
        self.height = height;
        self.goal_x = (end.x + HALF_TILE / 2).div_euclid(HALF_TILE);
        self.goal_y = (end.y + HALF_TILE / 2).div_euclid(HALF_TILE);
        self.reset(cells);
    }

    // A local repair and a full-map fallback can use different origins,
    // dimensions and exclusions. Only this search's visits have meaning.
    fn reset(&mut self, cells: usize) {
        if self.visits.len() < cells {
            self.visits.resize(cells, Visit::default());
        }
        self.epoch = self.epoch.wrapping_add(1);
        if self.epoch == 0 {
            self.visits.fill(Visit::default());
            self.epoch = 1;
        }
        self.frontier.clear();
    }

    fn cost(&self, id: usize) -> i32 {
        let visit = &self.visits[id];
        if visit.epoch == self.epoch {
            visit.cost
        } else {
            UNREACHED
        }
    }

    fn index(&self, x: i32, y: i32) -> usize {
        ((y - self.top) * self.width + x - self.left) as usize
    }

    fn coordinates(&self, id: usize) -> (i32, i32) {
        (
            self.left + id as i32 % self.width,
            self.top + id as i32 / self.width,
        )
    }

    fn enqueue(&mut self, x: i32, y: i32, cost: i32, parent: usize) {
        let id = self.index(x, y);
        let (dx, dy) = ((x - self.goal_x).abs(), (y - self.goal_y).abs());
        let score = cost + 10 * dx.max(dy) + 4 * dx.min(dy);
        self.frontier.push(score as usize, id);
        self.visits[id] = Visit {
            epoch: self.epoch,
            cost,
            parent,
        };
    }
}

fn lattice_point(x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: x * HALF_TILE,
        y: y * HALF_TILE,
    }
}

fn lattice_path(
    lattice: &mut Lattice,
    nav: &NavGrid,
    start: &Vec2i,
    end: &Vec2i,
    profile: TravelProfile<'_>,
    local: bool,
) -> Vec<Vec2i> {
    lattice.begin(nav, start, end, local);
    let (fx, fy) = (start.x.div_euclid(HALF_TILE), start.y.div_euclid(HALF_TILE));
    let (cx, cy) = (
        fx + i32::from(start.x.rem_euclid(HALF_TILE) != 0),
        fy + i32::from(start.y.rem_euclid(HALF_TILE) != 0),
    );
    for y in fy..=cy {
        for x in fx..=cx {
            if clear_sweep(nav, start, &lattice_point(x, y), profile) {
                lattice.enqueue(x, y, 0, NO_PARENT);
            }
        }
    }
    let wades = nav.shortcut_mask(profile.mask) != profile.mask;
    while let Some(id) = lattice.frontier.pop() {
        // All path costs are non-negative. A closed node cannot be
        // improved and any older copy still in the frontier is ignored.
        let distance = std::mem::replace(&mut lattice.visits[id].cost, CLOSED);
        if distance == CLOSED {
            continue;
        }
        let (x, y) = lattice.coordinates(id);
        let point = lattice_point(x, y);
        if (point.x - end.x).abs().max((point.y - end.y).abs()) <= HALF_TILE
            && clear_sweep(nav, &point, end, profile)
        {
            let mut path = vec![end.clone()];
            let mut node = id;
            while node != NO_PARENT {
                let (x, y) = lattice.coordinates(node);
                path.push(lattice_point(x, y));
                node = lattice.visits[node].parent;
            }
            path.reverse();
            return pull(nav, start, &path, profile);
        }
        for (dx, dy, weight) in MOVES {
            let (nx, ny) = (x + dx, y + dy);
            if !(lattice.left..lattice.left + lattice.width).contains(&nx)
                || !(lattice.top..lattice.top + lattice.height).contains(&ny)
            {
                continue;
            }
            let next = lattice.index(nx, ny);
            let wet = wades && nav.is_unfrozen_shallows(nav.index(nx / 2, ny / 2));
            let cost = distance + weight * if wet { 2 } else { 1 };
            let old = lattice.cost(next);
            if cost >= old {
                continue;
            }
            match half_step::edge(nav, profile, (x, y), (nx, ny), old != UNREACHED) {
                half_step::Edge::Clear => lattice.enqueue(nx, ny, cost, id),
                half_step::Edge::Blocked => {}
                half_step::Edge::BlockedNode => {
                    // An invalid endpoint cannot be entered from another side.
                    lattice.visits[next] = Visit {
                        epoch: lattice.epoch,
                        cost: CLOSED,
                        parent: NO_PARENT,
                    };
                }
            }
        }
    }
    Vec::new()
}

fn pull(nav: &NavGrid, start: &Vec2i, points: &[Vec2i], profile: TravelProfile<'_>) -> Vec<Vec2i> {
    let mut result = Vec::new();
    let mut anchor = start;
    let mut first = 0;
    while first < points.len() {
        if !clear_sweep(nav, anchor, &points[first], profile) {
            return Vec::new();
        }
        let mut last = first;
        if points.len() - first < 48 {
            while last + 1 < points.len() && clear_shortcut(nav, anchor, &points[last + 1], profile)
            {
                last += 1;
            }
        } else {
            let (mut stride, mut blocked) = (1, points.len());
            while last + 1 < points.len() {
                let candidate = (first + stride).min(points.len() - 1);
                if !clear_shortcut(nav, anchor, &points[candidate], profile) {
                    blocked = candidate;
                    break;
                }
                last = candidate;
                stride *= 2;
            }
            while last + 1 < blocked {
                let middle = (last + blocked) / 2;
                if clear_shortcut(nav, anchor, &points[middle], profile) {
                    last = middle;
                } else {
                    blocked = middle;
                }
            }
        }
        anchor = &points[last];
        result.push(anchor.clone());
        first = last + 1;
    }
    result
}

fn repair_edge(
    nav: &NavGrid,
    start: &Vec2i,
    end: &Vec2i,
    profile: TravelProfile<'_>,
) -> Vec<Vec2i> {
    let mut cache = nav.repairs.lock().unwrap_or_else(PoisonError::into_inner);
    if profile.excluded_tiles.is_some() {
        return lattice_path(&mut cache.lattice, nav, start, end, profile, true);
    }
    let key = (
        start.x,
        start.y,
        end.x,
        end.y,
        profile.mask,
        profile.radius,
        profile.team,
    );
    if cache.revision != nav.revision {
        cache.revision = nav.revision;
        cache.paths.clear();
        cache.order.clear();
    }
    if let Some(path) = cache.paths.get(&key) {
        return path.clone();
    }
    let path = lattice_path(&mut cache.lattice, nav, start, end, profile, true);
    if cache.paths.len() == 64
        && let Some(old) = cache.order.pop_front()
    {
        cache.paths.remove(&old);
    }
    cache.paths.insert(key, path.clone());
    cache.order.push_back(key);
    path
}

pub fn find_clearance_path(
    nav: &NavGrid,
    start: &Vec2i,
    goal: &Vec2i,
    profile: TravelProfile<'_>,
    guide: Option<&[Vec2i]>,
) -> Vec<Vec2i> {
    let Some(resolved) = nav.resolve_goal(goal, profile.mask, profile.team) else {
        return Vec::new();
    };
    if !clear_sweep(nav, start, start, profile) {
        return Vec::new();
    }
    let Some(end) = standing_point(nav, &resolved, profile) else {
        return Vec::new();
    };
    if guide.is_none() && clear_shortcut(nav, start, &end, profile) {
        return vec![end];
    }
    let computed;
    let tiles = match guide {
        Some(guide) => guide,
        None => {
            computed = nav.find_path(start, &end, profile.mask, None, profile.team, false);
            &computed
        }
    };
    if tiles.is_empty() {
        return Vec::new();
    }
    let mut points = Vec::new();
    let mut previous = start.clone();
    let span = CHUNK_SIZE * MILLI_TILE;
    for tile in tiles {
        let (cx, cy) = (tile.x.div_euclid(span), tile.y.div_euclid(span));
        let can_skip =
            profile.excluded_tiles.is_none() && nav.open_chunk(cx, cy, profile.mask) && {
                let inset = profile.radius.max(1);
                let left = cx * span + profile.radius;
                let top = cy * span + profile.radius;
                let right = ((cx + 1) * span).min(nav.width * MILLI_TILE) - inset;
                let bottom = ((cy + 1) * span).min(nav.height * MILLI_TILE) - inset;
                [&previous, tile]
                    .into_iter()
                    .all(|p| (left..=right).contains(&p.x) && (top..=bottom).contains(&p.y))
            };
        if can_skip || clear_sweep(nav, &previous, tile, profile) {
            points.push(tile.clone());
            previous = tile.clone();
            continue;
        }
        let Some(point) = standing_point(nav, tile, profile) else {
            break;
        };
        if point == *tile || !clear_sweep(nav, &previous, &point, profile) {
            if (previous.x - point.x)
                .abs()
                .max((previous.y - point.y).abs())
                > 2 * MILLI_TILE
            {
                break;
            }
            let repair = repair_edge(nav, &previous, &point, profile);
            if repair.is_empty() {
                break;
            }
            points.extend(repair);
        } else {
            points.push(point.clone());
        }
        previous = point;
    }
    if previous == end {
        pull(nav, start, &points, profile)
    } else {
        let mut cache = nav.repairs.lock().unwrap_or_else(PoisonError::into_inner);
        lattice_path(&mut cache.lattice, nav, start, &end, profile, false)
    }
}

pub fn plan_route(
    nav: &NavGrid,
    start: &Vec2i,
    goal: &Vec2i,
    profile: TravelProfile<'_>,
    field: Option<&mut FlowField>,
) -> Vec<Vec2i> {
    if clear_shortcut(nav, start, goal, profile) {
        return vec![goal.clone()];
    }
    route_around_obstacle(nav, start, goal, profile, field)
}

pub fn route_around_obstacle(
    nav: &NavGrid,
    start: &Vec2i,
    goal: &Vec2i,
    profile: TravelProfile<'_>,
    field: Option<&mut FlowField>,
) -> Vec<Vec2i> {
    let mut raw = Vec::new();
    let mut reached = false;
    if let Some(field) = field
        && field.distance(nav, start) >= 0
    {
        let mut from = start.clone();
        while let Some(next) = field.next(nav, &from, false) {
            raw.push(next.clone());
            if next == *goal || clear_shortcut(nav, &next, goal, profile) {
                raw.push(goal.clone());
                reached = true;
                break;
            }
            from = next;
        }
    }
    if !reached {
        raw = nav.find_path(start, goal, profile.mask, None, profile.team, false);
    }
    if raw.is_empty() {
        raw
    } else {
        find_clearance_path(nav, start, goal, profile, Some(&raw))
    }
}

#[test]
fn reused_clearance_lattice_forgets_open_and_closed_cells_and_pending_ties() {
    let mut lattice = Lattice {
        width: 5,
        height: 5,
        ..Lattice::default()
    };
    lattice.reset(25);
    lattice.enqueue(1, 0, 10, 0);
    lattice.enqueue(0, 1, 10, 0);
    lattice.enqueue(4, 4, 0, NO_PARENT);
    assert_eq!(lattice.frontier.pop(), Some(5));
    lattice.visits[5].cost = CLOSED;
    lattice.reset(4);
    assert!(lattice.frontier.is_empty());
    assert_eq!(lattice.cost(1), UNREACHED);
    lattice.enqueue(1, 0, 3, NO_PARENT);
    assert_eq!(lattice.cost(1), 3);
    lattice.epoch = u32::MAX;
    lattice.reset(25);
    assert_eq!(lattice.cost(5), UNREACHED);
    assert_eq!(lattice.cost(24), UNREACHED);
    assert!(lattice.frontier.is_empty());
}
