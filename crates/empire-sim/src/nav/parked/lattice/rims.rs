//! A narrow gap between two discs can be open in continuous space,
//! but have no lattice point in it. Flood a small superset of the fine
//! graph from all possible start attachments. Only a *closed* component
//! without the goal is useful: on any uncertainty continue the real heap.
use super::super::{Extent, ParkedArea};
use crate::math::{MILLI_TILE, milli_to_tile};
use empire_contracts::generated::Vec2i;

const STEP: i32 = 40;
const SIDE: i32 = 128;
const MIDDLE: i32 = SIDE / 2;
const LAST: i32 = SIDE - 1;

fn mask(left: i32, right: i32) -> u128 {
    if left > right {
        return 0;
    }
    (u128::MAX << left) & (u128::MAX >> (LAST - right))
}

struct Open {
    // Inclusive runs of sample centres. Outside the search box is closed.
    rows: [u128; SIDE as usize],
    x: i32,
    y: i32,
}

impl Open {
    fn new(origin: Vec2i, (tx, ty): (i32, i32), (width, height): (i32, i32)) -> Self {
        let (x, y) = (tx - MIDDLE, ty - MIDDLE);
        let columns = mask((-x).max(0), (width - 1 - x).min(LAST));
        let mut rows = [0; SIDE as usize];
        for j in (-y).max(0)..=(height - 1 - y).min(LAST) {
            rows[j as usize] = columns;
        }
        Self {
            rows,
            x: origin.x,
            y: origin.y,
        }
    }

    // Subtract the strict interior of a rounded tile (side = 1000)
    // or a disc (side = 0). A tangent never counts as an obstruction.
    fn cut(&mut self, x: i32, y: i32, side: i32, squared: i64) {
        if squared <= 0 {
            return;
        }
        let max = squared - 1;
        let radius = crate::math::length_from_sq(max) as i32;
        let (x, y) = (x - self.x, y - self.y);
        if x - radius > LAST * STEP || x + side + radius < 0 {
            return;
        }
        let begin = (y - radius + STEP - 1).div_euclid(STEP).max(0);
        let end = (y + side + radius).div_euclid(STEP).min(LAST);
        for j in begin..=end {
            let dy = 0.max(y - j * STEP).max(j * STEP - y - side);
            let reach = if dy == 0 {
                radius
            } else {
                crate::math::length_from_sq(max - i64::from(dy).pow(2)) as i32
            };
            let left = (x - reach + STEP - 1).div_euclid(STEP).max(0);
            let right = (x + side + reach).div_euclid(STEP).min(LAST);
            self.rows[j as usize] &= !mask(left, right);
        }
    }

    fn closed(&mut self, goal: &Vec2i, work: &mut Vec<(i32, u128)>) -> bool {
        let (gx, gy) = ((goal.x - self.x) / STEP, (goal.y - self.y) / STEP);
        work.clear();
        for j in MIDDLE - 2..=MIDDLE + 2 {
            work.push((j, mask(MIDDLE - 2, MIDDLE + 2)));
        }
        while let Some((y, seed)) = work.pop() {
            let row = &mut self.rows[y as usize];
            while *row & seed != 0 {
                // Expand a seed to the entire horizontal run, not to
                // just its two neighbors. The next row also sees diagonals.
                let first = (*row & seed).trailing_zeros() as i32;
                if first == 0 || y == 0 || y == LAST {
                    return false;
                }
                let left = first - (*row << (SIDE - first)).leading_ones() as i32;
                let right = first + (*row >> first).trailing_ones() as i32 - 1;
                if left == 0 || right == LAST || (y == gy && (left..=right).contains(&gx)) {
                    return false;
                }
                *row &= !mask(left, right);
                let adjacent = mask(left - 1, right + 1);
                work.push((y - 1, adjacent));
                work.push((y + 1, adjacent));
            }
        }
        true
    }
}

pub(in crate::nav::parked) fn sealed(
    area: &ParkedArea<'_>,
    target: (i32, i32),
    size: (i32, i32),
    center: Vec2i,
    goal: &Vec2i,
    work: &mut Vec<(i32, u128)>,
    tested: &mut Extent,
) -> bool {
    let p = area.profile;
    if !(1..=MILLI_TILE - STEP).contains(&p.radius) || area.discs.len() > 256 {
        return false;
    }
    let origin = Vec2i {
        x: center.x - STEP * MIDDLE,
        y: center.y - STEP * MIDDLE,
    };
    let mut open = Open::new(origin, target, size);
    // A step escaping an initial overlap may start inside a disc, but
    // can never get closer than the smaller of that distance and its radius.
    for d in area.discs {
        open.cut(d.x, d.y, 0, d.reachable_sq);
    }
    // Use the same strict tile distances as lattice_edge. Ignore rails
    // and all collisions in edge interiors: this must be an overestimate.
    let tiles = |start: i32, limit: i32| {
        milli_to_tile(start - p.radius).max(0)
            ..=milli_to_tile(start + LAST * STEP + p.radius).min(limit - 1)
    };
    for y in tiles(open.y, area.nav.height) {
        for x in tiles(open.x, area.nav.width) {
            if !area.nav.is_walkable(x, y, p.mask, p.team, p.excluded_tiles) {
                open.cut(
                    x * MILLI_TILE,
                    y * MILLI_TILE,
                    MILLI_TILE,
                    i64::from(p.radius).pow(2),
                );
            }
        }
    }
    if !open.closed(goal, work) {
        return false;
    }
    tested.include(open.x, open.y);
    tested.include(open.x + LAST * STEP, open.y + LAST * STEP);
    true
}

