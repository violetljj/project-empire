//! Short errands run along the existing street paint. Survey once per street
//! rebuild, not per character, frame, or simulation tick. This is scenery, not
//! a second copy of navigation: a narrow or ambiguous connection stays empty.
use bevy::prelude::*;
use std::collections::VecDeque;

#[derive(Clone, Copy)]
pub(crate) struct Door {
    pub id: u32,
    pub at: Vec2,
    /// Looking *out* from the building into the street.
    pub out: Vec2,
}

struct Point {
    at: Vec2,
    aside: [Vec2; 2],
    distance: f32,
}

pub(crate) struct Lane {
    pub shop: Door,
    pub home: Door,
    pub counter: bool,
    points: Vec<Point>,
    pub length: f32,
}

const SPACING: f32 = 1. / 3.;
const REACH: usize = 32;
const WIDTH: usize = 2 * REACH + 1;
const CENTRE: usize = REACH * WIDTH + REACH;

// A half-tile offset can fold back on itself at the inside of a bend.
// Relax only pinched turns, rechecking the shoulders, the diagonal
// approaches and the crossing to the centre against the same survey.
fn fair_corner(points: &mut [Point], side: usize, clear: impl Fn(Vec2, Vec2) -> bool) {
    let edge = |p: &Point| p.at + p.aside[side];
    for step in 0..3 {
        let mut changed = false;
        for j in 1..points.len() - 1 {
            let i = if step == 1 { points.len() - 1 - j } else { j };
            let (a, p, b) = (&points[i - 1], &points[i], &points[i + 1]);
            if p.aside[side] == Vec2::ZERO {
                continue;
            }
            let pinched = |a: &Point, b: &Point| {
                let along = b.at - a.at;
                (edge(b) - edge(a)).dot(along) < along.length_squared() * 0.67
            };
            if !pinched(a, p) && !pinched(p, b) {
                continue;
            }
            let q = edge(p).lerp(edge(a).midpoint(edge(b)), 0.68);
            if q.distance_squared(p.at) <= 0.64 * 0.64
                && [p.at, a.at, b.at, edge(a), edge(b)]
                    .into_iter()
                    .all(|v| clear(v, q))
            {
                points[i].aside[side] = q - p.at;
                changed = true;
            }
        }
        if !changed {
            break;
        }
    }
}

