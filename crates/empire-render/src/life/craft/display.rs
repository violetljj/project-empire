//! Colour at the scale of a street. The continuous folds are shaded in the
//! same wind as the flags, not separate actors or animated materials.
use super::{ASH, Batch, CLAY, FLAX, Vec3, canvas::Cut};
use std::f32::consts::TAU;

const WELD: Vec3 = Vec3::new(0.56, 0.315, 0.072);
const WOAD: Vec3 = Vec3::new(0.09, 0.217, 0.276);
const SAGE: Vec3 = Vec3::new(0.169, 0.292, 0.195);
const RACK_CUT: (usize, usize) = (10, 7);

impl Batch {
    // Two tie points on the warehouse fascia. A pinned corner holds fast
    // while the hem breathes. Leave the arch's stock and the heraldry clear.
    pub(super) fn swag(&mut self, lot: u32, abundant: bool) {
        let side = if crate::houses::store_kind(lot) == "linen" {
            1.
        } else {
            -1.
        };
        let dye = [WOAD, SAGE, CLAY, WELD][(lot / 5 % 4) as usize];
        let width = if abundant { 1.185 } else { 0.931 };
        let drop = if abundant { 0.338 } else { 0.229 };
        let point = |u: f32, v: f32| {
            let bow = u * (1. - u) * 4.;
            let ridge = (u * std::f32::consts::TAU * 3.).sin();
            Vec3::new(
                side * (0.598 - width * 0.5) + (u - 0.5) * width,
                2.21 - 0.134 * bow - v * (drop + 0.055 * bow + 0.016 * ridge),
                0.961 + v * (0.005 + 0.012 * ridge),
            )
        };
        self.sheet(10, 3, Cut::Hanging, 0.09, |i, j, u, _| {
            let shade = if i == 1 || i == 8 {
                dye.lerp(FLAX, 0.6)
            } else {
                dye
            };
            let trim = if j == 2 { FLAX } else { shade };
            (point(u, [0., 0.645, 0.812, 1.][j]), trim)
        });
    }

    // The right-hand apron of these two house types is empty above the stall.
    // A projecting drying arm sits above it, not on the street. All dimensions
    // are relative to the socket on the scaled upper floor.
    pub(super) fn rack(&mut self, lot: u32, linen: bool) {
        for z in [-0.60, 0.60] {
            self.block(Vec3::new(0.425, 0., z), Vec3::new(0.922, 0.055, 0.055), ASH);
        }
        self.block(
            Vec3::new(0.816, 0., 0.),
            Vec3::new(0.047, 0.049, 1.328),
            ASH,
        );
        let dye = [WOAD, CLAY, SAGE, WELD][(lot / 3 % 4) as usize];
        let fabrics = if linen {
            [dye, FLAX, dye]
        } else {
            [FLAX, dye, FLAX]
        };
        for (i, colour) in fabrics.into_iter().enumerate() {
            let z = (i as f32 - 1.) * 0.384;
            let drop = [0.336, 0.410, 0.267][(i + lot as usize) % 3];
            let trim = if colour == FLAX { dye } else { FLAX };
            // The top fold wraps over the rail. The heavier wet centre
            // hangs straight; the lighter free corners can catch the breeze.
            self.sheet(
                RACK_CUT.0,
                RACK_CUT.1,
                Cut::Hanging,
                drop * 0.87,
                |col, row, u, v| {
                    let dip = 4. * u * (1. - u);
                    let fold = (u * TAU * 1.71 + 1.34 * v + 8.1 * z).sin();
                    let offset = Vec3::new(
                        0.814 + 0.032 * (v * 7.).min(1.) + v * (0.015 * dip + 0.020 * fold),
                        0.028 - v * (drop + 0.039 * dip + 0.014 * fold + 0.012),
                        z + (0.5 - u) * (0.321 + v * 0.019),
                    );
                    let shade = match row {
                        6 => trim,
                        7 => colour * 0.68,
                        _ if col == 0 || col == RACK_CUT.0 => colour * 0.71,
                        _ => colour,
                    };
                    (offset, shade * (1. + fold * 0.105))
                },
            );
        }
    }
}

#[test]
fn rack_clears_the_stall_even_on_the_lowest_house() {
    for lot in 0..36 {
        let mut batch = Batch::default();
        batch.rack(lot, lot % 2 == 0);
        // Three rigid timbers + three indexed sheets; no per-face seams.
        let (cols, rows) = RACK_CUT;
        assert_eq!(batch.indices.len(), 3 * 36 + 3 * cols * rows * 6);
        let linen = batch
            .uv
            .iter()
            .zip(&batch.motion)
            .filter(|(uv, _)| uv[0] < -3.);
        assert_eq!(linen.clone().count(), 3 * (cols + 1) * (rows + 1));
        assert_eq!(linen.filter(|(_, m)| m[0] == 0.).count(), 3 * (cols + 1));
        for ([x, y, z], [weight, _]) in batch.positions.iter().zip(batch.motion) {
            assert!(x.abs().max(z.abs()) + 0.18 * weight < 1.);
            assert!(1.89 * 0.94 + y - 0.09 * weight > 1.25);
        }
    }
}
