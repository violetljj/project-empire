use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;

use super::ParkedArea;
use super::edges::TerrainEdge;

const STEPS: [(i32, i32); 8] = [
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
    seen: Vec<u32>,
    epoch: u32,
    queue: BTreeMap<i32, Vec<usize>>,
    pub(super) sealed: bool,
    enclosure: Enclosure,
}

impl Lattice {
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
        let index = |x, y| (y * width + x) as usize;
        let coords = |id: usize| (id as i32 % width, id as i32 / width);
        let home = index((goal.x - x0) / step, (goal.y - y0) / step);
        let size = (width * height) as usize;
        if size > self.parents.len() {
            self.parents.resize(size, 0);
            self.seen.resize(size, 0);
        }
        self.epoch = self.epoch.wrapping_add(1).max(1);
        if self.epoch == 1 {
            self.seen.fill(0);
        }
        self.seen[home] = self.epoch;
        self.queue.clear();
        self.queue.insert(0, vec![home]);
        let budget = if step == 160 { 8192 } else { 16384 };
        let check_pocket = step == 40 || area.discs.len() >= 8;
        let mut expanded = 0;
        while expanded < budget {
            let Some(mut slot) = self.queue.first_entry() else {
                return (Vec::new(), false);
            };
            let Some(id) = slot.get_mut().pop() else {
                slot.remove();
                continue;
            };
            if expanded == 256 && check_pocket && area.sealed_pocket(start, goal) {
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
            expanded += 1;
            let (x, y) = coords(id);
            let here = point(x, y);
            if within(x, y) && area.clear(start, &here) {
                let mut path = Vec::new();
                let mut anchor = start.clone();
                let mut previous = here;
                let (mut x, mut y) = (x, y);
                let mut node = id;
                while node != home {
                    let (dx, dy) = STEPS[self.parents[node] as usize];
                    (x, y) = (x - dx, y - dy);
                    node = index(x, y);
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
            for (dir, (dx, dy)) in STEPS.into_iter().enumerate() {
                let (nx, ny) = (x + dx, y + dy);
                if nx < 0 || ny < 0 || nx >= width || ny >= height {
                    continue;
                }
                let child = index(nx, ny);
                if self.seen[child] == self.epoch {
                    continue;
                }
                match area.lattice_edge(&point(nx, ny), &here, step) {
                    TerrainEdge::Blocked => {}
                    TerrainEdge::BlockedNode => self.seen[child] = self.epoch,
                    TerrainEdge::Clear => {
                        self.seen[child] = self.epoch;
                        self.parents[child] = dir as u8;
                        let rank = (nx - target_x).abs() + (ny - target_y).abs();
                        self.queue.entry(rank).or_default().push(child);
                    }
                }
            }
        }
        (
            Vec::new(),
            self.queue.values().any(|bucket| !bucket.is_empty()),
        )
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
            let blocked = area.buckets.get(&key).is_some_and(|bucket| {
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
