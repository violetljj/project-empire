use super::{CREAM, DARK, Rig, Species};
use bevy::prelude::*;

const INK: [f32; 3] = [0.009, 0.012, 0.023];
const STEEL: [f32; 3] = [0.024, 0.042, 0.069];
const CLAW: [f32; 3] = [0.053, 0.043, 0.054];

pub(super) fn rook(k: &mut Rig, phase: f32) {
    let peck = (phase.cos() * 2. - 1.).max(0.);
    let crown = Vec3::new(0., 0.205 - 0.116 * peck, 0.104 + 0.061 * peck);
    let axis = Quat::from_rotation_x(peck * 0.5);
    let bill = |y, z| crown + axis * Vec3::new(0., y, z);
    k.spindle(
        Vec3::new(0., 0.115, 0.11),
        Vec3::new(0., 0.116, -0.173),
        0.078,
        0.072,
        INK,
    );
    k.spindle(
        Vec3::new(0., 0.11, 0.036),
        bill(0.034, 0.),
        0.054,
        0.058,
        INK,
    );
    k.spindle(bill(0., -0.064), bill(0., 0.066), 0.053, 0.058, INK);
    // Bare grey face around the nostrils, dark culmen curving over the mandible.
    k.spindle(
        bill(-0.006, 0.043),
        bill(-0.008, 0.093),
        0.027,
        0.024,
        [0.19, 0.155, 0.122],
    );
    k.spindle(bill(0., 0.063), bill(-0.022, 0.154), 0.017, 0.012, CLAW);
    k.spindle(bill(-0.016, 0.051), bill(-0.025, 0.145), 0.014, 0.009, INK);
    k.spindle(
        bill(0.029, -0.052),
        bill(0.046, 0.012),
        0.036,
        0.019,
        [0.016, 0.021, 0.043],
    );
    for s in [-1., 1.] {
        let brow = bill(0.008, 0.016) + Vec3::X * s * 0.05;
        k.bead(brow, 0.011, DARK);
        k.bead(brow + Vec3::new(s * 0.009, 0.003, 0.003), 0.003, CREAM);
        k.bead(
            bill(0.008, 0.016) + Vec3::X * (0.044 * s),
            0.01,
            [0.22, 0.143, 0.038],
        );
        // Folded wing. Layer the long primaries over the tail and cover
        // their shafts with short iridescent scallops, not a single capsule.
        k.spindle(
            Vec3::new(s * 0.054, 0.137, 0.070),
            Vec3::new(s * 0.052, 0.122, -0.162),
            0.032,
            0.036,
            INK,
        );
        for j in 0..4 {
            let f = j as f32 / 3.;
            k.spindle(
                Vec3::new(s * 0.009, 0.14, -0.067),
                Vec3::new(
                    s * (0.005 + 0.052 * f),
                    0.114 - 0.009 * f,
                    -0.287 + 0.03 * f,
                ),
                0.017,
                0.009,
                INK.map(|v| v * (0.68 + 0.19 * f)),
            );
        }
        for j in 0..7 {
            let u = j as f32 / 6.;
            let x = s * (0.026 + 0.066 * u);
            let y = 0.187 - 0.063 * u * u;
            let feather = [0.016, 0.025, 0.048].map(|v| v * (0.72 + 0.23 * (j % 3) as f32));
            k.spindle(
                Vec3::new(x, y - 0.012, 0.022),
                Vec3::new(x * 0.87, y - 0.042, -0.232 + 0.067 * u),
                0.012,
                0.011,
                feather,
            );
            for row in 0..2 {
                let r = row as f32;
                let from = Vec3::new(x * 0.89, y - 0.019 + 0.008 * r, 0.068 - r * 0.052);
                let tip = Vec3::new(
                    x * 1.02,
                    y - 0.007 - r * 0.004,
                    -0.05 - 0.061 * r + 0.023 * u,
                );
                let sheen = if row == 0 {
                    [0.026, 0.043, 0.062]
                } else {
                    [0.022, 0.025, 0.054]
                };
                k.spindle(from, tip, 0.012, 0.010, sheen.map(|v| v * (1.1 - 0.39 * u)));
            }
        }
        let heel = Vec3::new(s * 0.034, 0.007, 0.009);
        k.spindle(
            heel,
            Vec3::new(s * 0.033, 0.091, -0.027),
            0.008,
            0.007,
            CLAW,
        );
        for spread in [-1., 0., 1.] {
            let toe = heel + Vec3::new(0.022 * spread, 0., 0.048 - 0.014 * spread * spread);
            k.spindle(heel, toe, 0.004, 0.004, CLAW);
        }
    }
}

