//! A low, sagging hemp line between two pegs in the early council gable.
//! The top edge follows the rope exactly; wind works on the free hem only.
use super::{ASH, Batch, FLAX, Vec3};

const WOAD: Vec3 = Vec3::new(0.138, 0.224, 0.268);
const MADDER: Vec3 = Vec3::new(0.375, 0.144, 0.082);
const LINEN: Vec3 = Vec3::new(0.68, 0.594, 0.465);

fn rope(z: f32) -> Vec3 {
    Vec3::new(0., 0.125 * (z * z - 0.36), z)
}

impl Batch {
    pub(super) fn wash(&mut self, lot: u32) {
        for z in [-0.60, 0.60] {
            self.block(Vec3::new(0.19, 0., z), Vec3::new(0.46, 0.039, 0.043), ASH * 0.78);
            self.block(Vec3::new(0., 0.004, z), Vec3::new(0.024, 0.062, 0.057), FLAX * 0.61);
        }
        for i in 0..8 {
            let a = rope(-0.60 + i as f32 * 0.15);
            let b = rope(a.z + 0.15);
            let d = Vec3::new(0.007, 0.01, 0.);
            self.panel([a - d, a + d, b + d, b - d], FLAX * 0.76, [0.; 4]);
        }
        let dye = if lot.is_multiple_of(2) { MADDER } else { WOAD };
        let side = if lot.is_multiple_of(3) { -1. } else { 1. };
        self.towel(-0.32 * side, 0.32, 0.25, dye);
        self.towel(0.025 * side, 0.226, 0.168, LINEN);
        if !lot.is_multiple_of(4) {
            self.towel(0.354 * side, 0.247, 0.225, FLAX * 0.85);
        }
    }

    fn towel(&mut self, z: f32, width: f32, drop: f32, dye: Vec3) {
        let at = |u: f32, v: f32| {
            let pleat = (u * 10. + z * 6.).sin();
            rope(z + (u - 0.5) * width) + Vec3::new(-0.022 - 0.014 * pleat, -drop - 0.017 * u, z * 0.04) * v
        };
        for i in 0..5 {
            let u = i as f32 * 0.2;
            let v = u + 0.2;
            for (a, b, tint) in [(0., 0.45, dye), (0.45, 0.88, dye * 0.96), (0.88, 1., dye.lerp(FLAX, 0.54))] {
                let w = 0.31 + z * 0.18;
                self.panel([at(u, a), at(u, b), at(v, b), at(v, a)], tint, [a * w, b * w, b * w, a * w]);
            }
        }
    }
}

#[test]
fn pegged_inside_the_court_and_clear_of_the_sill() {
    for lot in 0..12 {
        let mut mesh = Batch::default();
        mesh.wash(lot);
        assert!(mesh.normals.iter().all(|n| Vec3::from(*n).is_normalized()));
        assert!(mesh.motion.iter().any(|m| m[0] > 0.));
        for ([x, y, z], [w, _]) in mesh.positions.iter().zip(mesh.motion) {
            assert!((x - 1.84).abs() + w * 0.18 < 1.98 && z.abs() < 0.65);
            assert!(0.65 + y - w * 0.09 > 0.24);
        }
    }
}
