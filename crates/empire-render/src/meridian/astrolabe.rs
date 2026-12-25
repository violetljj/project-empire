use super::*;
fn celestial(r: f32, a: f32, depth: f32) -> Vec3 {
    Vec3::new(0., 2.16, -0.58)
        + Quat::from_rotation_x(-0.365) * Vec3::new(r * a.sin(), r * a.cos(), depth)
}

fn band(k: &mut Kit, r: f32, w: f32, depth: f32, c: Dye) {
    for i in 0..64 {
        let a = TAU * i as f32 / 64.;
        let b = TAU * (i + 1) as f32 / 64.;
        let row = |t| {
            [
                celestial(r - w, t, depth - 0.041),
                celestial(r + w, t, depth - 0.041),
                celestial(r + w, t, depth + 0.041),
                celestial(r - w, t, depth + 0.041),
            ]
        };
        let (u, v) = (row(a), row(b));
        for j in 0..4 {
            let t = (j + 1) % 4;
            k.face(
                &[u[j], u[t], v[t], v[j]].map(|p| p.to_array()),
                if j == 2 { c } else { mix(c, 0.63) },
            );
        }
    }
}

pub(super) fn sun() -> Mesh {
    let mut k = Kit::default();
    for s in [-1., 1.] {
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
        k.beam(
            [1.68 * s, 2.16, -0.62],
            [1.08 * s, 2.16, -0.58],
            0.117,
            0.119,
            JADE,
        );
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
        if i % 4 != 0 {
            continue;
        }
        let l = c(0.384, a - 0.144, 0.076);
        let r = c(0.384, a + 0.144, 0.076);
        let tip = c(if i % 8 == 0 { 1.083 } else { 0.80 }, a, 0.016);
        let ridge = c(0.59, a, 0.141);
        k.face(&[l, ridge, tip], GOLD);
        k.face(&[r, tip, ridge], BRONZE);
        k.face(&[l, r, ridge], PALE);
        if i % 8 == 0 {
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
    chased(&mut k);
    let mut wheel = k.finish();
    crate::architecture::patina::bake(&mut wheel);
    wheel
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
            let mut p = celestial(0.825, a, 0.01);
            for j in 1..=9 {
                let t = j as f32 / 9.;
                let q = celestial(
                    0.825 + 0.159 * t,
                    a + s * (0.136 * t).sin(),
                    0.021 + 0.054 * (t * std::f32::consts::PI).sin(),
                );
                k.beam(
                    p.to_array(),
                    q.to_array(),
                    0.032 - 0.021 * t,
                    0.041 - 0.02 * t,
                    if s < 0. { GOLD } else { PALE },
                );
                p = q;
            }
        }
    }
}