pub(super) fn soar(k: &mut Rig, species: Species, phase: f32) {
    let (body, cover, tips, span, tail, fan) = match species {
        Species::Kite => (
            [0.39, 0.119, 0.034],
            [0.24, 0.087, 0.036],
            INK,
            0.74,
            0.346,
            6,
        ),
        Species::Swift => ([0.044, 0.064, 0.079], STEEL, INK, 0.331, 0.233, 8),
        _ => (INK, STEEL, DARK, 0.49, 0.252, 5),
    };
    let length = span * 0.48;
    let chest = Vec3::Z * (length * 0.77);
    let waist = -Vec3::Z * (length * 0.81);
    k.spindle(chest, waist, 0.122 * span, 0.12 * span, body);
    k.spindle(
        chest - Vec3::Z * (length * 0.37),
        chest + Vec3::Z * (length * 0.33),
        0.091 * span,
        0.105 * span,
        if species == Species::Kite { CREAM } else { INK },
    );
    k.spindle(
        chest + Vec3::Z * (length * 0.18),
        chest + Vec3::Z * (length * 0.52),
        0.042 * span,
        0.038 * span,
        if species == Species::Kite {
            [0.92, 0.38, 0.023]
        } else {
            CLAW
        },
    );
    if species == Species::Swift {
        k.spindle(
            chest - Vec3::Y * 0.021,
            waist + Vec3::Z * 0.04 - Vec3::Y * 0.013,
            span * 0.103,
            span * 0.065,
            [0.47, 0.451, 0.39],
        );
    }
    let rear = -Vec3::Z * (length * 0.51);
    let arc = 0.11 + 0.68 * phase.sin();
    let bend = arc + 0.34 * (phase - 0.70).sin();
    for s in [-1., 1.] {
        // A cambered wing with one uninterrupted leading edge. Flight
        // feathers overlap until the very last tips on the larger birds;
        // swifts have a narrow scythe rather than a separated fan.
        let swift = species == Species::Swift;
        let foil = |u: f32, v: f32| {
            let arm = u.min(0.49);
            let hand = u - arm;
            let outer = (hand / 0.51).clamp(0., 1.);
            let spanwise = arm * arc.cos() + hand * bend.cos();
            let sweep = if swift { 0.69 } else { 0.33 };
            let chord = (0.39 + 0.108 * (u * std::f32::consts::PI).sin())
                * if swift {
                    1. - 0.972 * outer.powf(1.17)
                } else {
                    1. - 0.82 * outer.powi(3)
                };
            let front = 0.114 + 0.173 * u - sweep * outer.powf(1.53);
            let camber = (v * std::f32::consts::PI).sin() * 0.052 * (1. - u * u);
            let y = arm * arc.sin() + hand * bend.sin() + camber - 0.022 * v;
            Vec3::new(spanwise * s, y, front - v * chord) * span
        };
        let n = fan * 3;
        for j in 0..n {
            let a = j as f32 / n as f32;
            let b = (j + 1) as f32 / n as f32;
            let tip = if swift {
                1.009
            } else {
                1.015 + 0.072 * a.powi(4)
            };
            let u = (a + b) * 0.5;
            let tones = if species == Species::Kite && j < 2 {
                [0.53, 0.273, 0.157]
            } else if u > 0.62 {
                tips
            } else {
                cover
            };
            let pigment = |k: f32| tones.map(|c| c * k);
            for (v, w, light) in [
                (0., 0.10, 0.76),
                (0.10, 0.27, 1.26),
                (0.27, 0.51, 1.),
                (0.51, 0.59, 0.68),
            ] {
                k.panel(
                    [foil(a, v), foil(b, v), foil(b, w), foil(a, w)],
                    pigment(light),
                );
            }
            let feather = tips.map(|c| c * (0.81 + 0.13 * (j % 3) as f32));
            k.panel(
                [
                    foil(a, 0.59),
                    foil(b, 0.59),
                    foil(b, 0.965),
                    foil(u, tip),
                    foil(a, 0.965),
                ],
                feather,
            );
        }
        let fork = match species {
            Species::Swift => 0.43,
            Species::Kite => 0.69,
            _ => 1.02,
        };
        let middle = Vec3::new(0., -0.016, -tail * fork);
        let prong = Vec3::new(s * span * 0.17, 0., -tail);
        let tint = if species == Species::Kite { body } else { tips };
        k.panel(
            [rear, rear + Vec3::X * (s * span * 0.07), prong, middle],
            tint,
        );
    }
}

