//! Counting arcades, processional pennons and lanterns for the secondary
//! courts. Keep the same plot edges, clear aisle and single trim batch as
//! the old blockout. Carved stone and rolled metal use the shared atlas.
use crate::architecture::{Kit, Stock, masonry::ashlar, patina};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

const OAK: Vec3 = Vec3::new(0.19, 0.081, 0.034);
const CUT: Vec3 = Vec3::new(0.315, 0.163, 0.061);
const BRASS: Vec3 = Vec3::new(0.631, 0.312, 0.056);
const RUBBED: Vec3 = Vec3::new(0.878, 0.528, 0.151);
const OXIDE: Vec3 = Vec3::new(0.039, 0.112, 0.114);
const LIME: Vec3 = Vec3::new(0.429, 0.387, 0.313);
const SHADE: Vec3 = Vec3::new(0.086, 0.082, 0.078);
const FLAX: Vec3 = Vec3::new(0.84, 0.689, 0.42);

#[derive(Clone, Copy)]
enum Loom {
    Court,
    Oasis,
    Fjord,
    Sun,
    Foundry,
}

pub(super) struct Trim {
    k: Kit,
    loom: Loom,
}

impl Trim {
    pub(super) fn new(style: &str) -> Self {
        let loom = match style {
            "desert_oasis" => Loom::Oasis,
            "nordic_viking" => Loom::Fjord,
            "meso_sun" => Loom::Sun,
            "ironforge_guild" => Loom::Foundry,
            _ => Loom::Court,
        };
        Self { k: Kit::default(), loom }
    }

    pub(super) fn finish(self) -> Mesh {
        let mut mesh = self.k.finish();
        patina::bake(&mut mesh);
        mesh
    }

    pub(super) fn stall(&mut self, x: f32, z: f32, width: f32, dye: Vec3) {
        let k = &mut self.k;
        let back = Vec3::new(x, 1.013, z - 0.298);
        let front = Vec3::new(x, 0.799, z + 0.294);
        let half = Vec3::X * (width * 0.48);
        for a in [back, front] {
            k.dowel(a - half, a + half, 0.018, 0.018, CUT);
            for sign in [-1., 1.] {
                let post = a + half * (0.94 * sign);
                let foot = post.with_y(0.);
                k.dowel(foot + Vec3::Y * 0.093, post, 0.028, 0.022, OAK);
                ashlar(k, foot.with_y(0.057), Vec3::new(0.091, 0.113, 0.091), LIME * 0.81);
                k.dowel(post - Vec3::Y * 0.153, post - half * (0.36 * sign), 0.015, 0.014, CUT);
                k.inlay(Stock::Brass, |k| k.dowel(post - Vec3::Y * 0.031, post, 0.032, 0.033, BRASS));
            }
        }
        let cloth = match self.loom {
            Loom::Oasis => dye.lerp(FLAX, 0.09),
            Loom::Fjord => dye * 0.73,
            _ => dye,
        };
        k.awning(cloth.to_array(), width, back + Vec3::Y * 0.022, front + Vec3::Y * 0.025, 5);
        // Goods occupy the open front half. Set the tally shelf against
        // the rear braces, not through the sacks or the visiting cart.
        let shelf = back.with_y(0.332) + Vec3::Z * 0.075;
        k.boxed(shelf.to_array(), [width * 0.94, 0.038, 0.192], OAK.to_array());
        for sign in [-1., 1.] {
            let a = back.with_y(0.158) + half * (0.92 * sign);
            k.beam(a.to_array(), (a + Vec3::new(0., 0.157, 0.15)).to_array(), 0.029, 0.028, CUT.to_array());
        }
        for i in 0..3 {
            let pos = shelf + Vec3::new((i as f32 - 0.62) * 0.059, 0.041, 0.);
            k.dowel(pos - Vec3::Z * 0.071, pos + Vec3::Z * 0.071, 0.021, 0.021, FLAX * (0.84 + 0.07 * i as f32));
        }
    }

