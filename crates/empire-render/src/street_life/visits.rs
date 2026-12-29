//! One market round: leave home with an empty basket, collect provisions,
//! carry them back and unload. Turning and filling happen with both feet
//! planted. At the bell a shopper can abandon the trip at any point.
use super::{Role, STEPS, Shape, lanes::Lane};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};
mod clearance;
mod queue;
pub(super) use clearance::Space;

#[derive(Clone, Copy, Debug)]
pub(super) struct Pose {
    pub distance: f32,
    pub heading: f32,
    /// 0..1 loaded, 1..2 setting down, 2..3 empty, 3..4 receiving.
    pub phase: f32,
}

impl Pose {
    pub fn shape(self, style: u8, variant: u8) -> Shape {
        let base = self.phase.floor() as u8;
        let frame = (self.phase.fract() * STEPS as f32).round() as u8;
        let frame = if base.is_multiple_of(2) {
            frame % STEPS
        } else {
            frame.min(STEPS - 1)
        };
        Shape::Folk(Role::Carrier, style, variant, base * STEPS + frame)
    }

    pub fn handover(self) -> Option<f32> {
        (self.phase >= 3.).then_some(self.phase - 3.)
    }

    fn loaded(self) -> bool {
        self.phase < 1.5 || self.phase > 3.5
    }
}

fn yaw(d: Vec2) -> f32 {
    d.x.atan2(d.y)
}
fn ease(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}
fn turn(a: f32, b: f32, t: f32) -> f32 {
    a + ((b - a + PI).rem_euclid(TAU) - PI) * ease(t)
}

pub(super) const SCALE: f32 = 0.93;
const STRIDE: f32 = 0.56 * SCALE;
const FACE: f32 = 0.42;
const TAKE: f32 = 1.48;
const ABOUT: f32 = 0.61;
const LEAVE: f32 = 1.37;

pub(super) struct Round<'a> {
    lane: &'a Lane,
    steps: f32,
    outward: f32,
    inward: f32,
    pub duration: f32,
}

impl<'a> Round<'a> {
    pub fn new(lane: &'a Lane, seed: u32) -> Self {
        let steps = (lane.length / STRIDE).round();
        let gait = 1. + 0.032 * ((seed >> 4) % 5) as f32;
        let outward = lane.length / (0.81 * gait);
        let inward = lane.length / (0.68 * gait);
        let duration = outward + FACE + TAKE + ABOUT + inward + FACE + LEAVE;
        Self {
            lane,
            steps,
            outward,
            inward,
            duration,
        }
    }

    fn walk(&self, travel: f32, loaded: bool) -> Pose {
        // Constant ground speed between a brief acceleration and braking.
        let p = travel.clamp(0., 1.);
        let run = p.min(1. - p);
        let delta = if run < 0.07 {
            run * run / 0.14
        } else {
            run - 0.035
        };
        let fraction = if p <= 0.5 {
            delta / 0.93
        } else {
            1. - delta / 0.93
        };
        let d = self.lane.length * if loaded { 1. - fraction } else { fraction };
        let tangent = self.lane.direction(d);
        let heading = if loaded {
            yaw(-tangent)
        } else {
            turn(yaw(self.lane.home.out), yaw(tangent), d / 0.24)
        };
        let step = (self.steps * fraction).fract();
        Pose {
            distance: d,
            heading,
            phase: if loaded { step } else { 2. + step },
        }
    }

    pub fn pose(&self, t: f32) -> Pose {
        let end = self.lane.length;
        if t < self.outward {
            return self.walk(t / self.outward, false);
        }
        let stop = t - self.outward;
        let face = yaw(-self.lane.shop.out);
        let along = self.lane.direction(end);
        if stop < FACE {
            return Pose {
                distance: end,
                heading: turn(yaw(along), face, stop / FACE),
                phase: 2.,
            };
        }
        if stop < FACE + TAKE {
            return Pose {
                distance: end,
                heading: face,
                phase: 3. + ((stop - FACE) / TAKE).min(0.999),
            };
        }
        if stop < FACE + TAKE + ABOUT {
            return Pose {
                distance: end,
                heading: turn(face, yaw(-along), (stop - FACE - TAKE) / ABOUT),
                phase: 0.,
            };
        }
        let back = stop - FACE - TAKE - ABOUT;
        if back < self.inward {
            return self.walk(back / self.inward, true);
        }
        let door = back - self.inward;
        let home = yaw(-self.lane.home.out);
        if door < FACE {
            return Pose {
                distance: 0.,
                heading: turn(yaw(-self.lane.direction(0.)), home, door / FACE),
                phase: 0.,
            };
        }
        Pose {
            distance: 0.,
            heading: home,
            phase: 1. + ((door - FACE) / LEAVE).min(0.999),
        }
    }

