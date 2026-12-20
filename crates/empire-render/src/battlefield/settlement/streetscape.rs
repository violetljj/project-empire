//! An order-independent street skeleton for the modular ward. Cost is local:
//! sweep the sorted lots, then test obstructions only for shortlisted arcs.
//! This is paint, not a change to the sim's walkability or movement speed.
use super::{Lot, MapDocument, Paint, REACH, Street, clear, curvature, edge};
use bevy::prelude::*;
use std::collections::BTreeSet;

struct Link {
    i: usize,
    j: usize,
    a: Vec2,
    b: Vec2,
    heading: Vec2,
    price: f32,
    street: Street,
    corner: Option<Vec2>,
}

impl Link {
    fn segments(&self) -> impl Iterator<Item = (Vec2, Vec2)> {
        [
            (self.a, self.corner.unwrap_or(self.b)),
            (self.corner.unwrap_or(self.a), self.b),
        ]
        .into_iter()
        .take(1 + usize::from(self.corner.is_some()))
    }

    fn draw(&self, paint: &mut Paint, lots: &[Lot], laid: &mut BTreeSet<(usize, usize)>) {
        for (a, b) in self.segments() {
            paint.pave(a, b, self.street, lots[self.i].plot.paving);
        }
        laid.insert((self.i, self.j));
    }
}

// Neighbours along the same street use the front walk, not a trail stamped
// from one side wall into another. A pair facing into the same corner can
// share a little elbow instead of a diagonal scar across the whole yard.
fn porches(x: Lot, y: Lot) -> Option<(Vec2, Vec2, Option<Vec2>)> {
    let delta = y.centre - x.centre;
    if delta.length_squared() > 5.75 * 5.75 {
        return None;
    }
    let a = x.door() + x.front * 0.20;
    let b = y.door() + y.front * 0.20;
    let parallel = x.front.dot(y.front);
    if parallel > 0.99 && delta.dot(x.front).abs() < 1.25 {
        // A one-tile setback is common on a hand-built block. Carry the
        // walk along the more advanced facade and turn in at the recessed
        // door, rather than running a diagonal line into its neighbour.
        let step = (b - a).dot(x.front);
        let turn = if step > 0.75 {
            Some(a + x.front * step)
        } else if step < -0.75 {
            Some(b - x.front * step)
        } else {
            None
        };
        return Some((a, b, turn));
    }
    if parallel.abs() < 0.01 && delta.dot(x.front) > 2.2 && delta.dot(y.front) < -2.2 {
        let corner = a + x.front.perp() * x.front.perp_dot(b - a);
        if a.distance(corner) + b.distance(corner) < 5.5 {
            return Some((a, b, Some(corner)));
        }
    }
    None
}

fn link(lots: &[Lot], i: usize, j: usize) -> Option<Link> {
    let (x, y) = (lots[i], lots[j]);
    let delta = y.centre - x.centre;
    if x.plot.owner != y.plot.owner
        || !y.connects()
        || !y.complete
        || !y.plot.street()
        || delta.x.abs() > REACH + x.half.x + y.half.x + 0.52
    {
        return None;
    }
    let heading = delta.try_normalize()?;
    let homes = x.plot.role == "house" && y.plot.role == "house";
    if homes && let Some((a, b, corner)) = porches(x, y) {
        return Some(Link {
            i,
            j,
            a,
            b,
            heading,
            corner,
            price: (delta.length() - 2.35).max(0.),
            street: Street::Mews,
        });
    }
    let a = x.entry(y.centre);
    let b = y.entry(a);
    let run = (b - a).dot(heading);
    if run < 0.42 || b.distance_squared(a) > REACH * REACH {
        return None;
    }
    let (xc, yc) = (x.plot.civic(), y.plot.civic());
    let doors = (x.front.dot(heading).max(0.) + y.front.dot(-heading).max(0.)) * 0.64;
    let civic = if xc && yc {
        2.0
    } else if xc || yc {
        1.14
    } else {
        0.
    };
    let angle = heading.x.abs().min(heading.y.abs());
    let trade = x.plot.role == "market" || y.plot.role == "market";
    let price = a.distance(b) + angle * 1.5 - doors - civic - if trade { 0.6 } else { 0. };
    // A house has no reason to cut across a vacant green to a distant
    // back door. Keep the longer range for actual public destinations.
    if homes && (run > 4.25 || (doors < 0.12 && run > 1.8)) {
        return None;
    }
    let street = if xc && yc {
        Street::Boulevard
    } else if trade && run < 4.4 {
        Street::Paved
    } else if xc || yc {
        Street::Approach
    } else if homes {
        Street::Foot
    } else {
        Street::Cart
    };
    Some(Link {
        i,
        j,
        a,
        b,
        heading,
        price,
        street,
        corner: None,
    })
}

