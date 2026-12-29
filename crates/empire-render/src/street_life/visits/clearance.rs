//! Select a shoulder on the surveyed street, not a shove away from the
//! nearest centre. A rider's tail can reach a pedestrian a pace before the
//! saddle, especially where the road turns beside the market.
use super::{Lane, Pose, Visit, yaw};
use bevy::prelude::*;

#[derive(Clone, Copy)]
pub(in crate::street_life) struct Space {
    at: Vec2,
    axis: Vec2,
    reach: f32,
    room: f32,
}

impl Space {
    pub(in crate::street_life) fn disc(at: Vec2, room: f32) -> Self {
        Self {
            at,
            axis: Vec2::ZERO,
            reach: 0.,
            room,
        }
    }

    pub(in crate::street_life) fn saddle(at: Vec2, heading: Vec2, radius: f32) -> Self {
        // The issued scout has a ~1.43 long silhouette but a 0.36 sim
        // radius. Reserve the basket as well, without changing navigation.
        Self {
            at: at + heading * 0.045,
            axis: heading,
            reach: (radius * 1.23).clamp(0.42, 0.61),
            room: (radius + 0.19).max(0.55),
        }
    }

    fn distance(self, p: Vec2) -> f32 {
        let d = p - self.at;
        (d - self.axis * self.axis.dot(d).clamp(-self.reach, self.reach)).length()
    }
}

const SHOULDERS: [f32; 5] = [0., -0.5, 0.5, -1., 1.];
const AHEAD: [f32; 8] = [-0.27, -0.12, 0., 0.17, 0.38, 0.62, 0.91, 1.21];

impl Visit {
    pub(in crate::street_life) fn make_room(
        &mut self,
        lane: &Lane,
        pose: &mut Pose,
        dt: f32,
        traffic: impl Iterator<Item = Space>,
    ) -> Vec2 {
        let d = pose.distance;
        let middle = lane.position(d, 0.);
        // A waiting shopper cannot respond to a cart or a second
        // customer by sliding sideways underneath a standing mount.
        if self.queue.planted()
            && let Some(at) = self.feet
        {
            self.steering = 0.;
            return at;
        }
        let back = self.flight.is_some() || pose.phase < 1.;
        let sign = if back { -1. } else { 1. };
        // No basket, person or probe allocation per frame. Only lay
        // the five legal strips out when someone is actually close.
        let mut strips = None;
        let mut cost = SHOULDERS.map(|s| 0.012 * s * s + 0.009 * (s - self.aside).powi(2));
        let mut horse = None;
        for other in traffic {
            if middle.distance_squared(other.at) > (other.reach + other.room + 1.21).powi(2) {
                continue;
            }
            if other.reach > 0.
                && horse.is_none_or(|h: Space| h.distance(middle) > other.distance(middle))
            {
                horse = Some(other);
            }
            let points = strips.get_or_insert_with(|| {
                AHEAD.map(|step| SHOULDERS.map(|s| lane.position(d + sign * step, s)))
            });
            for (row, step) in points.iter().zip(AHEAD) {
                let weight = 1. - step.abs() * 0.67;
                for (sum, &p) in cost.iter_mut().zip(row.iter()) {
                    let into = other.room - other.distance(p);
                    let hard = if other.reach > 0. { 82. } else { 8. };
                    *sum += weight * (hard * into.max(0.).powi(2) + (into + 0.16).max(0.).powi(2));
                }
            }
        }
        let mut best = 0;
        for i in 1..cost.len() {
            if cost[i] < cost[best] {
                best = i;
            }
        }
        let target = if strips.is_some() {
            SHOULDERS[best]
        } else {
            0.
        };
        let speed = dt * if target == 0. { 1.32 } else { 1.92 };
        let previous = self.aside;
        self.aside += (target - previous).clamp(-speed, speed);
        let at = lane.position(d, self.aside);
        // Keep the handover, planted wait and turn on the authored keys.
        // During a sidestep turn the body with the basket, not into the horse.
        if pose.phase < 1. || (2.0..3.).contains(&pose.phase) {
            let mut aim = 0.;
            if previous.abs().max(self.aside.abs()) > 0.02 && d.min(lane.length - d) > 0.26 {
                let ahead = lane.position(
                    d + sign * 0.25,
                    self.aside + (target - self.aside).clamp(-0.28, 0.28),
                );
                if let Some(direction) = (ahead - at).try_normalize() {
                    let (s, c) = (yaw(direction) - pose.heading).sin_cos();
                    aim = s.atan2(c).clamp(-0.91, 0.91) * 0.81;
                }
            }
            self.steering += (aim - self.steering).clamp(-dt * 4.3, dt * 4.3);
            pose.heading += self.steering;
        } else {
            self.steering = 0.;
        }
        if let Some(other) = horse {
            trace!(target:"empire_client::render::haul", "pedestrian {} {:.3} {:.3} {:.3} {:.3} {:.3} {:.3} {:.3}",self.home,at.x,at.y,other.distance(at),d,self.aside,middle.x,middle.y);
        }
        self.feet = Some(at);
        at
    }
}

#[test]
fn clear_the_hindquarters_before_reaching_the_saddle_in_both_directions() {
    use crate::street_life::Door;
    let home = Door {
        id: 1,
        at: Vec2::ZERO,
        out: Vec2::X,
    };
    let shop = Door {
        id: 2,
        at: Vec2::new(6., 0.),
        out: -Vec2::X,
    };
    let road = Lane::survey(shop, true, &[home], |_| Some(0.))
        .pop()
        .unwrap();
    for back in [false, true] {
        let horse = Space::saddle(Vec2::new(3., 0.18), Vec2::X, 0.36);
        let mut visitor = Visit::new(1, 0.);
        for i in 0..=360 {
            let mut pose = Pose {
                heading: 0.,
                distance: (if back { 360 - i } else { i }) as f32 / 60.,
                phase: if back { 0.4 } else { 2.4 },
            };
            let at = visitor.make_room(&road, &mut pose, 1. / 60., [horse].into_iter());
            assert!(horse.distance(at) > 0.54, "{i} {at}");
            assert!(at.y <= 0.001);
            if i == 0 || i == 360 {
                assert!(at.y.abs() < 0.001);
            }
        }
    }
}
