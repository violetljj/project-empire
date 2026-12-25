//! Abandoned headframe. A ratchet still holds the suspended ore tub;
//! the other cable hangs slack and the upper landing has lost two boards.
use super::*;

fn pulley(k: &mut Kit, p: Vec3, r: f32) {
    for z in [-0.048, 0.048] {
        let c = p + Vec3::Z * z;
        ring(k, c, r, 0.057, INK);
        for i in 0..8 {
            let a = TAU * i as f32 / 8.;
            bar(k, c, c + Vec3::new(a.cos(), a.sin(), 0.) * r, 0.044, CUT);
        }
    }
    spindle(k, p - Vec3::Z * 0.18, p + Vec3::Z * 0.18, 0.097, 0.097, INK);
    spindle(k, p + Vec3::Z * 0.161, p + Vec3::Z * 0.205, 0.057, 0.057, BRASS);
}

pub(super) fn scaffold() -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    let foot = |x: f32, z: f32, t: f32| p(x * (0.88 - 0.095 * t), t, z * (0.68 - 0.057 * t) - 0.12);
    for s in [-1., 1.] {
        for z in [-1., 1.] {
            let base = foot(s, z, 0.);
            ashlar(&mut k, base + Vec3::Y * 0.49, p(0.43, 1.86, 0.41), SLATE * 0.82);
            bar(&mut k, base, foot(s, z, 4.03), 0.163, OAK);
            for y in [1.38, 2.46, 3.8] {
                bar(&mut k, foot(s, z, y), foot(s, z, y + 0.093), 0.19, INK);
            }
        }
        for (a, b) in [(0.65, 1.72), (1.72, 2.78), (2.78, 3.82)] {
            bar(&mut k, foot(s, -1., a), foot(s, 1., b), 0.091, CUT * 0.8);
            bar(&mut k, foot(s, 1., a), foot(s, -1., b), 0.083, OAK);
            bar(&mut k, foot(-1., s, b), foot(1., s, b), 0.125, OAK);
            if s < 0. {
                bar(&mut k, foot(-1., s, a), foot(1., s, b), 0.095, CUT);
                bar(&mut k, foot(1., s, a), foot(-1., s, b), 0.095, CUT);
            }
        }
        // Cantilever casting a triangular shadow over the face.
        bar(
            &mut k,
            p(0., 3.94, 0.17 * s + 0.43),
            p(1.41, 4.68, 0.17 * s + 0.43),
            0.129,
            CUT * 0.78,
        );
        bar(
            &mut k,
            p(0.4, 3.03, 0.17 * s + 0.37),
            p(1.24, 4.57, 0.17 * s + 0.43),
            0.092,
            OAK,
        );
    }
    for i in 0..11 {
        if matches!(i, 2 | 7) {
            continue;
        }
        k.boxed(
            [-0.9 + i as f32 * 0.18, 2.81, -0.052],
            [0.166, 0.068, 1.66 - 0.065 * (i % 3) as f32],
            (CUT * (0.8 + 0.10 * (i % 3) as f32)).to_array(),
        );
    }
    // Ladder deliberately stops short of the broken gangway.
    for x in [-0.96, -0.60] {
        bar(&mut k, p(x, -0.1, 0.81), p(x, 3.16, 0.63), 0.045, CUT);
    }
    for i in 0..13 {
        let y = 0.18 + i as f32 * 0.22;
        let z = 0.804 - y * 0.056;
        bar(&mut k, p(-1., y, z), p(-0.56, y, z), 0.043, CUT * 1.17);
    }
    let crown = p(1.22, 4.61, 0.43);
    // A through shaft, two notched bearing blocks and a pawl actually
    // support the lower wheel. The cross brace carries the outboard strut.
    bar(&mut k, p(-0.61, 3.57, 0.301), p(0.62, 3.57, 0.301), 0.139, OAK);
    for x in [0., 0.404] {
        let y = if x == 0. { 3.934 } else { 3.021 };
        bar(&mut k, p(x, y, 0.109), p(x, y, 0.654), 0.162, OAK);
        bar(&mut k, p(x, y, 0.291), p(x + 0.159, y - 0.263, 0.312), 0.141, CUT);
    }
    for x in [-0.473, 0.29] {
        bar(&mut k, p(x, 3.626, 0.34), p(x, 3.996, 0.34), 0.138, OAK);
        bar(&mut k, p(x, 3.723, 0.33), p(x, 3.8, 0.518), 0.077, INK);
    }
    bar(&mut k, p(-0.56, 3.551, 0.633), p(-0.19, 3.2, 0.633), 0.071, INK);
    spindle(
        &mut k,
        p(-0.56, 3.551, 0.237),
        p(-0.56, 3.551, 0.709),
        0.046,
        0.048,
        BRASS,
    );
    let cable = |i: f32| {
        let t = i / 13.;
        p(
            -0.6 + 0.191 * t + 0.11 * (4.7 * t).sin(),
            3.59 - 1.357 * t,
            0.532 + t * 0.176,
        )
    };
    for i in 0..13 {
        bar(&mut k, cable(i as f32), cable(i as f32 + 1.), 0.026, FLAX * 0.5);
    }
    ring(&mut k, cable(13.) - Vec3::Y * 0.112, 0.112, 0.032, INK);
    pulley(&mut k, crown, 0.297);
    pulley(&mut k, p(-0.13, 3.58, 0.494), 0.47);
    bar(
        &mut k,
        p(-0.49, 3.88, 0.48),
        p(1.08, 4.89, 0.43),
        0.042,
        FLAX * 0.57,
    );
    bar(
        &mut k,
        p(1.512, 4.614, 0.43),
        p(1.512, 2.83, 0.43),
        0.034,
        FLAX * 0.66,
    );
    twist(&mut k, p(1.512, 3.03, 0.43), p(1.512, 2.79, 0.43), 0.031, OAK);
    let tub = p(1.512, 2.14, 0.43);
    for s in [-1., 1.] {
        bar(
            &mut k,
            tub + p(s * 0.244, 0.436, 0.),
            tub + p(0., 0.73, 0.),
            0.029,
            INK,
        );
    }
    k.drum(tub.to_array(), 0.197, 0.269, 0.435, 11, CUT.to_array());
    for y in [0.059, 0.37] {
        let r = 0.221 + y * 0.15;
        k.drum((tub + Vec3::Y * y).to_array(), r, r, 0.046, 11, INK.to_array());
    }
    for i in 0..6 {
        let a = TAU * i as f32 / 6.;
        ashlar(
            &mut k,
            tub + p(0.139 * a.cos(), 0.435, 0.139 * a.sin()),
            p(0.12, 0.095 + a.sin() * 0.035, 0.101),
            BRASS * (0.49 + 0.18 * a.cos()),
        );
    }
    // Slate and lacings break the bright mineral into a ragged seam.
    for i in 0..11 {
        let x = i as f32 * 0.19 - 0.95;
        let y = 1.02 + 0.48 * x + (x * 10.).cos() * 0.099;
        let centre = p(x, y, 0.82);
        let backfill = p(x, 0.5 * y - 0.228, 0.756);
        k.taper(
            (backfill - Vec3::Y * (0.5 * y + 0.24)).to_array(),
            [0.301, 0.619],
            [0.223, 0.317],
            y + 0.471,
            (SLATE * 0.64 + OAK * 0.411).to_array(),
        );
        ashlar(&mut k, centre, p(0.29, 0.32, 0.34), SLATE * (0.60 + x * 0.16));
        bar(
            &mut k,
            centre + p(-0.16, -0.06, 0.181),
            centre + p(0.13, 0.067, 0.168),
            0.074,
            BRASS * (0.91 + 0.2 * x),
        );
    }
    k
}
