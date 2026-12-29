use super::*;
fn celestial(r: f32, a: f32, depth: f32) -> Vec3 {
    Vec3::new(0., 2.16, -0.58)
        + Quat::from_rotation_x(-0.365) * Vec3::new(r * a.sin(), r * a.cos(), depth)
}

fn band(k: &mut Kit, r: f32, w: f32, depth: f32, c: Dye) {
    k.inlay(stock(c), |k| {
        k.bezel(
            celestial(0., 0., depth),
            Quat::from_rotation_x(-0.365),
            r,
            Vec2::new(2. * w, 0.086),
            c.into(),
        )
    });
}

// Two feet below the zodiac, braced back to the cheek of the wheel.
// No truncated tie beams: the large sanctuary uses its side columns,
// the small one stands on these cast supports instead.
fn foot(k: &mut Kit, sign: f32) {
    let at = Vec3::new(0.98 * sign, 0., -0.78);
    k.banded(
        at,
        16,
        &[
            (-0.16, 0.215, DARK),
            (0.197, 0.215, ROCK),
            (0.226, 0.241, LIME),
            (0.265, 0.237, GOLD),
            (0.295, 0.193, DEEP),
            (0.362, 0.188, BRONZE),
            (0.396, 0.172, GOLD),
            (0.426, 0.142, JADE),
            (0.891, 0.102, DEEP),
            (0.926, 0.126, BRONZE),
            (0.952, 0.126, GOLD),
            (1.023, 0.087, BRONZE),
        ],
        |d| Some(stock(d)),
    );
    k.inlay(Stock::Brass, |k| {
        for (i, (start, a)) in [(0.55, 2.72), (0.95, 2.28), (0.94, 1.58)]
            .into_iter()
            .enumerate()
        {
            let tail = at + Vec3::Y * start;
            let tip = celestial(1.16, sign * a, -0.012);
            let bend =
                tail.lerp(tip, 0.57) + Vec3::new(sign * (i as f32 - 1.) * 0.043, 0.082, -0.067);
            k.beam(tail.to_array(), bend.to_array(), 0.093, 0.121, BRONZE);
            k.beam(bend.to_array(), tip.to_array(), 0.093, 0.102, GOLD);
            k.dome(
                celestial(1.16, sign * a, 0.054).to_array(),
                0.058,
                0.051,
                10,
                PALE,
            );
        }
    });
}

#[derive(Clone, Copy, PartialEq)]
pub(super) enum Dial {
    Sun,
    Dawn,
    Moon,
}

// The v2 altar has one cup and three low-poly flames. Its chased cover
// stays with the bowl whether or not the map issues a flag for that tile.
// Keep the chalk foot and all four inlaid arrows visible.
pub(super) fn censer(k: &mut Kit) {
    k.banded(
        Vec3::ZERO,
        24,
        &[
            (0.518, 0.314, DEEP),
            (0.551, 0.35, BRONZE),
            (0.575, 0.351, GOLD),
            (0.594, 0.306, LIME),
            (0.611, 0.233, BRONZE),
        ],
        |d| Some(stock(d)),
    );
    k.banded(
        Vec3::ZERO,
        24,
        &[
            (0.747, 0.26, BRONZE),
            (0.814, 0.342, DEEP),
            (0.835, 0.354, BRONZE),
            (0.853, 0.37, GOLD),
            (0.876, 0.369, BRONZE),
            (0.887, 0.331, DEEP),
            (0.906, 0.348, JADE),
            (0.98, 0.33, JADE),
            (1.072, 0.277, JADE),
            (1.145, 0.199, DEEP),
            (1.17, 0.183, BRONZE),
            (1.19, 0.189, GOLD),
            (1.21, 0.157, JADE),
            (1.24, 0.102, BRONZE),
            (1.255, 0.112, GOLD),
            (1.274, 0.108, DEEP),
            (1.293, 0.078, BRONZE),
            (1.304, 0.046, GOLD),
        ],
        |d| Some(stock(d)),
    );
    // A scalloped, repoussé lid. These raised ribs taper to the neck,
    // leaving the dark enamel visible through narrow leaf-shaped openings.
    k.inlay(Stock::Brass, |k| {
        for i in 0..12 {
            let a = TAU * i as f32 / 12.;
            let p = |r: f32, s: f32, y: f32| (point(r, a + s) + Vec3::Y * y).to_array();
            let ribs = [
                (0.354, 0.021, 0.895),
                (0.344, 0.139, 0.977),
                (0.294, 0.123, 1.066),
                (0.208, 0.024, 1.147),
            ];
            for span in ribs.windows(2) {
                let (r, w, y) = span[0];
                let (s, v, h) = span[1];
                let m = p(r + 0.014, 0., y);
                let n = p(s + 0.012, 0., h);
                k.face(
                    &[p(r, -w, y), m, n, p(s, -v, h)],
                    if i % 2 == 0 { GOLD } else { BRONZE },
                );
                k.face(&[m, p(r, w, y), p(s, v, h), n], BRONZE);
            }
        }
    });
}

