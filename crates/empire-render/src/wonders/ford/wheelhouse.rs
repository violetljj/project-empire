//! An open grinding shed on short piles, not a playable building. Its dark
//! slate roof, lime panels and russet verge belong to the nearby hamlets.
use super::*;
use crate::architecture::Stock;

const LIME: Vec3 = Vec3::new(0.359, 0.288, 0.188);
const TILE: Vec3 = Vec3::new(0.067, 0.079, 0.082);
const END: Vec3 = Vec3::new(0.227, 0.086, 0.035);

pub(super) fn shed(k: &mut Kit, q: &Quay) {
    let p = Vec3::new;
    for s in [-1., 1.] {
        let x = 0.766 * s;
        for z in [0.239, 1.293] {
            let pier = p(x, 0., z);
            spindle(
                k,
                pier - 0.4 * Vec3::Y,
                pier + 0.204 * Vec3::Y,
                0.141,
                0.114,
                OXIDE * 0.51,
            );
            spindle(
                k,
                pier + 0.178 * Vec3::Y,
                pier + 0.31 * Vec3::Y,
                0.12,
                0.128,
                INK,
            );
            bar(k, p(x, 0.299, z), p(x, 1.698, z), 0.126, OAK);
            bar(k, p(x, 1.146, z), p(x * 0.54, 1.527, z), 0.073, CUT * 0.88);
            bar(k, p(x, 1.325, z), p(0.999 * s, 1.562, z), 0.077, CUT);
        }
        bar(k, p(x, 0.29, 0.099), p(x, 0.29, 1.444), 0.141, OAK);
        bar(k, p(x, 1.663, 0.064), p(x, 1.663, 1.473), 0.124, OAK);
        handwork::counter(k, s);
        // The shaft is seated below a wood-framed, recessed gable.
        let z = 0.765 + 0.542 * s;
        bar(k, p(-0.893, 0.307, z), p(0.893, 0.307, z), 0.133, CUT);
        bar(k, p(-0.966, 1.57, z), p(0.966, 1.57, z), 0.135, OAK);
        k.gable(
            [0., 1.617, z],
            1.792,
            0.077,
            0.641,
            (LIME * 0.82).to_array(),
        );
        for d in [-1., 1.] {
            let v = z + s * 0.062;
            bar(k, p(0., 2.237, v), p(d, 1.563, v), 0.081, CUT);
            bar(k, p(0., 1.57, v), p(d * 0.443, 1.981, v), 0.062, OAK);
            bar(k, p(d * 0.763, 1.533, v), p(d * 0.763, 1.783, v), 0.08, OAK);
        }
        bar(
            k,
            p(0., 1.547, z + s * 0.066),
            p(0., 2.263, z + s * 0.066),
            0.093,
            OAK,
        );
    }
    for i in 0..10 {
        let z = 0.181 + 0.134 * i as f32;
        k.boxed(
            [0., 0.388, z],
            [1.712, 0.069, 0.131],
            (CUT * (0.92 + 0.16 * (z * 31.).cos())).to_array(),
        );
    }
    q.stair(k, 0.411);
    for x in [-0.52, 0.52] {
        let stone = Vec3::new(0.245, 0.231, 0.186);
        k.boxed(
            [x, 0.984, 1.282],
            [0.43, 1.07, 0.077],
            (LIME * 0.72).to_array(),
        );
        bar(
            k,
            p(x * 0.55, 0.426, 1.31),
            p(x * 0.55, 1.524, 1.31),
            0.095,
            CUT,
        );
        // End-grain joist through the sill.
        ashlar(k, p(x, 0.435, 1.371), p(0.291, 0.172, 0.212), stone * 0.56);
    }
    // Grinding stones under a timber grain hopper. The drive shaft from
    // the wheel seats in the dark block underneath; keep the throat open.
    k.boxed(
        [0., 0.668, 0.782],
        [0.77, 0.491, 0.587],
        (OAK * 0.68).to_array(),
    );
    k.banded(
        p(0., 0.914, 0.782),
        16,
        &[
            (0., 0.334, OAK.to_array()),
            (0.039, 0.372, (LIME * 0.44).to_array()),
            (0.104, 0.372, INK.to_array()),
            (0.12, 0.363, (LIME * 0.57).to_array()),
            (0.186, 0.366, LIME.to_array()),
            (0.211, 0.334, (LIME * 0.67).to_array()),
        ],
        |dye| (dye != OAK.to_array()).then_some(Stock::Limestone),
    );
    k.taper(
        [0., 1.124, 0.782],
        [0.169, 0.181],
        [0.581, 0.589],
        0.33,
        CUT.to_array(),
    );
    k.boxed([0., 1.458, 0.782], [0.531, 0.012, 0.549], INK.to_array());
    roof(k);
}