    pub(super) fn standard(&mut self, x: f32, z: f32, height: f32, dye: Vec3) {
        let k = &mut self.k;
        let foot = Vec3::new(x, 0., z);
        let top = foot.with_y(height);
        let dir = -x.signum();
        let gold = RUBBED.to_array();
        let bronze = BRASS.to_array();
        let green = OXIDE.to_array();
        let shaft = OAK.to_array();
        ashlar(k, foot.with_y(0.049), Vec3::new(0.217, 0.097, 0.217), LIME * 0.77);
        k.banded(
            foot,
            12,
            &[
                (0.085, 0.096, green),
                (0.108, 0.099, gold),
                (0.121, 0.096, bronze),
                (0.159, 0.071, green),
                (0.192, 0.049, bronze),
                (0.216, 0.049, gold),
                (0.226, 0.029, shaft),
                (height - 0.09, 0.021, bronze),
                (height - 0.06, 0.031, gold),
                (height - 0.047, 0.029, green),
                (height - 0.018, 0.033, bronze),
                (height + 0.035, 0.026, gold),
                (height + 0.057, 0.044, bronze),
                (height + 0.134, 0.004, gold),
            ],
            |pigment| (pigment != shaft).then_some(Stock::Brass),
        );
        let across = Vec3::X * dir;
        let head = top - Vec3::Y * 0.059;
        let span = match self.loom {
            Loom::Court => 0.262,
            Loom::Fjord => 0.354,
            _ => 0.31,
        };
        let end = head + across * (span + 0.063);
        k.dowel(head - across * 0.052, end, 0.014, 0.012, CUT);
        k.inlay(Stock::Brass, |k| {
            k.cabochon(end, Vec3::splat(0.023), RUBBED);
            for s in [0., 0.5, 1.] {
                let q = head + across * (0.052 + span * s);
                k.dowel(q + Vec3::Y * 0.012, q - Vec3::Y * 0.038, 0.011, 0.009, BRASS);
            }
        });
        // The upper selvage is fixed to the crossbar; wind lifts the points
        // below it. Keep a large, uninterrupted field of the owner's dye.
        let loom = self.loom;
        k.linen(12, 10, |i, j| {
            let u = i as f32 / 12.;
            let v = [0., 0.043, 0.091, 0.246, 0.406, 0.58, 0.74, 0.859, 0.923, 0.972, 1.][j];
            let distance = (2. * u - 1.).abs();
            let cut = match loom {
                Loom::Court => 0.65 - 0.056 * (u * PI).sin(),
                Loom::Oasis => 0.71 - 0.198 * distance,
                Loom::Fjord => 0.432 + 0.203 * distance,
                Loom::Sun => 0.618 - 0.135 * (u * PI * 2.).sin().abs(),
                Loom::Foundry => 0.611 - 0.294 * (distance - 0.64).max(0.),
            };
            let wind = (u * 8.31 - v * 3.16 + 0.74 * x).sin();
            let y = cut * v - 0.008 * wind * v;
            let q = head - Vec3::Y * (0.024 + y)
                + across * (0.052 + u * span + 0.039 * v * v)
                + Vec3::Z * v * (0.036 + 0.042 * wind);
            let thread = if j == 1 || j == 9 || i == 1 || i == 11 {
                RUBBED * 0.84
            } else if i == 0 || i == 12 || j == 10 {
                dye * 0.48
            } else {
                dye
            };
            (q, thread * (0.86 + 0.14 * wind + 0.16 * v))
        });
    }

    pub(super) fn lamp(&mut self, x: f32, z: f32) {
        let k = &mut self.k;
        let at = Vec3::new(x, 0., z);
        let ash = LIME.to_array();
        let flute = (LIME * 0.68).to_array();
        let gold = BRASS.to_array();
        let aged = OXIDE.to_array();
        let glass = Vec3::new(0.892, 0.407, 0.082).to_array();
        k.banded(
            at,
            10,
            &[
                (0., 0.136, flute),
                (0.062, 0.136, ash),
                (0.091, 0.122, flute),
                (0.123, 0.085, ash),
                (0.166, 0.073, flute),
                (0.563, 0.062, ash),
                (0.612, 0.117, flute),
                (0.654, 0.128, gold),
                (0.675, 0.132, aged),
                (0.71, 0.081, glass),
                (0.826, 0.094, glass),
                (0.906, 0.077, gold),
                (0.936, 0.126, aged),
                (0.924, 0.161, gold),
                (0.947, 0.162, aged),
                (0.973, 0.119, aged),
                (1.026, 0.061, gold),
                (1.049, 0.028, aged),
                (1.071, 0.043, gold),
                (1.128, 0.005, gold),
            ],
            |ink| {
                Some(if ink == ash || ink == flute {
                    Stock::Limestone
                } else if ink == glass {
                    Stock::Glaze
                } else {
                    Stock::Brass
                })
            },
        );
        k.inlay(Stock::Brass, |k| {
            for i in 0..6 {
                let (s, c) = (i as f32 * TAU / 6.).sin_cos();
                let p = at + Vec3::new(c, 0., s) * 0.102;
                k.dowel(p.with_y(0.694), p.with_y(0.919), 0.012, 0.009, BRASS * 0.57);
            }
        });
    }

    pub(super) fn stair(&mut self, x: f32, z: f32, width: f32) {
        for i in 0..4 {
            let step = i as f32;
            let w = width + 0.08 * step;
            let h = 0.18 - step * 0.044;
            let centre = Vec3::new(x, 0.5 * h, z + 0.134 * step);
            let seam = if i % 2 == 0 { 0.4 } else { 0.634 };
            for (offset, fraction) in [(seam - 1., seam), (seam, 1. - seam)] {
                ashlar(
                    &mut self.k,
                    centre + Vec3::X * w * offset * 0.5,
                    Vec3::new(w * fraction - 0.007, h, 0.137),
                    LIME * (0.774 + 0.089 * step + offset * 0.063),
                );
            }
        }
    }

    pub(super) fn wall(&mut self, x: f32, z: f32, width: f32) {
        let p = Vec3::new(x, 0., z);
        for (h, y, depth, shade) in [
            (0.146, 0.073, 0.18, LIME * 0.62),
            (0.16, 0.229, 0.158, LIME * 0.83),
            (0.032, 0.321, 0.173, SHADE),
            (0.078, 0.374, 0.216, LIME),
        ] {
            ashlar(&mut self.k, p.with_y(y), Vec3::new(width, h, depth), shade);
        }
    }
}
