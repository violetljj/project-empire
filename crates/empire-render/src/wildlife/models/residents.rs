//! A stretched gallop and a folded resting pose. No loose tufts: coat,
//! whisker pad, lining and dark ear rims are shaded into the same skin.
use super::skin::Skin;
use bevy::prelude::*;

const NUT: Vec3 = Vec3::new(0.273, 0.138, 0.055);
const BARK: Vec3 = Vec3::new(0.077, 0.041, 0.020);
const FAWN: Vec3 = Vec3::new(0.49, 0.288, 0.133);
const FLAX: Vec3 = Vec3::new(0.74, 0.583, 0.359);
const LINING: Vec3 = Vec3::new(0.381, 0.128, 0.077);
const INK: Vec3 = Vec3::new(0.015, 0.008, 0.006);

pub(super) fn hare(frame: u8) -> Mesh {
    let moving = frame < 6;
    let lift = if moving {
        [0., 0.48, 1., 1., 0.65, 0.12][frame as usize]
    } else {
        0.
    };
    let listen = if moving {
        0.
    } else {
        [0., 0.18, 0., 0.74, 1., 0.83][frame as usize - 6]
    };
    let mut skin = Skin::default();
    let hip = -0.058 - 0.045 * lift;
    let shoulder = 0.063 + 0.061 * lift;
    let brow = Vec3::new(
        0.,
        0.078 + 0.166 * listen + 0.048 * lift,
        shoulder + 0.093 - 0.033 * listen,
    );
    let back = [
        // spine, height of centre, half breadth and depth
        (hip - 0.110, 0.101, 0.003, 0.005),
        (hip - 0.099, 0.110, 0.038, 0.047),
        (hip - 0.074, 0.115, 0.064, 0.076),
        (hip - 0.043, 0.118, 0.078, 0.091),
        (hip - 0.013, 0.119, 0.085, 0.098),
        (hip + 0.025, 0.117, 0.082, 0.095),
        (hip + 0.049, 0.115 + 0.007 * listen, 0.075, 0.089),
        (0.017, 0.108 + 0.022 * listen, 0.071, 0.078),
        (shoulder - 0.016, 0.102 + 0.044 * listen, 0.073, 0.074),
        (shoulder + 0.009, 0.096 + 0.069 * listen, 0.068, 0.073),
        (
            shoulder + 0.029,
            0.093 + 0.095 * listen + 0.012 * lift,
            0.059,
            0.069,
        ),
        (
            shoulder + 0.049,
            0.089 + 0.118 * listen + 0.020 * lift,
            0.048,
            0.058,
        ),
        (
            shoulder + 0.069,
            0.086 + 0.127 * listen + 0.026 * lift,
            0.035,
            0.040,
        ),
        (
            shoulder + 0.086,
            0.087 + 0.128 * listen + 0.032 * lift,
            0.003,
            0.004,
        ),
    ];
    skin.rings(22, back.len(), |j, a| {
        let (z, y, rx, ry) = back[j];
        let (s, c) = a.sin_cos();
        let p = Vec3::new(rx * c, y + ry * s, z);
        let coat = ticking(j, a, s).lerp(FLAX, ((-s - 0.33) * 1.68).clamp(0., 1.));
        (p, coat)
    });
    scut(&mut skin, hip);
    head(&mut skin, brow);
    for side in [-1., 1.] {
        ear(&mut skin, brow, side, lift, listen);
        legs(&mut skin, hip, shoulder, side, lift, listen);
    }
    skin.finish()
}

// Chestnut flanks, peppered saddle, dark guard hairs along the back.
fn ticking(j: usize, a: f32, high: f32) -> Vec3 {
    let d = a * 8. + j as f32 * 7.91;
    let marl = 0.17 * d.sin() * (1.97 * d).cos();
    NUT.lerp(FAWN, (0.32 - high).clamp(0., 0.55))
        .lerp(BARK, (0.56 * high + marl).clamp(0., 0.78))
}

