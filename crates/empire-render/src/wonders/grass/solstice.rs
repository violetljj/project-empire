//! The three tall steles tell sunrise, noon and dusk. Lesser fragments
//! follow the same bedding but have lost both marks and bindings.
use super::*;
use crate::architecture::Stock;

pub(super) fn tooth(k: &mut Kit, base: Vec3, r: f32, h: f32, seed: f32, station: usize) -> Vec3 {
    let chief = station == 1;
    let broken = station >= 3;
    let key = seed * 3.618;
    let lean = if broken { 0.31 } else { 0.178 };
    let shift = Vec3::new(lean * key.cos(), 0., -0.12 + 0.08 * key.sin()) * r;
    let centre = |t: f32| base + shift * t + Vec3::Y * (h * t);
    let colour = Vec3::new(0.275, 0.206, 0.141).lerp(
        Vec3::new(0.461, 0.341, 0.191),
        0.5 + 0.46 * (seed * 1.57).cos(),
    );
    // Each broad, split face has two shoulders and a patient bevel worn
    // round by the wind. A lower, broken tooth exposes a steep sheared top.
    let slash = if chief {
        0.033
    } else {
        0.162 + 0.12 * key.sin()
    };
    let crust = (0.36 + key.cos() * 0.057).min(0.41);
    let rim = |j: usize, t: f32, size: f32| {
        let angle = (j % 12) as f32 * TAU / 12. + if broken { key * 0.82 } else { 0. };
        let (sn, cs) = angle.sin_cos();
        let wind = (angle * 3. + key + t * 1.384).cos();
        let front = sn.clamp(-0.78, 0.81) * (0.93 + 0.047 * wind);
        let side = cs * (1. + 0.053 * wind + 0.037 * (4. * angle + seed).sin());
        let lip = 0.034 * (angle * 2. + seed).cos() * r;
        let cut = slash * (0.67 * cs + 0.33 * wind) * t.max(0.).powi(4) * h;
        let fracture = if broken {
            1. - (0.185 + 0.084 * wind) * t * t
        } else {
            1.
        };
        centre(t)
            + Vec3::new(
                side * size * r * fracture,
                lip + cut,
                front * size * r * fracture,
            )
    };
    // Water stains the bottom at one physical height, not one
    // percentage of each monument. Ledges change with the bedding.
    let sill = (0.093 / h).min(0.198);
    let mut wall = std::array::from_fn::<_, 12, _>(|j| rim(j, -0.21, 1.13));
    for (t, size, gain) in [
        (0.005, 1.139, 0.37),
        (sill, 1.034, 0.51),
        (sill + 0.019, 0.983, 0.84),
        (crust - 0.041, 0.882, 0.89),
        (crust, 0.923, 0.811),
        (crust + 0.015, 0.89, 1.163),
        (0.621, 0.814, 0.897),
        (0.711, 0.776, 0.987),
        (0.723, 0.733, 0.658),
        (0.746, 0.792, 0.888),
        (0.913, 0.715, 1.053),
        (0.975, 0.622, 1.214),
        (1., 0.536, 1.077),
    ] {
        let next = std::array::from_fn(|j| rim(j, t, size));
        let stain = if t <= sill {
            colour.lerp(OXIDE * 0.67, 0.55)
        } else {
            colour
        };
        mortar(k, wall, next, stain * gain);
        wall = next;
    }
    // Fit each fractured plane to the rock, rather than capping a
    // non-planar loop with a fan radiating from its first vertex.
    let top = centre(1.005);
    for i in 0..wall.len() {
        let points = [top, wall[(i + 1) % wall.len()], wall[i]];
        k.hewn(
            &points.map(|p| p.to_array()),
            (colour * (1.13 + 0.126 * (key + i as f32).sin())).to_array(),
        );
    }
    if broken {
        return top;
    }
    let boss = centre(if station == 0 { 0.516 } else { 0.567 }) + Vec3::Z * r * 0.676;
    seal(k, boss, r, seed, station);
    // The lowest dressed stone has lost its sash to the water.
    if station == 0 {
        return top;
    }
    let pigment = if chief { MADDER } else { LAKE.lerp(FLAX, 0.15) };
    let tension = if chief { 1. } else { -0.68 };
    let band = |j: usize, u: f32| {
        let (s, c) = (j as f32 * TAU / 12. + 0.66).sin_cos();
        let width = if chief { 0.122 } else { 0.076 };
        let y = 0.314 + (u * width + tension * (0.062 * s - 0.037 * c)) / h;
        rim(j, y, 0.949 + 0.013 * u)
    };
    k.linen(12, 4, |i, j| {
        let u = [0., 0.13, 0.59, 0.89, 1.][j];
        let dye = if j == 0 || j == 4 {
            pigment.lerp(FLAX, 0.46)
        } else {
            pigment
        };
        (band(i, u), dye * (0.682 + 0.218 * (i as f32 * 3.3).sin()))
    });
    let knot = band(if chief { 2 } else { 4 }, 0.46);
    for s in [-1., 1.] {
        if !chief && s > 0. {
            continue;
        }
        k.linen(3, 8, |i, j| {
            let t = j as f32 / 8.;
            let u = i as f32 / 3. - 0.5;
            let loose = (6.71 * t + 1.3 * seed).sin();
            let x = 0.135 * s * t + (0.063 + 0.014 * loose) * u + t * 0.079 * loose;
            let y = -(0.316 + 0.088 * s) * t + 0.023 * u * (5. * u + key).cos();
            let z = 0.01 + t * 0.087 + 0.038 * (3. * t).sin() + u * 0.033 * t;
            let edge = if i == 0 {
                FLAX * 0.65
            } else {
                pigment * (0.89 + 0.158 * s)
            };
            (knot + Vec3::new(x, y, z), edge)
        });
    }
    oval(k, knot, Vec3::new(0.057, 0.041, 0.032), pigment * 0.79);
    top
}

