//! Longwater's royal road. Four crouching guardians, outward-facing at
//! each end. No roof or transverse gate casts a shadow on the capture mark.
use super::{Ensemble, Kit, MapDocument, carving::*, ford::Span};
use crate::architecture::Stock;
use bevy::prelude::*;
use std::f32::consts::{FRAC_PI_2, TAU};

const LIMESTONE: Vec3 = Vec3::new(0.515, 0.433, 0.322);
const PORPHYRY: Vec3 = Vec3::new(0.191, 0.077, 0.045);
const JADE: Vec3 = Vec3::new(0.113, 0.231, 0.189);

mod lion;
use lion::guardian;

pub(super) fn parade(map: &MapDocument, b: &Span, scene: &mut Ensemble) {
    let frame = b.frame();
    let mut k = Kit::default();
    let p = Vec3::new;
    let end = b.radius - 0.86;
    b.threshold(&mut k, map);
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
                k.inlay(
                    if c == BRASS {
                        Stock::Brass
                    } else {
                        Stock::Limestone
                    },
                    |k| bar(k, a + offset, h + offset, r, c),
                );
            }
            k.inlay(Stock::Brass, |k| {
                for u in [0.24, 0.76] {
                    let q = a.lerp(h, u);
                    bar(
                        k,
                        q + p(-0.116, 0.12, 0.),
                        q + p(0.116, height * 0.9, 0.011),
                        0.044,
                        OXIDE * 0.68,
                    );
                    bar(
                        k,
                        q + p(0.116, 0.12, 0.),
                        q + p(-0.116, height * 0.9, -0.011),
                        0.044,
                        OXIDE * 0.68,
                    );
                }
            });
            if i > 0 {
                ashlar(
                    &mut k,
                    a + p(0., 0.206, 0.),
                    p(0.18, 0.611, 0.218),
                    LIMESTONE,
                );
                ashlar(&mut k, a + p(0., 0.484, 0.), p(0.244, 0.082, 0.258), SLATE);
                // Turned gilt bud, with a narrow neck rather than a
                // polygon cap. Keep the regular beat below the lion's paw.
                let bronze = BRASS.to_array();
                let jade = (JADE * 0.67).to_array();
                k.banded(
                    a + Vec3::Y * 0.518,
                    10,
                    &[
                        (0., 0.103, bronze),
                        (0.027, 0.109, bronze),
                        (0.041, 0.088, jade),
                        (0.057, 0.073, jade),
                        (0.083, 0.081, bronze),
                        (0.133, 0.042, (BRASS * 1.19).to_array()),
                        (0.161, 0.008, bronze),
                    ],
                    |c| {
                        Some(if c == jade {
                            Stock::Glaze
                        } else {
                            Stock::Brass
                        })
                    },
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
                    [
                        band(0, -0.056),
                        band(0, 0.056),
                        band(1, 0.056),
                        band(1, -0.056),
                    ],
                    if j == 2 { BRASS * 0.84 } else { PORPHYRY },
                );
            }
        }
        for dir in [-1., 1.] {
            let x = end * dir;
            let y = b.y(map, x);
            let base = p(x, y, z + s * 0.2);
            let bottom = -0.3;
            let bed = 0.59 * y;
            for (a, h, w, c) in [
                (bottom, bed, 1.049, SLATE * Vec3::new(0.38, 0.53, 0.41)),
                (bed - 0.006, y + 0.14, 0.99, SLATE * 0.78),
            ] {
                ashlar(
                    &mut k,
                    p(base.x, (a + h) * 0.5, base.z),
                    p(w, h - a, 0.717),
                    c,
                );
            }
            ashlar(
                &mut k,
                base + p(0., 0.21, 0.),
                p(1.06, 0.181, 0.897),
                LIMESTONE,
            );
            ashlar(
                &mut k,
                base + p(0., 0.39, 0.),
                p(0.896, 0.207, 0.747),
                PORPHYRY,
            );
            ashlar(
                &mut k,
                base + p(0., 0.508, 0.),
                p(1.081, 0.114, 0.851),
                LIMESTONE,
            );
            for i in -2..=2 {
                let q = base + p(i as f32 * 0.169, 0.391, 0.379 * s);
                spindle(&mut k, q, q + Vec3::Z * s * 0.018, 0.053, 0.043, BRASS);
            }
            let rest = Transform::from_translation(base + Vec3::Y * 0.555)
                .with_rotation(Quat::from_rotation_y(dir * FRAC_PI_2));
            scene.put(guardian(dir * s), frame.mul_transform(rest), None);
        }
    }
    let height = b.y(map, 0.);
    if height > 0.31 {
        for side in [-1., 1.] {
            cutwater(&mut k, b, height, side);
        }
    }
    scene.put(k, frame, None);
}

