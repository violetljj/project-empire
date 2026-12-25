//! Longwater's royal road. Four crouching guardians, outward-facing at
//! each end. No roof or transverse gate casts a shadow on the capture mark.
use super::{Ensemble, Kit, MapDocument, carving::*, ford::Span};
use bevy::prelude::*;
use std::f32::consts::{FRAC_PI_2, TAU};

const LIMESTONE: Vec3 = Vec3::new(0.515, 0.433, 0.322);
const PORPHYRY: Vec3 = Vec3::new(0.191, 0.077, 0.045);
const JADE: Vec3 = Vec3::new(0.113, 0.231, 0.189);

pub(super) fn parade(map: &MapDocument, b: &Span, scene: &mut Ensemble) {
    let frame = b.frame();
    let mut k = Kit::default();
    let p = Vec3::new;
    let end = b.radius - 0.86;
    // Fit the cambered edge one course at a time. Paired low bronze strips
    // mark the royal way; never scale the road or raise the walking plane.
    let count = (end * 1.6).ceil() as usize;
    for s in [-1., 1.] {
        let z = s * (b.half + 0.028);
        let point = |i| {
            let x = end * (2. * i as f32 / count as f32 - 1.);
            p(x, b.y(map, x), z)
        };
        for i in 0..count {
            let a = point(i);
            let h = point(i + 1);
            let middle = a.lerp(h, 0.5);
            let height = 0.28 + (1. - (middle.x / end).abs()) * 0.16;
            for (y, r, c) in [
                (0.031, 0.167, LIMESTONE),
                (0.104, 0.110, PORPHYRY),
                (0.31, 0.081, LIMESTONE),
                (0.378, 0.04, BRASS),
            ] {
                let offset = p(0., y * height / 0.35, 0.);
                bar(&mut k, a + offset, h + offset, r, c);
            }
            for u in [0.24, 0.76] {
                let q = a.lerp(h, u);
                bar(
                    &mut k,
                    q + p(-0.116, 0.12, 0.),
                    q + p(0.116, height * 0.9, 0.011),
                    0.044,
                    OXIDE,
                );
                bar(
                    &mut k,
                    q + p(0.116, 0.12, 0.),
                    q + p(-0.116, height * 0.9, -0.011),
                    0.044,
                    OXIDE,
                );
            }
            if i > 0 {
                ashlar(&mut k, a + p(0., 0.206, 0.), p(0.18, 0.611, 0.218), LIMESTONE);
                ashlar(&mut k, a + p(0., 0.484, 0.), p(0.244, 0.082, 0.258), SLATE);
                k.dome(
                    (a + p(0., 0.506, 0.)).to_array(),
                    0.101,
                    0.155,
                    8,
                    BRASS.to_array(),
                );
            }
            // Inlaid, not signposted: follow deck_height right up the arch.
            for j in 0..5 {
                let band = |index, offset| {
                    let x = a.lerp(h, (j + index) as f32 * 0.2).x;
                    p(x, b.y(map, x) + 0.015, b.half * s * 0.69 + offset)
                };
                quad(
                    &mut k,
                    [band(0, -0.056), band(0, 0.056), band(1, 0.056), band(1, -0.056)],
                    if j == 2 { BRASS * 0.84 } else { PORPHYRY },
                );
            }
        }
        for dir in [-1., 1.] {
            let x = end * dir;
            let y = b.y(map, x);
            let base = p(x, y, z + s * 0.2);
            ashlar(
                &mut k,
                p(base.x, (y - 0.13) * 0.5, base.z),
                p(0.995, y + 0.47, 0.716),
                SLATE,
            );
            ashlar(&mut k, base + p(0., 0.21, 0.), p(1.06, 0.181, 0.897), LIMESTONE);
            ashlar(&mut k, base + p(0., 0.39, 0.), p(0.896, 0.207, 0.747), PORPHYRY);
            ashlar(&mut k, base + p(0., 0.508, 0.), p(1.081, 0.114, 0.851), LIMESTONE);
            for i in -2..=2 {
                let q = base + p(i as f32 * 0.169, 0.391, 0.379 * s);
                spindle(&mut k, q, q + Vec3::Z * s * 0.018, 0.053, 0.043, BRASS);
            }
            let rest = Transform::from_translation(base + Vec3::Y * 0.555)
                .with_rotation(Quat::from_rotation_y(dir * FRAC_PI_2));
            scene.put(guardian(dir * s), frame.mul_transform(rest), None);
        }
    }
    // Seal and jade scales along the water-facing cutwater. Not a unit banner.
    for s in [-1., 1.] {
        let q = p(0., b.y(map, 0.) * 0.58, (b.half + 0.102) * s);
        spindle(
            &mut k,
            q - Vec3::Z * 0.219 * s,
            q + Vec3::Z * 0.143 * s,
            0.408,
            0.381,
            JADE,
        );
        ring(&mut k, q + Vec3::Z * 0.156 * s, 0.346, 0.056, BRASS);
        for i in 0..10 {
            let ray = |j: f32, r: f32| {
                let (y, x) = ((i as f32 + j) * TAU / 10.).sin_cos();
                q + p(x * r, y * r, 0.177 * s)
            };
            quad(
                &mut k,
                [ray(0., 0.072), ray(-0.32, 0.184), ray(0., 0.31), ray(0.32, 0.184)],
                LIMESTONE,
            );
        }
    }
    scene.put(k, frame, None);
}

