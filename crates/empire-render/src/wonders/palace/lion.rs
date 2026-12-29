//! A pair of limestone sentinels. Cut the chest, toes and face from
//! measured sections. A continuous fluted mane catches a sweep of light
//! around the cheek instead of reading as a necklace of little spheres.
use super::*;
use crate::architecture::Stock;

const WARM: Vec3 = Vec3::new(0.62, 0.505, 0.344);
const BED: Vec3 = Vec3::new(0.255, 0.185, 0.12);
const SHADE: Vec3 = Vec3::new(0.086, 0.051, 0.031);

pub(super) fn guardian(side: f32) -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    // A long haunch, arch of the spine and narrow tuck between the
    // forelegs. The nape disappears under the carved ruff.
    seated(
        &mut k,
        18,
        0.,
        LIMESTONE,
        &[
            (-0.026, -0.116, 0.231, 0.269),
            (0.074, -0.114, 0.276, 0.326),
            (0.199, -0.138, 0.279, 0.338),
            (0.338, -0.127, 0.242, 0.306),
            (0.453, -0.092, 0.206, 0.319),
            (0.542, -0.024, 0.242, 0.355),
            (0.641, 0.025, 0.254, 0.312),
            (0.739, 0.051, 0.227, 0.277),
            (0.86, 0.115, 0.172, 0.176),
        ],
    );
    for hand in [-1., 1.] {
        seated(
            &mut k,
            12,
            hand * 0.219,
            LIMESTONE * 0.89,
            &[
                (-0.019, -0.115, 0.105, 0.266),
                (0.092, -0.123, 0.127, 0.264),
                (0.16, -0.221, 0.137, 0.194),
                (0.281, -0.177, 0.153, 0.21),
                (0.371, -0.127, 0.145, 0.198),
                (0.47, -0.108, 0.105, 0.127),
                (0.524, -0.099, 0.046, 0.044),
                (0.529, -0.099, 0.003, 0.003),
            ],
        );
        leg(&mut k, hand);
    }
    // The carver has left a bridge of stone under the hook of the tail.
    let tail = |t: f32| {
        let a = -1.47 + 4.38 * t;
        let curl = 0.248 - 0.174 * t;
        p(
            side * (0.073 + curl * a.cos()),
            0.373 + curl * 1.13 * a.sin(),
            -0.374 - 0.083 * (t * 3.1).sin(),
        )
    };
    cord(&mut k, 18, Vec3::Z, 0.053, LIMESTONE * 0.84, tail);
    oval(&mut k, tail(1.), p(0.055, 0.096, 0.068), WARM * 0.87);
    // The inlaid bib is narrow; leave daylight between the two wrists.
    k.banded(
        p(0., 0.522, 0.039),
        20,
        &[
            (-0.022, 0.293, BED.to_array()),
            (0., 0.302, BRASS.to_array()),
            (0.013, 0.307, JADE.to_array()),
            (0.052, 0.307, BRASS.to_array()),
            (0.067, 0.304, LIMESTONE.to_array()),
        ],
        |dye| {
            Some(if dye == BRASS.to_array() {
                Stock::Brass
            } else if dye == JADE.to_array() {
                Stock::Glaze
            } else {
                Stock::Limestone
            })
        },
    );
    k.inlay(Stock::Brass, |k| {
        ring(k, p(0., 0.523, 0.351), 0.072, 0.019, BRASS)
    });
    oval(
        &mut k,
        p(0., 0.52, 0.357),
        p(0.046, 0.058, 0.031),
        JADE * 0.68,
    );

    let bend = Quat::from_rotation_y(-0.38 * side) * Quat::from_rotation_x(-0.046);
    let head = |v: Vec3| p(-0.042 * side, 0.869, 0.191) + bend * v;
    mane(&mut k, head);
    face(&mut k, head);
    k
}

type Section = (f32, f32, f32, f32); // elevation, depth, half width, half length

