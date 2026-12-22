mod edges;
mod lattice;

use std::{cell::Cell, collections::BTreeMap};

use empire_contracts::generated::Vec2i;

use super::{AgentFrame, NavGrid, OrcaAgent, TravelProfile, clear_sweep};
use crate::math::{MILLI_TILE, milli_to_tile};

#[derive(Clone, Copy)]
struct Disc {
    id: i32,
    x: i32,
    y: i32,
    radius: i32,
    radius_sq: i64,
    reachable_sq: i64,
}

impl Disc {
    fn clears(self, a: &Vec2i, b: &Vec2i) -> bool {
        let (dx, dy) = (i64::from(b.x - a.x), i64::from(b.y - a.y));
        let (px, py) = (i64::from(self.x - a.x), i64::from(self.y - a.y));
        let along = px * dx + py * dy;
        if along <= 0 {
            return dx != 0 || dy != 0 || px * px + py * py >= self.radius_sq;
        }
        let length = dx * dx + dy * dy;
        if along >= length {
            return (px - dx).pow(2) + (py - dy).pow(2) >= self.radius_sq;
        }
        let cross = i128::from(px * dy - py * dx);
        cross * cross >= i128::from(self.radius_sq) * i128::from(length)
    }
}

type Bounds = (i32, i32, i32, i32);
type MissKey = (i32, i32, i32, i32, i32, i32, Option<i32>, u32, bool);

struct Miss {
    key: MissKey,
    discs: Vec<(i32, i32, i32, i32)>,
}

pub struct ParkedQuery {
    pub include_stalled: bool,
    /// A new local destination may also require a route around terrain.
    pub terrain_detour: bool,
    pub skip_fine_on_exhaustion: bool,
    pub largest_radius: i32,
}

impl ParkedQuery {
    pub fn for_frame(
        frame: &AgentFrame,
        start: &OrcaAgent,
        include_stalled: bool,
        is_stalled: impl Fn(i32) -> bool,
        skip_fine_on_exhaustion: bool,
    ) -> Self {
        let largest_radius = frame
            .agents()
            .iter()
            .filter(|a| {
                a.layer == start.layer && (!a.moving || include_stalled && is_stalled(a.id))
            })
            .map(|a| a.radius)
            .max()
            .unwrap_or(0);
        Self {
            include_stalled,
            terrain_detour: false,
            skip_fine_on_exhaustion,
            largest_radius,
        }
    }
}

#[derive(Default)]
pub struct ParkedPath {
    discs: Vec<Disc>,
    buckets: Vec<Vec<usize>>,
    occupied_buckets: Vec<usize>,
    lattice_tile_masks: Vec<Cell<Option<u16>>>,
    neighbors: Vec<i32>,
    misses: BTreeMap<i32, Miss>,
    lattice: lattice::Lattice,
}

impl ParkedPath {
    pub fn keep(&mut self, frame: &AgentFrame) {
        self.misses.retain(|id, _| frame.get(*id).is_some());
    }