    fn flee(&self, from: Pose, t: f32) -> Option<Pose> {
        let turn_back =
            ((yaw(-self.lane.direction(from.distance)) - from.heading + PI).rem_euclid(TAU) - PI)
                .abs();
        let delay = 0.08 + 0.075 * turn_back;
        let travelled = (t - delay).max(0.) * 1.27;
        let distance = (from.distance - travelled).max(0.);
        let towards = yaw(-self.lane.direction(distance));
        let heading = turn(from.heading, towards, t / delay);
        let heading = turn(heading, yaw(-self.lane.home.out), (0.32 - distance) / 0.32);
        let phase = (travelled / STRIDE).fract() + if from.loaded() { 0. } else { 2. };
        (travelled <= from.distance).then_some(Pose {
            distance,
            heading,
            phase,
        })
    }
}

pub(super) struct Visit {
    pub home: u32,
    aside: f32,
    feet: Option<Vec2>,
    steering: f32,
    pub wait: f32,
    pub clear_at: f32,
    pub centre: Option<Vec2>,
    time: f32,
    flight: Option<Pose>,
    queue: queue::Yield,
}

impl Visit {
    pub fn new(home: u32, arrival: f32) -> Self {
        Self {
            home,
            aside: 0.,
            feet: None,
            steering: 0.,
            wait: 0.,
            time: arrival,
            flight: None,
            queue: queue::Yield::default(),
            clear_at: 0.,
            centre: None,
        }
    }

    pub fn away(&self) -> bool {
        self.centre.is_some()
    }

    pub fn advance(&mut self, round: &Round, dt: f32, shelter: bool, rest: f32) -> Option<Pose> {
        if self.wait > 0. {
            self.wait = if shelter {
                rest
            } else {
                (self.wait - dt).max(0.)
            };
            return None;
        }
        if shelter && !self.away() && self.time == 0. {
            self.wait = rest;
            return None;
        }
        if shelter && self.flight.is_none() {
            self.flight = Some(round.pose(self.time));
            self.time = 0.;
        }
        self.time += dt;
        let next = match self.flight {
            Some(origin) => round.flee(origin, self.time),
            None => (self.time < round.duration).then(|| round.pose(self.time)),
        };
        if let Some(pose) = next {
            let centre = round.lane.position(pose.distance, 0.);
            // A changed door or new wall can force a new street survey.
            // Never carry the old progress across a disconnected route.
            if self
                .centre
                .is_none_or(|at| at.distance(centre) <= 0.075 + 1.35 * dt)
            {
                self.centre = Some(centre);
                return Some(pose);
            }
        }
        self.flight = None;
        self.time = 0.;
        self.wait = rest;
        self.aside = 0.;
        self.centre = None;
        self.feet = None;
        self.steering = 0.;
        None
    }
}

#[cfg(test)]
mod tests {
    use super::super::lanes::Door;
    use super::*;
    fn road() -> Lane {
        let h = Door {
            id: 1,
            at: Vec2::ZERO,
            out: Vec2::X,
        };
        let s = Door {
            id: 2,
            at: Vec2::X * 4.,
            out: Vec2::NEG_X,
        };
        Lane::survey(s, true, &[h], |_| Some(0.))
            .pop()
            .expect("road")
    }

    #[test]
    fn no_turn_teleports_or_load_changes_between_the_two_doors() {
        let r = road();
        let round = Round::new(&r, 28);
        let mut previous = round.pose(0.);
        let mut changes = 0;
        for n in 1..=(round.duration * 90.) as i32 {
            let p = round.pose(n as f32 / 90.);
            assert!((previous.distance - p.distance).abs() < 0.013);
            assert!((previous.heading - p.heading).cos() > 0.98);
            if previous.loaded() != p.loaded() {
                assert!(p.distance == 0. || p.distance == r.length);
                changes += 1;
            }
            previous = p;
        }
        assert_eq!(changes, 2);
    }

    #[test]
    fn the_bell_turns_a_pedestrian_home_then_waits_for_the_all_clear() {
        let r = road();
        let round = Round::new(&r, 3);
        let mut visitor = Visit::new(1, 2.32);
        let first = visitor.advance(&round, 0., false, 1.).unwrap();
        let mut prev = visitor.advance(&round, 0., true, 1.).unwrap();
        assert_eq!(prev.distance, first.distance);
        for _ in 0..900 {
            if let Some(p) = visitor.advance(&round, 1. / 60., true, 1.) {
                assert!(p.distance <= prev.distance);
                prev = p;
            }
        }
        assert!(prev.distance < 0.025);
        assert!(visitor.advance(&round, 0., false, 1.).is_none());
        assert!(visitor.advance(&round, 1., false, 1.).is_none());
        assert!(visitor.advance(&round, 0.04, false, 1.).is_some());
    }
}
