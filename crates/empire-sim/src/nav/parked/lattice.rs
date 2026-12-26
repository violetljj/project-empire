pub(super) mod rims;
mod visits;

use empire_contracts::generated::Vec2i;

use self::visits::{Layout, Visits};
use super::edges::TerrainEdge;
use super::{Extent, ParkedArea};
use crate::nav::frontier::Frontier;

pub(super) const STEPS: [(i32, i32); 8] = [
    (1, 0),
    (-1, 0),
    (0, 1),
    (0, -1),
    (1, 1),
    (1, -1),
    (-1, 1),
    (-1, -1),
];
const POCKET_RADIUS: i32 = 28;
const POCKET_SIDE: i32 = POCKET_RADIUS * 2 + 1;

#[derive(Default)]
pub(super) struct Lattice {
    parents: Vec<u8>,
    seen: Visits,
    queue: Frontier,
    pub(super) sealed: bool,
    pub(super) tested: Extent,
    pocket: super::pocket::Pocket,
    enclosure: Enclosure,
    barrier: super::barrier::Barrier,
    rim_stack: Vec<(i32, u128)>,
}

impl Lattice {
    pub(super) fn begin(&mut self, start: &Vec2i, goal: &Vec2i) {
        self.tested = Extent::new(start, goal);
        self.pocket.reset();
        self.barrier.reset();
    }

    pub fn search(
        &mut self,
        area: &ParkedArea<'_>,
        start: &Vec2i,
        goal: &Vec2i,
        step: i32,
    ) -> (Vec<Vec2i>, bool) {
        let (left, top, right, bottom) = area.bounds;
        let x0 = goal.x - step * ((goal.x - left) / step);
        let y0 = goal.y - step * ((goal.y - top) / step);
        let width = 1 + (right - x0) / step;
        let height = 1 + (bottom - y0) / step;
        self.sealed = false;
        if width <= 0 || height <= 0 {
            return (Vec::new(), false);
        }
        let target_x = (start.x - x0 + step / 2).div_euclid(step);
        let target_y = (start.y - y0 + step / 2).div_euclid(step);
        let point = |x, y| Vec2i {
            x: x0 + x * step,
            y: y0 + y * step,
        };
        let within = |x: i32, y: i32| (x - target_x).abs() <= 2 && (y - target_y).abs() <= 2;
        let enters = (0.max(target_y - 2)..=(height - 1).min(target_y + 2)).any(|y| {
            (0.max(target_x - 2)..=(width - 1).min(target_x + 2))
                .any(|x| area.clear(start, &point(x, y)))
        });
        if !enters {
            return (Vec::new(), false);
        }
        let layout = Layout::new(width, height);
        let home = layout.index((goal.x - x0) / step, (goal.y - y0) / step);
        if layout.cells() > self.parents.len() {
            self.parents.resize(layout.cells(), 0);
        }
        self.seen.begin(layout);
        self.seen.mark(home);
        self.queue.clear();
        self.queue.push(0, home);
        let budget = if step == 160 { 8192 } else { 16384 };
        let check_pocket = step == 40 || area.discs.len() >= 8;
        let mut expanded = 0;
        while expanded < budget {
            let Some(id) = self.queue.pop() else {
                return (Vec::new(), false);
            };
            if expanded == 256
                && check_pocket
                && self.pocket.sealed(area, start, goal, &mut self.tested)
            {
                self.sealed = true;
                return (Vec::new(), false);
            }
            if expanded == 512
                && step == 40
                && self
                    .enclosure
                    .sealed(area, (target_x, target_y), (width, height), point, goal)
            {
                return (Vec::new(), false);
            }
            // The two fine grids share the same forbidden geometry. A
            // separating obstacle chain rules out both without assuming
            // that a failed coarse pass implies a failed fine pass.
            if expanded == 320 && step <= 160 && self.barrier.sealed(area, start, goal) {
                self.tested.include(left, top);
                self.tested.include(right, bottom);
                self.sealed = true;
                return (Vec::new(), false);
            }
            if expanded == 1536
                && step == 40
                && rims::sealed(
                    area,
                    (target_x, target_y),
                    (width, height),
                    point(target_x, target_y),
                    goal,
                    &mut self.rim_stack,
                    &mut self.tested,
                )
            {
                return (Vec::new(), false);
            }
            expanded += 1;
            let (x, y) = layout.coords(id);
            let here = point(x, y);
            self.tested.include(here.x, here.y);
            if within(x, y) && area.clear(start, &here) {
                let mut path = Vec::new();
                let mut anchor = start.clone();
                let mut previous = here;
                let (mut x, mut y) = (x, y);
                let mut node = id;
                while node != home {
                    let (dx, dy) = STEPS[self.parents[node] as usize];
                    (x, y) = (x - dx, y - dy);
                    node = layout.index(x, y);
                    let candidate = point(x, y);
                    if !area.clear(&anchor, &candidate) {
                        anchor = previous;
                        path.push(anchor.clone());
                    }
                    previous = candidate;
                }
                path.push(goal.clone());
                let mut corners = Vec::new();
                let mut first = 0;
                let mut anchor = start;
                while first < path.len() {
                    let mut last = path.len() - 1;
                    while last > first && !area.clear(anchor, &path[last]) {
                        last -= 1;
                    }
                    anchor = &path[last];
                    corners.push(anchor.clone());
                    first = last + 1;
                }
                return (corners, false);
            }
            let mut pending = self.seen.pending(layout, id, x, y);
            if pending == 0 {
                continue;
            }
            let near = area.neighborhood(&here, step);
            pending &= !near.blocked;
            let open = near.terrain_open();
            while pending != 0 {
                let dir = pending.trailing_zeros() as usize;
                pending &= pending - 1;
                let (dx, dy) = STEPS[dir];
                let (nx, ny) = (x + dx, y + dy);
                let child = layout.index(nx, ny);
                let edge = if open {
                    TerrainEdge::Clear
                } else {
                    area.terrain_edge(&point(nx, ny), &here, &near)
                };
                match edge {
                    TerrainEdge::Blocked => {}
                    TerrainEdge::BlockedNode => self.seen.mark(child),
                    TerrainEdge::Clear => {
                        self.seen.mark(child);
                        self.parents[child] = dir as u8;
                        let rank = (nx - target_x).abs() + (ny - target_y).abs();
                        self.queue.push(rank as usize, child);
                    }
                }
            }
        }
        (Vec::new(), !self.queue.is_empty())
    }
}

