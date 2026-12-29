//! Thresholds are scenery in the same mesh as the other street props. They
//! react to supply/evacuation/repair, not to a random animation timer.
use super::{ASH, BRASS, Batch, CLAY, FLAX, TIMBER, Vec3, dye};
use crate::life::signals::Sign;
use empire_contracts::generated::MarketReceiptBenefit;

impl Batch {
    // A brass balance in an enamel cartouche, on two corbels which
    // return into the masonry. Opening hours belong to the sill below.
    fn scales(&mut self) {
        let mut k = crate::architecture::Kit::default();
        let p = Vec3::new;
        let gilt = (BRASS * 1.17).to_array();
        let bronze = [0.315, 0.133, 0.03];
        let enamel = [0.012, 0.055, 0.074];
        let edge = [0.029, 0.126, 0.139];
        let oak = [0.139, 0.061, 0.022];
        let mut cast = |z: f32, s: f32, dye| {
            let ring = [
                (-0.442, 0.),
                (-0.442, -0.289),
                (-0.41, -0.357),
                (-0.321, -0.392),
                (-0.123, -0.41),
                (0., -0.464),
                (0.123, -0.41),
                (0.321, -0.392),
                (0.41, -0.357),
                (0.442, -0.289),
                (0.442, 0.),
            ];
            let plate = ring.map(|(x, y)| [x * s, (y + 0.205) * s - 0.205, z]);
            k.face(&plate, dye);
            if s >= 1. {
                let mut lower = plate.map(|[x, y, _]| [x, y, -0.03]);
                for i in 0..plate.len() {
                    let j = (i + 1) % plate.len();
                    k.face(&[plate[j], plate[i], lower[i], lower[j]], oak);
                }
                lower.reverse();
                k.face(&lower, oak);
            }
        };
        cast(0.024, 1.027, oak);
        cast(0.028, 0.996, bronze);
        cast(0.032, 0.963, gilt);
        cast(0.036, 0.934, edge);
        cast(0.039, 0.898, enamel);
        k.boxed([0., 0.027, 0.], [0.975, 0.06, 0.085], oak);
        k.boxed([0., 0.045, 0.043], [0.984, 0.013, 0.016], bronze);
        k.turned(
            p(0., -0.424, 0.044),
            12,
            &[
                (0., 0.017, bronze),
                (0.035, 0.075, gilt),
                (0.049, 0.071, bronze),
                (0.067, 0.037, gilt),
                (0.112, 0.019, bronze),
                (0.286, 0.014, gilt),
                (0.329, 0.043, bronze),
                (0.378, 0.012, gilt),
            ],
        );
        for s in [-1., 1.] {
            let x = s * 0.372;
            k.boxed([x, 0.028, -0.112], [0.051, 0.058, 0.372], oak);
            k.beam([x, -0.117, -0.262], [x, 0.015, -0.049], 0.044, 0.049, oak);
            k.turned(p(x, 0.003, 0.053), 10, &[(0., 0.015, bronze), (0.026, 0.024, gilt), (0.056, 0.015, bronze)]);
            let x = s * 0.234;
            let height = -0.106 + s * 0.018;
            let peg = p(x, height, 0.066);
            k.beam([0., -0.108, 0.066], peg.to_array(), 0.028, 0.029, gilt);
            k.beam(peg.to_array(), [x + s * 0.061, height + 0.023, 0.066], 0.023, 0.027, bronze);
            k.dome((peg - Vec3::Y * 0.006).to_array(), 0.027, 0.027, 12, gilt);
            for a in [-1., 1.] {
                k.beam(peg.to_array(), [x + a * 0.096, height - 0.119, 0.071], 0.011, 0.014, gilt);
            }
            // The bowls are repoussé, not flat trapezoids. The lip
            // projects further from the board than the dished underside.
            for i in 0..8 {
                let dish = |i: usize, t: f32| {
                    let u = i as f32 * 0.25 - 1.;
                    [
                        x + u * 0.122,
                        height - 0.119 - t * (0.061 * (1. - u * u) + 0.005),
                        0.076 + (1. - u * u) * t * (1. - t) * 0.123,
                    ]
                };
                for (a, b, c) in [(0., 0.25, gilt), (0.25, 0.65, bronze), (0.65, 1., gilt)] {
                    k.face(&[dish(i, a), dish(i, b), dish(i + 1, b), dish(i + 1, a)], c);
                }
            }
        }
        self.mount(k);
    }

