//! Wind-bent firs in pockets of soil. A bough is a keeled spray with a
//! short upright leader and two drooping sides, not a stack of cones.
use super::{Quarry, Rng, cut::Corner};
use bevy::prelude::*;

pub(super) fn fir(out: &mut Quarry, rng: &mut Rng, root: Vec3, height: f32, larch: bool) {
    let axis = Vec3::new(rng.range(-0.045, 0.077), 1., rng.range(-0.073, 0.04)) * height;
    let bark = Vec3::new(0.121, 0.069, 0.036);
    let wood = |at| Corner { at, tint: bark };
    let dark = Vec3::new(0.012, 0.053, 0.044);
    let green = if larch {
        Vec3::new(0.47, 0.246, 0.042).lerp(Vec3::new(0.72, 0.49, 0.089), rng.float())
    } else {
        Vec3::new(0.039, 0.127, 0.104).lerp(Vec3::new(0.171, 0.255, 0.073), rng.float().powi(2))
    };
    let ring = |i: i32| {
        let d = Vec2::from_angle(i as f32 * std::f32::consts::TAU / 6.);
        Vec3::new(d.x, 0., d.y) * height * 0.021
    };
    for i in 0..6 {
        let a = ring(i);
        let b = ring(i + 1);
        out.face(wood(root + a), wood(root + axis), wood(root + b), 1.);
    }
    let fullness = height * rng.range(0.179, 0.249);
    let count = if height > 1.0 { 76 } else { 47 };
    let yaw = rng.range(0., std::f32::consts::TAU);
    for j in 0..count {
        let t = (j as f32 + rng.float()) / count as f32;
        let level = 0.185 + t * 0.79;
        let start = root + axis * level;
        let d = Vec2::from_angle(yaw + j as f32 * 2.39996 + rng.range(-0.23, 0.23));
        let axis_out = Vec3::new(d.x, 0., d.y);
        let run = fullness * (1. - t).powf(0.77) * rng.range(0.68, 1.21);
        let limb = axis_out * run;
        let fan = axis_out.cross(Vec3::Y) * run * rng.range(0.21, 0.42);
        let dy = Vec3::Y * height;
        let droop = (0.093 - 0.115 * t) * rng.range(0.47, 1.36);
        let end = start + limb - dy * droop;
        let keel = start.lerp(end, 0.54) + dy * (0.019 + 0.02 * t);
        let tint = dark.lerp(green, 0.41 + t * 0.59) * rng.range(0.64, 1.24);
        let leaf = |at, value: f32| Corner {
            at,
            tint: tint * value,
        };
        for sign in [-1., 1.] {
            let p = start.lerp(end, 0.49) + fan * sign - dy * 0.028;
            let q = start.lerp(end, 0.83) + fan * sign * 0.69 - dy * rng.range(0.011, 0.035);
            let mut spray = |a: Corner, b: Corner, c: Corner| {
                if sign > 0. {
                    out.face(a, b, c, 1.);
                } else {
                    out.face(a, c, b, 1.);
                }
            };
            spray(
                leaf(start + dy * 0.046, 0.61),
                leaf(p, 0.65),
                leaf(keel, 1.14),
            );
            spray(leaf(keel, 1.14), leaf(p, 0.65), leaf(q, 0.88));
            spray(
                leaf(keel, 1.14),
                leaf(q, 0.88),
                leaf(end + dy * 0.023, 1.26),
            );
            let twig = keel.lerp(p, 0.6);
            spray(
                leaf(keel, 1.11),
                leaf(twig, 0.87),
                leaf(twig + limb * 0.37 + fan * sign * 0.63, 1.24),
            );
        }
    }
}