fn seated(k: &mut Kit, steps: usize, x: f32, stone: Vec3, rows: &[Section]) {
    k.relief(steps, rows.len() - 1, |i, j| {
        let (y, z, w, d) = rows[j];
        let (s, c) = (TAU * (i % steps) as f32 / steps as f32).sin_cos();
        (
            Vec3::new(x + w * s, y, z - d * c),
            stone * (0.66 + 0.43 * y.min(0.8) - 0.116 * c),
        )
    });
}

fn leg(k: &mut Kit, hand: f32) {
    let sections = [
        (-0.012, 0.354, 0.129, 0.149),
        (0.032, 0.355, 0.139, 0.166),
        (0.083, 0.353, 0.132, 0.154),
        (0.111, 0.332, 0.113, 0.136),
        (0.151, 0.267, 0.079, 0.084),
        (0.201, 0.248, 0.082, 0.078),
        (0.273, 0.236, 0.079, 0.084),
        (0.408, 0.184, 0.099, 0.134),
        (0.524, 0.136, 0.129, 0.152),
        (0.609, 0.103, 0.125, 0.148),
        (0.692, 0.088, 0.085, 0.099),
    ];
    k.relief(20, sections.len() - 1, |i, j| {
        let (y, z, w, d) = sections[j];
        let theta = TAU * ((i % 20) as f32 / 20. - 0.5);
        let (s, c) = theta.sin_cos();
        let cut = if j <= 3 && c > 0.4 {
            (5.0 * theta).cos().abs().powi(6)
        } else {
            0.
        };
        let knuckle = if j == 2 { 0.009 * (1. - cut) } else { 0. };
        let p = Vec3::new(
            hand * (0.164 - 0.036 * y) - s * w,
            y + knuckle,
            z + c * d - 0.027 * cut,
        );
        let light = if j == 0 {
            0.57
        } else {
            0.94 + 0.18 * c - 0.48 * cut
        };
        (p, LIMESTONE * light)
    });
}

fn mane(k: &mut Kit, head: impl Fn(Vec3) -> Vec3) {
    // The spiral ridges tighten as they turn up behind the brow.
    // Side locks are longer than the hair on the crown.
    let courses = [
        (-0.347, 0.025),
        (-0.302, 0.171),
        (-0.236, 0.285),
        (-0.133, 0.341),
        (-0.047, 0.359),
        (0.017, 0.351),
        (0.071, 0.307),
        (0.107, 0.259),
        (0.118, 0.19),
        (0.096, 0.113),
    ];
    k.relief(64, courses.len() - 1, |i, j| {
        let u = TAU * (i % 64) as f32 / 64.;
        let (z, r) = courses[j];
        let (s, c) = u.sin_cos();
        // In the frontal view the brow is framed by a crown of
        // flame-shaped locks. Follow each valley onto the cheek.
        let roll = u + z * 0.79 + 0.064 * (u * 3. - 2.1 * z).sin();
        let fan = (16. * roll).cos();
        let flute = (0.5 + 0.5 * fan).powi(2);
        let ripple = (4. * u + z * 3.5).sin();
        let size = r * (0.912 + 0.119 * flute + 0.041 * ripple);
        let p = head(Vec3::new(
            s * size,
            c * size * (0.974 - 0.066 * c) - s.abs() * 0.02,
            z + flute * 0.034,
        ));
        let shade = if j == 7 { 0.77 } else { 1. };
        let light = (0.502 + 0.385 * flute + 0.108 * c + 0.049 * ripple) * shade;
        (p, LIMESTONE * light)
    });
}

