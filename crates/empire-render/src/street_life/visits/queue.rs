//! Give a barrow the whole swept lane, not just the axle's position
//! this frame. Feet plant and the basket stays empty until the counter.
use super::{Pose, Round, Visit, ease, turn, yaw};
use crate::street_life::Bay;
use bevy::prelude::*;

#[derive(Default)]
pub(super) struct Yield {
    planted: f32,
    clear: f32,
    toward: Option<Vec2>,
}

impl Yield {
    pub(super) fn planted(&self) -> bool {
        self.planted >= 0.999 && self.clear > 0.
    }
}

impl Visit {
    fn rejoin(&mut self, round: &Round) {
        let Some(at) = self.centre else { return };
        if self.time >= round.outward || self.flight.is_some() {
            return;
        }
        let predicted = round.pose(self.time);
        let lane = round.lane;
        if lane.position(predicted.distance, 0.).distance_squared(at) < 0.07 * 0.07 {
            return;
        }
        let Some((d, offset)) = lane.project(self.feet.unwrap_or(at)) else {
            trace!(target:"empire_client::render::haul", home=self.home, ?at, previous=?self.feet, "shopper lost the legal path");
            return;
        };
        self.aside = offset;
        self.centre = Some(lane.position(d, 0.));
        // Inverse of Round::walk, including the short run-in and run-out.
        let f = d / lane.length;
        let delta = 0.93 * f.min(1. - f);
        let t = if delta < 0.035 {
            (0.14 * delta).sqrt()
        } else {
            delta + 0.035
        };
        self.time = round.outward * if f < 0.5 { t } else { 1. - t };
    }

    pub(in crate::street_life) fn cross(
        &mut self,
        round: &Round,
        dt: f32,
        shelter: bool,
        rest: f32,
        bays: &[Bay],
    ) -> Option<Pose> {
        if self.flight.is_some() || self.wait > 0. || shelter || self.time >= round.outward {
            self.queue = Yield::default();
            return self.advance(round, dt, shelter, rest);
        }
        self.rejoin(round);
        let d = round.pose(self.time).distance;
        let at = round.lane.position(d, 0.);
        let next = round.lane.position(d + 0.24 + dt.min(0.2), 0.);
        // Start braking before even the basket enters the path. A
        // parallel errand walking away on the next street keeps moving.
        let blocked = bays.iter().find_map(|bay| {
            let touch = bay.nearest(next);
            let future = next.distance_squared(touch);
            let here = at.distance_squared(bay.nearest(at));
            (future < 0.86 * 0.86 && (future < here || here < 0.64)).then_some(touch)
        });
        let q = &mut self.queue;
        if let Some(p) = blocked {
            q.clear = 0.17;
            q.toward = Some(p);
        } else {
            q.clear = (q.clear - dt).max(0.);
        }
        let goal = if q.clear > 0. { 1. } else { 0. };
        q.planted += (goal - q.planted).clamp(-dt * 5., dt * 7.);
        let wait = ease(q.planted);
        let mut pose = self.advance(round, dt * (1. - wait), false, rest)?;
        if wait > 0. && (2.0..3.).contains(&pose.phase) {
            let f = pose.phase.fract();
            // 0 and 1/2 are the two double-support keys.
            let plant = 0.5 * (2. * f).round();
            pose.phase = 2. + f.lerp(plant, wait).fract();
            if let Some(direction) = self.queue.toward.and_then(|p| (p - at).try_normalize()) {
                pose.heading = turn(pose.heading, yaw(direction), 0.63 * wait);
            }
        }
        Some(pose)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::street_life::{Door, Lane};

    #[test]
    fn waits_clear_of_the_whole_unloading_lane_then_resumes_the_same_trip() {
        let door = |x: f32| Door {
            id: x as u32 + 1,
            at: Vec2::new(x, 0.),
            out: if x > 0. { -Vec2::X } else { Vec2::X },
        };
        let lane = Lane::survey(door(5.), true, &[door(0.)], |_| Some(0.))
            .pop()
            .unwrap();
        let round = Round::new(&lane, 9);
        let mut buyer = Visit::new(1, 0.);
        let bay = [Bay {
            start: Vec2::new(3., -1.2),
            end: Vec2::new(3., 1.5),
        }];
        let mut old = 0.;
        let mut paid = false;
        for frame in 0..810 {
            let waiting = frame < 365;
            let p = buyer
                .cross(
                    &round,
                    1. / 60.,
                    false,
                    1.,
                    if waiting { &bay } else { &[] },
                )
                .unwrap();
            assert!((old - p.distance).abs() <= 0.018);
            if waiting {
                assert!(p.distance < 2.29 && p.phase >= 2. && p.phase < 3.);
                if frame > 186 {
                    assert_eq!(old, p.distance);
                    assert_eq!((2. * p.phase).fract(), 0.);
                }
            } else if p.handover().is_some() {
                paid = true;
            }
            old = p.distance;
        }
        assert!(paid && old < lane.length);
    }
}
