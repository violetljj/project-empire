//! Castings and carved mouldings. Profiles are swept in the local frame,
//! not through successive, intersecting boxes. The slight tonal changes at
//! each section separate a burnished lip from the recess underneath it.
use super::*;
use std::f32::consts::TAU;

fn course<const N: usize>(k: &mut Kit, a: [[f32; 3]; N], b: [[f32; 3]; N], c: Dye) {
    for i in 0..N {
        let j = (i + 1) % N;
        k.face(&[a[i], b[i], b[j], a[j]], c);
    }
}

pub(super) fn plinth(k: &mut Kit, stone: Dye, trim: Dye) {
    let shape = |w: f32, z: f32, y: f32| {
        let b = w * 0.146;
        [
            [w - b, y, z],
            [-w + b, y, z],
            [-w, y, z - b],
            [-w, y, -z + b],
            [-w + b, y, -z],
            [w - b, y, -z],
            [w, y, -z + b],
            [w, y, z - b],
        ]
    };
    let mut previous = shape(0.268, 0.214, -0.039);
    for (w, z, y, dye) in [
        (0.268, 0.214, 0.096, ASH),
        (0.244, 0.192, 0.13, stone),
        (0.251, 0.197, 0.153, stone.map(|v| v * 0.7)),
        (0.227, 0.166, 0.177, stone),
        (0.206, 0.149, 0.189, ASH),
        (0.198, 0.145, 0.296, stone),
        (0.211, 0.161, 0.306, trim),
        (0.214, 0.164, 0.32, trim.map(|v| v * 0.73)),
        (0.238, 0.181, 0.35, stone.map(|v| v * 0.74)),
        (0.238, 0.181, 0.373, stone),
        (0.222, 0.16, 0.388, stone),
    ] {
        let next = shape(w, z, y);
        course(k, previous, next, dye);
        previous = next;
    }
    previous.reverse();
    k.face(&previous, stone);
    for x in [-0.117, 0., 0.117] {
        let pts = [
            [x - 0.045, 0.249, 0.148],
            [x, 0.202, 0.149],
            [x + 0.045, 0.249, 0.148],
            [x, 0.289, 0.148],
        ];
        for i in 0..4 {
            k.face(&[pts[i], pts[(i + 1) % 4], [x, 0.247, 0.173]], trim);
        }
    }
}

// Smoothly pivot the section at each bend. The reference is kept constant
// for the whole curve, so sides cannot swap places at a steep tangent.
pub(super) fn sweep<const N: usize>(
    k: &mut Kit,
    path: [[f32; 3]; N],
    radii: [f32; N],
    reference: Vec3,
    c: Dye,
) {
    let path = path.map(Vec3::from);
    let profile = |i: usize| -> [[f32; 3]; 10] {
        let tangent = (path[(i + 1).min(N - 1)] - path[i.saturating_sub(1)]).normalize_or(Vec3::Y);
        let z = reference.cross(tangent).normalize_or(Vec3::Z);
        let x = tangent.cross(z);
        std::array::from_fn(|j| {
            let (s, a) = (TAU * j as f32 / 10.).sin_cos();
            (path[i] + radii[i] * (s * z + a * x)).to_array()
        })
    };
    let mut previous = profile(0);
    k.face(&previous, c);
    for i in 1..N {
        let next = profile(i);
        course(k, previous, next, c);
        previous = next;
    }
    previous.reverse();
    k.face(&previous, c);
}

pub(super) fn cuirass(k: &mut Kit, patina: Dye) {
    let profile = |y: f32, w: f32, d: f32, pleat: f32| -> [[f32; 3]; 24] {
        std::array::from_fn(|i| {
            let a = TAU * i as f32 / 24.;
            let (s, c) = a.sin_cos();
            let fold = (a * 7.).sin() * pleat;
            [
                c * w * (1. + fold),
                y + 0.019 * s * pleat,
                s * d * (1. + fold),
            ]
        })
    };
    let mut prev = profile(0.566, 0.153, 0.103, 0.117);
    for (y, w, d, bend, dye) in [
        (0.59, 0.153, 0.103, 0.117, BRONZE),
        (0.744, 0.096, 0.071, 0.055, patina),
        (0.755, 0.099, 0.078, 0., BRONZE),
        (0.777, 0.099, 0.078, 0., GOLD),
        (0.849, 0.116, 0.086, 0., patina),
        (0.917, 0.143, 0.116, 0., patina),
        (0.976, 0.122, 0.071, 0., patina),
        (0.992, 0.079, 0.065, 0., BRONZE),
    ] {
        let next = profile(y, w, d, bend);
        course(k, prev, next, dye);
        prev = next;
    }
    // Radiating folds fan out from the back of the mantle. Projected
    // widths stay inside the plinth even on the outermost folds.
    let drop = |i: usize, t: f32| {
        let u = i as f32 / 8. - 1.;
        let flute = (i as f32 * 2.62).sin();
        [
            u * (0.181 - 0.083 * t),
            0.461 + 0.505 * t + (1. - t) * (0.014 * flute + 0.049 * u * u),
            (-0.162 + 0.061 * u * u + 0.03 * flute) * (1. - 0.64 * t),
        ]
    };
    for i in 0..16 {
        for (a, b, dye) in [
            (0., 0.043, BRONZE),
            (0.043, 0.59, patina),
            (0.59, 1., patina),
        ] {
            k.face(
                &[drop(i, a), drop(i, b), drop(i + 1, b), drop(i + 1, a)],
                dye,
            );
        }
    }
}

pub(super) fn escutcheon(k: &mut Kit, patina: Dye) {
    let point = |u: f32, h: f32| {
        let w = 0.143 * (1. - (1. - h).powi(4));
        [
            0.106 + u * w,
            0.555 + h * 0.401 - 0.019 * h * u.abs(),
            0.195 - w * 0.451 * u * u,
        ]
    };
    let heights = [0., 0.16, 0.36, 0.62, 0.94, 1.];
    for i in 0..10 {
        let a = i as f32 / 5. - 1.;
        let b = a + 0.2;
        for pair in heights.windows(2) {
            let (l, h) = (pair[0], pair[1]);
            let rim = i == 0 || i == 9 || l > 0.9 || h < 0.2;
            k.face(
                &[point(a, l), point(b, l), point(b, h), point(a, h)],
                if rim { GOLD } else { patina },
            );
        }
    }
    let top = [0.106, 0.866, 0.203];
    let low = [0.106, 0.688, 0.203];
    for side in [-1., 1.] {
        let outer = [0.106 + side * 0.066, 0.788, 0.189];
        let eye = [0.106, 0.796, 0.224];
        k.face(&[top, eye, outer], GOLD);
        k.face(&[low, eye, outer], BRONZE);
    }
}
