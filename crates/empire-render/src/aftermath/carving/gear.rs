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
        // A leather loop cut short, held by two bindings. A long flat
        // pennon here read as another company flag on a fallen knight.
        for x in [0.247, 0.332] {
            let z = (0.244 - x) * 0.355 + 0.039;
            k.beam(
                [x, 0.046, z],
                [x + 0.012, 0.046, z - 0.004],
                0.068,
                0.067,
                GOLD,
            );
        }
        let knot = [
            [0.284, 0.064, 0.031],
            [0.282, 0.061, 0.083],
            [0.309, 0.038, 0.109],
            [0.294, 0.017, 0.143],
            [0.253, 0.013, 0.164],
            [0.238, 0.016, 0.183],
        ];
        for seg in knot.windows(2) {
            k.beam(seg[0], seg[1], 0.028, 0.014, dye);
        }
    }
}

pub(super) fn shield(k: &mut Kit, dye: Rgb) {
    scuff(k, [-0.044, -0.017], 0.283, 0.86, DARK);
    // One continuous rim, including the raw ends of the two split
    // planks. The boss nestles among the fibres, not upright on a plinth.
    const N: usize = 32;
    let edge = |i: usize| match i % N {
        0 => 0.144,
        1 => 0.207,
        2 => 0.153,
        3 => 0.197,
        31 => 0.178,
        _ => 0.268,
    };
    let point = |i: usize, band: usize| {
        let t = TAU * (i % N) as f32 / N as f32 + 0.49;
        let r = edge(i);
        let (radius, h) = [
            (0.072, 0.091),
            (0.117, 0.082),
            (r - 0.029, 0.049),
            (r - 0.023, 0.054),
            (r - 0.006, 0.054),
            (r, 0.046),
            (r, 0.023),
        ][band];
        let lift = (0.061 * t.sin() + 0.049 * t.cos()) * radius;
        [radius * t.cos() - 0.05, h + lift, radius * t.sin()]
    };
    for i in 0..N {
        let wet = 0.83 + 0.1 * (i as f32 * 0.93).sin();
        let broken = edge(i) < 0.26 || edge(i + 1) < 0.26;
        let band = if broken { SPLIT } else { GOLD };
        let face = dye.map(|v| v * wet);
        let lip = if broken { WOOD } else { IRON };
        for (j, tone) in [DARK, face, lip, band, lip, WOOD].into_iter().enumerate() {
            k.face(
                &[
                    point(i, j),
                    point(i + 1, j),
                    point(i + 1, j + 1),
                    point(i, j + 1),
                ],
                tone,
            );
        }
        if i % 4 == 0 && !broken {
            k.dome(point(i, 3), 0.008, 0.006, 6, EDGE);
        }
    }
    k.drum([-0.05, 0.072, 0.], 0.098, 0.096, 0.022, 16, IRON);
    k.drum([-0.05, 0.094, 0.], 0.087, 0.084, 0.006, 16, GOLD);
    k.dome([-0.05, 0.1, 0.], 0.074, 0.034, 16, STEEL);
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
