//! Turned oak, striped canvas and baskets of produce. Local +Z faces the lane.
use super::Job;
use crate::architecture::Kit;
use std::f32::consts::TAU;
type C = [f32; 3];
const OAK: C = [0.215, 0.090, 0.036];
const END: C = [0.433, 0.244, 0.098];
const WICKER: C = [0.555, 0.325, 0.126];
const WHITE: C = [0.865, 0.706, 0.411];
const DARK: C = [0.061, 0.036, 0.023];
const SILK: [C; 8] = [
    [0.056, 0.183, 0.312],
    [0.57, 0.078, 0.026],
    [0.031, 0.28, 0.272],
    [0.258, 0.079, 0.027],
    [0.048, 0.32, 0.357],
    [0.67, 0.211, 0.036],
    [0.316, 0.046, 0.164],
    [0.605, 0.161, 0.038],
];
const GOODS: [C; 4] = [
    [0.730, 0.050, 0.012],
    [0.415, 0.567, 0.056],
    [0.965, 0.407, 0.020],
    [0.233, 0.073, 0.213],
];

fn basket(k: &mut Kit, x: f32, z: f32, y: f32, r: f32, fruit: C) {
    k.drum([x, y, z], r * 0.73, r, r * 0.73, 11, OAK);
    for i in 0..4 {
        let s = i as f32 / 4.;
        let w = r * (0.8 + s * 0.27);
        k.drum(
            [x, y + r * (0.11 + s * 0.75), z],
            w,
            w,
            r * 0.09,
            11,
            if i == 3 { WICKER } else { END },
        );
    }
    for i in 0..17 {
        let (u, v) = (TAU * i as f32 / 17.).sin_cos();
        let side = |w: f32, h: f32| [x + u * r * w, y + r * h, z + v * r * w];
        k.beam(side(0.74, 0.04), side(1.01, 0.746), 0.007, 0.006, WICKER);
    }
    for i in 0..8 {
        let (a, b) = (TAU * i as f32 / 7.).sin_cos();
        let q = if i == 7 { 0. } else { r * 0.63 };
        k.dome(
            [
                x + a * q,
                y + r * if i == 7 { 0.88 } else { 0.73 },
                z + b * q,
            ],
            0.31 * r,
            r * 0.35,
            8,
            fruit.map(|v| v * (0.83 + 0.17 * a)),
        );
    }
}

fn booth(k: &mut Kit, x: f32, dye: C) {
    for sign in [-1., 1.] {
        let p = x + sign * 0.47;
        k.boxed([p, 0.535, -0.32], [0.049, 1.16, 0.05], OAK);
        k.boxed([p, 0.661, -0.305], [0.074, 0.036, 0.075], END);
        k.beam([p, 0.61, -0.32], [p, 0.926, 0.085], 0.035, 0.031, OAK);
        for z in [0.067, 0.317] {
            k.boxed([p, 0.136, z], [0.056, 0.36, 0.055], OAK);
        }
    }
    for i in 0..3 {
        k.boxed(
            [x, 0.309, 0.072 + i as f32 * 0.113],
            [1.105, 0.039, 0.109],
            END,
        );
    }
    for i in 0..4 {
        k.boxed(
            [x, 0.067 + 0.061 * i as f32, 0.319],
            [1.016, 0.055, 0.036],
            if i == 3 { END } else { OAK },
        );
    }
    k.boxed([x, 1.025, -0.313], [1.164, 0.052, 0.054], DARK);
    k.boxed([x, 0.958, 0.156], [1.125, 0.037, 0.039], OAK);
    // Shallow, concave lengths of pieced linen. A lifted front lip leaves faces visible.
    for i in 0..9 {
        let a = x - 0.567 + 0.126 * i as f32;
        let c = if i % 2 == 0 { dye } else { WHITE };
        let hem = |u: f32, t: f32| {
            [
                u,
                1.075
                    - 0.095 * t
                    - 0.055 * (t * std::f32::consts::PI).sin()
                    - 0.03 * (1. - ((u - x) / 0.57).powi(2)),
                -0.414 + 0.636 * t,
            ]
        };
        for j in 0..5 {
            let v = j as f32 * 0.2;
            k.face(
                &[
                    hem(a, v),
                    hem(a, v + 0.2),
                    hem(a + 0.126, v + 0.2),
                    hem(a + 0.126, v),
                ],
                c,
            );
        }
        let [_, y, z] = hem(a, 1.);
        k.face(
            &[
                hem(a, 1.),
                [a, y - 0.061, z + 0.015],
                [a + 0.063, y - 0.103, z + 0.018],
                [a + 0.126, y - 0.06, z + 0.015],
                hem(a + 0.126, 1.),
            ],
            c,
        );
    }
    // A knotted braid of dry bulbs and a hanging brass scale frame
    // the stall. They hang from the front beam, not the fabric.
    for sign in [-1., 1.] {
        let p = x + sign * 0.456;
        k.beam([p, 0.958, 0.156], [p, 0.774, 0.156], 0.009, 0.009, END);
        for j in 0..4 {
            let v = 0.88 + j as f32 * 0.02;
            k.drum([p, v, -0.32], 0.042, 0.04, 0.015, 8, WICKER);
        }
        if sign < 0. {
            for j in 0..10 {
                let a = j as f32 * 2.4;
                let at = [
                    p + a.cos() * 0.028,
                    0.837 - 0.022 * j as f32,
                    0.156 + a.sin() * 0.029,
                ];
                k.drum(at, 0.013, 0.024, 0.019, 7, WHITE);
                k.dome([at[0], at[1] + 0.019, at[2]], 0.025, 0.031, 7, WHITE);
            }
        } else {
            k.beam(
                [p - 0.156, 0.747, 0.156],
                [p + 0.088, 0.786, 0.156],
                0.016,
                0.019,
                WICKER,
            );
            k.drum([p + 0.077, 0.695, 0.156], 0.027, 0.011, 0.093, 8, DARK);
            for i in 0..3 {
                let (a, b) = (TAU * i as f32 / 3.).sin_cos();
                k.beam(
                    [p - 0.156, 0.747, 0.156],
                    [p - 0.156 + a * 0.083, 0.576, 0.156 + b * 0.083],
                    0.005,
                    0.004,
                    END,
                );
            }
            k.drum([p - 0.156, 0.548, 0.156], 0.04, 0.09, 0.029, 14, WICKER);
            k.drum([p - 0.156, 0.577, 0.156], 0.082, 0.082, 0.003, 14, OAK);
        }
    }
    for (i, &c) in GOODS.iter().enumerate() {
        basket(k, x - 0.396 + i as f32 * 0.264, 0.223, 0.33, 0.118, c);
    }
    k.boxed([x - 0.274, 0.188, 0.355], [0.27, 0.28, 0.009], dye);
    k.boxed([x - 0.274, 0.087, 0.364], [0.27, 0.017, 0.007], WHITE);
}

