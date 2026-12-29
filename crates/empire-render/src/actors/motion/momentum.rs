//! Visual turn and load transfer in model space. The host and selection root
//! never inherit the correction to a planted boot.
use crate::vat::{
    Footfalls, Response,
    stride::{SHORT, Style},
};
use bevy::prelude::*;

mod transfer;

#[derive(Default)]
pub(in crate::actors) struct Momentum {
    velocity: Vec3,
    lag: Vec3,
    catch: f32,
    burden: f32,
    trim: f32,
    press: f32,
    rate: f32,
    pace: f32,
    cruise: f32,
    recovery: f32,
    cadence: Option<f32>,
    pub(super) output: Response,
    pub(super) reset: bool,
}

fn smooth(current: f32, target: f32, dt: f32, rate: f32) -> f32 {
    let next = current + (target - current) * (1. - (-dt * rate).exp());
    if next.abs() < 0.0005 { 0. } else { next }
}

fn ground(rotation: Quat, p: Vec2) -> Vec2 {
    (rotation * Vec3::new(p.x, 0., p.y)).xz()
}

// Left mid-stance is phase zero. Model +X is the left leg. Follow the
// ankle's contact segment, not a point halfway between the two boots.
fn support(phase: f32, stride: f32) -> (Vec2, f32) {
    let half = (phase * 2.).round();
    let side = if half == 1. { -1. } else { 1. };
    let t = phase - 0.5 * half;
    (Vec2::new(0.059 * side, -0.025 - stride * t), t.abs())
}

impl Momentum {
    pub(super) fn clear(&mut self) {
        *self = Self {
            reset: true,
            cadence: self.cadence,
            ..default()
        };
    }

    pub(super) fn active(&self) -> bool {
        self.output != Response::default() || self.rate != 0. || self.cruise != 0.
            || self.coasting() || self.burden != 0.
    }