// A yoke keyed into the tilted ring, directly over the hour mark.
// The short mast and the casting take the same point, not two estimates.
pub(super) fn zenith() -> Vec3 {
    celestial(1.215, 0., 0.)
}

pub(super) fn instrument(dial: Dial) -> Mesh {
    let mut k = Kit::default();
    for s in [-1., 1.] {
        if dial != Dial::Sun {
            foot(&mut k, s);
            continue;
        }
        k.inlay(Stock::Brass, |k| {
            k.beam(
                [0.29 * s, 0.26, -0.32],
                [1.19 * s, 2.0, -0.60],
                0.109,
                0.154,
                BRONZE,
            );
            k.beam(
                [1.68 * s, 1.80, -0.62],
                [1.05 * s, 2.175, -0.58],
                0.145,
                0.145,
                GOLD,
            );
        });
        k.inlay(Stock::Glaze, |k| {
            k.beam(
                [1.68 * s, 2.16, -0.62],
                [1.08 * s, 2.16, -0.58],
                0.117,
                0.119,
                JADE,
            )
        });
    }
    for (r, w, z, c) in [
        (1.158, 0.095, 0., JADE),
        (1.258, 0.02, 0.035, GOLD),
        (1.063, 0.026, 0.037, GOLD),
        (0.893, 0.025, -0.02, BRONZE),
        (0.434, 0.052, 0.018, GOLD),
        (0.3185, 0.065, 0.04, DEEP),
    ] {
        band(&mut k, r, w, z, c);
    }
    k.inlay(Stock::Brass, |k| tracery(k, dial));
    if dial == Dial::Sun {
        k.banded(
            zenith(),
            16,
            &[
                (-0.069, 0.119, BRONZE),
                (-0.031, 0.134, GOLD),
                (0.006, 0.131, DEEP),
                (0.053, 0.092, JADE),
                (0.099, 0.084, BRONZE),
                (0.112, 0.101, GOLD),
                (0.138, 0.098, BRONZE),
                (0.153, 0.066, DEEP),
            ],
            |d| Some(stock(d)),
        );
    }
    chased(&mut k);
    let mut wheel = k.finish();
    crate::architecture::patina::bake(&mut wheel);
    wheel
}

fn tracery(k: &mut Kit, dial: Dial) {
    for i in 0..64 {
        let a = i as f32 * TAU / 64.;
        let c = |r, angle, z| celestial(r, angle, z).to_array();
        k.beam(
            c(1.112, a, 0.049),
            c(if i % 4 == 0 { 1.235 } else { 1.178 }, a, 0.049),
            0.028,
            0.027,
            PALE,
        );
        if i % 4 != 0 || (dial == Dial::Moon && i % 8 != 0) {
            continue;
        }
        let l = c(0.384, a - 0.144, 0.076);
        let r = c(0.384, a + 0.144, 0.076);
        let tip = c(if i % 8 == 0 { 1.083 } else { 0.80 }, a, 0.016);
        let ridge = c(0.59, a, 0.141);
        k.face(&[l, ridge, tip], GOLD);
        k.face(&[r, tip, ridge], BRONZE);
        k.face(&[l, r, ridge], PALE);
        if i % 8 == 0 && !(i == 0 && dial == Dial::Sun) {
            k.face(
                &[
                    c(1.249, a - 0.061, 0.),
                    c(1.488, a, 0.034),
                    c(1.249, a + 0.061, 0.),
                    c(1.311, a, 0.074),
                ],
                GOLD,
            );
        }
    }
    if dial == Dial::Moon {
        // The paired instrument has a crescent in relief, fixed to the
        // same spokes as its twin. No new variant of the capture marker.
        let knot = |i: i32| {
            let t = i as f32 / 32.;
            let angle = 0.23 + 3.81 * t;
            let full = (t * std::f32::consts::PI).sin().max(0.) * 0.269 + 0.009;
            [
                celestial(0.855, angle, 0.149),
                celestial(0.855 - full * 0.28, angle, 0.195),
                celestial(0.855 - full, angle, 0.146),
                celestial(0.855 - full * 0.56, angle, 0.027),
            ]
        };
        for i in 0..32 {
            let (a, b) = (knot(i), knot(i + 1));
            for j in 0..4 {
                let n = (j + 1) % 4;
                k.face(
                    &[a[j], a[n], b[n], b[j]].map(|p| p.to_array()),
                    [GOLD, [0.934, 0.812, 0.612], BRONZE, PALE][j],
                );
            }
        }
    }
}

