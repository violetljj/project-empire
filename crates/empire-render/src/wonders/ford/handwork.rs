//! Signs of the work these landings serve. Fit all the grain and tackle
//! inside the existing shed/wharf meshes, behind the limit of the eaves.
use super::*;

const MEAL: Vec3 = Vec3::new(0.518, 0.411, 0.259);
const RUBIA: Vec3 = Vec3::new(0.28, 0.045, 0.016);

pub(super) fn counter(k: &mut Kit, hand: f32) {
    let p = |x, y, z| Vec3::new(hand * x, y, z);
    // Lower the boards beneath the counter. A beam across the opening
    // hides both the millstones and the delivery through this hatch.
    for i in 0..3 {
        let t = i as f32;
        k.boxed(
            p(0.764 + t * 0.014, 0.477 + t * 0.128, 0.769).to_array(),
            [0.079, 0.126, 1.04],
            (CUT * (0.87 + 0.179 * (4.1 * t + hand).sin())).to_array(),
        );
    }
    for z in [0.396, 1.16] {
        bar(k, p(0.807, 0.544, z), p(0.959, 0.811, z), 0.064, OAK);
        bar(k, p(0.793, 0.782, z), p(1.008, 0.782, z), 0.059, CUT);
    }
    bar(k, p(0.841, 0.466, 0.257), p(0.841, 0.761, 1.10), 0.064, OAK);
    bar(
        k,
        p(0.764, 1.417, 0.231),
        p(0.764, 1.417, 1.304),
        0.076,
        CUT,
    );
    for i in 0..2 {
        k.boxed(
            p(0.689 + 0.207 * i as f32, 0.823, 0.774).to_array(),
            [0.204, 0.051, 1.08],
            (CUT * (0.91 + 0.32 * i as f32)).to_array(),
        );
    }
    // One bay for dry meal, the other for the miller's straining cloth.
    // Do not mirror two identical piles of goods.
    let end = 0.771 - hand * 0.216;
    sack(k, p(0.789, 0.852, end), hand);
    let at = 0.786 + hand * 0.182;
    let dye = if hand > 0. { RUBIA } else { OXIDE };
    let path = [
        (0.64, 0.854),
        (0.84, 0.859),
        (0.997, 0.86),
        (1.013, 0.838),
        (1.019, 0.764),
        (1.032, 0.598),
        (1.033, 0.574),
        (1.033, 0.548),
        (1.036, 0.529),
    ];
    k.linen(10, path.len() - 1, |u, v| {
        let t = u as f32 * 0.1;
        let (x, y) = path[v];
        let bend = (v as f32 - 2.).clamp(0., 1.);
        let drop = (v as f32 / 8.).powi(2);
        let tuck = (t * 16.7 + drop).sin() * (0.006 + drop * 0.018);
        let z = at + (0.46 - t) * 0.32 * hand - drop * 0.051;
        let folds = p(
            x + bend * tuck,
            y + (1. - bend) * (0.007 + tuck) + drop * (t - 0.6) * 0.072,
            z,
        );
        let band = if matches!(v, 5 | 7) { dye } else { MEAL };
        (folds, band * (0.82 + 9.4 * tuck - 0.19 * drop))
    });
}

// Filled linen bulges out at the base and folds back under the cinch.
// The seam, two woven stripes and the shadow under the rolled lip use
// the same vertices as the bag, not a decal or an extra alpha surface.
fn sack(k: &mut Kit, foot: Vec3, hand: f32) {
    let rows = [
        (-0.009, 0.097, -0.89, 0.38),
        (0.023, 0.143, -0.54, 0.59),
        (0.084, 0.171, -0.18, 0.85),
        (0.214, 0.152, 0.18, 0.93),
        (0.278, 0.138, 0.39, 1.),
        (0.346, 0.067, 0.81, 0.71),
        (0.377, 0.042, 0.45, 0.57),
        (0.396, 0.045, -0.38, 0.49),
        (0.447, 0.09, -0.7, 0.96),
        (0.445, 0.067, 0.8, 0.68),
        (0.414, 0.002, 1.9, 0.37),
    ];
    let mut prev = None;
    for (row, (y, r, slope, light)) in rows.into_iter().enumerate() {
        let t = row as f32 / 10.;
        let fold = |i: usize| {
            0.51 * (i as f32 * 2.3 + 1.17 * t).sin() + 0.49 * (i as f32 * 3.06 - t).cos()
        };
        let rim: [_; 14] = std::array::from_fn(|i| {
            let a = TAU * i as f32 / 14. + 0.27 * t;
            let d = r * (1. + fold(i) * (0.069 + 0.16 * t * t));
            let lip = if row >= 8 {
                fold(i) * 0.031
            } else {
                fold(i) * 0.007
            };
            foot + Vec3::new(
                0.93 * a.cos() * d - hand * y * 0.088,
                y + lip,
                a.sin() * d + hand * t * t * 0.051,
            )
        });
        let pigment = std::array::from_fn(|i| {
            let seam = if matches!(i, 1 | 6 | 8 | 13) && row < 6 {
                RUBIA * 0.68
            } else {
                MEAL
            };
            let flax = if matches!(row, 6 | 7) { OAK } else { seam };
            flax * light * (0.91 + 0.21 * fold(i))
        });
        prev = Some(k.cambium(
            rim,
            Vec3::Y,
            slope,
            pigment,
            |u| [0.56 + t * 0.37, 0.56 + u * 0.37],
            prev,
        ));
    }
}

