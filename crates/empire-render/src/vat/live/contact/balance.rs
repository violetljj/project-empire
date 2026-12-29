//! Secondary motion is driven by the contacts we actually have. Keep the
//! seat, hooves and neck of the mount in the baked frame. The rein solver
//! receives the transported chest and resolves the bit afterwards.
use crate::vat::live::{Palette, exchange::transform, room::posed, smooth};
use bevy::prelude::*;

#[derive(Default)]
pub(super) struct Balance {
    saddle: Vec2,
    collar: Vec3,
}

// Diagonal and lateral gaits have different phases. Read the material
// trajectories instead of winding a second oscillator on the rider.
fn post(feet: [Vec3; 4], pace: Vec2) -> Vec2 {
    let [lf, rf, lh, rh] = feet.map(|p| 1. - smooth(0.011, 0.054, p.y));
    let fore = lf.max(rf);
    let hind = lh.max(rh);
    let bank = 0.5 * (lf + lh - rf - rh);
    // Give through the waist on the leading forefoot and come up on
    // the hind push. The two forefeet landing together do not double it.
    let pitch = (0.123 + 0.028 * pace.x) * fore - (0.079 - 0.02 * pace.y) * hind;
    Vec2::new(pitch, bank * (0.107 + 0.019 * pace.y))
}

impl Balance {
    pub(super) fn follow(
        &mut self,
        strain: Vec3,
        mounted: bool,
        moving: Option<[Vec3; 4]>,
        pace: Vec2,
        dt: f32,
        rows: &mut Palette,
    ) {
        let mut head = Vec3::ZERO;
        if mounted && (moving.is_some() || self.saddle != Vec2::ZERO) {
            let goal = moving.map_or(Vec2::ZERO, |feet| post(feet, pace));
            self.saddle = self.saddle.lerp(goal, 1. - (-dt * 25.).exp());
            if self.saddle.length_squared() < 1e-7 {
                self.saddle = Vec2::ZERO;
            } else {
                let pivot = posed(&rows[2], Vec3::Y * 0.866);
                let turn = Vec3::new(self.saddle.x, 0., self.saddle.y);
                let q = Quat::from_scaled_axis(turn);
                for i in [2, 3, 9, 14, 15] {
                    transform(&mut rows[i], q, pivot - q * pivot);
                }
                head = turn * -0.68;
            }
        }
        if strain != Vec3::ZERO || self.collar != Vec3::ZERO {
            // On impact the shoulders lead the helmet. As the knees
            // recover the head catches up. This is rate-dependent, not
            // another wound, and stops even during sustained pressure.
            let lag = self.collar - strain;
            self.collar = self.collar.lerp(strain, 1. - (-dt * 13.).exp());
            if self.collar.length_squared() < 1e-7 {
                self.collar = Vec3::ZERO;
            }
            head += Vec3::new(lag.z - 2.1 * lag.y, -0.63 * lag.x, -0.65 * lag.x);
        }
        if head.length_squared() > 1e-7 {
            let height = if mounted { 1.094 } else { 0.65 };
            let hinge = posed(&rows[3], Vec3::new(0., height, 0.022));
            let q = Quat::from_scaled_axis(head.clamp_length_max(0.18));
            transform(&mut rows[3], q, hinge - q * hinge);
        }
    }
}

#[test]
fn loading_one_forefoot_keeps_the_seat_and_grip_closed_then_releases() {
    let raised = Vec3::Y * 0.07;
    let feet = [Vec3::ZERO, raised, raised, raised];
    let base = [[0., 0., 0., 1., 0., 0., 0., 1.]; 18];
    let mut state = Balance::default();
    let mut rows = base;
    state.follow(Vec3::ZERO, true, Some(feet), Vec2::ZERO, 0.05, &mut rows);
    assert_ne!(rows[2], base[2]);
    assert_eq!(rows[2], rows[15]);
    let seat = Vec3::Y * 0.866;
    assert!(posed(&rows[2], seat).distance(seat) < 1e-6);
    assert_eq!(rows[1], base[1]);
    assert_eq!(rows[16..], base[16..]);
    for _ in 0..60 {
        rows = base;
        state.follow(Vec3::ZERO, true, None, Vec2::ZERO, 1. / 60., &mut rows);
    }
    assert_eq!(rows, base);
}