// A turned head, heavy forepaws, leonine mane and hook tail. The body
// points along the bridge; each head turns a little toward the water.
fn guardian(side: f32) -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    let head = p(-side * 0.052, 0.866, 0.253);
    let stone = LIMESTONE * 0.96;
    oval(&mut k, p(0., 0.372, -0.105), p(0.286, 0.345, 0.339), stone * 0.89);
    oval(&mut k, p(0., 0.584, 0.073), p(0.252, 0.381, 0.281), stone);
    for s in [-1., 1.] {
        oval(
            &mut k,
            p(0.189 * s, 0.241, -0.168),
            p(0.178, 0.247, 0.224),
            stone * 0.9,
        );
        spindle(
            &mut k,
            p(s * 0.165, 0.092, 0.271),
            p(s * 0.144, 0.631, 0.122),
            0.079,
            0.129,
            stone,
        );
        oval(&mut k, p(s * 0.169, 0.072, 0.341), p(0.132, 0.087, 0.155), stone);
        for i in -1..=1 {
            oval(
                &mut k,
                p(0.169 * s + 0.062 * i as f32, 0.058, 0.44),
                p(0.041, 0.045, 0.073),
                stone * 1.09,
            );
        }
    }
    let tail = [
        p(0., 0.19, -0.33),
        p(0., 0.316, -0.467),
        p(0.125 * side, 0.593, -0.505),
        p(0.219 * side, 0.632, -0.444),
    ];
    for ab in tail.windows(2) {
        spindle(&mut k, ab[0], ab[1], 0.058, 0.052, stone * 0.9);
    }
    oval(&mut k, tail[3], p(0.076, 0.119, 0.082), stone * 0.85);
    for i in 0..11 {
        let a = TAU * i as f32 / 11.;
        let q = head + p(0.235 * a.cos(), 0.235 * a.sin(), -0.093);
        oval(&mut k, q, p(0.128, 0.125, 0.166), stone * (0.82 + 0.1 * a.sin()));
        oval(
            &mut k,
            q + p(0.015, 0.026, 0.106),
            p(0.068, 0.073, 0.077),
            stone * 1.085,
        );
    }
    let n = p(-side * 0.039, 0., 0.);
    oval(&mut k, head, p(0.24, 0.24, 0.219), stone * 1.046);
    oval(
        &mut k,
        head + n + p(0., -0.082, 0.194),
        p(0.133, 0.102, 0.137),
        stone,
    );
    oval(
        &mut k,
        head + n + p(0., -0.026, 0.309),
        p(0.079, 0.048, 0.044),
        SLATE * 0.58,
    );
    for s in [-1., 1.] {
        let brow = head + n + p(s * 0.111, 0.054, 0.178);
        bar(
            &mut k,
            brow - p(s * 0.053, 0., 0.),
            brow + p(s * 0.081, 0.074, -0.05),
            0.062,
            stone,
        );
        oval(
            &mut k,
            brow - p(0., 0.043, 0.),
            p(0.031, 0.029, 0.025),
            JADE * 0.56,
        );
        spindle(
            &mut k,
            head + p(s * 0.132, 0.124, -0.055),
            head + p(s * 0.238, 0.285, -0.13),
            0.104,
            0.016,
            stone,
        );
    }
    k.drum([0., 0.613, 0.101], 0.283, 0.283, 0.068, 14, JADE.to_array());
    oval(&mut k, p(0., 0.565, 0.398), p(0.062, 0.087, 0.044), BRASS);
    k
}