fn seal(k: &mut Kit, c: Vec3, r: f32, seed: f32, station: usize) {
    let chief = station == 1;
    let radius = r * if chief { 0.523 } else { 0.423 };
    k.inlay(Stock::Brass, |k| {
        spindle(
            k,
            c - Vec3::Z * 0.123,
            c,
            radius * 1.12,
            radius,
            OXIDE * 0.66,
        );
        ring(k, c + Vec3::Z * 0.012, radius * 0.91, radius * 0.157, BRASS);
        let p = c + Vec3::Z * 0.021;
        if station == 0 {
            // The solar disc rising over a horizontal stroke.
            let start = p - Vec3::Y * (0.146 * radius);
            for i in 0..10 {
                let arc = |j| {
                    let (y, x) = (TAU * j as f32 / 20.).sin_cos();
                    start + Vec3::new(x, y, 0.) * radius * 0.562
                };
                k.face(
                    &[start, arc(i), arc(i + 1)].map(|v| v.to_array()),
                    SUN.to_array(),
                );
            }
            let horizon = Vec3::X * radius * 0.69;
            bar(k, start - horizon, start + horizon, 0.022, BRASS);
            return;
        }
        if station == 2 {
            // Two arcs share horns. The crescent is part of the bronze,
            // not a second, smaller copy of the main calendar.
            let moon = |j, cut: f32| {
                let t = j as f32 / 12.;
                let (y, x) = ((t - 0.5) * TAU * 0.66).sin_cos();
                p + Vec3::new(0.31 - x * 0.97 + (0.482 + x) * cut, y * 0.91, 0.) * radius * 0.67
            };
            for i in 0..12 {
                quad(
                    k,
                    [
                        moon(i, 0.),
                        moon(i, 0.44),
                        moon(i + 1, 0.44),
                        moon(i + 1, 0.),
                    ],
                    SUN,
                );
            }
            return;
        }
        ring(k, c + Vec3::Z * 0.018, radius * 0.476, radius * 0.092, SUN);
        for i in 0..12 {
            let a = i as f32 * TAU / 12.;
            let axis = Vec3::new(a.cos(), a.sin(), 0.) * radius;
            let side = Vec3::Z.cross(axis) * 0.081;
            let p = c + Vec3::Z * 0.012;
            let end = p + axis * if i % 3 == 0 { 0.872 } else { 0.749 };
            let ridge = p + axis * 0.497 + Vec3::Z * 0.027;
            let a = p + axis * 0.343;
            for (face, dye) in [
                ([a + side, ridge, end], BRASS),
                ([a - side, end, ridge], SUN),
            ] {
                k.face(&face.map(|p| p.to_array()), dye.to_array());
            }
        }
        spindle(k, c, c + Vec3::Z * 0.044, radius * 0.31, radius * 0.21, SUN);
    });
    // A few hand-cut count notches above the sun. The little recess
    // follows the rake of the stone and is nearly erased at either end.
    let notches: i32 = if chief { 2 } else { 1 };
    for i in -notches..=notches {
        let x = i as f32 * 0.051;
        let a = c + Vec3::new(x, radius * 1.38, -0.023 - x * x * 1.8);
        let b = a + Vec3::new(-0.024 * seed.sin(), 0.134 - 0.689 * x.abs(), -0.022);
        k.inlay(Stock::Limestone, |k| bar(k, a, b, 0.022, INK * 1.07));
    }
}

pub(super) fn mast(k: &mut Kit, stone: Vec3) -> Vec3 {
    spindle(
        k,
        stone - Vec3::Y * 0.18,
        stone + Vec3::Y * 0.817,
        0.048,
        0.031,
        OAK,
    );
    let pole = stone + Vec3::Y * 0.79;
    k.banded(
        stone,
        12,
        &[
            (-0.042, 0.104, OXIDE.to_array()),
            (0.02, 0.115, BRASS.to_array()),
            (0.039, 0.111, SUN.to_array()),
            (0.054, 0.083, OXIDE.to_array()),
            (0.127, 0.056, BRASS.to_array()),
            (0.161, 0.061, SUN.to_array()),
        ],
        |_| Some(Stock::Brass),
    );
    k.inlay(Stock::Brass, |k| {
        for i in 0..3 {
            let anchor = pole - Vec3::Y * (0.214 + i as f32 * 0.177);
            spindle(
                k,
                anchor - Vec3::Y * 0.044,
                anchor + Vec3::Y * 0.04,
                0.049,
                0.048,
                BRASS,
            );
        }
        ring(k, pole + Vec3::Y * 0.089, 0.136, 0.028, SUN);
        spindle(
            k,
            pole - Vec3::Y * 0.09,
            pole + Vec3::Y * 0.087,
            0.054,
            0.013,
            BRASS,
        );
        spindle(
            k,
            pole + Vec3::Y * 0.208,
            pole + Vec3::Y * 0.308,
            0.046,
            0.003,
            SUN,
        );
    });
    pole
}