fn room(lot: Lot, ends: &[(usize, Vec2)], dir: Vec2) -> bool {
    let civic = lot.plot.civic();
    ends.len() < if civic { 5 } else { 3 }
        && ends
            .iter()
            .all(|&(_, other)| other.dot(dir) < if civic { 0.76 } else { 0.48 })
}

fn cross(a: Vec2, b: Vec2, c: Vec2, d: Vec2) -> bool {
    let sides = |p: Vec2, q: Vec2, r: Vec2, s: Vec2| {
        (q - p).perp_dot(r - p) * (q - p).perp_dot(s - p) < -0.0001
    };
    sides(a, b, c, d) && sides(c, d, a, b)
}

// Do not claim an open market frontage through an uncut tree or ore vein.
pub(super) fn obstructed(a: Vec2, b: Vec2, fixed: &[(Vec2, f32)]) -> bool {
    let line = b - a;
    let len2 = line.length_squared().max(f32::EPSILON);
    let bend = line.perp().normalize_or_zero() * curvature(a, b);
    let lo = a.min(b) - bend.abs() - 0.18;
    let hi = a.max(b) + bend.abs() + 0.18;
    fixed.iter().any(|&(p, r)| {
        if p.y + r < lo.y || p.y - r > hi.y || p.x + r < lo.x || p.x - r > hi.x {
            return false;
        }
        let along = ((p - a).dot(line) / len2).clamp(0., 1.);
        p.distance_squared(a + along * line + bend * (4. * along * (1. - along)))
            < (r + 0.18).powi(2)
    })
}

fn anchor(lot: Lot) -> bool {
    lot.plot.civic() || matches!(lot.plot.role.as_str(), "granary" | "mill")
}

fn candidates(lots: &[Lot], main: bool) -> Vec<Link> {
    let mut options = Vec::new();
    let widest = lots.iter().map(|l| l.half.y).fold(0., f32::max);
    for (i, &x) in lots.iter().enumerate() {
        let public = anchor(x);
        if !x.plot.street() || !x.complete || !x.connects() || main && !public {
            continue;
        }
        for j in i + 1..lots.len() {
            if lots[j].centre.y - x.centre.y > REACH + x.half.y + widest + 0.52 {
                break;
            }
            let y = lots[j];
            let avenue = public && anchor(y) && (x.plot.civic() || y.plot.civic());
            if main == avenue
                && let Some(l) = link(lots, i, j)
            {
                options.push(l);
            }
        }
    }
    // Stable ties follow position, not creation tick, entity or player colour.
    options.sort_by(|a, b| a.price.total_cmp(&b.price));
    options
}

/// Reserve the public routes before handing out domestic frontages. A
/// cottage must not consume the market's only approach in that direction.
#[derive(Default)]
pub(super) struct Network {
    mains: Vec<Link>,
    ends: Vec<Vec<(usize, Vec2)>>,
    routes: Vec<(Vec2, Vec2)>,
}

struct Turn {
    main: usize,
    mouth: Vec2,
    distance: f32,
}

