//! Thresholds are scenery in the same mesh as the other street props. They
//! react to supply/evacuation/repair, not to a random animation timer.
use super::{ASH, BRASS, Batch, CLAY, FLAX, TIMBER, Vec3, dye};
use crate::life::signals::Sign;
use empire_contracts::generated::MarketReceiptBenefit;

impl Batch {
    // A brass beam and hanging pans on a dark enamel board. Anchor the
    // two return brackets *behind* the top rail in the masonry. A shop's
    // opening hours are shown separately by the threshold and vendors.
    fn scales(&mut self) {
        let brass = BRASS * 1.27 + FLAX * 0.25;
        let enamel = Vec3::new(0.023, 0.061, 0.082);
        self.block(
            Vec3::new(0., -0.206, 0.),
            Vec3::new(0.91, 0.438, 0.055),
            enamel,
        );
        self.block(Vec3::new(0., 0.03, 0.), Vec3::new(1.02, 0.068, 0.083), ASH);
        self.block(
            Vec3::new(0., -0.419, 0.),
            Vec3::new(0.91, 0.034, 0.062),
            BRASS,
        );
        self.block(
            Vec3::new(0., -0.19, 0.036),
            Vec3::new(0.051, 0.35, 0.022),
            brass,
        );
        self.block(
            Vec3::new(0., -0.094, 0.036),
            Vec3::new(0.68, 0.05, 0.022),
            brass,
        );
        for sign in [-1., 1.] {
            self.block(
                Vec3::new(sign * 0.375, 0.037, -0.142),
                Vec3::new(0.053, 0.055, 0.32),
                TIMBER,
            );
            let x = sign * 0.266;
            self.block(
                Vec3::new(x, -0.18, 0.036),
                Vec3::new(0.028, 0.17, 0.018),
                brass,
            );
            let point = |dx, y| Vec3::new(x + dx, y, 0.042);
            self.panel(
                [
                    point(-0.124, -0.244),
                    point(-0.068, -0.327),
                    point(0.068, -0.327),
                    point(0.124, -0.244),
                ],
                brass,
                [0.; 4],
            );
        }
    }

    pub(super) fn sign(&mut self, sign: Sign) {
        match sign {
            Sign::Scales => self.scales(),
            Sign::Gantry | Sign::Boards => {
                let repair = sign == Sign::Gantry;
                let h = if repair { 1.33 } else { 0.62 };
                for side in [-0.43, 0.43] {
                    self.block(
                        Vec3::new(side, h * 0.5, 0.00),
                        Vec3::new(0.049, h, 0.048),
                        TIMBER,
                    );
                    for y in [0.13, h - 0.09] {
                        self.block(
                            Vec3::new(side, y, 0.00),
                            Vec3::new(0.055, 0.067, 0.056),
                            ASH,
                        );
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
                    self.block(
                        Vec3::new(0., 1.20, 0.),
                        Vec3::new(0.94, 0.052, 0.055),
                        TIMBER,
                    );
                    for x in [-0.36, -0.161] {
                        self.block(
                            Vec3::new(x, 0.48, 0.032),
                            Vec3::new(0.023, 0.96, 0.023),
                            ASH,
                        );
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
                        self.block(
                            Vec3::new(x, 0.812, 0.),
                            Vec3::new(0.063, 0.082, 0.073),
                            FLAX * 0.58,
                        );
                    }
                    for (i, tone) in [FLAX * 0.83, CLAY, FLAX].into_iter().enumerate() {
                        let x = 0.006 + i as f32 * 0.12;
                        let edge = |p: f32| Vec3::new(p + 0.019, 0.858 + p * 0.104, 0.049);
                        self.panel(
                            [
                                Vec3::new(x, 1.22, 0.03),
                                edge(x),
                                edge(x + 0.12),
                                Vec3::new(x + 0.12, 1.22, 0.03),
                            ],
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
                self.block(
                    Vec3::new(0., 0.063, 0.),
                    Vec3::new(0.239, 0.12, 0.166),
                    TIMBER,
                );
                for i in 0..2 {
                    self.block(
                        Vec3::new(0.017 * i as f32, 0.153 + i as f32 * 0.068, 0.),
                        Vec3::new(0.204, 0.066, 0.134),
                        fabric * (0.87 + 0.18 * i as f32),
                    );
                }
                for x in [-0.056, 0.065] {
                    self.block(
                        Vec3::new(x, 0.183, 0.),
                        Vec3::new(0.019, 0.148, 0.141),
                        BRASS,
                    );
                }
            }
            Sign::Bunting(team) => {
                // A taut auction cord with individually weighted cloth tails.
                for x in [-0.54, 0.54] {
                    self.block(
                        Vec3::new(x, 0.59, 0.),
                        Vec3::new(0.025, 1.18, 0.031),
                        TIMBER,
                    );
                    self.block(Vec3::new(x, 1.177, 0.), Vec3::new(0.05, 0.051, 0.05), BRASS);
                }
                let point = |x: f32| Vec3::new(x, 1.067 + x * x * 0.322, 0.0);
                for i in 0..7 {
                    let a = point((i as f32 - 3.5) * 0.154);
                    let b = point((i as f32 - 2.5) * 0.154);
                    self.panel(
                        [a, a - Vec3::Y * 0.017, b - Vec3::Y * 0.017, b],
                        ASH,
                        [0.; 4],
                    );
                    let m =
                        a.midpoint(b) - Vec3::Y * (0.13 + (i % 2) as f32 * 0.072) + Vec3::Z * 0.023;
                    self.panel(
                        [a, m - Vec3::X * 0.018, m + Vec3::X * 0.019, b],
                        [BRASS, FLAX, CLAY, dye(team)][i % 4],
                        [0., 0.074, 0.069, 0.],
                    );
                }
            }
        }
    }
}