fn roof(k: &mut Kit) {
    let p = Vec3::new;
    for s in [-1., 1.] {
        // A slight kick to the eaves, staggered joints and overlapping
        // courses. No separate material, entity, or alpha pass for slates.
        let at = |t: f32, z: f32| p(1.097 * s * t, 2.364 - 0.923 * t + 0.132 * t * t, z);
        for z in [0.04, 0.426, 0.796, 1.113, 1.466] {
            bar(
                k,
                at(0., z) - Vec3::Y * 0.07,
                at(1., z) - Vec3::Y * 0.115,
                0.094,
                OAK,
            );
        }
        let face = |k: &mut Kit, mut a: [Vec3; 4], dye: Vec3| {
            if s < 0. {
                a.reverse();
            }
            k.hewn(&a.map(|p| p.to_array()), dye.to_array());
        };
        // A straight chord between ridge and eave broke through the
        // kicked courses by more than the depth of a slate at mid-slope.
        for i in 0..3 {
            let u = i as f32 / 3.;
            let v = (i + 1) as f32 / 3.;
            let board = |t, z| at(t, z) - Vec3::Y * 0.022;
            face(
                k,
                [
                    board(u, -0.012),
                    board(u, 1.535),
                    board(v, 1.535),
                    board(v, -0.012),
                ],
                OAK * 0.4,
            );
        }
        for i in 0..6 {
            let t = i as f32 / 6.;
            let mut z = -0.023;
            for j in 0..9 {
                let seed = (i * 9 + j) as f32 * 13.713 + s;
                let w = if i % 2 == 1 && j == 0 { 0.096 } else { 0.208 };
                let end = (z + w + 0.017 * seed.cos()).min(1.543);
                let toe = t + 0.179 + 0.008 * (seed * 7.194).cos();
                let top = Vec3::Y * 0.009;
                let lip = Vec3::Y * (0.045 + 0.007 * seed.sin());
                let a = at(t, z) + top;
                let b = at(t, end) + top;
                let c = at(toe, end - 0.005) + lip;
                let d = at(toe - 0.007, z + 0.004) + lip;
                let slate = TILE.lerp(Vec3::new(0.092, 0.109, 0.089), (seed * 4.3).sin().max(0.));
                let colour = slate * (1.06 + 0.25 * seed.sin() + 0.12 * (seed * 2.87).cos());
                face(k, [a, b, c, d], colour);
                let fall = Vec3::Y * 0.067;
                face(k, [d, c, c - fall, d - fall], colour * 0.51);
                if (j + 3 * i) % 4 == 2 {
                    face(k, [c, b, b - fall, c - fall], colour * 0.64);
                }
                if end >= 1.54 {
                    break;
                }
                z = end;
            }
        }
        for z in [-0.021, 1.549] {
            let q = |t| at(t, z) + Vec3::Y * 0.023;
            bar(k, q(0.), q(0.58), 0.081, END * 0.78);
            bar(k, q(0.58), q(1.03), 0.077, END * 0.92);
        }
        bar(
            k,
            at(1., -0.023) - Vec3::Y * 0.032,
            at(1., 1.549) - Vec3::Y * 0.032,
            0.093,
            CUT,
        );
    }
    for i in 0..8 {
        let z = 0.195 * i as f32 - 0.035;
        spindle(
            k,
            p(0., 2.371, z),
            p(0., 2.371, z + 0.218),
            0.072,
            0.079,
            END * (0.81 + 0.147 * (i as f32 * 3.7).sin()),
        );
    }
}