impl Network {
    pub(super) fn survey(map: &MapDocument, lots: &[Lot], fixed: &[(Vec2, f32)]) -> Self {
        if !lots.iter().any(|l| l.plot.street()) {
            return Self::default();
        }
        let mut plan = Self {
            ends: vec![Vec::new(); lots.len()],
            ..Self::default()
        };
        for l in candidates(lots, true) {
            if plan.accept(map, lots, fixed, &l) {
                plan.mains.push(l);
            }
        }
        // Before the first market or mill, the lane to an established
        // cottage can already serve the next household. Don't guess the
        // facing of another site being oriented in this very survey.
        for (i, &hall) in lots.iter().enumerate() {
            if !hall.plot.street()
                || !hall.complete
                || hall.plot.role != "town_center"
                || !plan.ends[i].is_empty()
            {
                continue;
            }
            let mut lanes = Vec::new();
            for (j, &house) in lots.iter().enumerate() {
                if !house.household()
                    || house.plot.owner != hall.plot.owner
                    || house.plot.auto_front
                {
                    continue;
                }
                let toward = hall.centre - house.centre;
                let (a, b) = edge(i, j);
                if toward.dot(house.front) > 0.64 * toward.perp_dot(house.front).abs()
                    && let Some(l) = link(lots, a, b)
                    && l.a.distance_squared(l.b) >= 2.25 * 2.25
                {
                    // A shorter side spur must not steal the through lane
                    // on completion. Prefer the door facing straight down it.
                    lanes.push((l.heading.perp_dot(house.front).abs(), l));
                }
            }
            lanes.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.price.total_cmp(&b.1.price)));
            if let Some((_, l)) = lanes
                .into_iter()
                .find(|(_, l)| plan.accept(map, lots, fixed, l))
            {
                plan.mains.push(l);
            }
        }
        plan
    }

    fn accept(&mut self, map: &MapDocument, lots: &[Lot], fixed: &[(Vec2, f32)], l: &Link) -> bool {
        let ends = &mut self.ends;
        let (i, j) = (l.i, l.j);
        if !room(lots[i], &ends[i], l.heading) || !room(lots[j], &ends[j], -l.heading) {
            return false;
        }
        // Don't cut through the middle of a three-building court if walking
        // round it is short. Keep useful second entrances to the main square.
        let shortcut = ends[i].iter().any(|&(k, _)| {
            ends[j].iter().any(|&(o, _)| {
                o == k
                    && lots[i].centre.distance(lots[k].centre)
                        + lots[j].centre.distance(lots[k].centre)
                        < lots[i].centre.distance(lots[j].centre) * 1.55
            })
        });
        if shortcut
            || l.segments().any(|(a, b)| {
                self.routes.iter().any(|&(c, d)| cross(a, b, c, d))
                    || !clear(map, lots, i, j, a, b)
                    || obstructed(a, b, fixed)
            })
        {
            return false;
        }
        self.routes.extend(l.segments());
        ends[i].push((j, l.heading));
        ends[j].push((i, -l.heading));
        true
    }

    // Aim at the actual bowed paving, not the chord between two buildings.
    // The same test turns an unbuilt house and later draws its footpath.
    fn turn_in(
        &self,
        map: &MapDocument,
        lots: &[Lot],
        fixed: &[(Vec2, f32)],
        i: usize,
        front: Vec2,
    ) -> Option<Turn> {
        let home = lots[i];
        let door = home.threshold(front, 0.26);
        let mut best = None;
        let mut nearest = 3.65;
        for (main, l) in self.mains.iter().enumerate() {
            if i == l.i || i == l.j || home.plot.owner != lots[l.i].plot.owner {
                continue;
            }
            let line = l.b - l.a;
            let len2 = line.length_squared();
            if len2 < 2.25 * 2.25 {
                continue;
            }
            let t = (door - l.a).dot(line) / len2;
            if !(0.11..=0.89).contains(&t) {
                continue;
            }
            let side = line.perp() / len2.sqrt();
            let mouth = l.a + t * line + side * curvature(l.a, l.b) * (4. * t * (1. - t));
            let to = mouth - door;
            let distance = to.length();
            if distance >= nearest
                || to.dot(front) < distance * 0.64
                || self
                    .routes
                    .iter()
                    .enumerate()
                    .any(|(k, &(a, b))| k != main && cross(door, mouth, a, b))
                || !clear(map, lots, i, i, door, mouth)
                || obstructed(door, mouth, fixed)
            {
                continue;
            }
            nearest = distance;
            best = Some(Turn {
                main,
                mouth,
                distance,
            });
        }
        best
    }

    pub(super) fn attraction(
        &self,
        map: &MapDocument,
        lots: &[Lot],
        fixed: &[(Vec2, f32)],
        i: usize,
        front: Vec2,
    ) -> f32 {
        self.turn_in(map, lots, fixed, i, front)
            .map_or(0., |turn| 4.5 - 0.39 * turn.distance)
    }

    pub(super) fn connect(
        mut self,
        paint: &mut Paint,
        lots: &[Lot],
        laid: &mut BTreeSet<(usize, usize)>,
        fixed: &[(Vec2, f32)],
    ) {
        for l in &self.mains {
            l.draw(paint, lots, laid);
        }
        let mut attached = vec![None; lots.len()];
        if !self.mains.is_empty() {
            for (i, &home) in lots.iter().enumerate() {
                if !home.household() || !self.ends[i].is_empty() {
                    continue;
                }
                let Some(turn) = self.turn_in(paint.map, lots, fixed, i, home.front) else {
                    continue;
                };
                let l = &self.mains[turn.main];
                // The short spur consumes a doorway, not a second arm of
                // the square. Shops may use the nearer end via this street.
                let j = if turn.mouth.distance_squared(l.a) < turn.mouth.distance_squared(l.b) {
                    l.i
                } else {
                    l.j
                };
                paint.pave(home.door(), turn.mouth, Street::Mews, home.plot.paving);
                self.routes.push((home.door(), turn.mouth));
                laid.insert(edge(i, j));
                self.ends[i].push((j, home.front));
                attached[i] = Some(turn.main);
            }
        }
        for l in candidates(lots, false) {
            // Do not follow a T junction with a parallel diagonal to its far end.
            let repeats = |i: usize, j: usize| {
                attached[i].is_some_and(|k| {
                    let lane = &self.mains[k];
                    lane.i == j || lane.j == j || attached[j] == Some(k)
                })
            };
            if !repeats(l.i, l.j) && !repeats(l.j, l.i) && self.accept(paint.map, lots, fixed, &l) {
                l.draw(paint, lots, laid);
            }
        }
    }
}