fn scut(skin: &mut Skin, hip: f32) {
    let brush = [
        (0., 0.004),
        (0.12, 0.016),
        (0.33, 0.029),
        (0.56, 0.033),
        (0.81, 0.026),
        (1., 0.009),
    ];
    skin.rings(12, brush.len(), |j, a| {
        let (t, r) = brush[j];
        let (s, c) = a.sin_cos();
        let p = Vec3::new(r * c, 0.159 - 0.046 * t + r * s, hip - 0.153 + 0.091 * t);
        let col = FLAX.lerp(BARK, ((s + 0.32) * 1.6).clamp(0., 1.) * (0.42 + t * 0.52));
        (p, col)
    });
}

fn head(skin: &mut Skin, at: Vec3) {
    let profile = [
        (-0.068, 0.018, 0.004, 0.004),
        (-0.057, 0.016, 0.033, 0.039),
        (-0.038, 0.013, 0.050, 0.056),
        (-0.012, 0.007, 0.057, 0.064),
        (0.009, 0.005, 0.058, 0.063),
        (0.026, 0.001, 0.054, 0.057),
        (0.043, -0.006, 0.046, 0.046),
        (0.056, -0.012, 0.042, 0.038),
        (0.075, -0.016, 0.035, 0.030),
        (0.084, -0.016, 0.025, 0.021),
        (0.090, -0.013, 0.004, 0.004),
    ];
    skin.rings(20, profile.len(), |j, a| {
        let (z, y, rx, ry) = profile[j];
        let (s, c) = a.sin_cos();
        let throat = (-s * 2. + (z - 0.060) * 8.).clamp(0., 1.);
        let blaze = ((s - 0.34) * 4.).clamp(0., 1.) * ((z + 0.01) * 12.).clamp(0., 1.);
        (
            at + Vec3::new(rx * c, y + ry * s, z),
            ticking(j, a, s).lerp(FAWN, blaze).lerp(FLAX, throat),
        )
    });
    for side in [-1., 1.] {
        let turn = Quat::from_rotation_y(-0.39 * side) * Quat::from_rotation_x(0.22);
        let orbit = at + Vec3::new(0.048 * side, 0.018, 0.026);
        skin.oval(orbit, Vec3::new(0.010, 0.017, 0.025), turn, FLAX, 10);
        skin.oval(
            orbit + Vec3::new(0.007 * side, 0., 0.001),
            Vec3::new(0.010, 0.012, 0.014),
            turn,
            INK,
            12,
        );
        skin.oval(
            orbit + Vec3::new(0.0155 * side, 0.005, 0.006),
            Vec3::splat(0.0032),
            Quat::IDENTITY,
            Vec3::ONE,
            6,
        );
        skin.oval(
            at + Vec3::new(0.016 * side, -0.022, 0.072),
            Vec3::new(0.019, 0.019, 0.020),
            turn,
            FLAX,
            10,
        );
    }
    skin.oval(
        at + Vec3::new(0., -0.008, 0.089),
        Vec3::new(0.011, 0.008, 0.007),
        Quat::IDENTITY,
        BARK,
        8,
    );
}