impl Lane {
    /// One short flood per trading door. A cart-wide strip of brown through two
    /// gardens is not a road: the caller checks the actual finished obstacles.
    pub(crate) fn survey(
        shop: Door,
        counter: bool,
        doors: &[Door],
        ground: impl Fn(Vec2) -> Option<f32>,
    ) -> Vec<Self> {
        let Some(level) = ground(shop.at) else {
            return Vec::new();
        };
        let xy = |i: usize| {
            let xy = Vec2::new((i % WIDTH) as f32, (i / WIDTH) as f32);
            shop.at + (xy - REACH as f32) * SPACING
        };
        let mut queue = VecDeque::from([(CENTRE, level, 0)]);
        let mut back = vec![usize::MAX; WIDTH * WIDTH];
        back[CENTRE] = CENTRE;
        while let Some((i, h, depth)) = queue.pop_front() {
            if depth == REACH {
                continue;
            }
            // The diamond cannot reach an edge of the square before REACH.
            for j in [i - 1, i + 1, i - WIDTH, i + WIDTH] {
                if back[j] != usize::MAX {
                    continue;
                }
                if let Some(next) = ground(xy(j)) {
                    if (h - next).abs() < 0.115 {
                        back[j] = i;
                        queue.push_back((j, next, depth + 1));
                    }
                } else {
                    back[j] = 0; // blocked; never part of a path
                }
            }
        }
        let mut trips = Vec::new();
        for &home in doors {
            let relative = ((home.at - shop.at) / SPACING).round().as_ivec2();
            if relative.abs().max_element() >= REACH as i32 {
                continue;
            }
            let mid = CENTRE as i32 + relative.y * WIDTH as i32 + relative.x;
            let Some(mut i) = (-1..=1)
                .flat_map(|y| (-1..=1).map(move |x| (mid + y * WIDTH as i32 + x) as usize))
                .filter(|&k| {
                    !matches!(back[k], usize::MAX | 0) && xy(k).distance_squared(home.at) < 0.15
                })
                .min_by(|&i, &j| {
                    xy(i)
                        .distance_squared(home.at)
                        .total_cmp(&xy(j).distance_squared(home.at))
                })
            else {
                continue;
            };
            let mut path = vec![xy(i)];
            while i != CENTRE {
                i = back[i];
                path.push(xy(i));
            }
            if path.len() < 6 {
                continue;
            }
            // Remove right-angle stair steps without cutting corners. Resample
            // every span at street-texel spacing and keep a wall's full margin.
            let mut points = Vec::with_capacity(path.len());
            let mut distance = 0.;
            for (i, &p) in path.iter().enumerate() {
                let mut at = p;
                if i > 0 && i + 1 < path.len() {
                    let rounded = p.lerp(path[i - 1].midpoint(path[i + 1]), 0.5);
                    if ground(rounded).is_some() {
                        at = rounded;
                    }
                }
                if let Some(Point { at: prev, .. }) = points.last() {
                    distance += at.distance(*prev);
                }
                points.push(Point {
                    at,
                    distance,
                    aside: [Vec2::ZERO; 2],
                });
            }
            if distance < 1.45 || distance > 2.25 * shop.at.distance(home.at) + 1. {
                continue;
            }
            let clear = |a: Vec2, b: Vec2| {
                let Some(mut h) = ground(a) else { return false };
                for i in 1..=3 {
                    let Some(level) = ground(a.lerp(b, i as f32 / 3.)) else {
                        return false;
                    };
                    if (level - h).abs() > 0.064 {
                        return false;
                    }
                    h = level;
                }
                true
            };
            if points.windows(2).any(|p| !clear(p[0].at, p[1].at)) {
                continue;
            }
            // Mark a real shoulder for passing carts. Don't sidestep into a
            // wall to avoid a wagon; stay planted if the street is too tight.
            for (side, sign) in [-1., 1.].into_iter().enumerate() {
                for i in 1..points.len() - 1 {
                    let before = &points[i - 1];
                    let next = &points[i + 1];
                    let tangent = (next.at - before.at).normalize_or_zero();
                    let offset = tangent.perp() * (sign * 0.51);
                    let p = points[i].at;
                    if clear(p, p + offset)
                        && clear(before.at, p + offset)
                        && clear(next.at, p + offset)
                        && clear(before.at + before.aside[side], p + offset)
                    {
                        points[i].aside[side] = offset;
                    }
                }
                // Taper in and out of the shoulder at corners and doors;
                // a single clear texel shouldn't cause a sideways jump.
                for i in 1..points.len() - 1 {
                    let room = points[i - 1].aside[side].length() + 0.17;
                    points[i].aside[side] = points[i].aside[side].clamp_length_max(room);
                }
                for i in (1..points.len() - 1).rev() {
                    let room = points[i + 1].aside[side].length() + 0.17;
                    points[i].aside[side] = points[i].aside[side].clamp_length_max(room);
                }
                fair_corner(&mut points, side, clear);
            }
            trips.push(Self {
                home,
                shop,
                points,
                length: distance,
                counter,
            });
        }
        // Prefer a visible stretch of street to a single pace across a threshold.
        trips.sort_by(|a, b| (a.length - 4.6).abs().total_cmp(&(b.length - 4.6).abs()));
        trips.truncate(5);
        trips
    }