    pub(super) fn update(
        &mut self,
        from: Quat,
        target: Quat,
        travel: Vec2,
        dt: f32,
        style: Style,
        feet: Option<&mut Footfalls>,
    ) -> Quat {
        if dt <= 0. {
            return from;
        }
        // Footfalls starts each actor on either foot with a dispersed phase.
        // Sample once, never once per step: a short-striding walker should
        // overtake a neighbour in *phase*, not in world position. Preserve
        // the preference across halts, work clips and position corrections.
        if self.cadence.is_none() && let Some(first) = &feet {
            self.cadence = Some((first.phase * 8.).fract());
        }
        let cadence = self.cadence.unwrap_or_default();
        let local = (from.inverse() * target) * Vec3::Z;
        let mut error = local.x.atan2(local.z);
        // Hold the chosen side when a path alternates either side of 180°.
        if error.abs() > 3. && self.rate.abs() > 1. {
            error = error.abs().copysign(self.rate);
        }
        // Exact critically damped yaw response to a fixed heading. In contrast
        // to a slerp it builds angular velocity before reaching full speed.
        let weight = style.inertia * (1. - 0.12 * cadence) * (1. + 0.44 * self.burden);
        let frequency = (24. - 4.6 * (error.abs() / 2.6).min(1.)) / weight.sqrt();
        let decay = (-frequency * dt).exp();
        let impulse = (frequency * error - self.rate) * dt;
        let turn = error - (error + impulse) * decay;
        self.rate = (self.rate + frequency * impulse) * decay;
        let rotation = if error.abs() < 0.0005 && self.rate.abs() < 0.01 {
            self.rate = 0.;
            target
        } else {
            (from * Quat::from_rotation_y(turn)).normalize()
        };

        let old = self.output;
        let out = &mut self.output;
        let steer = (turn / (dt * 17.)).clamp(-1., 1.);
        let speed = (travel.length() / dt / 1.58).min(1.4);
        // The short field bakes keep both hands on the same weapon. Let
        // the ribs counter-turn over alternate planted feet. The eyes
        // remain on the path. Steering, heavy loads and a halt suppress
        // this motion; the authored stride and support never change.
        let balance = if style.direct
            && let Some(foot) = &feet
        {
            let strength = speed.min(1.) * (1. - steer.abs()) * (1. - 0.7 * self.burden);
            carriage(foot.phase, cadence) * strength
        } else {
            Vec2::ZERO
        };
        // The eyes lead the hips into a cut, the grip arrives last. Store
        // relative neck rotation, not an angle in world coordinates.
        let look = error.clamp(-1., 1.) * 0.52;
        out.focus = smooth(old.focus, look, dt, 36. / weight);
        out.shoulder = smooth(old.shoulder, -0.31 * steer + balance.x, dt, 31. / weight);
        // Drive the load from the shoulder's midpoint over this frame, not
        // its endpoint. At 30 Hz the latter advances it by half a frame.
        let carrying = 0.5 * (old.shoulder + out.shoulder) * weight;
        out.gear = smooth(old.gear, carrying, dt, 20. / weight);

        // Two differently damped readings of *visible* travel separate a
        // launch or stop from the small ripple at publication boundaries.
        self.pace = smooth(self.pace, speed, dt, 34.);
        self.cruise = smooth(self.cruise, speed, dt, 8. / weight);
        let surge = self.pace - self.cruise;
        let push = (surge - 0.055).max(0.);
        let stop = (-surge - 0.045).max(0.);
        let corner = ((steer.abs() - 0.12) / 0.88).max(0.);
        // Deceleration first throws the chest forward. The legs then
        // unload and the torso checks back a little before it settles.
        self.recovery = smooth(self.recovery, stop, dt, 9. / weight);
        out.pitch = smooth(
            old.pitch,
            0.29 * push + 0.28 * (stop - self.recovery) + 0.061 * corner + balance.y,
            dt,
            27.,
        );
        out.sink = smooth(
            old.sink,
            0.02 * push + 0.055 * stop + 0.016 * corner,
            dt,
            32.,
        );
        // Blend stride length, foot clearance and arm excursion together.
        // At a halt release the short-step blend, including after a pivot.
        let walk = if feet.is_some() && speed > 0.015 {
            let s = ((1.04 - self.pace) / 0.62).clamp(0., 1.);
            // Vary the actual reach rather than multiplying animation time.
            // The same blend drives IK, ground advance and the arm swing.
            let short = s * s * (3. - 2. * s);
            short + (1. - short) * 0.21 * cadence
        } else {
            0.
        };
        let brace = (corner * 1.35 + stop * 1.9 + push * 0.55 + 0.21 * self.burden).clamp(walk, 1.);
        out.brace = smooth(
            old.brace,
            brace,
            dt,
            if brace > old.brace { 38. } else { 14. },
        );

        // In a cut, shorten the stride rather than running backwards. The
        // outside foot can stay on the ground while the other comes through.
        let mut correction = old.offset * (-dt * 19.).exp();
        if let Some(feet) = feet {
            let shortened = if style.direct { style.travel * 0.60 } else { SHORT };
            let length = |brace| style.travel + (shortened - style.travel) * brace;
            let stance = |phase: f32| if style.direct { (phase - 0.177).rem_euclid(1.) } else { phase };
            let stride = length(out.brace);
            let (before, age) = support(stance(feet.phase), length(old.brace));
            let forward = travel.dot((rotation * Vec3::Z).xz()).max(0.);
            let mut distance = travel.length().lerp(forward, out.brace);
            // During an about-face, let the outside boot come through even
            // while the centre is braking. Never run the walk cycle backwards.
            if style.direct {
                distance = distance.max(turn.abs() * 0.082 * corner);
            }
            feet.advance(distance, stride, dt);
            let (after, next_age) = support(stance(feet.phase), stride);
            if (corner > 0. || old.offset != Vec2::ZERO)
                && age.max(next_age) < 0.14 + out.brace * 0.06
                && before.x == after.x
            {
                let planted = ground(from, before + old.offset) - travel;
                let fixed = ground(rotation.inverse(), planted) - after;
                correction = correction
                    .lerp(fixed, (corner * 2.).min(1.))
                    .clamp_length_max(0.095);
            }
        }
        // A short step around the supporting boot. Release when a normal
        // stride takes over; no periodic fidget in the idle pose.
        let swivel = steer * corner * (1. - 0.44 * self.pace.min(1.));
        out.pivot = smooth(old.pivot, swivel, dt, 28.);
        out.offset = if correction.length_squared() < 0.00000025 {
            Vec2::ZERO
        } else {
            correction
        };
        self.reset = old != Response::default() && *out == Response::default();
        rotation
    }
}

fn carriage(phase: f32, cadence: f32) -> Vec2 {
    let (swing, stand) = ((phase - 0.177) * std::f32::consts::TAU).sin_cos();
    // A short, quick file tucks its shoulders; a striding file opens up.
    let reach = 0.105 - 0.048 * cadence;
    Vec2::new(-reach * swing, 0.048 + 0.032 * cadence - 0.044 * stand * stand)
}

