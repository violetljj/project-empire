//! Abandoned headframe. A ratchet still holds the suspended ore tub;
//! the other cable hangs slack and the upper landing has lost two boards.
use super::*;
use crate::architecture::Stock;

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
    spindle(
        k,
        p + Vec3::Z * 0.161,
        p + Vec3::Z * 0.205,
        0.057,
        0.057,
        BRASS,
    );
}

pub(super) fn scaffold() -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    let foot = |x: f32, z: f32, t: f32| p(x * (0.88 - 0.095 * t), t, z * (0.68 - 0.057 * t) - 0.12);
    for s in [-1., 1.] {
        for z in [-1., 1.] {
            // Battered sandstone courses centre on the raked post at
            // the bearing, not on its buried end. A short iron shoe
            // bridges the collar and holds the timber clear of the bed.
            let footing = foot(s, z, 1.17);
            let quarry = p(0.19, 0.102, 0.056) * (0.98 + 0.079 * s - 0.07 * z);
            for (y, h, w, tone) in [
                (0.12, 1.13, 0.56, 0.63),
                (0.826, 0.305, 0.478, 0.85),
                (1.096, 0.252, 0.441, 0.93),
                (1.286, 0.145, 0.488, 1.14),
            ] {
                ashlar(&mut k, footing.with_y(y), p(w, h, w * 0.94), quarry * tone);
            }
            bar(&mut k, foot(s, z, 1.32), foot(s, z, 4.03), 0.163, OAK);
            k.inlay(Stock::Steel, |k| {
                let heel = foot(s, z, 1.371);
                #[expect(clippy::approx_constant, reason = "Keep the fitted width of the steel plate")]
                k.boxed(
                    heel.to_array(),
                    [0.318, 0.048, 0.308],
                    (INK * 1.26).to_array(),
                );
                for (y, h) in [(1.383, 0.159), (2.46, 0.093), (3.8, 0.093)] {
                    bar(k, foot(s, z, y), foot(s, z, y + h), 0.198, INK * 1.32);
                }
                let pin = foot(s, z, 1.46) + Vec3::Z * (z * 0.092);
                spindle(
                    k,
                    pin,
                    pin + Vec3::Z * (z * 0.026),
                    0.029,
                    0.022,
                    CUT * 0.68,
                );
            });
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
    // Both ends of every surviving board bear on a joist. The outboard
    // wedges pass into the posts, clear of the slot for the slack cable.
    for s in [-1., 1.] {
        let z = s * 0.528 - 0.075;
        bar(&mut k, p(-1.006, 2.726, z), p(1.016, 2.726, z), 0.117, OAK);
        for h in [-1., 1.] {
            bar(
                &mut k,
                foot(h, s, 2.352),
                p(h * 0.932, 2.708, z),
                0.083,
                OAK,
            );
        }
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
    // Put the foot of the ladder past the cut, not through the vein.
    // The upper rail hangs on the intact end of the gangway.
    let rung = |x: f32, y: f32| p(-1.386 + x + 0.161 * y, y, 0.851 - y * 0.063);
    for x in [-0.178, 0.178] {
        bar(&mut k, rung(x, -0.16), rung(x, 3.147), 0.048, CUT);
    }
    bar(
        &mut k,
        p(-1.191, 2.758, 0.676),
        p(-0.58, 2.758, 0.676),
        0.078,
        OAK,
    );
    for i in 0..13 {
        let y = 0.18 + i as f32 * 0.22;
        bar(&mut k, rung(-0.212, y), rung(0.212, y), 0.043, CUT * 1.17);
    }
    let crown = p(1.22, 4.61, 0.43);
    // A through shaft, two notched bearing blocks and a pawl actually
    // support the lower wheel. The cross brace carries the outboard strut.
    bar(
        &mut k,
        p(-0.61, 3.57, 0.301),
        p(0.62, 3.57, 0.301),
        0.139,
        OAK,
    );
    for x in [0., 0.404] {
        let y = if x == 0. { 3.934 } else { 3.021 };
        bar(&mut k, p(x, y, 0.109), p(x, y, 0.654), 0.162, OAK);
        bar(
            &mut k,
            p(x, y, 0.291),
            p(x + 0.159, y - 0.263, 0.312),
            0.141,
            CUT,
        );
    }
    for x in [-0.473, 0.29] {
        bar(&mut k, p(x, 3.626, 0.34), p(x, 3.996, 0.34), 0.138, OAK);
        bar(&mut k, p(x, 3.723, 0.33), p(x, 3.8, 0.518), 0.077, INK);
    }
    bar(
        &mut k,
        p(-0.56, 3.551, 0.633),
        p(-0.19, 3.2, 0.633),
        0.071,
        INK,
    );
    spindle(
        &mut k,
        p(-0.56, 3.551, 0.237),
        p(-0.56, 3.551, 0.709),
        0.046,
        0.048,
        BRASS,
    );
    let drum = p(-0.13, 3.58, 0.494);
    pulley(&mut k, crown, 0.297);
    pulley(&mut k, drum, 0.47);
    // A common tangent between the two unequal sheaves. Follow the top
    // groove down to the bucket; don't stop the cable above the spokes.
    let delta = crown.xy() - drum.xy();
    let out = (0.47 - 0.292) / delta.length();
    let n = delta.normalize();
    let radial = n.perp() * (1. - out * out).sqrt() + n * out;
    let angle = radial.y.atan2(radial.x);
    let turn = |centre: Vec3, r: f32, a: f32| centre + r * p(a.cos(), a.sin(), 0.);
    let cable = |t: f32| {
        let i = t * 32.;
        if i < 8. {
            let d = 1. - i / 8.;
            drum + p(
                -0.47 + d * 0.117 - d * (1. - d) * 0.057,
                -1.347 * d,
                d * 0.167,
            )
        } else if i < 15. {
            turn(drum, 0.47, (TAU * 0.5).lerp(angle, (i - 8.) / 7.))
        } else if i < 18. {
            turn(drum, 0.47, angle).lerp(turn(crown, 0.292, angle), (i - 15.) / 3.)
        } else if i < 29. {
            turn(crown, 0.292, angle * (29. - i) / 11.)
        } else {
            p(1.512, 4.61 - (i - 29.) * 0.61, 0.43)
        }
    };
    cord(&mut k, 32, Vec3::Z, 0.021, FLAX * 0.713, cable);
    ring(&mut k, cable(0.) - Vec3::Y * 0.112, 0.112, 0.032, INK);
    twist(
        &mut k,
        p(1.512, 3.03, 0.43),
        p(1.512, 2.79, 0.43),
        0.031,
        OAK,
    );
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
    bucket(&mut k, tub);
    working_face(&mut k);
    k
}

// Iron hoops seat in a recess; the load is broken rock, not a flat cap
// with six identical building bricks laid on its rim.
fn bucket(k: &mut Kit, tub: Vec3) {
    let band = INK.to_array();
    let timber = (OAK * 0.88).to_array();
    let cut = (CUT * 0.86).to_array();
    k.banded(
        tub,
        18,
        &[
            (0., 0.178, band),
            (0.016, 0.201, timber),
            (0.058, 0.207, band),
            (0.062, 0.218, band),
            (0.104, 0.222, cut),
            (0.109, 0.213, timber),
            (0.359, 0.252, band),
            (0.362, 0.266, band),
            (0.395, 0.272, cut),
            (0.401, 0.259, timber),
            (0.434, 0.265, cut),
            (0.441, 0.248, cut),
            (0.434, 0.224, timber),
            (0.342, 0.211, band),
        ],
        |dye| (dye == band).then_some(Stock::Steel),
    );
    for j in 0..13 {
        let a = TAU * j as f32 / 13.;
        let d = Vec3::new(a.cos(), 0., a.sin());
        let foot = tub + d * 0.206 + Vec3::Y * 0.095;
        let top = tub + d * 0.254 + Vec3::Y * 0.375;
        bar(k, foot, top, 0.009, INK * 0.62);
        if j % 2 == 0 {
            let end = tub + d * 0.265 + Vec3::Y * 0.381;
            spindle(k, end, end + d * 0.016, 0.014, 0.009, OXIDE);
        }
        let r = if j < 8 { 0.161 } else { 0.066 };
        let p = tub + d * r + Vec3::Y * (0.388 + 0.051 * (j as f32 * 1.725).sin().abs());
        let colour = if j % 3 == 0 {
            BRASS * 0.57
        } else {
            SLATE * 0.62
        };
        spall(k, p, Vec3::new(0.081, 0.074, 0.079), a * 1.9, colour);
    }
}

// An excavated vein follows the dip of the strata. Recess the dark
// joint behind broken quartz lips, expose brass in pockets rather than
// laying a row of straight rails over the face.
fn working_face(k: &mut Kit) {
    let stroke = |t: f32| {
        let x = -1.043 + 2.117 * t;
        let y = 0.837 + 0.501 * x + 0.112 * (10.7 * t).cos() + 0.054 * (24.2 * t).sin();
        let z = 0.884 + 0.092 * (9.5 * t).sin() - 0.024 * (31.7 * t).sin();
        let pocket = 0.5 + 0.5 * (17.37 * t - 1.13).cos();
        let aperture = 0.009 + 0.072 * pocket;
        let lode = aperture * (0.43 + 0.37 * (43.7 * t).sin());
        let rim = 0.073 + 0.052 * (21.4 * t + 0.92).cos();
        let crest = 0.292 + 0.084 * (15.41 * t + 0.61).sin();
        let p = |h, d| Vec3::new(x - 0.072 * h, y + h, z + d);
        [
            p(-y - 0.437, -0.324),
            p(-0.136 - rim, 0.087),
            p(-aperture - 0.042, 0.098),
            p(-aperture, 0.042),
            p(-lode, 0.003),
            p(lode, 0.011),
            p(aperture, 0.022),
            p(aperture + 0.04, 0.096),
            p(crest, 0.014),
            p(crest + 0.039, -0.139),
            p(crest - 0.046, -0.447),
            p(-y - 0.437, -0.455),
        ]
    };
    // Iron-stained country rock, with grey spar only in the fresh cut.
    let matrix = Vec3::new(0.169, 0.084, 0.051);
    let quartz = Vec3::new(0.319, 0.205, 0.119);
    let mut previous = stroke(0.);
    for i in 1..=15 {
        let phase = i as f32 * 4.127;
        let t = i as f32 / 15.;
        let next = stroke(t);
        let grain = 1. + 0.22 * phase.cos();
        let exposed = if matches!(i, 3 | 7 | 8 | 14) {
            matrix * 0.53
        } else {
            BRASS * (0.59 + 0.21 * phase.sin())
        };
        let stratum = [
            matrix * 0.71,
            matrix * 0.97,
            quartz * 0.67,
            INK,
            exposed,
            OXIDE * 0.49,
            quartz * 0.82,
            matrix,
            matrix * 1.19,
            matrix * 1.12,
            matrix * 0.81,
        ];
        for (j, c) in stratum.into_iter().enumerate() {
            let band = [previous[j], next[j], next[j + 1], previous[j + 1]];
            let face = |k: &mut Kit| k.hewn(&band.map(|p| p.to_array()), (c * grain).to_array());
            if j == 4 && !matches!(i, 3 | 7 | 8 | 14) {
                k.inlay(Stock::Brass, face);
            } else {
                face(k);
            }
        }
        if i == 1 || i == 15 {
            let side = if i == 1 { previous } else { next };
            for j in 0..10 {
                k.hewn(
                    &[side[11], side[j], side[j + 1]].map(|p| p.to_array()),
                    (matrix * 0.82).to_array(),
                );
            }
        }
        if matches!(i, 1 | 4 | 5 | 9 | 11 | 12) {
            // A small spur of the lode crosses its country rock.
            let seam = next[5].lerp(previous[4], 0.37);
            let upper = seam + Vec3::new(-0.061, 0.082 + 0.055 * phase.sin(), 0.072);
            let lower = seam + Vec3::new(0.048, -0.063, 0.101);
            let lip = seam + Vec3::new(-0.05, -0.007, 0.091);
            let ridge = seam + Vec3::new(0.017, 0.011, 0.108);
            k.inlay(Stock::Brass, |k| {
                k.hewn(
                    &[lip, lower, ridge, upper].map(|p| p.to_array()),
                    (BRASS * 0.87).to_array(),
                );
                spall(
                    k,
                    ridge,
                    Vec3::new(0.047, 0.029, 0.024),
                    phase,
                    BRASS * 1.12,
                );
            });
        }
        if i % 3 != 0 {
            let height = 0.214 + 0.126 * (phase * 0.36).cos();
            spall(
                k,
                next[1] - Vec3::Y * (height * 0.81 + 0.035) - Vec3::Z * 0.057,
                Vec3::new(0.21 + 0.05 * phase.sin(), height, 0.179),
                phase,
                matrix * grain,
            );
        }
        // A few fallen flakes run down the slope. Vary the toe and
        // depth of burial rather than stringing chips along the seam.
        if !matches!(i, 2 | 5 | 10 | 11 | 15) {
            let size = 0.094 + 0.068 * (phase * 0.49).sin();
            spall(
                k,
                Vec3::new(
                    next[0].x + 0.071 * phase.cos(),
                    0.129 + phase.cos() * 0.044,
                    1.031 + 0.21 * phase.sin(),
                ),
                Vec3::new(1.22, 0.67, 0.94) * size,
                phase,
                matrix * (0.89 + 0.23 * phase.cos()),
            );
        }
        previous = next;
    }
}