#[derive(Default)]
struct Enclosure {
    seen: Vec<bool>,
    stack: Vec<i32>,
}

impl Enclosure {
    /// Ignore swept edge collisions to conservatively test whether the start's
    /// reachable lattice neighborhood can escape a small pocket.
    fn sealed(
        &mut self,
        area: &ParkedArea<'_>,
        (target_x, target_y): (i32, i32),
        (width, height): (i32, i32),
        point: impl Fn(i32, i32) -> Vec2i,
        goal: &Vec2i,
    ) -> bool {
        const SIDE: i32 = POCKET_SIDE;
        const CENTER: i32 = POCKET_RADIUS * SIDE + POCKET_RADIUS;
        const OFFSETS: [i32; 8] = [-1, 1, -SIDE, SIDE, -SIDE - 1, -SIDE + 1, SIDE - 1, SIDE + 1];
        self.stack.clear();
        self.seen.resize((SIDE * SIDE) as usize, false);
        self.seen.fill(false);
        for y in -2..=2 {
            for x in -2..=2 {
                let i = CENTER + x + SIDE * y;
                self.stack.push(i);
                self.seen[i as usize] = true;
            }
        }
        for _ in 0..512 {
            let Some(i) = self.stack.pop() else {
                return true;
            };
            let (lx, ly) = (i % SIDE, i / SIDE);
            let (x, y) = (target_x + lx - POCKET_RADIUS, target_y + ly - POCKET_RADIUS);
            if !(0..width).contains(&x) || !(0..height).contains(&y) {
                continue;
            }
            let p = point(x, y);
            let key = area.nav.index(
                crate::math::milli_to_tile(p.x),
                crate::math::milli_to_tile(p.y),
            );
            let blocked = area.bucket(key).is_some_and(|bucket| {
                bucket.iter().any(|&i| {
                    let d = area.discs[i];
                    super::sq(p.x - d.x, p.y - d.y) < d.reachable_sq
                })
            });
            if blocked || !crate::nav::clear_sweep(area.nav, &p, &p, area.profile) {
                continue;
            }
            if p == *goal || lx == 0 || ly == 0 || lx == SIDE - 1 || ly == SIDE - 1 {
                return false;
            }
            for delta in OFFSETS {
                let next = i + delta;
                if !self.seen[next as usize] {
                    self.seen[next as usize] = true;
                    self.stack.push(next);
                }
            }
        }
        self.stack.is_empty()
    }
}
