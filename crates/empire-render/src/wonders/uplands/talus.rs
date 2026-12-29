//! Rubble is confined to the shoulder of the pass. Recess the rear of
//! each stone into the outcrop; the weathered front catches the same light
//! as the displaced courses above it. No free-standing stones in the lane.
use super::{BED, Kit, STONE, creepers, mortar, spall};
use bevy::prelude::*;

// A fallen springer: the pale, wider moulding, rough broken back and
// buried dark bed make it distinct from the slate that caught it.
fn fragment(k: &mut Kit, centre: Vec3, tilt: Quat, size: Vec3, seed: f32) {
    let place = |x, y, z| centre + tilt * (Vec3::new(x, y, z) * size);
    let cross = |y: f32, r: f32, damage: f32| {
        let bevel = [
            (-0.483, -0.275),
            (-0.272, -0.50),
            (0.45, -0.49),
            (0.50, -0.39),
            (0.468, 0.34),
            (0.326, 0.497),
            (-0.417, 0.483),
            (-0.51, 0.36),
        ];
        std::array::from_fn::<_, 8, _>(|i| {
            let (x, z) = bevel[i];
            let bite = damage * (seed + i as f32 * 1.81).sin();
            place(x * (r + 0.19 * bite), y - bite.abs() * 0.24, z * (r + 0.11 * bite))
        })
    };
    let mut low = cross(-0.7, 0.913, 0.5);
    for (y, width, damage, tint) in [
        (0.19, 0.87, 0.36, BED * 1.31),
        (0.24, 0.995, 0., STONE * 0.71),
        (0.431, 0.97, 0.4, STONE * 1.06),
        (0.503, 0.842, 0.54, STONE * 1.24),
    ] {
        let high = cross(y, width, damage);
        mortar(k, low, high, tint);
        low = high;
    }
    low.reverse();
    k.hewn(&low.map(|p| p.to_array()), (STONE * 0.897).to_array());
}

// Slate peels lengthwise. A deep, buried heel is important here: the
// in-game cliff can fall away between two adjacent samples of the crest.
fn shale(k: &mut Kit, centre: Vec3, size: Vec3, roll: f32, seed: f32, host: Vec3) {
    let turn = Quat::from_euler(EulerRot::YXZ, seed.sin() * 0.49, 0.229, roll);
    let taper = [
        (-0.89, -0.597),
        (-0.10, -0.86),
        (0.87, -0.624),
        (1., 0.26),
        (0.49, 0.71),
        (-0.07, 0.996),
        (-0.751, 0.785),
        (-0.98, 0.28),
    ];
    let edge = |r: f32, h: f32, drop: f32| {
        std::array::from_fn::<_, 8, _>(|i| {
            let (x, z) = taper[i];
            let nib = (seed + i as f32 * 2.776).cos();
            let worn = r * (1. + nib * 0.084);
            let p = Vec3::new(x * worn, h + nib * 0.041, z * worn);
            centre + turn * (size * p) - Vec3::Y * drop
        })
    };
    let mut lo = edge(0.813, -0.45, 0.61);
    for (r, h, light) in [(0.989, -0.23, 0.68), (1., 0.328, 0.925), (0.839, 0.572, 1.18)] {
        let hi = edge(r, h, 0.);
        mortar(k, lo, hi, host * light);
        lo = hi;
    }
    lo.reverse();
    k.hewn(&lo.map(|p| p.to_array()), (host * 1.22).to_array());
}

