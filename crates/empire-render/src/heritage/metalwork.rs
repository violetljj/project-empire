//! Castings and carved mouldings. Profiles are swept in the local frame,
//! not through successive, intersecting boxes. The slight tonal changes at
//! each section separate a burnished lip from the recess underneath it.
use super::*;
use std::f32::consts::TAU;

fn course<const N: usize>(
    k: &mut Casting,
    a: [[f32; 3]; N],
    b: [[f32; 3]; N],
    stock: impl Fn(usize) -> Dye,
) {
    for i in 0..N {
        let j = (i + 1) % N;
        k.face(&[a[i], b[i], b[j], a[j]], stock(i));
    }
}

pub(super) fn plinth(k: &mut Casting, stone: Dye, trim: Dye) {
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
        (0.251, 0.197, 0.153, stone.tint(0.7)),
        (0.227, 0.166, 0.177, stone),
        (0.206, 0.149, 0.189, ASH),
        (0.198, 0.145, 0.296, stone),
        (0.211, 0.161, 0.306, trim),
        (0.214, 0.164, 0.32, trim.tint(0.73)),
        (0.238, 0.181, 0.35, stone.tint(0.74)),
        (0.238, 0.181, 0.373, stone),
        (0.222, 0.16, 0.388, stone),
    ] {
        let next = shape(w, z, y);
        course(k, previous, next, |i| {
            dye.tint(0.86 + 0.14 * (i as f32 * 1.67).cos())
        });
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

// Share the ring at each station. Parallel transport keeps the raised
// surfaces continuous, even on the back bend of a dolphin's neck.
pub(super) fn sweep<const N: usize>(
    k: &mut Casting,
    path: [[f32; 3]; N],
    radii: [f32; N],
    reference: Vec3,
    c: Dye,
) {
    let path = path.map(Vec3::from);
    k.cut(c, |mesh, dye| {
        let mut previous = None;
        let mut z = reference
            .cross((path[1] - path[0]).normalize_or(Vec3::Y))
            .normalize_or(Vec3::Z);
        for i in 0..N {
            let (a, b) = (i.saturating_sub(1), (i + 1).min(N - 1));
            let arc = path[b] - path[a];
            let tangent = arc.normalize_or(Vec3::Y);
            // Transport the cross section: no half turn as a bent casting
            // passes through the original reference axis.
            let x = tangent
                .cross(z)
                .normalize_or(tangent.any_orthonormal_vector());
            z = x.cross(tangent);
            let rim: [Vec3; 10] = std::array::from_fn(|j| {
                let (s, a) = (TAU * j as f32 / 10.).sin_cos();
                path[i] + radii[i] * (s * z + a * x)
            });
            let taper = (radii[a] - radii[b]) / arc.length().max(0.001);
            let swatch = |t| {
                [
                    0.042 + t * 0.33,
                    0.081 + 0.312 * (i as f32 / (N - 1) as f32),
                ]
            };
            previous =
                Some(mesh.cambium(rim, tangent, taper, [Vec3::from(dye); 10], swatch, previous));
            if i == 0 || i + 1 == N {
                let mut end = rim.map(|p| p.to_array());
                if i != 0 {
                    end.reverse();
                }
                mesh.face(&end, dye);
            }
        }
    });
}

pub(super) fn cuirass(k: &mut Casting, patina: Dye) {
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
        (0.614, 0.151, 0.102, 0.113, patina.tint(0.89)),
        (0.744, 0.096, 0.071, 0.055, patina.tint(0.64)),
        (0.755, 0.099, 0.078, 0., BRONZE),
        (0.777, 0.099, 0.078, 0., GOLD),
        (0.849, 0.116, 0.086, 0., BRONZE.tint(0.69)),
        (0.917, 0.143, 0.116, 0., BRONZE.tint(1.11)),
        (0.976, 0.122, 0.071, 0., patina),
        (0.992, 0.079, 0.065, 0., BRONZE),
    ] {
        let next = profile(y, w, d, bend);
        // Bright ribs on the cuirass, darker valleys at the skirt.
        course(k, prev, next, |i| {
            let t = (i as f32 + 0.5) * TAU / prev.len() as f32;
            let fold = if y < 0.75 {
                0.31 * (7. * t).sin()
            } else {
                0.11 * t.sin()
            };
            dye.tint(0.84 + fold + (2. * t).cos() * 0.067)
        });
        prev = next;
    }
    // Radiating folds fan out from the back of the mantle. Projected
    // widths stay inside the plinth even on the outermost folds.
    let cloak = |u: f32, t: f32| {
        let fall = 1. - t;
        let flute = (13.7 * u + 0.73 * fall + 0.41 * (6. * u).sin()).sin();
        let shift = 0.024 * fall * (3.3 * u + 0.91).sin();
        Vec3::new(
            u * (0.194 - 0.094 * t) + shift,
            0.429 + 0.545 * t + fall * (0.011 * flute + 0.063 * u * u),
            (-0.169 + 0.068 * u * u + 0.021 * flute) * (1. - 0.62 * t),
        )
    };
    for (lo, hi, steps, colour) in [(0., 0.036, 1, BRONZE), (0.036, 1., 4, patina)] {
        k.cut(colour, |k, c| {
            k.linen(22, steps, |i, j| {
                let u = i as f32 / 11. - 1.;
                let t = lo + (hi - lo) * (j as f32 / steps as f32);
                let light = 0.82 + 0.17 * t - 0.11 * (13.7 * u + 0.6).sin();
                (cloak(u, t), Vec3::from(c) * light)
            });
        });
    }
}

pub(super) fn escutcheon(k: &mut Casting, patina: Dye) {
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
            let field = patina.tint(0.58 + 0.43 * h - 0.18 * a.abs());
            k.face(
                &[point(a, l), point(b, l), point(b, h), point(a, h)],
                if rim { GOLD } else { field },
            );
        }
    }
    // Echo the tower and sally port of the large banner. Follow the
    // curved shield so the badge sits on the casting, not in front of it.
    let crest = |u, v: f32| {
        let mut p = point(u, v);
        p[2] += 0.005;
        p
    };
    for i in 0..5 {
        let a = i as f32 * 0.206 - 0.515;
        let b = a + 0.206;
        let top = if i % 2 == 0 { 0.785 } else { 0.704 };
        let gate = |j| match j {
            2 | 3 => 0.561,
            _ => 0.407,
        };
        k.face(
            &[
                crest(a, gate(i)),
                crest(b, gate(i + 1)),
                crest(b, top),
                crest(a, top),
            ],
            GOLD,
        );
    }
}