#[test]
fn lane_turns_around_the_corner_and_retracts_if_either_leg_is_blocked() {
    use super::{Plot, blank, tests::valley};
    let map = valley();
    let mut mask = blank(&map);
    let mut paint = Paint {
        cache: None,
        pixels: mask.data.as_mut().unwrap(),
        map: &map,
    };
    let mut plot = Plot::new("house", 0, 1, 1.);
    plot.ward = true;
    let a = Transform::from_xyz(3., 0., 3.);
    let b = Transform::from_xyz(7., 0., 7.)
        .with_rotation(Quat::from_rotation_y(-std::f32::consts::FRAC_PI_2));
    let lots = [a, b].map(|p| Lot::new(Entity::PLACEHOLDER, &plot, &p, true));
    let (_, _, corner) = porches(lots[0], lots[1]).expect("two doors facing the same courtyard");
    let corner = corner.expect("an elbow");
    let mut roads = BTreeSet::new();
    Network::survey(&map, &lots, &[]).connect(&mut paint, &lots, &mut roads, &[]);
    assert_eq!(roads.len(), 1);
    assert!(paint.texel(corner)[0] > 128);
    roads.clear();
    paint.pixels.fill(0);
    Network::survey(&map, &lots, &[]).connect(&mut paint, &lots, &mut roads, &[(corner, 0.35)]);
    assert!(roads.is_empty());
    assert!(paint.pixels.iter().all(|&v| v == 0));
}