    pub(super) fn sign(&mut self, sign: Sign) {
        match sign {
            Sign::Scales => self.scales(),
            Sign::Gantry | Sign::Boards => {
                let repair = sign == Sign::Gantry;
                let h = if repair { 1.33 } else { 0.62 };
                for side in [-0.43, 0.43] {
                    self.block(Vec3::new(side, h * 0.5, 0.00), Vec3::new(0.049, h, 0.048), TIMBER);
                    for y in [0.13, h - 0.09] {
                        self.block(Vec3::new(side, y, 0.00), Vec3::new(0.055, 0.067, 0.056), ASH);
                    }
                }
                if repair {
                    // Fresh replacement boards on a scaffold, plank walk, ladder.
                    for i in 0..3 {
                        self.block(
                            Vec3::new(0., 0.809, -0.138 + i as f32 * 0.068),
                            Vec3::new(1.07, 0.048, 0.066),
                            ASH.lerp(FLAX, i as f32 * 0.1),
                        );
                    }
                    self.block(Vec3::new(0., 1.20, 0.), Vec3::new(0.94, 0.052, 0.055), TIMBER);
                    for x in [-0.36, -0.161] {
                        self.block(Vec3::new(x, 0.48, 0.032), Vec3::new(0.023, 0.96, 0.023), ASH);
                    }
                    for i in 1..=6 {
                        self.block(
                            Vec3::new(-0.26, i as f32 * 0.136, 0.05),
                            Vec3::new(0.218, 0.023, 0.025),
                            FLAX * 0.75,
                        );
                    }
                    // A diagonal brace, trestle lashings and the repairer's
                    // unbleached tool roll with a madder selvage.
                    self.panel(
                        [
                            Vec3::new(-0.101, 0.706, 0.028),
                            Vec3::new(0.383, 0.153, 0.028),
                            Vec3::new(0.431, 0.185, 0.028),
                            Vec3::new(-0.063, 0.753, 0.028),
                        ],
                        ASH,
                        [0.; 4],
                    );
                    for x in [-0.43, 0.43] {
                        self.block(Vec3::new(x, 0.812, 0.), Vec3::new(0.063, 0.082, 0.073), FLAX * 0.58);
                    }
                    for (i, tone) in [FLAX * 0.83, CLAY, FLAX].into_iter().enumerate() {
                        let x = 0.006 + i as f32 * 0.12;
                        let edge = |p: f32| Vec3::new(p + 0.019, 0.858 + p * 0.104, 0.049);
                        self.panel(
                            [Vec3::new(x, 1.22, 0.03), edge(x), edge(x + 0.12), Vec3::new(x + 0.12, 1.22, 0.03)],
                            tone,
                            [0., 0.039, 0.039, 0.],
                        );
                    }
                } else {
                    for i in 0..4 {
                        self.block(
                            Vec3::new(0., 0.124 + i as f32 * 0.112, -0.045),
                            Vec3::new(0.85, 0.103, 0.044),
                            TIMBER * (0.6 + 0.16 * i as f32),
                        );
                    }
                    self.panel(
                        [
                            Vec3::new(-0.445, 0.137, 0.03),
                            Vec3::new(-0.445, 0.057, 0.03),
                            Vec3::new(0.444, 0.468, 0.03),
                            Vec3::new(0.444, 0.548, 0.03),
                        ],
                        ASH,
                        [0.; 4],
                    );
                }
            }
            Sign::Stores(benefit) => {
                // Tied bales just inside the occupied house's own sill.
                let fabric = match benefit {
                    MarketReceiptBenefit::Recovery => FLAX,
                    MarketReceiptBenefit::Upgrade => Vec3::new(0.069, 0.218, 0.195),
                    MarketReceiptBenefit::Tax => CLAY,
                };
                self.block(Vec3::new(0., 0.063, 0.), Vec3::new(0.239, 0.12, 0.166), TIMBER);
                for i in 0..2 {
                    self.block(
                        Vec3::new(0.017 * i as f32, 0.153 + i as f32 * 0.068, 0.),
                        Vec3::new(0.204, 0.066, 0.134),
                        fabric * (0.87 + 0.18 * i as f32),
                    );
                }
                for x in [-0.056, 0.065] {
                    self.block(Vec3::new(x, 0.183, 0.), Vec3::new(0.019, 0.148, 0.141), BRASS);
                }
            }
            Sign::Bunting(team) => {
                let mut posts = crate::architecture::Kit::default();
                for x in [-0.54, 0.54] {
                    posts.turned(
                        Vec3::new(x, 0., 0.),
                        9,
                        &[
                            (-0.027, 0.034, [0.03, 0.026, 0.021]),
                            (0.101, 0.027, TIMBER.to_array()),
                            (1.116, 0.014, [0.315, 0.156, 0.029]),
                            (1.147, 0.019, FLAX.to_array()),
                            (1.168, 0.021, BRASS.to_array()),
                            (1.189, 0.033, BRASS.to_array()),
                            (1.242, 0.004, BRASS.to_array()),
                        ],
                    );
                }
                self.mount(posts);
                let point = |x: f32| Vec3::new(x, 1.067 + x * x * 0.322, 0.);
                for i in 0..7 {
                    let a = point((i as f32 - 3.5) * 0.154);
                    let b = point((i as f32 - 2.5) * 0.154);
                    self.panel([a, a - Vec3::Y * 0.011, b - Vec3::Y * 0.011, b], ASH, [0.; 4]);
                    let tint = [BRASS, FLAX, CLAY, dye(team)][i % 4];
                    let h = 0.143 + (i % 2) as f32 * 0.064;
                    let pleat = |s: f32, t: f32| {
                        let breeze = (i as f32 * 3.95 + 2.75 * t).sin();
                        let centre = 0.5 + 0.43 * s * (1. - 0.849 * t);
                        a.lerp(b, centre)
                            + Vec3::new(0.022 * t, -h * t, 0.004 + t * (0.042 + 0.019 * breeze) - 0.011 * s.abs() * t)
                    };
                    for s in [-1., 0.] {
                        for (t, r, tone) in [(0., 0.145, FLAX * 0.68), (0.145, 0.622, tint), (0.622, 1., tint * 0.84)] {
                            self.panel(
                                [pleat(s, t), pleat(s, r), pleat(s + 1., r), pleat(s + 1., t)],
                                tone,
                                [0.098 * t, 0.098 * r, 0.098 * r, 0.098 * t],
                            );
                        }
                    }
                }
            }
        }
    }
}