pub(super) fn gems() -> Mesh {
    let mut k = Kit::default();
    // A hot pupil behind a faceted carnelian, not a flat luminous disc.
    for i in 0..32 {
        let a = TAU * i as f32 / 32.;
        let b = TAU * (i + 1) as f32 / 32.;
        k.face(
            &[
                celestial(0., 0., 0.265),
                celestial(0.066, b, 0.257),
                celestial(0.066, a, 0.257),
            ]
            .map(|v| v.to_array()),
            [1., 0.76, 0.24],
        );
    }
    for i in 0..8 {
        let a = TAU * i as f32 / 8.;
        k.dome(celestial(1.17, a, 0.086).to_array(), 0.049, 0.067, 7, PALE);
    }
    k.finish()
}

fn chased(k: &mut Kit) {
    band(k, 0.252, 0.025, 0.114, BRONZE);
    band(k, 0.234, 0.012, 0.133, PALE);
    band(k, 0.371, 0.011, 0.088, GOLD);
    band(k, 0.50, 0.009, 0.040, DEEP);
    k.inlay(Stock::Brass, chase);
}

fn chase(k: &mut Kit) {
    for i in 0..32 {
        let a = TAU * i as f32 / 32.;
        let b = TAU * (i + 1) as f32 / 32.;
        let glint = (a - 2.31).cos().max(0.).powi(6);
        for (r, z, s, w, colour) in [
            (0.066, 0.257, 0.115, 0.246, [0.98, 0.376, 0.035]),
            (0.115, 0.246, 0.19, 0.211, [0.77, 0.173, 0.009]),
            (0.19, 0.211, 0.231, 0.14, [0.28, 0.041, 0.009]),
        ] {
            k.face(
                &[
                    celestial(r, a, z),
                    celestial(r, b, z),
                    celestial(s, b, w),
                    celestial(s, a, w),
                ]
                .map(|p| p.to_array()),
                mix(colour, 0.72 + glint * 1.8 + (i % 3) as f32 * 0.077),
            );
        }
        let at = |r, t, z| celestial(r, t, z).to_array();
        // Alternating engraved studs along the inner bezel and two
        // stepped gilt rims; separate the bright lip from its undercut.
        k.beam(
            at(0.285, a, 0.091),
            at(0.347, a + 0.087, 0.124),
            0.021,
            0.039,
            if i % 2 == 0 { PALE } else { GOLD },
        );
        k.beam(
            at(0.347, a + 0.087, 0.124),
            at(0.285, b, 0.091),
            0.021,
            0.039,
            BRONZE,
        );
        let r = if i % 2 == 0 { 1.203 } else { 1.151 };
        k.face(
            &[
                at(r, a - 0.026, 0.055),
                at(r + 0.036, a, 0.075),
                at(r, a + 0.026, 0.055),
                at(r - 0.036, a, 0.058),
            ],
            if i % 2 == 0 { BRONZE } else { PALE },
        );
    }
    // The inner zodiac is pierced. Hammered half-moons sit in the spaces
    // between rays instead of filling the silhouette with another disk.
    for i in 0..8 {
        let a = TAU * (i as f32 + 0.5) / 8.;
        for s in [-1., 1.] {
            // One bent, burnished wire. Match the radius of the old
            // rectangular stroke without the caps poking through a bend.
            let at = |t: f32| {
                celestial(
                    0.825 + 0.159 * t,
                    a + s * (0.136 * t).sin(),
                    0.021 + 0.054 * (t * std::f32::consts::PI).sin(),
                )
            };
            let mut prev = None;
            for j in 0..=10 {
                let t = j as f32 / 10.;
                let axis = (at(t + 0.01) - at(t - 0.01)).normalize();
                let side = Vec3::Z.cross(axis).normalize();
                let up = side.cross(axis);
                let rim = std::array::from_fn(|i| {
                    let (z, x) = (TAU * i as f32 / 5.).sin_cos();
                    at(t) + (side * x + up * z) * (0.021 - 0.019 * t)
                });
                let dye = Vec3::from(if s < 0. { GOLD } else { PALE });
                prev = Some(k.cambium(
                    rim,
                    axis,
                    0.086,
                    [dye; 5],
                    |v| [0.33 + 0.23 * t, 0.18 + 0.09 * v],
                    prev,
                ));
            }
        }
    }
}
