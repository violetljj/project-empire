//! A sliding tip turns the forearm; a blow into the face checks the
//! shoulder too. Measure relative closing speed at the intercepted point,
//! not speed at the tip or HP. This never changes who was actually struck.
use super::{Entry, buckler};
use crate::vat::live::{Palette, exchange::transform, smooth};
use bevy::prelude::*;

pub(super) fn closing(a: &Entry, b: &Entry, face: buckler::Face, p: Vec3, dt: f32) -> Vec2 {
    let (Some(old), Some(new), Some(last)) = (a.state.previous, a.blade, b.state.brace.centre)
    else {
        return Vec2::ZERO;
    };
    let edge = new.tip - new.base;
    let u = ((b.f.world(p) - new.base).dot(edge) / edge.length_squared().max(1e-6)).clamp(0., 1.);
    let blade = new.base.lerp(new.tip, u) - old.base.lerp(old.tip, u);
    let boss = b.f.world(face.centre) - last;
    let normal = b.f.root.rotation * face.normal;
    let speed = (boss - blade).dot(normal) / dt.max(0.001);
    let pressure = smooth(0.16, 2.15, speed);
    let off_axis = ((p.x - face.centre.x) / face.radius.max(0.05)).clamp(-1., 1.);
    Vec2::new(pressure, pressure * off_axis)
}

#[derive(Default)]
pub(super) struct Brace {
    pub(super) centre: Option<Vec3>,
    lock: f32,
    arm: Vec2,
    chest: Vec2,
}

impl Brace {
    pub(super) fn catch(&mut self, impulse: Vec2) {
        if self.lock == 0. && impulse.x > self.arm.x {
            self.arm = impulse;
        }
    }

    pub(super) fn apply(&mut self, dt: f32, trapped: bool, out: &mut Palette) {
        if dt <= 0. {
            return;
        }
        self.lock = if trapped {
            0.11
        } else {
            (self.lock - dt).max(0.)
        };
        if self.chest.x == 0. && self.arm.x == 0. {
            return;
        }
        // Exact cascade: arm decays at 10/s, chest follows at 20/s.
        // One broad impulse that peaks just after the elbow has yielded.
        let e = (-10. * dt).exp();
        self.chest = self.chest * (e * e) + self.arm * (2. * e * (1. - e));
        self.arm *= e;
        if self.chest.x.max(self.arm.x) < 0.001 {
            self.chest = Vec2::ZERO;
            self.arm = Vec2::ZERO;
            return;
        }
        let load = self.chest.x;
        let torque = self.chest.y;
        let hip = Vec3::Y * 0.415;
        let q = Quat::from_euler(EulerRot::YXZ, 0.18 * torque, -0.23 * load, 0.11 * torque);
        let pull = hip - q * hip - Vec3::Y * (0.025 * load);
        for i in [2, 3, 7, 8, 9, 13, 14, 15] {
            transform(&mut out[i], q, pull);
        }
    }
}

#[test]
fn a_sustained_bind_loads_once_and_releases_at_every_frame_rate() {
    let pose = [[0., 0., 0., 1., 0., 0., 0., 1.]; 18];
    for fps in [30, 60, 144] {
        let mut brace = Brace::default();
        let mut peak = 0_f32;
        let mut out = pose;
        for _ in 0..fps {
            out = pose;
            brace.catch(Vec2::X);
            brace.apply(1. / fps as f32, true, &mut out);
            peak = peak.max(brace.chest.x);
            assert_eq!(out[2], out[9]);
            assert_eq!(out[6], pose[6]);
        }
        assert!((0.485..=0.501).contains(&peak));
        assert_eq!(out, pose);
    }
}
