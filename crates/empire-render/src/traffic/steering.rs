//! The drawbar turns more slowly than a man. Keep the actor, its hit target
//! and its published path untouched; only the fitted vehicle swivels here.
use crate::vat::RunningGear;
use bevy::prelude::*;
use empire_host::runner::WorldView;
use std::f32::consts::{PI, TAU};

#[derive(Default)]
pub(super) struct Steering {
    heading: Option<Quat>,
    offset: Vec3,
    lane: Vec2,
    travel: Vec3,
    branch: f32,
    meter: Meter,
}

#[derive(Clone, Copy, Default)]
struct Meter {
    pull: f64,
    axle: f64,
    angle: f64,
}

impl Meter {
    fn distance(self, part: RunningGear) -> f64 {
        match part {
            RunningGear::Wheel { lateral, .. } => self.axle - f64::from(lateral) * self.angle,
            _ => self.pull,
        }
    }
}

pub(super) struct Stroke {
    start: Meter,
    end: Meter,
    compensation: Transform,
    pub(super) shown: Transform,
}

impl Stroke {
    pub(super) fn track(&self, part: RunningGear) -> (f64, f64) {
        (self.start.distance(part), self.end.distance(part))
    }

    pub(super) fn apply(&self, at: &mut Transform) {
        *at = self.compensation.mul_transform(*at);
    }
}

// At a market stop, favour the side with space for the animal's head.
// Only the presented, fog-filtered neighbours count, never the trade route.
// This query happens once per exchange, not once per vehicle per frame.
pub(super) fn open_side(view: &WorldView, id: u32, root: &Transform) -> f32 {
    let side = (root.rotation * Vec3::X).xz();
    let here = root.translation.xz();
    let mut load = 0.;
    for e in &view.entities {
        if e.id == id || e.hp_permille <= 0 {
            continue;
        }
        let d = Vec2::new(e.x as f32, e.y as f32) * 0.001 - here;
        let range = 1.72 + (e.radius_milli as f32 * 0.001).min(0.75);
        if d.length_squared() < range * range {
            load += d.dot(side) * (range - d.length()).powi(2);
        }
    }
    if load.abs() > 0.025 {
        -load.signum()
    } else {
        0.
    }
}

impl Steering {
    pub(super) fn forward(&self) -> Option<Vec2> {
        self.heading.map(|q| (q * Vec3::Z).xz())
    }