pub(super) fn foot(k: &mut Kit, dir: f32, tall: bool, rock: impl Fn(Vec3) -> bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    let host = Vec3::new(0.077, 0.106, 0.128);
    // An outcrop with receding ledges and a concave cleft for the roots.
    for (i, (x, y, z, w, h, d)) in [
        (-0.42, -0.79, 0.58, 0.78, 0.97, 0.48),
        (-1.01, -0.35, 0.38, 0.62, 1.27, 0.47),
        (-1.26, -0.39, 0.79, 0.58, 0.84, 0.34),
        (-0.77, -0.77, 0.95, 0.41, 0.91, 0.38),
        (0.24, -0.75, 0.52, 0.52, 0.65, 0.39),
        (0.53, -0.84, 0.20, 0.39, 0.78, 0.52),
        (-1.67, -0.33, 0.58, 0.45, 1.37, 0.54),
    ]
    .into_iter()
    .enumerate()
    {
        let phase = i as f32 * 1.31 + if tall { 1.3 } else { -0.45 };
        let centre = v(x, y + 0.08 * phase.sin(), z);
        if i < 2 || rock(centre) {
            spall(k, centre, Vec3::new(w, h, d), phase, host * (1.06 + 0.27 * phase.cos()));
        }
    }

    // Match the scale of the fault behind the masonry. Leave the
    // old timber visible between the split roots, bury only their tips.
    #[expect(clippy::approx_constant, reason = "The fourth rock's width is an authored dimension")]
    for (i, (x, y, z, w, h, d, lean)) in [
        (-0.942, -0.018, 0.606, 0.411, 0.296, 0.299, 0.379),
        (-0.514, -0.454, 1.045, 0.562, 0.258, 0.372, 0.196),
        (0.624, -0.174, 0.373, 0.353, 0.369, 0.474, -0.568),
        (0.819, -0.542, 0.651, 0.318, 0.272, 0.456, -0.427),
        (0.464, -0.346, 0.793, 0.431, 0.237, 0.241, -0.334),
        (-0.42, -0.854, 1.326, 0.617, 0.437, 0.435, 0.245),
    ]
    .into_iter()
    .enumerate()
    {
        let phase = i as f32 * 2.68 + dir + if tall { 0.042 } else { 2.905 };
        let at = v(x, y + phase.cos() * 0.068, z);
        if i == 0 || rock(at) && (x < 0. || rock(at + v(w * 0.68, 0., 0.))) {
            shale(k, at, Vec3::new(w, h, d), dir * lean, phase, host * (1.06 + phase.sin() * 0.23));
        }
    }

    let angles = |a, b, c| Quat::from_euler(EulerRot::YXZ, dir * a, b, dir * c);
    for (p, q, size, seed) in [
        (
            v(-1.205, -0.39, 0.875),
            angles(-0.41, 0.19, if tall { 0.85 } else { -0.28 }),
            Vec3::new(0.78, 0.46, 0.61),
            4.9,
        ),
        (v(0.228, -0.447, 0.791), angles(0.25, 0.17, -0.33), Vec3::new(0.56, 0.35, 0.37), 2.4),
    ] {
        if rock(p) {
            fragment(k, p, q, size, seed);
        }
    }

    for i in 0..14 {
        let t = i as f32 * 2.78 + dir;
        let p = v(-0.61 + 0.92 * t.sin(), -0.398 - 0.16 * (t * 2.97).cos(), 0.847 + 0.219 * (t * 1.29).sin());
        if !rock(p) {
            continue;
        }
        let colour = host.lerp(STONE, 0.41 + 0.37 * t.cos());
        let r = 0.13 + 0.066 * (3.901 * t).sin();
        spall(k, p, Vec3::new(1.28, 1., 0.93) * r, t, colour);
    }

    for (i, (a, b)) in [(-0.86, 0.128), (-0.746, 0.007), (-0.16, -0.31), (0.47, -0.524)].into_iter().enumerate() {
        let p = v(a, b, if i < 2 { 0.665 } else { 0.802 });
        if i >= 2 && !rock(p) {
            continue;
        }
        for j in 0..=i + 2 {
            let phase = 2.40 * j as f32 + 1.4 * a;
            creepers::frond(
                k,
                p,
                v(0.292 * phase.cos(), 0.157 + 0.121 * phase.sin(), 0.243 + 0.144 * (phase * 1.67).cos()),
                phase + dir,
            );
        }
    }
}