fn face(k: &mut Kit, head: impl Fn(Vec3) -> Vec3) {
    // Eye sockets, cheeks, planes beside the nose, and the swell
    // of the brow are cuts into a single piece of limestone.
    let rows = [
        (-0.215, 0.156, 0.048, 0.049),
        (-0.184, 0.154, 0.117, 0.114),
        (-0.132, 0.142, 0.159, 0.133),
        (-0.087, 0.135, 0.2, 0.129),
        (-0.026, 0.123, 0.215, 0.133),
        (0.033, 0.115, 0.191, 0.13),
        (0.079, 0.108, 0.196, 0.151),
        (0.125, 0.09, 0.208, 0.137),
        (0.181, 0.061, 0.166, 0.098),
        (0.208, 0.044, 0.078, 0.071),
    ];
    let p = Vec3::new;
    k.relief(24, rows.len() - 1, |i, j| {
        let (y, z, w, d) = rows[j];
        let (s, c) = (TAU * (i % 24) as f32 / 24.).sin_cos();
        let socket = if j == 5 && c < -0.4 {
            (1. - (s.abs() - 0.52).abs() * 2.6).max(0.)
        } else {
            0.
        };
        let y = y + if j == 6 { s.abs() * 0.031 } else { 0. };
        let at = head(p(s * w, y, z - d * c - 0.031 * socket));
        (at, WARM * (0.86 + 0.42 * y - 0.071 * c - 0.48 * socket))
    });
    for hand in [-1., 1.] {
        // Keep the folded ear proud of the mane but set its root
        // down inside the temple. A dark triangular hollow under the rim.
        let ear = [
            (-0.051, 0.77, BED),
            (0., 1., LIMESTONE),
            (0.042, 0.9, WARM),
            (0.056, 0.73, WARM),
            (0.046, 0.59, BED),
            (0.014, 0.37, BED * 0.73),
            (0.009, 0.001, SHADE),
        ];
        k.relief(16, ear.len() - 1, |i, j| {
            let (s, c) = (TAU * (i % 16) as f32 / 16.).sin_cos();
            let (z, r, dye) = ear[j];
            let at = head(p(
                hand * (0.211 + c * r * 0.033) + s * 0.075 * (1. - c * 0.22) * r,
                0.162 + c * 0.091 * r,
                0.104 + z - hand * s * 0.019,
            ));
            (at, dye)
        });
        countenance(k, &head, hand);
        locks(k, &head, hand);
    }
    // A broad squared muzzle, cleft below the nose.
    let muzzle = [
        (-0.211, 0.204, 0.059, 0.041, BED),
        (-0.184, 0.231, 0.103, 0.073, LIMESTONE),
        (-0.157, 0.255, 0.113, 0.071, WARM),
        (-0.143, 0.254, 0.127, 0.075, BED),
        (-0.134, 0.25, 0.129, 0.074, SHADE),
        (-0.126, 0.259, 0.137, 0.073, BED),
        (-0.108, 0.261, 0.146, 0.075, WARM),
        (-0.067, 0.252, 0.136, 0.094, WARM),
        (-0.027, 0.249, 0.076, 0.091, LIMESTONE),
        (0.049, 0.217, 0.051, 0.041, WARM),
        (0.078, 0.185, 0.046, 0.019, LIMESTONE),
    ];
    k.relief(20, muzzle.len() - 1, |i, j| {
        let (y, z, w, d, dye) = muzzle[j];
        let (s, c) = (TAU * (i % 20) as f32 / 20.).sin_cos();
        let split = if (5..=7).contains(&j) && i == 10 {
            1.
        } else {
            0.
        };
        let cheek = if (3..=6).contains(&j) {
            -0.016 * (s.abs() * 4.3).sin()
        } else {
            0.
        };
        let at = head(p(
            s * w,
            y + cheek + 0.008 * split,
            z - c * d - 0.026 * split,
        ));
        (at, dye * (0.94 - 0.4 * split))
    });
    k.relief(12, 4, |i, j| {
        let (s, c) = (TAU * (i % 12) as f32 / 12.).sin_cos();
        let (y, w, d) = [
            (-0.083, 0.013, 0.014),
            (-0.06, 0.052, 0.035),
            (-0.031, 0.079, 0.046),
            (-0.012, 0.074, 0.034),
            (-0.006, 0.008, 0.002),
        ][j];
        (
            head(p(s * w, y, 0.326 - c * d)),
            if j == 3 { BED * 1.27 } else { BED * 0.635 },
        )
    });
}