fn forge(k: &mut Kit) {
    let steel = [0.143, 0.154, 0.155];
    k.drum([0., -0.048, 0.13], 0.131, 0.115, 0.242, 11, OAK);
    k.drum([0., 0.125, 0.13], 0.124, 0.124, 0.034, 11, DARK);
    k.taper([0., 0.187, 0.13], [0.23, 0.16], [0.11, 0.091], 0.073, steel);
    k.taper(
        [0., 0.256, 0.13],
        [0.154, 0.112],
        [0.33, 0.14],
        0.071,
        steel,
    );
    // Forged horn, burnished face, hardy hole and a hot blank.
    for i in 0..12 {
        let horn = |i: i32, t: f32| {
            let (s, c) = (TAU * i as f32 / 12.).sin_cos();
            [
                0.146 + 0.132 * t,
                0.289 + 0.027 * t + s * 0.037 * (1. - t),
                0.13 + c * 0.058 * (1. - t),
            ]
        };
        k.face(&[horn(i, 0.), horn(i + 1, 0.), horn(i, 1.)], steel);
    }
    k.boxed(
        [0., 0.328, 0.13],
        [0.337, 0.013, 0.141],
        [0.28, 0.296, 0.317],
    );
    k.boxed([-0.113, 0.335, 0.13], [0.032, 0.002, 0.031], DARK);
    k.beam(
        [-0.205, 0.349, 0.083],
        [0.024, 0.349, 0.142],
        0.021,
        0.029,
        [0.71, 0.121, 0.025],
    );
    k.beam(
        [-0.036, 0.35, 0.128],
        [0.104, 0.35, 0.16],
        0.024,
        0.03,
        [3.25, 0.624, 0.03],
    );
    let brick = [
        [0.162, 0.081, 0.041],
        [0.21, 0.127, 0.078],
        [0.086, 0.069, 0.054],
        [0.164, 0.093, 0.065],
    ];
    k.boxed([-0.415, 0.154, -0.092], [0.307, 0.356, 0.382], DARK);
    for j in 0..6 {
        for i in 0..3 {
            let width = if j % 2 == 0 { 0.108 } else { 0.083 };
            let x = -0.415 + (i as f32 - 1.) * width;
            let y = 0.03 + j as f32 * 0.067;
            k.boxed(
                [x, y, 0.068],
                [width - 0.005, 0.061, 0.085],
                brick[(j * 7 + i) % 4],
            );
            for sign in [-1., 1.] {
                k.boxed(
                    [-0.415 + sign * 0.136, y, -0.144 + 0.108 * (i as f32 - 1.)],
                    [0.063, 0.061, 0.101],
                    brick[(j * 3 + i + 1) % 4],
                );
            }
        }
    }
    k.drum([-0.415, 0.33, -0.092], 0.14, 0.162, 0.04, 15, DARK);
    for i in 0..22 {
        let (s, c) = (TAU * i as f32 / 22.).sin_cos();
        k.dome(
            [-0.415 + s * 0.125, 0.368, -0.092 + c * 0.131],
            0.031,
            0.033 + 0.011 * s,
            6,
            [0.03, 0.024, 0.02],
        );
    }
    for i in 0..14 {
        let t = i as f32 * 2.4;
        let q = (i % 5) as f32 * 0.026;
        let hot = if i % 3 == 0 {
            [2.6, 0.431, 0.031]
        } else {
            [0.48, 0.067, 0.022]
        };
        k.dome(
            [-0.415 + t.cos() * q, 0.37, -0.092 + t.sin() * q],
            0.044,
            0.052,
            5,
            hot,
        );
    }
    for (y, r) in [(0.037, 0.116), (0.16, 0.136)] {
        k.drum([0.396, y, 0.1], r, r + 0.004, 0.019, 14, steel);
    }
    for i in 0..14 {
        let (s, c) = (TAU * i as f32 / 14.).sin_cos();
        k.beam(
            [0.396 + s * 0.094, -0.04, 0.1 + c * 0.094],
            [0.396 + s * 0.127, 0.217, 0.1 + c * 0.127],
            0.016,
            0.022,
            END,
        );
    }
    k.drum([0.396, -0.04, 0.1], 0.1, 0.133, 0.23, 14, OAK);
    k.drum(
        [0.396, 0.20, 0.1],
        0.122,
        0.122,
        0.005,
        10,
        [0.059, 0.111, 0.126],
    );
}