    pub(super) fn step(
        &mut self,
        root: &Transform,
        delta: Vec3,
        dt: f32,
        reset: bool,
        room: f32,
        space: Vec2,
    ) -> Stroke {
        let start = self.meter;
        if reset || self.heading.is_none() || dt > 0.24 || delta.length_squared() > 0.5 * 0.5 {
            self.offset = Vec3::ZERO;
            self.lane = Vec2::ZERO;
            self.travel = Vec3::ZERO;
            self.branch = 0.;
            self.heading = Some(root.rotation);
        } else if dt > 0. {
            let before = self.heading.unwrap_or(root.rotation);
            let forward = before * Vec3::Z;
            // The smoothed actor can still face up-road on the first frame
            // of a return. Commit only after the observed path bends.
            let err = space - self.lane;
            // Set out a little quicker than we drift back to the wheel ruts.
            let rate = if err.dot(self.lane) >= 0. { 11. } else { 6.8 };
            let yielding = (err * (1. - (-rate * dt).exp())).clamp_length_max(1.29 * dt);
            self.lane += yielding;
            let side = Vec3::new(yielding.x, 0., yielding.y);
            let shift = delta.with_y(0.);
            // Near the head of a queue the visible root shuffles back and
            // forth by centimetres. Don't start an about-face on each shuffle.
            let pace = shift / dt;
            self.travel += (pace - self.travel) * (1. - (-10. * dt).exp());
            let aiming = if room != 0. && pace.length_squared() > 0.28 * 0.28 {
                shift
            } else if self.travel.length_squared() > 0.47 * 0.47 {
                self.travel * dt + side * 0.35
            } else if shift.length_squared() > 1e-10 {
                forward
            } else {
                root.rotation * Vec3::Z
            };
            let local = before.inverse() * aiming;
            let mut gap = local.x.atan2(local.z);
            if gap.abs() > 2.58 {
                if self.branch == 0. {
                    self.branch = if room != 0. { room } else { gap.signum() };
                }
                if gap * self.branch < 0. {
                    gap += self.branch * TAU;
                }
            } else if gap.abs() < PI * 0.5 {
                self.branch = 0.;
            }
            let limit = 5.42 * dt;
            let turn = (gap * (1. - (-14. * dt).exp())).clamp(-limit, limit);
            let after = (before * Quat::from_rotation_y(turn)).normalize();
            self.heading = Some(after);
            let next = after * Vec3::Z;
            let mid = (next + forward).normalize_or(forward);
            let old = self.offset;
            // Keep a little weight on the drawbar through a reversal.
            // Never delay the rig by more than a fraction of one tile.
            let hinder = -shift.dot(mid).min(0.);
            let release = if hinder > 0. { 2.4 } else { 9.5 };
            self.offset = (old * (-release * dt).exp() + mid * hinder).clamp_length_max(0.215);
            if self.offset.length_squared() < 1e-9 {
                self.offset = Vec3::ZERO;
            }
            let advance = shift + self.offset - old + side;
            let scale = root.scale.x.max(0.001);
            self.meter.axle += f64::from(advance.dot(mid) / scale);
            self.meter.angle += f64::from(turn);
            // Hooves describe a wider arc than the centre of the chassis.
            self.meter.pull += f64::from((advance / scale + (next - forward) * 0.54).length());
        }
        let heading = self.heading.unwrap_or(root.rotation);
        let inv = root.rotation.inverse();
        let offset = self.offset + Vec3::new(self.lane.x, 0., self.lane.y);
        Stroke {
            start,
            end: self.meter,
            compensation: Transform::from_rotation(inv * heading)
                .with_translation((inv * offset) / root.scale),
            shown: Transform {
                rotation: heading,
                translation: root.translation + offset,
                ..*root
            },
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_about_face_uses_one_side_and_rolls_the_inside_wheel_backwards() {
        let left = RunningGear::Wheel {
            circumference: 1.8,
            lateral: -0.445,
        };
        let right = RunningGear::Wheel {
            circumference: 1.8,
            lateral: 0.445,
        };
        for hz in [30, 60, 120] {
            let dt = 1. / hz as f32;
            let mut s = Steering::default();
            let mut root = Transform::IDENTITY;
            s.step(&root, Vec3::ZERO, dt, false, 0., Vec2::ZERO);
            for i in 0..hz {
                let wobble = if i < hz / 8 && i % 2 == 0 { 0.017 } else { 0. };
                root.rotation = Quat::from_rotation_y(PI + wobble);
                let step = s.step(&root, Vec3::ZERO, dt, false, 1., Vec2::ZERO);
                let (a, b) = step.track(left);
                let (c, d) = step.track(right);
                assert!(b - a >= -1e-6 && d - c <= 1e-6);
                if i == hz / 4 {
                    assert!((1.3..1.6).contains(&s.meter.angle));
                }
            }
            assert!((s.meter.angle - f64::from(PI)).abs() < 0.003);
            assert!((s.meter.distance(left) - 1.398).abs() < 0.005);
            assert!((s.meter.pull - 1.696).abs() < 0.005);
        }
    }

    #[test]
    fn a_pair_gives_room_at_walking_speed_and_does_not_slide_through_a_pause() {
        for hz in [24, 60, 120] {
            let dt = 1. / hz as f32;
            let mut s = Steering::default();
            let root = Transform::IDENTITY;
            let clear = Vec2::X * 0.55;
            let step = Vec3::Z * (2. * dt);
            s.step(&root, step, dt, false, 0., Vec2::ZERO);
            for _ in 0..hz {
                let before = s.lane;
                s.step(&root, step, dt, false, 0., clear);
                assert!(before.distance(s.lane) <= 1.291 * dt);
            }
            assert!(s.lane.x > 0.54);
            let paused = s.lane;
            s.step(&root, Vec3::ZERO, 0., false, 0., Vec2::ZERO);
            assert_eq!(s.lane, paused);
            for _ in 0..hz {
                s.step(&root, step, dt, false, 0., Vec2::ZERO);
            }
            assert!(s.lane.length() < 0.002);
        }
    }

    #[test]
    fn a_stop_freezes_the_hitch_and_a_jump_never_runs_the_meter() {
        let mut s = Steering::default();
        let root = Transform::IDENTITY;
        let frame = RunningGear::Frame(3.72);
        let dt = 1. / 60.;
        s.step(&root, Vec3::ZERO, dt, false, 0., Vec2::ZERO);
        let a = s.step(&root, Vec3::Z * 0.04, dt, false, 0., Vec2::ZERO);
        assert!((a.track(frame).1 - 0.04).abs() < 1e-6);
        let reverse = Transform::from_rotation(Quat::from_rotation_y(PI));
        let b = s.step(&reverse, -Vec3::Z * 0.04, dt, false, -1., Vec2::ZERO);
        let c = s.step(&reverse, Vec3::ZERO, 0., false, -1., Vec2::ZERO);
        let d = s.step(&root, Vec3::X * 3., dt, false, -1., Vec2::ZERO);
        assert_eq!(b.shown, c.shown);
        assert_eq!(b.track(frame).1, d.track(frame).1);
        assert_eq!(d.shown, root);
    }
}