pub(super) fn butterfly(k: &mut Rig, species: Species, phase: f32) {
    let (dye, under) = if species == Species::Copper {
        ([0.95, 0.288, 0.023], [0.69, 0.122, 0.018])
    } else {
        ([0.056, 0.374, 0.854], [0.039, 0.165, 0.45])
    };
    k.spindle(-Vec3::Z * 0.049, Vec3::Z * 0.036, 0.008, 0.008, DARK);
    let angle = 0.54 + 0.84 * phase.sin();
    for s in [-1., 1.] {
        let radial = Vec3::new(s * angle.cos(), angle.sin(), 0.);
        let back = radial * 0.94 - Vec3::Y * 0.004;
        k.0.beam(
            [0., 0., 0.031],
            [0.018 * s, 0.009, 0.065],
            0.0015,
            0.0017,
            DARK,
        );
        for (axis, upper) in [(back, false), (radial, true)] {
            let point =
                |r: f32, z: f32| axis * r + Vec3::Z * z + Vec3::Y * (0.003 - (r * 0.74).powi(2));
            let root = point(0.003, if upper { 0.022 } else { -0.004 });
            let edge = |u: f32| {
                let (s, c) = (u * std::f32::consts::PI).sin_cos();
                if upper {
                    point(0.015 + 0.042 * u + 0.064 * s, 0.026 + 0.045 * c + 0.013 * s)
                } else {
                    point(
                        0.076 - 0.062 * u + 0.029 * s,
                        -0.025 + 0.023 * c - 0.018 * s,
                    )
                }
            };
            for i in 0..22 {
                let a = edge(i as f32 / 22.);
                let b = edge((i + 1) as f32 / 22.);
                let pigment = if upper { dye } else { under };
                let tone = if i % 4 == 0 { 0.66 } else { 1. };
                k.panel(
                    [root, root.lerp(a, 0.83), root.lerp(b, 0.83)],
                    pigment.map(|x| x * tone),
                );
                k.panel([root.lerp(a, 0.83), a, b, root.lerp(b, 0.83)], DARK);
                if i % 4 == 2 {
                    let spot = a.lerp(root, 0.099) + Vec3::Y * 0.0005;
                    let r = axis * 0.0038;
                    k.panel(
                        [
                            spot - r,
                            spot + Vec3::Z * 0.0036,
                            spot + r,
                            spot - Vec3::Z * 0.0036,
                        ],
                        CREAM,
                    );
                }
            }
        }
    }
}