    /// Return a detour and whether the direct line is occupied, even when an
    /// occupied slot has no route in the local search budget.
    #[allow(
        clippy::too_many_arguments,
        reason = "A detour needs the immutable agent frame and its travel profile"
    )]
    pub fn around(
        &mut self,
        nav: &NavGrid,
        start: &OrcaAgent,
        goal: &Vec2i,
        profile: TravelProfile<'_>,
        frame: &AgentFrame,
        query: ParkedQuery,
        stalled: impl Fn(i32) -> bool,
    ) -> (Vec<Vec2i>, bool) {
        let largest = query.largest_radius;
        if largest == 0 {
            return (Vec::new(), false);
        }
        let padding = 12 * MILLI_TILE;
        let bounds = (
            0.max(start.x.min(goal.x) - padding),
            0.max(start.y.min(goal.y) - padding),
            (nav.width * MILLI_TILE - 1).min(start.x.max(goal.x) + padding),
            (nav.height * MILLI_TILE - 1).min(start.y.max(goal.y) + padding),
        );
        let (left, top, right, bottom) = bounds;
        let radius = ((right - left).max(bottom - top) + 1) / 2 + largest + start.radius + 128;
        let position = start.position();
        frame.spatial.query_radius_into(
            (left + right) / 2,
            (top + bottom) / 2,
            radius,
            &mut self.neighbors,
        );
        let (mut min_x, mut min_y, mut max_x, mut max_y) = bounds;
        let mut blocked = false;
        self.discs.clear();
        for &id in &self.neighbors {
            let Some(a) = frame.get(id) else { continue };
            if a.id == start.id
                || a.layer != start.layer
                || a.moving && !(query.include_stalled && stalled(id))
            {
                continue;
            }
            let minimum = start.radius + a.radius;
            let min_sq = i64::from(minimum).pow(2);
            let end_sq = sq(goal.x - a.x, goal.y - a.y);
            if end_sq < min_sq {
                return (Vec::new(), true);
            }
            let start_sq = sq(start.x - a.x, start.y - a.y);
            let cap = minimum + 16;
            let radius = (start_sq.min(end_sq).isqrt() as i32).clamp(minimum, cap);
            let radius_sq = i64::from(radius).pow(2);
            let disc = Disc {
                id,
                x: a.x,
                y: a.y,
                radius,
                radius_sq,
                reachable_sq: start_sq.min(radius_sq),
            };
            blocked |= !disc.clears(&position, goal);
            self.discs.push(disc);
            (min_x, min_y, max_x, max_y) = (
                min_x.min(a.x),
                min_y.min(a.y),
                max_x.max(a.x),
                max_y.max(a.y),
            );
        }
        if !blocked && (!query.terrain_detour || clear_sweep(nav, &position, goal, profile)) {
            return (Vec::new(), false);
        }
        let margin = profile.radius + 2 * MILLI_TILE;
        let region = nav.area_revision(
            min_x - margin,
            min_y - margin,
            max_x + margin,
            max_y + margin,
        );
        let key = (
            start.x,
            start.y,
            goal.x,
            goal.y,
            profile.mask,
            profile.radius,
            profile.team,
            region,
            query.terrain_detour,
        );
        if profile.excluded_tiles.is_none()
            && self.misses.get(&start.id).is_some_and(|m| {
                m.key == key && m.discs.iter().copied().eq(self.discs.iter().map(disc_key))
            })
        {
            return (Vec::new(), true);
        }
        if !clear_sweep(nav, goal, goal, profile) {
            return (Vec::new(), false);
        }
        self.index_discs(nav);
        let area = ParkedArea {
            bounds,
            nav,
            profile,
            discs: &self.discs,
            buckets: &self.buckets,
            lattice_tile_masks: &self.lattice_tile_masks,
        };
        if let Some(path) = area.portal_path(&position, goal) {
            return (path, false);
        }
        if query.terrain_detour {
            // A loaded cart can fit down a one-tile lane with only a few
            // centimetres to spare. A 160-unit grid anchored to the next
            // intersection need not sample that lane at all. Try the lane
            // centres first; the same swept hull / railing tests apply.
            let (streets, _) = self.lattice.search(&area, &position, goal, MILLI_TILE / 2);
            if !streets.is_empty() {
                return (streets, true);
            }
        }
        let (coarse, exhausted) = self.lattice.search(&area, &position, goal, 160);
        if !coarse.is_empty() || exhausted && query.skip_fine_on_exhaustion {
            return (coarse, true);
        }
        // Coarse search delays the exact face proof until it has seen enough of the pocket.
        let (fine, _) = if self.lattice.sealed {
            (Vec::new(), false)
        } else {
            self.lattice.search(&area, &position, goal, 40)
        };
        if fine.is_empty() && profile.excluded_tiles.is_none() {
            self.misses.insert(
                start.id,
                Miss {
                    key,
                    discs: self.discs.iter().map(disc_key).collect(),
                },
            );
        }
        (fine, true)
    }

    fn index_discs(&mut self, nav: &NavGrid) {
        for index in self.occupied_buckets.drain(..) {
            self.buckets[index].clear();
        }
        let tiles = (nav.width * nav.height) as usize;
        self.buckets.resize_with(tiles, Vec::new);
        self.lattice_tile_masks.resize_with(tiles, Cell::default);
        // Each area has its own travel profile, including tile exclusions.
        self.lattice_tile_masks.fill(Cell::new(None));
        for (i, a) in self.discs.iter().enumerate() {
            let x0 = milli_to_tile(a.x - a.radius).max(0);
            let x1 = milli_to_tile(a.x + a.radius).min(nav.width - 1);
            let y0 = milli_to_tile(a.y - a.radius).max(0);
            let y1 = milli_to_tile(a.y + a.radius).min(nav.height - 1);
            for y in y0..=y1 {
                for x in x0..=x1 {
                    let index = nav.index(x, y);
                    let bucket = &mut self.buckets[index];
                    if bucket.is_empty() {
                        self.occupied_buckets.push(index);
                    }
                    bucket.push(i);
                }
            }
        }
    }
}