// A wood pillow block with a replaceable metal bearing. Only that
// sleeve, not the full axle and truss, takes the narrow glint.
pub(super) fn bearing(k: &mut Kit, axis: Vec3) {
    let z = |d| axis + Vec3::Z * d;
    k.inlay(Stock::Steel, |k| {
        spindle(
            k,
            z(0.641),
            z(0.675),
            0.158,
            0.133,
            Vec3::new(0.107, 0.092, 0.079),
        );
        spindle(k, z(0.706), z(0.749), 0.071, 0.062, INK);
    });
    k.inlay(Stock::Brass, |k| {
        spindle(k, z(0.67), z(0.71), 0.108, 0.095, BRASS * 0.68);
        spindle(k, z(0.745), z(0.761), 0.051, 0.041, BRASS);
    });
    k.inlay(Stock::Steel, |k| {
        bar(
            k,
            z(0.72) - Vec3::Y * 0.119,
            z(0.72) + Vec3::Y * 0.103,
            0.019,
            Vec3::splat(0.117),
        )
    });
}

// An open wicker creel beside the single tarred barrel. A crushed oval
// rim, a wet lining and two glints of silver replace the second barrel.
pub(super) fn creel(k: &mut Kit, at: Vec3) {
    let mut prev = None;
    let reed = Vec3::new(0.353, 0.169, 0.05);
    for (j, (y, r, light)) in [
        (-0.008, 0.129, 0.34),
        (0.024, 0.147, 0.68),
        (0.04, 0.15, 0.41),
        (0.065, 0.163, 0.94),
        (0.098, 0.17, 0.76),
        (0.151, 0.164, 0.82),
        (0.156, 0.169, 0.47),
        (0.183, 0.171, 1.03),
        (0.19, 0.153, 0.93),
        (0.143, 0.144, 0.28),
    ]
    .into_iter()
    .enumerate()
    {
        let rim: [_; 20] = std::array::from_fn(|i| {
            let a = TAU * i as f32 / 20.;
            let h = (a * 3. + 0.46).cos();
            at + Vec3::new(
                1.19 * a.cos() * r,
                y * (1. + 0.052 * h),
                0.849 * r * a.sin() + 0.014 * h,
            )
        });
        let dye =
            std::array::from_fn(|i| reed * light * if (i + j) % 2 == 0 { 1.16 } else { 0.71 });
        prev = Some(k.cambium(
            rim,
            Vec3::Y,
            if j == 8 { 1.63 } else { -0.11 },
            dye,
            |s| [0.051 + y * 1.91, 0.037 + s * 0.387],
            prev,
        ));
        if j == 9 {
            k.face(&rim.map(|p| p.to_array()), INK.to_array());
        }
    }
    cord(k, 12, Vec3::X, 0.014, reed * 1.13, |t| {
        let (s, c) = (t * std::f32::consts::PI).sin_cos();
        at + Vec3::new(-0.092 * s, 0.164 + 0.165 * s, 0.142 * c)
    });
    for (s, h) in [(-1., 0.206), (1., 0.193)] {
        let fish = at + Vec3::new(-0.021 * s, h, 0.061 * s);
        // Broad flanks taper to the tail, rising above the lip.
        let pt = |u: f32| fish + Vec3::new(s * u, 0.031 * (u * 7.).powi(2), 0.189 * u);
        for (a, b, ra, rb) in [
            (-0.157, -0.069, 0.013, 0.045),
            (-0.069, 0.044, 0.045, 0.035),
            (0.044, 0.146, 0.035, 0.008),
        ] {
            let dye = Vec3::new(0.241, 0.326, 0.299) * (0.81 + s * 0.15);
            // A few facets suffice at the width of a finger.
            let ring = |u, r| {
                std::array::from_fn::<_, 6, _>(|i| {
                    let a = TAU * i as f32 / 6.;
                    pt(u) + Vec3::new(0., a.cos() * r * 0.81, -a.sin() * r * s)
                })
            };
            join(k, ring(a, ra), ring(b, rb), dye);
        }
        let tail = pt(0.196);
        k.face(
            &[pt(0.119), tail + Vec3::Z * 0.038, tail - Vec3::Z * 0.04].map(|p| p.to_array()),
            OXIDE.to_array(),
        );
    }
}
