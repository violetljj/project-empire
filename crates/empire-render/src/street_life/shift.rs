use super::{Job, Pitch, Role, STEPS, Shape, yard};
use bevy::prelude::*;
use std::f32::consts::FRAC_PI_2;

pub(super) struct Hours {
    pub now: f32,
    pub since: f32,
    pub style: u8,
    pub shut: f32,
    pub customer: Option<f32>,
    pub busy: bool,
    pub reduced: bool,
}

fn smooth(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

// A shove to lift the load, exactly two strides to the counter, tip the fruit,
// turn in place and come back for more. The feet, not a fixed timer, set speed.
fn carry(t: f32) -> (f32, f32, f32) {
    let turn = FRAC_PI_2;
    match t {
        t if t < 1.84 => (1.12 * (1. - t / 1.84), -turn, (t / 0.92).fract()),
        t if t < 3.44 => (0., -turn, 1. + (t - 1.84) / 1.60),
        t if t < 4.10 => (0., turn * (2. * smooth((t - 3.44) / 0.66) - 1.), 2.),
        t if t < 5.66 => (
            1.12 * (t - 4.1) / 1.56,
            turn,
            2. + ((t - 4.10) / 0.78).fract(),
        ),
        t if t < 7.26 => (1.12, turn, 1. + (7.26 - t) / 1.60),
        _ => (1.12, turn * (1. - 2. * smooth((t - 7.26) / 0.66)), 0.),
    }
}

impl Hours {
    pub(super) fn perform(&self, p: &Pitch, mut put: impl FnMut(u8, Shape, Transform)) {
        let pose = |x, z, yaw| {
            p.frame.mul_transform(
                Transform::from_xyz(x, 0.008, z).with_rotation(Quat::from_rotation_y(yaw)),
            )
        };
        let t = self.now + (p.seed.wrapping_mul(0x9e3779b9) >> 16) as f32 * 0.00027;
        let person = |role, phase: f32| {
            let frame = if self.shut > 0.05 {
                let base = if role == Role::Carrier && phase < 1.5 {
                    5
                } else {
                    4
                };
                base * STEPS + (self.shut * STEPS as f32).round() as u8
            } else {
                let i = (phase * STEPS as f32).round() as u8;
                if i == STEPS * 3 {
                    STEPS * 2
                } else if role == Role::Vendor && phase >= 1. {
                    i.min(2 * STEPS - 1)
                } else if role != Role::Carrier {
                    i % STEPS
                } else {
                    i
                }
            };
            Shape::Folk(role, self.style, (p.seed & 1) as u8, frame)
        };
        let extra =
            self.shut < 0.32 && self.busy && matches!(p.job, Job::Stand | Job::Fair | Job::Stores);
        if !matches!(p.job, Job::Hens | Job::Broom) {
            put(0, Shape::Bench(p.job, self.style, extra), p.frame);
        }
        if p.job == Job::Hens {
            for i in 0..4 {
                let (r, yaw, bird, frame) = yard::pose(p.seed, i, self.now, self.since);
                put(i + 1, Shape::Bird(bird, frame), pose(r.x, r.y, yaw));
            }
            return;
        }
        if matches!(p.job, Job::Stand | Job::Fair) {
            let x = if p.job == Job::Fair { -0.8 } else { 0. };
            let frame = p.frame.mul_transform(Transform::from_xyz(x, 0., 0.));
            put(7, Shape::Canvas(self.style), frame);
        }
        if self.shut > 0.87 {
            return;
        }
        match p.job {
            Job::Fair | Job::Stand => {
                let x = if p.job == Job::Fair { -0.80 } else { 0. };
                let phase = if self.busy {
                    (self.now * 0.48).fract()
                } else {
                    ((t % 7.92) / 3.54).min(1.)
                };
                let action = self.customer.map_or(phase.fract(), |elapsed| 1. + elapsed);
                put(1, person(Role::Vendor, action), pose(x, -0.12, 0.));
            }
            Job::Anvil => {
                let phase = ((t % 4.93) / 1.15).min(3.).fract();
                put(1, person(Role::Smith, phase), pose(0., -0.16, 0.));
                if self.shut == 0. && !self.reduced && (0.49..0.74).contains(&phase) {
                    put(
                        2,
                        Shape::Sparks(((phase - 0.49) * 32.) as u8),
                        pose(0., -0.16, 0.),
                    );
                }
            }
            Job::Broom => {
                let phase = ((t % 6.6) / 1.43).min(3.).fract();
                put(1, person(Role::Sweeper, phase), pose(0., -0.15, 0.));
            }
            _ => {}
        }
        if matches!(p.job, Job::Fair | Job::Stores) {
            let (x, yaw, phase) = carry(t % 7.92);
            let x = x - if p.job == Job::Fair { 0.11 } else { 0.56 };
            put(
                3,
                person(Role::Carrier, phase.min(2.999)),
                pose(x, 0.03, yaw),
            );
        }
    }
}

#[test]
fn rolling_a_shutter_does_not_scale_or_swap_the_timber() {
    let pitch = Pitch {
        id: 8,
        seed: 17,
        job: Job::Fair,
        frame: Transform::from_xyz(2., 0., 1.).with_scale(Vec3::splat(0.82)),
    };
    let mut first = None;
    for shut in [0., 0.07, 0.5, 0.97, 1., 0.42, 0.] {
        let shift = Hours {
            now: 3.5,
            since: 12.,
            style: 1,
            shut,
            customer: None,
            busy: false,
            reduced: false,
        };
        let mut count = 0;
        shift.perform(&pitch, |slot, shape, pose| {
            if matches!(shape, Shape::Canvas(_)) {
                let held = (slot, shape, pose);
                assert_eq!(*first.get_or_insert(held), held);
                assert_eq!(pose.scale, pitch.frame.scale);
                count += 1;
            }
            if shut == 1. {
                assert!(!matches!(shape, Shape::Folk(..)));
            }
        });
        assert_eq!(count, 1);
    }
}

#[test]
fn deliveries_have_no_teleport_or_reverse_stride() {
    let mut prev = carry(0.);
    for i in 1..=792 {
        let next = carry(i as f32 * 0.01);
        assert!((next.0 - prev.0).abs() < 0.008 && (next.1 - prev.1).abs() < 0.073);
        prev = next;
    }
    assert_eq!(prev.0, carry(0.).0);
}