fn disc_key(a: &Disc) -> (i32, i32, i32, i32) {
    (a.id, a.x, a.y, a.radius)
}

fn sq(x: i32, y: i32) -> i64 {
    i64::from(x).pow(2) + i64::from(y).pow(2)
}

struct ParkedArea<'a> {
    bounds: Bounds,
    nav: &'a NavGrid,
    profile: TravelProfile<'a>,
    discs: &'a [Disc],
    buckets: &'a [Vec<usize>],
    lattice_tile_masks: &'a [Cell<Option<u16>>],
}

impl ParkedArea<'_> {
    fn bucket(&self, index: usize) -> Option<&[usize]> {
        self.buckets
            .get(index)
            .map(Vec::as_slice)
            .filter(|b| !b.is_empty())
    }

    fn clear(&self, a: &Vec2i, b: &Vec2i) -> bool {
        self.clears_people(a, b) && clear_sweep(self.nav, a, b, self.profile)
    }

    fn clears_people(&self, a: &Vec2i, b: &Vec2i) -> bool {
        let (dx, dy) = (b.x - a.x, b.y - a.y);
        let steps = (dx.abs().max(dy.abs()) + MILLI_TILE - 1).max(MILLI_TILE) / MILLI_TILE;
        let (mut tx, mut ty) = (milli_to_tile(a.x), milli_to_tile(a.y));
        for i in 1..=steps {
            let nx = milli_to_tile(a.x + dx * i / steps);
            let ny = milli_to_tile(a.y + dy * i / steps);
            for y in ty.min(ny)..=ty.max(ny) {
                for x in tx.min(nx)..=tx.max(nx) {
                    if self
                        .bucket(self.nav.index(x, y))
                        .is_some_and(|bucket| bucket.iter().any(|&id| !self.discs[id].clears(a, b)))
                    {
                        return false;
                    }
                }
            }
            (tx, ty) = (nx, ny);
        }
        true
    }

    fn portal_path(&self, start: &Vec2i, goal: &Vec2i) -> Option<Vec<Vec2i>> {
        let mut portals = Vec::new();
        for a in self.discs {
            let reach = a.radius + 350;
            let mut candidates = Vec::new();
            for y in milli_to_tile(a.y - reach)..=milli_to_tile(a.y + reach) {
                for x in milli_to_tile(a.x - reach)..=milli_to_tile(a.x + reach) {
                    if let Some(bucket) = self.bucket(self.nav.index(x, y)) {
                        candidates.extend(bucket.iter().copied());
                    }
                }
            }
            candidates.sort_unstable();
            candidates.dedup();
            for index in candidates {
                let b = self.discs[index];
                if b.id <= a.id {
                    continue;
                }
                let (dx, dy) = (b.x - a.x, b.y - a.y);
                let d2 = sq(dx, dy);
                let inner = a.radius + b.radius;
                if d2 < i64::from(inner).pow(2) || d2 >= i64::from(inner + 351).pow(2) {
                    continue;
                }
                let len = d2.isqrt();
                let offset = i64::from(a.radius) + (len - i64::from(inner)) / 2;
                portals.push(Vec2i {
                    x: a.x + (i64::from(dx) * offset / len) as i32,
                    y: a.y + (i64::from(dy) * offset / len) as i32,
                });
            }
        }
        // The broad search spans twelve tiles to find obstructions, not
        // shortcuts via a distant crowd. Fall back to the local lattice.
        if self.nav.street_traffic {
            let pad = 2 * MILLI_TILE;
            portals.retain(|p| {
                (start.x.min(goal.x) - pad..=start.x.max(goal.x) + pad).contains(&p.x)
                    && (start.y.min(goal.y) - pad..=start.y.max(goal.y) + pad).contains(&p.y)
            });
        }
        let mut nearest = |origin: &Vec2i| {
            portals.sort_by_key(|p| (sq(p.x - origin.x, p.y - origin.y), p.y, p.x));
            portals
                .iter()
                .filter(|p| self.clear(origin, p))
                .take(8)
                .cloned()
                .collect::<Vec<_>>()
        };
        let entrances = nearest(start);
        if entrances.is_empty() {
            return None;
        }
        let exits = nearest(goal);
        for entry in entrances {
            if self.clear(&entry, goal) {
                return Some(vec![entry, goal.clone()]);
            }
            for exit in &exits {
                if self.clear(&entry, exit) {
                    return Some(vec![entry, exit.clone(), goal.clone()]);
                }
            }
        }
        None
    }

    fn sealed_face(&self, x: i32, y: i32, nx: i32, ny: i32, discs: &[usize]) -> bool {
        let vertical = x != nx;
        let fixed = if vertical { x.max(nx) } else { y.max(ny) } * MILLI_TILE;
        let mut open = if vertical { y } else { x } * MILLI_TILE;
        let mut end = open + MILLI_TILE;
        let (sx, sy) = if vertical { (0, 1) } else { (1, 0) };
        let p = self.profile;
        let walk = |x, y| self.nav.is_walkable(x, y, p.mask, p.team, p.excluded_tiles);
        if !walk(x - sx, y - sy) || !walk(nx - sx, ny - sy) {
            open += p.radius;
        }
        if !walk(x + sx, y + sy) || !walk(nx + sx, ny + sy) {
            end -= p.radius;
        }
        while open <= end {
            let mut covered = open;
            for &i in discs {
                let d = self.discs[i];
                let (normal, along) = if vertical {
                    (fixed - d.x, d.y)
                } else {
                    (fixed - d.y, d.x)
                };
                let span = d.reachable_sq - i64::from(normal).pow(2);
                if i64::from(open - along).pow(2) < span {
                    covered = covered.max(along + span.isqrt() as i32);
                }
            }
            if covered == open {
                return false;
            }
            open = covered;
        }
        true
    }

    fn sealed_pocket(&self, start: &Vec2i, goal: &Vec2i) -> bool {
        if self.profile.radius == 0 {
            return false;
        }
        let (x0, y0, x1, y1) = self.bounds;
        let (left, top, right, bottom) = (
            milli_to_tile(x0),
            milli_to_tile(y0),
            milli_to_tile(x1),
            milli_to_tile(y1),
        );
        let mut seen = std::collections::BTreeSet::new();
        let first = (milli_to_tile(start.x), milli_to_tile(start.y));
        let target = (milli_to_tile(goal.x), milli_to_tile(goal.y));
        let mut queue = vec![first];
        seen.insert(first);
        let mut head = 0;
        while let Some(&(x, y)) = queue.get(head) {
            head += 1;
            if (x, y) == target {
                return false;
            }
            let p = self.profile;
            let discs = self.bucket(self.nav.index(x, y));
            for (nx, ny) in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)] {
                if !(left..=right).contains(&nx)
                    || !(top..=bottom).contains(&ny)
                    || seen.contains(&(nx, ny))
                {
                    continue;
                }
                if !self
                    .nav
                    .is_walkable(nx, ny, p.mask, p.team, p.excluded_tiles)
                {
                    seen.insert((nx, ny));
                    continue;
                }
                if discs.is_some_and(|d| self.sealed_face(x, y, nx, ny, d)) {
                    continue;
                }
                if queue.len() == 96 {
                    return false;
                }
                seen.insert((nx, ny));
                queue.push((nx, ny));
            }
        }
        true
    }
}