    pub(super) fn position(&self, distance: f32, aside: f32) -> Vec2 {
        let i = self
            .points
            .partition_point(|p| p.distance <= distance)
            .clamp(1, self.points.len() - 1);
        let a = &self.points[i - 1];
        let b = &self.points[i];
        let t = ((distance - a.distance) / (b.distance - a.distance)).clamp(0., 1.);
        let side = usize::from(aside > 0.);
        a.at.lerp(b.at, t) + a.aside[side].lerp(b.aside[side], t) * aside.abs()
    }

    /// Recover one walker after a street repaint. Only used when the
    /// previous survey would place two consecutive steps too far apart.
    pub(super) fn project(&self, at: Vec2) -> Option<(f32, f32)> {
        let mut best = 0.112 * 0.112;
        let mut match_at = None;
        for ab in self.points.windows(2) {
            if at.distance_squared(ab[0].at) > 1.42 * 1.42 {
                continue;
            }
            // Between adjacent street texels both centre and shoulder
            // interpolate. Project *the last foot position*, not the old
            // centreline, to that ribbon. Never cut across a new wall.
            for i in 0..=12 {
                let t = i as f32 / 12.;
                let base = ab[0].at.lerp(ab[1].at, t);
                for (k, side) in [-1., 1.].into_iter().enumerate() {
                    let axis = ab[0].aside[k].lerp(ab[1].aside[k], t);
                    let f = (axis.dot(at - base) / axis.length_squared().max(1e-6)).clamp(0., 1.);
                    let err = at.distance_squared(base + axis * f);
                    if err < best {
                        best = err;
                        match_at = Some((ab[0].distance.lerp(ab[1].distance, t), side * f));
                    }
                }
            }
        }
        match_at
    }

    pub(super) fn direction(&self, distance: f32) -> Vec2 {
        (self.position(distance + 0.29, 0.) - self.position(distance - 0.29, 0.))
            .normalize_or(self.home.out)
    }

    pub(crate) fn apron(&self, radius: f32) -> impl Iterator<Item = Vec2> + '_ {
        self.points
            .iter()
            .rev()
            .map(|p| p.at)
            .take_while(move |p| p.distance_squared(self.shop.at) <= radius * radius)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_clear_inner_shoulder_must_not_walk_backwards_at_a_right_angle() {
        let shop = Door {
            id: 1,
            at: Vec2::ZERO,
            out: Vec2::X,
        };
        let home = Door {
            id: 2,
            at: Vec2::splat(3.),
            out: Vec2::NEG_Y,
        };
        let lanes = Lane::survey(shop, true, &[home], |_| Some(0.));
        let lane = &lanes[0];
        for pair in lane.points.windows(2) {
            let along = pair[1].at - pair[0].at;
            for side in 0..2 {
                let d = along + pair[1].aside[side] - pair[0].aside[side];
                assert!(d.dot(along) > 0., "reversed shoulder: {d} vs {along}");
            }
        }
    }

    #[test]
    fn follow_the_corner_without_crossing_walls_or_a_steep_bank() {
        let door = Door {
            id: 1,
            at: Vec2::ZERO,
            out: Vec2::X,
        };
        let home = Door {
            id: 2,
            at: Vec2::splat(3.),
            out: Vec2::NEG_Y,
        };
        let ground = |p: Vec2| (p.y.abs() < 0.48 || (p.x - 3.).abs() < 0.48).then_some(0.);
        let lanes = Lane::survey(door, true, &[home], ground);
        assert_eq!(lanes.len(), 1);
        let lane = &lanes[0];
        for i in 0..240 {
            let d = i as f32 * lane.length / 239.;
            for shoulder in [-1., -0.4, 0., 0.5, 1.] {
                assert!(ground(lane.position(d, shoulder)).is_some());
            }
            assert!(lane.direction(d).is_normalized());
        }
        let bank = |p: Vec2| ground(p).map(|_| if p.x < 1.5 { 0. } else { 0.4 });
        assert!(Lane::survey(door, false, &[home], bank).is_empty());
    }
}