// The concave ear has one folded edge on either side. The two ears
// swivel independently instead of turning like rigid parallel antennae.
fn ear(skin: &mut Skin, at: Vec3, side: f32, lift: f32, listen: f32) {
    let base = at + Vec3::new(0.024 * side, 0.043, -0.019);
    let splay = 0.040 + side * (0.012 + 0.017 * listen);
    let axis = Vec3::new(
        side * splay,
        0.128 + 0.047 * listen - 0.060 * lift - 0.011 * side,
        -0.098 - 0.070 * lift + 0.066 * listen,
    );
    let blade = [
        (0., 0.011),
        (0.13, 0.014),
        (0.27, 0.018),
        (0.44, 0.025),
        (0.61, 0.026),
        (0.75, 0.022),
        (0.84, 0.018),
        (0.91, 0.013),
        (0.97, 0.008),
        (1., 0.002),
    ];
    let turn = Quat::from_rotation_arc(Vec3::Y, axis.normalize())
        * Quat::from_rotation_y(0.76 * side + 0.41 * listen);
    skin.rings(16, blade.len(), |j, a| {
        let (t, r) = blade[j];
        let (s, c) = a.sin_cos();
        let bow = t * (1. - t);
        let p = base
            + t * axis
            + turn * Vec3::new(s * r, 0., 0.049 * bow + r * (0.41 * c + 0.55 * s * s));
        let ridge = ((s.abs() - 0.6) * 3.4).clamp(0., 1.);
        let inner = (c * 1.65).clamp(0., 1.);
        let fur = NUT.lerp(LINING, inner).lerp(FLAX, ridge * 0.7);
        let cap = ((t + (1. - c) * 0.077 - 0.884) * 19.).clamp(0., 1.);
        (p, fur.lerp(INK, cap))
    });
}

// Shape each leg as one ankle-to-shoulder taper. The long rear feet
// trail behind the body during extension; on landing they fold below it.
fn legs(skin: &mut Skin, hip: f32, shoulder: f32, side: f32, lift: f32, listen: f32) {
    let heel = hip - 0.037 - 0.104 * lift;
    let hind = [
        (0.010, heel, 0.065, 0.009, 0.016),
        (0.026, heel, 0.065, 0.021, 0.036),
        (0.043, heel + 0.023 + 0.024 * lift, 0.067, 0.028, 0.053),
        (0.060, hip + 0.008 - 0.031 * lift, 0.067, 0.034, 0.079),
        (0.086, hip + 0.008 - 0.013 * lift, 0.063, 0.040, 0.084),
        (0.115, hip - 0.005, 0.057, 0.042, 0.075),
        (0.146, hip - 0.014, 0.052, 0.038, 0.062),
        (0.171, hip - 0.016, 0.049, 0.025, 0.038),
        (0.185, hip - 0.012, 0.039, 0.004, 0.006),
    ];
    let wrist = shoulder + 0.022 + 0.050 * lift;
    let front = [
        (0.009 + 0.038 * lift, wrist, 0.038, 0.011, 0.011),
        (0.024 + 0.036 * lift, wrist, 0.038, 0.016, 0.017),
        (
            0.050 + 0.022 * lift + listen * 0.018,
            shoulder + 0.012 + 0.022 * lift,
            0.040,
            0.017,
            0.021,
        ),
        (
            0.071 + listen * 0.036,
            shoulder - 0.008,
            0.046,
            0.022,
            0.028,
        ),
        (
            0.088 + listen * 0.042,
            shoulder - 0.008,
            0.049,
            0.026,
            0.032,
        ),
        (
            0.106 + listen * 0.046,
            shoulder - 0.002,
            0.045,
            0.026,
            0.031,
        ),
        (0.136 + listen * 0.043, shoulder, 0.033, 0.007, 0.006),
    ];
    for rows in [&hind[..], &front[..]] {
        skin.rings(12, rows.len(), |j, a| {
            let (y, z, x, rx, rz) = rows[j];
            let (s, c) = a.sin_cos();
            let p = Vec3::new(x * side + s * rx, y, z + c * rz);
            let col = ticking(j, a, ((y - 0.087) * 8.).clamp(-0.6, 1.))
                .lerp(FLAX, ((0.047 - y) * 22.).clamp(0., 0.78));
            (p, col)
        });
    }
    skin.oval(
        Vec3::new(0.065 * side, 0.015, heel + 0.035 - 0.068 * lift),
        Vec3::new(0.022, 0.016, 0.067),
        Quat::IDENTITY,
        FAWN,
        12,
    );
    skin.oval(
        Vec3::new(0.038 * side, 0.014 + 0.038 * lift, wrist + 0.015),
        Vec3::new(0.016, 0.014, 0.033),
        Quat::IDENTITY,
        FLAX,
        10,
    );
}