// Leave the middle strip clear for the return trip. The empty basket
// dips into the low hamper at x = 1.23 when the porter bends down.
fn loading_bay(k: &mut Kit) {
    basket(k, 1.225, 0.03, 0., 0.131, GOODS[1]);
    basket(k, 1.186, 0.343, 0., 0.145, GOODS[2]);
    let x = 1.08;
    let z = -0.297;
    for a in [-1., 1.] {
        for b in [-1., 1.] {
            k.boxed(
                [x + 0.203 * a, 0.125, z + 0.131 * b],
                [0.029, 0.25, 0.029],
                OAK,
            );
        }
        for i in 0..3 {
            let y = 0.04 + i as f32 * 0.081;
            let c = if i == 1 { WICKER } else { END };
            k.boxed([x, y, z + 0.153 * a], [0.45, 0.068, 0.018], c);
            k.boxed([x + 0.224 * a, y, z], [0.018, 0.068, 0.295], c);
        }
    }
    k.boxed([x, 0.177, z], [0.421, 0.037, 0.265], DARK);
    for i in 0..15 {
        let at = [
            x + (i % 5) as f32 * 0.08 - 0.16,
            0.207,
            z + (i / 5) as f32 * 0.084 - 0.084,
        ];
        k.dome(at, 0.044, 0.053, 9, GOODS[if i % 4 == 0 { 2 } else { 0 }]);
    }
}

pub(super) fn build(k: &mut Kit, job: Job, style: u8, extra: bool) {
    match job {
        Job::Anvil => forge(k),
        Job::Stand => booth(k, 0., SILK[style as usize]),
        Job::Fair => {
            booth(k, -0.80, SILK[style as usize]);
            loading_bay(k);
        }
        Job::Stores => {
            basket(k, -0.895, 0.03, 0., 0.169, GOODS[1]);
            basket(k, 0.875, 0.03, 0., 0.154, GOODS[2]);
        }
        _ => {}
    }
    if extra {
        for (i, c) in GOODS.iter().take(3).enumerate() {
            basket(
                k,
                if job == Job::Stand { 0.36 } else { 0.45 } + 0.181 * (i as f32 - 1.),
                -0.281,
                0.,
                0.087,
                *c,
            );
        }
    }
}
pub(super) fn sparks(k: &mut Kit, frame: u8) {
    let t = (frame + 1) as f32 * 0.115;
    for i in 0..9 {
        let a = i as f32 * 2.4;
        let v = (i % 4) as f32 * 0.131 + 0.427;
        let at = |t: f32| {
            [
                0.38 * t * a.cos(),
                0.36 + v * t - 0.642 * t * t,
                0.29 + t * 0.23 * a.sin(),
            ]
        };
        k.beam(at(t), at(t - 0.065), 0.008, 0.008, [3.2, 1.105, 0.142]);
    }
}
