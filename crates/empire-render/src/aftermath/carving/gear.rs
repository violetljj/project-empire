use super::*;

// The two halves no longer share an axis; pale torn fibres project from
// the split. The lance's recognition knot stays on the long fragment.
pub(super) fn pike(k: &mut Kit, dye: Rgb, mounted: bool) {
    scuff(k, [-0.10, -0.025], 0.32, 0.31, DARK);
    let staff = if mounted { 0.052 } else { 0.035 };
    k.beam(
        [-0.63, 0.025, -0.16],
        [-0.09, 0.071, 0.022],
        staff,
        staff,
        WOOD,
    );
    k.beam(
        [-0.49, 0.04, -0.113],
        [-0.35, 0.05, -0.069],
        staff * 1.24,
        staff * 1.24,
        DARK,
    );
    k.beam(
        [-0.108, 0.078, 0.018],
        [-0.016, 0.09, 0.047],
        0.014,
        0.015,
        SPLIT,
    );
    k.beam(
        [-0.18, 0.025, 0.189],
        [0.409, 0.041, -0.023],
        staff,
        staff,
        SPLIT,
    );
    k.beam(
        [0.241, 0.04, 0.039],
        [0.379, 0.048, -0.013],
        0.06,
        0.062,
        dye,
    );
    k.beam(
        [0.356, 0.044, 0.002],
        [0.484, 0.049, -0.05],
        0.055,
        0.054,
        IRON,
    );
    let leaf = [
        [0.41, 0.05, -0.021],
        [0.482, 0.053, -0.12],
        [0.667, 0.032, -0.12],
        [0.53, 0.05, 0.026],
    ];
    for i in 0..4 {
        k.face(
            &[leaf[(i + 1) % 4], leaf[i], [0.517, 0.087, -0.064]],
            if i < 2 { STEEL } else { EDGE },
        );
    }
    if mounted {
        k.face(
            &[
                [0.295, 0.068, 0.017],
                [0.359, 0.063, -0.012],
                [0.332, 0.055, 0.171],
                [0.194, 0.021, 0.235],
            ],
            dye,
        );
        k.face(
            &[
                [0.332, 0.055, 0.171],
                [0.401, 0.01, 0.295],
                [0.257, 0.016, 0.243],
                [0.194, 0.021, 0.235],
            ],
            dye.map(|v| v * 0.69),
        );
        for x in [-0.31, -0.16] {
            k.dome([x, 0.007, -0.22], 0.076, 0.043, 6, EARTH);
        }
    }
}

pub(super) fn shield(k: &mut Kit, dye: Rgb) {
    scuff(k, [-0.024, 0.], 0.345, 0.89, DARK);
    // Convex painted timber roundel missing a bite through two planks.
    // Twin brass bands and the forged boss remain legible at town zoom.
    let p = |i: usize, r: f32, h: f32| {
        let t = TAU * i as f32 / 22. + 0.62;
        [
            r * t.cos() - 0.05,
            h + (t.sin() * 0.13 + t.cos() * 0.096) * r,
            r * t.sin(),
        ]
    };
    for i in 0..22 {
        let radius = match i {
            0 | 1 => 0.142,
            2 => 0.205,
            21 => 0.181,
            _ => 0.268,
        };
        let rim = if radius > 0.26 { GOLD } else { SPLIT };
        let segment = |k: &mut Kit, r1, h1, r2, h2, ink| {
            k.face(
                &[
                    p(i, r1, h1),
                    p(i + 1, r1, h1),
                    p(i + 1, r2, h2),
                    p(i, r2, h2),
                ],
                ink,
            )
        };
        segment(
            k,
            0.074,
            0.132,
            radius - 0.022,
            0.086,
            if matches!(i, 3 | 4 | 14 | 15) {
                EDGE
            } else {
                dye.map(|v| v * (0.78 + 0.1 * (i % 4) as f32))
            },
        );
        segment(k, radius - 0.022, 0.086, radius, 0.088, rim);
        segment(k, radius, 0.088, radius, 0.044, WOOD);
        if i % 3 == 0 && radius > 0.26 {
            k.dome(p(i, 0.241, 0.09), 0.012, 0.01, 5, EDGE);
        }
    }
    k.drum([-0.05, 0.108, 0.], 0.103, 0.094, 0.03, 12, IRON);
    k.dome([-0.05, 0.135, 0.], 0.076, 0.06, 12, STEEL);
    for i in 0..3 {
        let z = i as f32 * 0.066;
        k.beam(
            [0.149 + z * 0.5, 0.028, z],
            [0.396 - z, 0.018, z + 0.114],
            0.045 - i as f32 * 0.009,
            0.024,
            if i == 0 { dye } else { SPLIT },
        );
    }
}