// A bevel cut from the bridge of the nose, over the lid and back
// into the temple. Both eyes have the same winding in head space.
// Keep the iris a recessed cut in stone, not a separate gem or ball.
fn countenance(k: &mut Kit, head: &impl Fn(Vec3) -> Vec3, hand: f32) {
    k.relief(16, 11, |i, j| {
        let t = if hand < 0. { i } else { 16 - i } as f32 / 16.;
        let x = 0.018 + t * 0.178;
        let y = 0.021 + t * 0.035;
        let z = 0.249 - 0.11 * t * t - t * 0.023;
        let falloff = (t * std::f32::consts::PI).sin().max(0.);
        // Bury the corners in the cheek instead of collapsing several
        // courses onto a single vertex at the corner of an eye.
        let lid = ((t - 0.455) * 4.61).cos().max(0.087);
        let core = 1. - ((t - 0.4375).abs() * 7.1).min(1.);
        let hollow = SHADE.lerp(BED, 0.54);
        let (rise, lift, dye) = [
            (-0.067, -0.021, LIMESTONE),
            (-0.031, 0.019, WARM),
            (-0.025 * lid, 0.018, BED),
            (-0.021 * lid, 0.015, hollow),
            (
                -0.016 * lid,
                0.025,
                BED.lerp(WARM, lid * 0.68).lerp(SHADE, core * 0.7),
            ),
            (
                0.002 * lid,
                0.033 - core * 0.004,
                BED.lerp(WARM, lid * 0.81)
                    .lerp(SHADE * 0.48, (core * 1.63).min(1.)),
            ),
            (0.016 * lid, 0.026, BED.lerp(SHADE, core)),
            (0.021 * lid + 0.002, 0.026, SHADE),
            (0.026 * lid + 0.004, 0.047, WARM),
            (0.048 * lid + 0.017, 0.042, LIMESTONE),
            (0.071 * lid + 0.019, 0.012, WARM),
            (0.118, -0.057, LIMESTONE),
        ][j];
        let shade = WARM.lerp(dye, (0.25 + 1.27 * falloff).min(1.));
        // Behind the brow the forehead sweeps back quite sharply.
        // Recess the entire return, including the two ends near the nose.
        let tuck = if j == 11 { 0.051 } else { 0. };
        let depth = z + lift * falloff - 0.026 * (1. - falloff) - tuck;
        (head(Vec3::new(x * hand, y + rise, depth)), shade)
    });
}

// Long, overlapping cuts swept from each cheek towards the neck.
// Ends tuck back into the hood. A ridge, groove and a narrow secondary
// ridge carry the light around each bend, even on the shadow side.
fn locks(k: &mut Kit, head: &impl Fn(Vec3) -> Vec3, hand: f32) {
    // Leave a break at the ear. The first lock rolls over the crown;
    // the rest fan down the jaw without growing through the ear cup.
    for j in [0, 2, 3, 4, 5] {
        let u = j as f32;
        let tilt = if j == 0 { 0.228 } else { 0.34 + u * 0.433 };
        let reach = 0.072 + (tilt * 1.1).sin() * 0.048;
        k.relief(6, 7, |i, row| {
            let t = row as f32 / 7.;
            let phase = (t * std::f32::consts::PI).sin().max(0.);
            let edge = if hand > 0. { 6 - i } else { i };
            let v = edge as f32 / 3. - 1.;
            let width = (0.139 + 0.122 * phase) * (1. - 0.86 * t.powi(3));
            let curl = if j == 0 { 0.502 } else { 0.527 * tilt.sin() };
            let angle = tilt + curl * t + v * width;
            let r = 0.174 + reach * (t * 2.147).sin() + t * 0.041 - 0.04 * t.powi(5);
            let ridge = [0., 0.51, 0.47, 1., 0.73, 0.51, 0.][edge];
            let relief = ridge * (0.046 + 0.014 * u.cos()) * phase;
            let z = 0.11 + 0.061 * phase - t * t * 0.105 + relief - 0.036 * v * v;
            let p = head(Vec3::new(
                hand * r * angle.sin(),
                r * angle.cos() - 0.026 * t,
                z,
            ));
            (p, LIMESTONE * (0.34 + ridge * 0.48 + 0.11 * angle.cos()))
        });
    }
}