#[test]
fn a_stride_swaps_the_loaded_shoulder_not_the_pitch() {
    for i in 0..13 {
        let phase = i as f32 / 13.;
        let a = carriage(phase, 0.5);
        let b = carriage(phase + 0.5, 0.5);
        assert!((a.x + b.x).abs() < 1e-6 && (a.y - b.y).abs() < 1e-6);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_column_drifts_in_phase_but_not_distance() {
        let mut intervals = [0.; 2];
        for (id, interval) in intervals.iter_mut().enumerate() {
            let mut motion = Momentum::default();
            let mut feet = Footfalls::start(id as u32);
            let style = Style::default();
            for frame in 0..180 {
                let phase = feet.phase;
                motion.update(
                    Quat::IDENTITY,
                    Quat::IDENTITY,
                    Vec2::Y * 0.03,
                    1. / 60.,
                    style,
                    Some(&mut feet),
                );
                if frame >= 120 {
                    let advance = (feet.phase - phase).rem_euclid(1.);
                    let stride = style.travel + (SHORT - style.travel) * motion.output.brace;
                    assert!((advance * stride - 0.03).abs() < 1e-5);
                    *interval += advance;
                }
            }
            let acquired = motion.cadence;
            motion.clear();
            assert_eq!(motion.cadence, acquired);
        }
        assert!(intervals[1] - intervals[0] > 0.08);
    }

    #[test]
    fn braking_has_one_forward_catch_then_recovers_to_idle() {
        for fps in [30, 60, 144] {
            let dt = 1. / fps as f32;
            let mut motion = Momentum::default();
            let mut pitch = Vec::new();
            for frame in 0..2 * fps {
                let speed = if frame < fps { 1.6 } else { 0. };
                motion.update(
                    Quat::IDENTITY,
                    Quat::IDENTITY,
                    Vec2::Y * speed * dt,
                    dt,
                    Style::default(),
                    None,
                );
                if frame >= fps {
                    pitch.push(motion.output.pitch);
                }
            }
            assert!(pitch[fps / 16] > 0.04);
            assert!(pitch[fps / 3] < -0.01);
            assert!(!motion.active());
        }
    }

    #[test]
    fn slow_steps_shorten_without_losing_ground_distance() {
        for speed in [0.52, 1.84] {
            let mut motion = Momentum::default();
            let mut feet = Footfalls::default();
            for _ in 0..90 {
                motion.update(Quat::IDENTITY, Quat::IDENTITY, Vec2::Y * speed / 60.,
                    1. / 60., Style::default(), Some(&mut feet));
            }
            let prior = feet.phase;
            motion.update(Quat::IDENTITY, Quat::IDENTITY, Vec2::Y * speed / 60.,
                1. / 60., Style::default(), Some(&mut feet));
            let stride = if speed < 1. { SHORT } else { Style::default().travel };
            let travelled = (feet.phase - prior).rem_euclid(1.) * stride;
            assert!((travelled - speed / 60.).abs() < 0.00001);
        }
    }

    #[test]
    fn cut_builds_up_from_the_ground_and_settles_at_the_commanded_angle() {
        let target = Quat::from_rotation_y(3.12);
        for fps in [30, 60, 144, 240] {
            let mut momentum = Momentum::default();
            let mut rotation = Quat::IDENTITY;
            let mut feet = Footfalls::start(0);
            let mut peak = [0.; 3];
            let mut when = [0; 3];
            let dt = 1. / fps as f32;
            for frame in 0..fps {
                let old = rotation;
                rotation = momentum.update(
                    old,
                    target,
                    Vec2::ZERO,
                    dt,
                    Style::default(),
                    Some(&mut feet),
                );
                let body = momentum.output;
                let speeds = [momentum.rate, body.shoulder.abs(), body.gear.abs()];
                for i in 0..3 {
                    if speeds[i] > peak[i] {
                        when[i] = frame;
                        peak[i] = speeds[i];
                    }
                }
                assert!(body.offset.length() <= 0.09501);
                assert!(rotation.angle_between(target) <= old.angle_between(target) + 0.001);
                if frame == 0 {
                    assert!(body.gear.abs() < body.shoulder.abs());
                    assert!(rotation.angle_between(old) < 0.8);
                }
            }
            assert!(
                when[0] <= when[1] && when[1] < when[2],
                "{fps} fps: {when:?}"
            );
            assert!(peak[1] > 0.2 && peak[2] > 0.12);
            assert!(rotation.angle_between(target) < 0.001);
            assert!(!momentum.active());
        }
    }

    #[test]
    fn contact_point_stays_put_in_a_loaded_pivot() {
        let mut momentum = Momentum::default();
        let mut feet = Footfalls::start(0);
        let mut yaw = Quat::IDENTITY;
        let goal = Quat::from_rotation_y(2.55);
        let shoe = support(0., SHORT).0;
        let mut planted = 0;
        for _ in 0..12 {
            let before = ground(yaw, shoe + momentum.output.offset);
            yaw = momentum.update(
                yaw,
                goal,
                Vec2::ZERO,
                0.005,
                Style::default(),
                Some(&mut feet),
            );
            if momentum.rate > 15. {
                let after = ground(yaw, shoe + momentum.output.offset);
                assert!(after.distance(before) < 0.00001);
                planted += 1;
            }
        }
        assert!(planted >= 6);
    }

    #[test]
    fn push_brake_and_recovery_survive_a_clip_change_but_not_a_teleport() {
        let mut motion = Momentum::default();
        let mut at = |speed: f32, dt: f32| {
            motion.update(
                Quat::IDENTITY,
                Quat::IDENTITY,
                Vec2::Y * speed * dt,
                dt,
                Style::default(),
                None,
            );
            motion.output
        };
        for _ in 0..6 {
            at(1.6, 0.01);
        }
        assert!(at(1.6, 0.01).pitch > 0.07);
        for _ in 0..110 {
            at(1.6, 0.01);
        }
        assert_eq!(at(1.6, 0.01).sink, 0.);
        for _ in 0..7 {
            at(0., 0.01);
        }
        let brake = at(0., 0.01);
        assert!(brake.sink > 0.012 && brake.brace > 0.45);
        assert_eq!(at(0., 0.).sink, brake.sink);
        motion.clear();
        assert!(motion.reset && !motion.active());
    }
}