pub(super) fn colours(k: &mut Kit, dye: Rgb) {
    scuff(k, [-0.04, 0.05], 0.487, 0.54, DARK);
    k.beam(
        [-0.78, 0.03, -0.167],
        [0.72, 0.14, -0.14],
        0.052,
        0.052,
        WOOD,
    );
    k.beam(
        [-0.79, 0.04, -0.174],
        [-0.85, 0.053, -0.183],
        0.014,
        0.017,
        SPLIT,
    );
    k.beam(
        [0.598, 0.131, -0.14],
        [0.754, 0.14, -0.14],
        0.077,
        0.077,
        GOLD,
    );
    k.face(
        &[
            [0.68, 0.175, -0.14],
            [0.763, 0.251, -0.138],
            [0.864, 0.136, -0.161],
            [0.752, 0.061, -0.142],
        ],
        GOLD,
    );
    // A folded hem under the pole, then a diagonal gather fanning into
    // three torn tongues. Narrow raised piping, never a floating map icon.
    let offsets = [
        0.089, 0.022, 0.071, 0.11, 0.046, 0.078, 0.015, 0.02, 0.068, 0.037, 0.054,
    ];
    let hem = [
        0.105, 0.23, 0.25, 0.223, 0.092, 0.205, 0.292, 0.207, 0.085, 0.24, 0.185,
    ];
    let fold = |i: usize, j: usize| {
        let v = [0., 0.085, 0.44, 0.553, 0.75, 1.][j];
        let h = (0.082 + i as f32 * 0.006) * (1. - v)
            + offsets[i] * v
            + 0.034 * (v * std::f32::consts::PI + i as f32 * 0.83).sin();
        [
            -0.25 + 0.082 * i as f32 - 0.17 * v,
            h.max(0.017),
            -0.137 + (hem[i] + 0.137) * v * 1.35,
        ]
    };
    for i in 0..10 {
        for j in 0..5 {
            let tone = if j == 0 || i == 9 {
                GOLD
            } else if j == 2 || i == 5 {
                EDGE
            } else {
                dye
            };
            k.face(
                &[
                    fold(i, j),
                    fold(i, j + 1),
                    fold(i + 1, j + 1),
                    fold(i + 1, j),
                ],
                tone.map(|v| v * (0.73 + 0.07 * (i % 4) as f32)),
            );
        }
    }
    for x in [-0.23, 0.14, 0.54] {
        k.beam(
            [x, 0.093 + 0.07 * x, -0.157],
            [x + 0.036, 0.098 + 0.07 * x, -0.152],
            0.078,
            0.072,
            EDGE,
        );
    }
}

pub(super) fn bow(k: &mut Kit) {
    // A torn leather quiver lies across the lower horn. The second limb
    // has twisted out of plane; its silk string curls into the grass.
    scuff(k, [0.046, 0.054], 0.264, 0.42, DARK);
    let grip = [0.022, 0.014, 0.009];
    let limb = |i: i32| {
        let t = i as f32 / 14.;
        [
            0.422 * t,
            0.051 - 0.019 * t + 0.019 * (4. * t).sin(),
            0.24 * t * t - 0.098 - 0.042 * (t * 6.1).cos(),
        ]
    };
    for i in -14..14 {
        let w = 0.012 + 0.019 * (1. - (i as f32 / 14.).abs());
        let a = limb(i);
        let b = limb(i + 1);
        let ink = match i.abs() {
            0..=2 => grip,
            3 | 11 => GOLD,
            12.. => DARK,
            _ => WOOD,
        };
        k.beam(a, b, w, 0.025, ink);
        if i.abs() > 3 {
            let raised = |p: P| [p[0], p[1] + 0.011, p[2] - 0.005];
            k.beam(raised(a), raised(b), 0.005, 0.007, SPLIT);
        }
    }
    for sign in [-1., 1.] {
        let point = |i: i32| {
            let v = i as f32 / 8.;
            [
                sign * (0.422 - 0.315 * v),
                0.05 * (1. - v) + 0.009,
                0.1 + 0.034 * v + 0.038 * (4.7 * v).sin(),
            ]
        };
        for i in 0..8 {
            k.beam(point(i), point(i + 1), 0.005, 0.005, SPLIT);
        }
    }
    let tube = |u: f32, h: f32| [318. / 1000. - 0.312 * u, 0.06 + h, 0.126 - 0.102 * u];
    k.beam(
        tube(0., 0.),
        tube(1., 0.),
        0.107,
        0.104,
        [0.113, 0.043, 0.018],
    );
    for u in [0., 0.113, 0.867, 0.971] {
        k.beam(
            tube(u, 0.),
            tube(u + 0.044, 0.),
            0.116,
            0.112,
            if u > 0.9 { GOLD } else { DARK },
        );
    }
    k.beam(tube(0.17, 0.054), tube(0.82, 0.054), 0.011, 0.009, WOOD);
    for (x, z, h) in [
        (-0.28, 0.051, 0.048),
        (-0.23, -0.021, 0.076),
        (-0.329, -0.099, 0.078),
    ] {
        arrow(k, tube(0.61, 0.), [x, h, z]);
    }
}
pub(super) fn musket(k: &mut Kit) {
    scuff(k, [0.036, 0.], 0.46, 0.2, DARK);
    k.beam(
        [-0.511, 0.05, 0.024],
        [0.125, 0.054, 0.],
        0.086,
        0.076,
        WOOD,
    );
    k.beam(
        [-0.538, 0.05, 0.059],
        [-0.34, 0.054, 0.042],
        0.111,
        0.097,
        DARK,
    );
    k.beam(
        [-0.183, 0.096, 0.],
        [0.556, 0.077, -0.02],
        0.058,
        0.061,
        IRON,
    );
    for x in [0.07, 0.34, 0.53] {
        k.beam(
            [x - 0.017, 0.094 - 0.028 * x, -0.04 * x],
            [x + 0.015, 0.093 - 0.028 * x, -0.04 * x],
            0.073,
            0.072,
            GOLD,
        );
    }
    k.beam(
        [-0.153, 0.117, 0.033],
        [-0.189, 0.155, 0.067],
        0.02,
        0.023,
        GOLD,
    );
    k.drum([0.235, 0.018, 0.158], 0.055, 0.063, 0.128, 8, WOOD);
    k.drum([0.235, 0.143, 0.158], 0.064, 0.036, 0.036, 8, GOLD);
}