#[test]
fn a_continuous_gap_can_lack_a_lattice_point_but_a_tangent_is_open() {
    // A north/south chain, with 10 milli of air between consecutive
    // discs. The actual grid is offset 20 milli on either side of the gap.
    let mut work = Vec::new();
    for (radius, closed) in [(495_i64, true), (480, false)] {
        let mut open = Open::new(Vec2i { x: 0, y: 0 }, (36, 32), (170, 66));
        for y in [0, 1000, 2000, 3000, 4000, 5000] {
            open.cut(3200, y, 0, radius.pow(2));
        }
        assert!(!open.closed(&Vec2i { x: 2480, y: 2400 }, &mut work));
        let mut open = Open::new(Vec2i { x: 0, y: 0 }, (36, 32), (170, 66));
        for y in [0, 1000, 2000, 3000, 4000, 5000] {
            open.cut(3200, y, 0, radius.pow(2));
        }
        assert_eq!(open.closed(&Vec2i { x: 4360, y: 2400 }, &mut work), closed);
    }
}

#[test]
fn rounded_cuts_match_strict_squared_distance_at_every_sample() {
    let origin = Vec2i { x: -1360, y: 970 };
    for (x, y, side, threshold) in [
        (-1400, 1270, MILLI_TILE, 325_i64.pow(2)),
        (3551, 6074, 0, 421_i64.pow(2) - 13),
        (0, 3000, MILLI_TILE, 10_i64.pow(2)),
        (-1360, 2970, 0, 2000_i64.pow(2)),
        (-1470, -30, 0, 0),
        (123, 2810, MILLI_TILE, 1),
    ] {
        let mut open = Open::new(origin.clone(), (MIDDLE, MIDDLE), (SIDE, SIDE));
        open.cut(x, y, side, threshold);
        for j in 0..SIDE {
            for i in 0..SIDE {
                let px = origin.x + i * STEP;
                let py = origin.y + j * STEP;
                let dx = px - px.clamp(x, x + side);
                let dy = py - py.clamp(y, y + side);
                assert_eq!(
                    open.rows[j as usize] >> i & 1 != 0,
                    i64::from(dx).pow(2) + i64::from(dy).pow(2) >= threshold
                );
            }
        }
    }
}

#[test]
fn horizontal_runs_agree_with_eight_way_flood_including_corner_escape() {
    fn reference(rows: &[u128; 128], goal: (i32, i32)) -> bool {
        let mut visited = [[false; 128]; 128];
        let mut todo = Vec::new();
        for x in MIDDLE - 2..=MIDDLE + 2 {
            for y in MIDDLE - 2..=MIDDLE + 2 {
                todo.push((x, y));
            }
        }
        while let Some((x, y)) = todo.pop() {
            if rows[y as usize] >> x & 1 == 0 || visited[y as usize][x as usize] {
                continue;
            }
            if x == 0 || x == LAST || y == 0 || y == LAST || (x, y) == goal {
                return false;
            }
            visited[y as usize][x as usize] = true;
            for (dx, dy) in super::STEPS {
                todo.push((x + dx, y + dy));
            }
        }
        true
    }

    let mut work = Vec::new();
    let mut state = 0xa345_084d_u32;
    for trial in 0..48 {
        let mut open = Open::new(Vec2i { x: 0, y: 0 }, (MIDDLE, MIDDLE), (SIDE, SIDE));
        for (j, row) in open.rows.iter_mut().enumerate() {
            if trial < 2 {
                *row = if j == LAST as usize || (j == 0 && trial == 1) {
                    0
                } else {
                    1 << j
                };
                continue;
            }
            *row = 0;
            for i in 0..SIDE {
                state = state.wrapping_mul(1664525).wrapping_add(1013904223);
                if state % 100 < trial + 15 {
                    *row |= 1 << i;
                }
            }
        }
        let goal = (27, 72);
        let expected = reference(&open.rows, goal);
        if trial < 2 {
            assert_eq!(expected, trial == 1);
        }
        let goal = Vec2i {
            x: goal.0 * STEP,
            y: goal.1 * STEP,
        };
        assert_eq!(open.closed(&goal, &mut work), expected, "case {trial}");
    }
}
