//! Two raking pegs socket into the early hall's gable. The line clears
//! the limestone sill so the washing reads against the dark oak, not as
//! two grey rectangles projected onto a pale foundation.
use super::{ASH, Batch, FLAX, Kit, TIMBER, Vec3, canvas::Cut};

const WOAD: Vec3 = Vec3::new(0.026, 0.099, 0.132);
const MADDER: Vec3 = Vec3::new(0.295, 0.049, 0.021);
const LINEN: Vec3 = Vec3::new(0.552, 0.435, 0.258);
const SPAN: f32 = 0.58;
const LIFT: f32 = 0.194;
const COILS: i32 = 12;

fn knot(i: i32) -> Vec3 {
    let u = 2. * i as f32 / COILS as f32 - 1.;
    let bow = 1. - u * u;
    Vec3::new(-0.010 * bow, LIFT - bow * (0.056 - 0.008 * u), SPAN * u)
}

// The folded cloth and the cord need the same *polyline* even at the
// two short ends between knots. The free lower corners are wind driven.
fn rope(z: f32) -> Vec3 {
    let t = (z / SPAN + 1.) * (0.5 * COILS as f32);
    knot(t.floor() as i32).lerp(knot(t.floor() as i32 + 1), t.fract())
}

impl Batch {
    pub(super) fn wash(&mut self, lot: u32) {
        let mut k = Kit::default();
        for tip in [knot(0), knot(COILS)] {
            let z = tip.z;
            // A collar at the end, with a short knee taking the weight.
            k.beam(
                [0.42, LIFT - 0.043, z],
                [-0.062, LIFT + 0.006, z],
                0.039,
                0.047,
                TIMBER.to_array(),
            );
            k.beam(
                [0.426, -0.054, z],
                [0.085, LIFT - 0.018, z],
                0.032,
                0.034,
                (TIMBER * 0.7).to_array(),
            );
            k.beam(
                [0.425, -0.09, z],
                [0.35, LIFT + 0.012, z],
                0.046,
                0.076,
                (TIMBER * 0.53).to_array(),
            );
            k.boxed(
                tip.to_array(),
                [0.044, 0.054, 0.063],
                (FLAX * 0.44).to_array(),
            );
        }
        for i in 0..COILS {
            let (a, b) = (knot(i), knot(i + 1));
            let shade = ASH * if i % 2 == 0 { 1.21 } else { 1.06 };
            k.beam(a.to_array(), b.to_array(), 0.014, 0.013, shade.to_array());
        }
        for end in [knot(0), knot(COILS)] {
            for y in [-0.010, 0.011] {
                k.boxed(
                    (end + y * Vec3::Y).to_array(),
                    [0.052, 0.011, 0.067],
                    LINEN.to_array(),
                );
            }
            let tip = end - Vec3::Y * 0.094 - Vec3::X * 0.022;
            k.beam(end.to_array(), tip.to_array(), 0.012, 0.013, ASH.to_array());
            k.boxed(tip.to_array(), [0.023, 0.026, 0.023], LINEN.to_array());
        }
        self.mount(k);
        let dye = if lot.is_multiple_of(2) { MADDER } else { WOAD };
        let side = if lot.is_multiple_of(3) { -1. } else { 1. };
        #[expect(
            clippy::approx_constant,
            reason = "Authored offset along the clothesline, not 1/pi"
        )]
        self.towel(-0.318 * side, 0.347, 0.352, dye, LINEN);
        self.towel(0.049 * side, 0.244, 0.239, LINEN, MADDER);
        if !lot.is_multiple_of(4) {
            self.towel(0.368 * side, 0.225, 0.307, ASH, WOAD);
        }
    }

    fn towel(&mut self, z: f32, width: f32, drop: f32, dye: Vec3, stripe: Vec3) {
        let at = |u: f32, v: f32| {
            let pleat = (u * 12. + z * 5.5 + v * 0.65).sin();
            let drape = (u * 2. - 1.).powi(2);
            let pull = 0.023 + 0.021 * pleat + 0.011 * (1. - v);
            let sag = drop + 0.038 * (1. - drape) + 0.019 * u - 0.013 * pleat;
            rope(z + (u - 0.5) * width) + Vec3::new(-pull, -sag, z * 0.049 + (u - 0.5) * 0.022) * v
        };
        for u in [0.1, 0.9] {
            self.block(
                at(u, 0.) - Vec3::Y * 0.009,
                Vec3::new(0.036, 0.053, 0.019),
                ASH * 0.88,
            );
        }
        self.sheet(10, 8, Cut::Hanging, 0.32 + z * 0.17, |i, j, u, v| {
            let fold = 0.98 + 0.14 * (11.2 * u + 7. * z + v * 0.53).sin();
            let tone = match j {
                6 => stripe,
                7 => dye.lerp(stripe, 0.52),
                8 => dye * 0.69,
                _ if i == 0 || i == 10 => dye * 0.73,
                _ => dye,
            };
            (at(u, v), tone * fold)
        });
    }
}

#[test]
fn pegged_inside_the_court_and_clear_of_the_sill() {
    for lot in 0..12 {
        let mut mesh = Batch::default();
        mesh.wash(lot);
        assert!(mesh.normals.iter().all(|n| Vec3::from(*n).is_normalized()));
        assert!(mesh.motion.iter().any(|m| m[0] > 0.));
        for ((p, uv), motion) in mesh.positions.iter().zip(&mesh.uv).zip(&mesh.motion) {
            if uv[0] < -3. && uv[1] == 0. {
                assert_eq!(motion[0], 0.);
                assert!(Vec3::from(*p).distance(rope(p[2])) < 0.0001);
            }
        }
        for ([x, y, z], [w, _]) in mesh.positions.iter().zip(mesh.motion) {
            assert!((x - 1.84).abs() + w * 0.18 < 1.98 && z.abs() < 0.65);
            assert!(0.65 + y - w * 0.09 > 0.24);
        }
    }
}