// The central pier ends in a knife edge. A deep cylinder in front
// of that point reads like a rolled carpet. Dress the nose itself,
// from the wet courses up to the cornice that carries the rail.
fn cutwater(k: &mut Kit, b: &Span, height: f32, side: f32) {
    let frame = |x: f32, y: f32, advance: f32| {
        Vec3::new(x * side, y * height, side * (b.half + advance))
    };
    let w = (b.radius * 0.091).clamp(0.30, 0.45);
    let bed = |level, breadth: f32, depth| {
        let left = w * breadth;
        let throat = left * 0.725;
        [
            frame(-left, level, -0.466),
            frame(left, level, -0.466),
            frame(left, level, -0.168),
            frame(throat, level, depth),
            frame(-throat, level, depth),
            frame(-left, level, -0.168),
        ]
    };
    k.inlay(Stock::Limestone, |k| {
        let mut last = bed(-0.21, 1.07, 0.14);
        for (y, d, step, colour) in [
            (0.114, 1.066, 0.126, SLATE * Vec3::new(0.323, 0.477, 0.38)),
            (0.159, 1.027, 0.109, SLATE * 0.63),
            (0.186, 1.033, 0.107, LIMESTONE * 0.72),
            (0.223, 0.977, 0.039, LIMESTONE * 0.93),
            (0.237, 0.956, 0.032, SLATE * 0.62),
            (0.796, 0.956, 0.032, LIMESTONE * 0.69),
            (0.844, 1.054, 0.074, PORPHYRY),
            (0.868, 1.069, 0.081, SLATE * 0.71),
            (0.897, 1.126, 0.105, LIMESTONE * 0.97),
            (0.947, 1.119, 0.105, LIMESTONE * 1.01),
            (0.982, 1.067, 0.062, LIMESTONE * 1.13),
        ] {
            let next = bed(y, d, step);
            mortar(k, last, next, colour);
            last = next;
        }
        last.reverse();
        k.hewn(&last.map(|v| v.to_array()), LIMESTONE.to_array());
    });
    let centre = frame(0., 0.518, 0.035);
    let radius = (0.245 * height).min(0.622 * w);
    let ray = |turn: f32, r: f32, lift: f32| {
        let (sin, cos) = (turn * TAU).sin_cos();
        centre + Vec3::new(cos * r, sin * r * side, lift * side) * radius
    };
    let enamel = std::array::from_fn::<_, 24, _>(|i| ray(i as f32 / 24., 0.968, 0.).to_array());
    k.inlay(Stock::Glaze, |k| k.face(&enamel, (JADE * 0.425).to_array()));
    k.inlay(Stock::Brass, |k| {
        // Chase the edge on the same disk. The high point is the boss
        // of the sun, not a post protruding from the arch.
        for i in 0..24 {
            let a = i as f32 / 24.;
            let b = (i + 1) as f32 / 24.;
            for (outer, high, inner, low, light) in [
                (1., -0.018, 0.955, 0.091, 0.76),
                (0.955, 0.091, 0.89, 0.012, 1.04),
            ] {
                quad(k, [ray(a,outer,high),ray(b,outer,high),ray(b,inner,low),ray(a,inner,low)], BRASS * light);
            }
        }
        for i in 0..12 {
            let t = i as f32 / 12.;
            let a = ray(t, 0.145, 0.051);
            let b = ray(t, 0.417, 0.143);
            let c = ray(t, if i % 2 == 0 { 0.848 } else { 0.69 }, 0.016);
            for s in [-1., 1.] {
                let wing = ray(t + 0.026 * s, 0.38, 0.013);
                for mut facet in [[wing, a, b], [wing, b, c]] {
                    if s < 0. {
                        facet.reverse();
                    }
                    k.face(&facet.map(|v| v.to_array()), (BRASS * (1.06 + 0.28 * s)).to_array());
                }
            }
        }
        spindle(k, centre, centre + Vec3::Z * side * (radius * 0.16), radius * 0.216, radius * 0.147, BRASS * 1.1);
    });
}
