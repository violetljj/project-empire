//! The foremost plinth of each town. Keep a readable outline even where
//! the gilding is only one pixel across at the default camera.
use super::*;
use std::f32::consts::TAU;

pub(super) fn carve(k: &mut Kit, style: Tradition) {
    match style {
        Tradition::Aegis => warden(k),
        Tradition::Jade => watch_drum(k),
        Tradition::Steppe => wolf(k),
        Tradition::North => prow(k),
        Tradition::Oasis => fountain(k),
        Tradition::Sun => calendar(k),
        Tradition::Purple => dolphins(k),
        Tradition::Forge => clock(k),
    }
}

use super::metalwork::{plinth as socle, sweep};
fn warden(k: &mut Kit) {
    socle(k, MARBLE, BRONZE);
    let patina = [0.094, 0.239, 0.186];
    for s in [-1., 1.] {
        let x = 0.071 * s;
        sweep(
            k,
            [
                [x, 0.396, 0.103],
                [x, 0.412, 0.048],
                [x, 0.426, 0.],
                [x, 0.491, -0.009],
                [x, 0.541, 0.],
                [x * 0.8, 0.667, 0.],
            ],
            [0.016, 0.037, 0.043, 0.036, 0.047, 0.053],
            Vec3::X,
            patina,
        );
        let shoulder = [0.106 * s, 0.949, 0.];
        let elbow = [0.177 * s, 0.816, 0.047];
        let hand = if s < 0. {
            [-0.186, 0.935, 0.079]
        } else {
            [0.104, 0.848, 0.118]
        };
        sweep(
            k,
            [shoulder, [0.148 * s, 0.908, 0.], elbow, hand],
            [0.055, 0.05, 0.041, 0.036],
            Vec3::Z,
            patina,
        );
        k.dome(shoulder, 0.076, 0.057, 12, BRONZE);
        k.drum([0.106 * s, 0.927, 0.], 0.079, 0.077, 0.024, 12, GOLD);
        k.dome(hand, 0.039, 0.03, 10, BRONZE);
    }
    super::metalwork::cuirass(k, patina);
    k.drum([0., 0.963, 0.], 0.062, 0.079, 0.126, 12, BRONZE);
    k.drum([0., 1.081, 0.], 0.079, 0.084, 0.028, 12, IRON);
    k.dome([0., 1.106, 0.], 0.091, 0.103, 15, patina);
    k.drum([0., 1.105, 0.], 0.094, 0.09, 0.016, 15, GOLD);
    sweep(
        k,
        [
            [0., 1.027, 0.08],
            [0., 1.108, 0.095],
            [0., 1.18, 0.067],
            [0., 1.212, 0.],
            [0., 1.193, -0.063],
        ],
        [0.009, 0.013, 0.012, 0.014, 0.01],
        Vec3::X,
        GOLD,
    );
    k.drum([-0.186, 0.38, 0.079], 0.014, 0.015, 0.858, 9, GOLD);
    k.drum([-0.186, 1.23, 0.079], 0.046, 0., 0.166, 6, GOLD);
    super::metalwork::escutcheon(k, patina);
}
fn watch_drum(k: &mut Kit) {
    socle(k, ASH, RED);
    for side in [-1., 1.] {
        let x = side * 0.209;
        k.drum([x, 0.362, 0.], 0.041, 0.032, 0.753, 10, RED);
        for h in [0.43, 0.931, 1.062] {
            k.drum([x, h, 0.], 0.051, 0.046, 0.035, 10, GOLD);
        }
        for end in [-1., 1.] {
            let z = end * 0.181;
            k.face(
                &[
                    [0., 1.128, z],
                    [x, 1.13, z],
                    [side * 0.299, 1.176, z],
                    [side * 0.174, 1.267, 0.],
                    [0., 1.341, 0.],
                ],
                IRON,
            );
            k.beam([0., 1.119, z], [side * 0.296, 1.16, z], 0.03, 0.034, RED);
            k.beam(
                [side * 0.296, 1.16, z],
                [side * 0.174, 1.267, 0.],
                0.034,
                0.029,
                GOLD,
            );
        }
        k.face(
            &[
                [side * 0.295, 1.17, -0.181],
                [side * 0.295, 1.17, 0.181],
                [side * 0.174, 1.27, 0.],
            ],
            IRON,
        );
        k.drum([x, 0.78, 0.128], 0.039, 0.057, 0.078, 8, RED);
        k.drum([x, 0.858, 0.128], 0.057, 0.039, 0.084, 8, RED);
        k.drum([x, 0.942, 0.128], 0.034, 0.034, 0.032, 8, GOLD);
        k.beam([x, 0.744, 0.128], [x, 0.594, 0.128], 0.018, 0.018, RED);
        k.beam([x, 1.055, 0.], [x, 0.964, 0.128], 0.012, 0.012, BARK);
    }
    k.boxed([0., 1.054, 0.], [0.56, 0.092, 0.154], RED);
    k.boxed([0., 1.331, 0.], [0.211, 0.043, 0.057], GOLD);
    k.boxed([0., 0.735, 0.], [0.467, 0.038, 0.032], GOLD);
    for i in 0..16 {
        let pt = |j: i32, z| {
            let (s, c) = (TAU * j as f32 / 16.).sin_cos();
            [s * 0.178, 0.735 + c * 0.178, z]
        };
        k.face(
            &[
                pt(i, 0.117),
                pt(i + 1, 0.117),
                pt(i + 1, -0.117),
                pt(i, -0.117),
            ],
            RED,
        );
        for z in [-0.117, 0.117] {
            k.face(&[pt(i, z), pt(i + 1, z), [0., 0.735, z]], MARBLE);
        }
    }
    hoop(k, 0.735, 0.128, 0.191, 0.026, GOLD);
    hoop(k, 0.735, 0.126, 0.057, 0.051, RED);
}

fn wolf(k: &mut Kit) {
    k.drum([0., -0.04, 0.], 0.226, 0.126, 0.29, 9, ASH);
    k.drum([0., 0.201, 0.], 0.098, 0.077, 0.764, 8, BARK);
    for y in [0.27, 0.67, 0.917] {
        k.drum([0., y, 0.], 0.105, 0.11, 0.051, 8, GOLD);
    }
    k.beam(
        [-0.295, 0.924, 0.],
        [0.295, 0.924, 0.],
        0.046,
        0.063,
        BRONZE,
    );
    k.taper(
        [0., 0.909, -0.054],
        [0.148, 0.209],
        [0.243, 0.244],
        0.244,
        BARK,
    );
    k.taper(
        [0., 1.091, -0.043],
        [0.22, 0.253],
        [0.18, 0.181],
        0.109,
        BRONZE,
    );
    k.beam([0., 1.117, 0.033], [0., 1.156, 0.176], 0.11, 0.08, MARBLE);
    k.boxed([0., 1.17, 0.19], [0.083, 0.049, 0.045], IRON);
    for s in [-1., 1.] {
        k.taper(
            [0.093 * s, 1.136, -0.055],
            [0.092, 0.126],
            [0.02, 0.025],
            0.211,
            BARK,
        );
        k.beam(
            [0.12 * s, 1.163, 0.028],
            [0.042 * s, 1.128, 0.114],
            0.044,
            0.046,
            GOLD,
        );
        for (i, dye) in [RED, MARBLE, JADE].into_iter().enumerate() {
            let x = s * (0.146 + i as f32 * 0.057);
            let end = 0.26 + (i as f32 + s * 0.65).abs() * 0.089;
            let knot = [x, 0.919, 0.];
            let mid = [x + s * 0.032, 0.673, 0.056];
            k.beam(knot, mid, 0.038, 0.012, dye);
            k.beam(mid, [x - 0.022, end, 0.13], 0.046, 0.012, dye);
        }
    }
}

fn prow(k: &mut Kit) {
    socle(k, ASH, BRONZE);
    let slate = [0.164, 0.236, 0.24];
    k.taper([0., 0.36, 0.], [0.361, 0.219], [0.29, 0.16], 0.657, slate);
    for i in 0..3 {
        let h = 0.466 + i as f32 * 0.165;
        let z = 0.116 - i as f32 * 0.007;
        let x = if i == 1 { -0.061 } else { 0.061 };
        k.beam([0., h + 0.11, z], [0., h, z], 0.017, 0.019, GOLD);
        for sign in [-1., 1.] {
            k.beam(
                [0., h + 0.047, z],
                [x * sign, h + 0.106, z],
                0.018,
                0.016,
                GOLD,
            );
        }
    }
    for side in [-1., 1.] {
        let neck = [
            [0.145, 0.371, 0.],
            [0.244, 0.56, 0.],
            [0.226, 0.888, 0.],
            [0.159, 1.11, 0.],
            [0.211, 1.196, 0.],
            [0.273, 1.175, 0.089],
            [0.259, 1.16, 0.163],
        ]
        .map(|[x, y, z]| [side * x, y, z]);
        sweep(
            k,
            neck,
            [0.062, 0.058, 0.047, 0.038, 0.046, 0.044, 0.027],
            Vec3::Z,
            BARK,
        );
        k.beam(neck[4], [side * 0.146, 1.339, -0.092], 0.036, 0.029, BRONZE);
        k.beam(neck[4], [side * 0.273, 1.199, 0.058], 0.044, 0.04, GOLD);
        k.beam(neck[3], [side * 0.24, 1.06, 0.15], 0.053, 0.053, BRONZE);
    }
}

fn fountain(k: &mut Kit) {
    k.drum([0., -0.032, 0.], 0.22, 0.218, 0.162, 10, ASH);
    k.drum([0., 0.13, 0.], 0.214, 0.221, 0.151, 12, JADE);
    k.drum([0., 0.28, 0.], 0.223, 0.223, 0.044, 12, MARBLE);
    k.drum(
        [0., 0.323, 0.],
        0.196,
        0.196,
        0.008,
        12,
        [0.094, 0.392, 0.466],
    );
    for side in [-1., 1.] {
        let x = side * 0.199;
        k.drum([x, 0.01, -0.046], 0.075, 0.062, 0.794, 7, MARBLE);
        for y in [0.169, 0.699] {
            k.drum([x, y, -0.046], 0.087, 0.087, 0.066, 8, BLUE);
        }
        k.beam(
            [x, 0.747, -0.046],
            [x * 0.65, 0.941, -0.046],
            0.086,
            0.117,
            JADE,
        );
        k.beam(
            [x * 0.65, 0.941, -0.046],
            [0., 1.041, -0.046],
            0.082,
            0.116,
            JADE,
        );
        k.beam([x, 0.879, -0.046], [0., 1.04, -0.046], 0.082, 0.153, MARBLE);
        k.drum([x, 0.778, -0.046], 0.062, 0.031, 0.231, 6, GOLD);
    }
    k.dome([0., 1.041, -0.046], 0.11, 0.206, 9, BLUE);
    k.drum([0., 1.195, -0.046], 0.042, 0., 0.174, 8, GOLD);
    k.drum([0., 0.322, 0.], 0.069, 0.039, 0.268, 9, MARBLE);
    k.drum([0., 0.553, 0.], 0.052, 0.135, 0.082, 10, BRONZE);
    k.drum([0., 0.635, 0.], 0.114, 0.114, 0.009, 10, JADE);
    for s in [-1., 1.] {
        k.beam(
            [s * 0.123, 0.633, 0.],
            [s * 0.159, 0.33, 0.064],
            0.011,
            0.016,
            [0.36, 0.69, 0.78],
        );
    }
}

fn calendar(k: &mut Kit) {
    socle(k, MARBLE, JADE);
    k.taper([0., 0.371, 0.], [0.38, 0.244], [0.241, 0.164], 0.374, RED);
    let y = 0.904;
    hoop(k, y, 0.046, 0.259, 0.119, JADE);
    hoop(k, y, 0.077, 0.233, 0.06, GOLD);
    hoop(k, y, 0.094, 0.158, 0.081, BRONZE);
    hoop(k, y, 0.112, 0.097, 0.096, GOLD);
    for i in 0..12 {
        let (s, c) = (TAU * i as f32 / 12.).sin_cos();
        let edge = if i % 2 == 0 { 0.301 } else { 0.27 };
        k.beam(
            [s * 0.235, y + c * 0.235, 0.],
            [s * edge, y + c * edge, 0.],
            0.079,
            0.141,
            GOLD,
        );
        k.boxed(
            [s * 0.207, y + c * 0.207, 0.085],
            [0.034, 0.037, 0.015],
            RED,
        );
    }
    for s in [-1., 1.] {
        k.boxed([s * 0.043, y + 0.017, 0.112], [0.046, 0.023, 0.027], IRON);
        k.beam(
            [s * 0.19, 0.382, 0.],
            [s * 0.255, 0.756, 0.],
            0.057,
            0.122,
            JADE,
        );
    }
    k.boxed([0., y - 0.043, 0.12], [0.066, 0.024, 0.019], RED);
}

fn dolphins(k: &mut Kit) {
    socle(k, MARBLE, BLUE);
    k.drum([0., 0.366, 0.], 0.129, 0.2, 0.147, 10, BLUE);
    k.drum([0., 0.513, 0.], 0.219, 0.221, 0.049, 10, GOLD);
    k.drum([0., 0.56, 0.], 0.192, 0.192, 0.008, 10, JADE);
    for side in [-1., 1.] {
        let arc = [
            [0.038, 0.461, 0.],
            [0.168, 0.72, -0.031],
            [0.174, 0.942, -0.061],
            [0.113, 1.011, -0.027],
            [0.068, 0.978, 0.057],
            [0.058, 0.897, 0.132],
        ]
        .map(|[x, y, z]| [side * x, y, z]);
        sweep(
            k,
            arc,
            [0.024, 0.053, 0.074, 0.069, 0.05, 0.017],
            Vec3::X,
            BRONZE,
        );
        k.dome(arc[3], 0.064, 0.05, 11, GOLD);
        k.dome([side * 0.133, 1.017, 0.029], 0.015, 0.013, 6, IRON);
        k.beam(arc[2], [0.289 * side, 1.079, -0.141], 0.061, 0.054, GOLD);
        k.beam(arc[1], [0.241 * side, 0.61, 0.109], 0.046, 0.094, JADE);
        k.beam(
            arc[5],
            [0.033 * side, 0.561, 0.154],
            0.017,
            0.016,
            [0.48, 0.72, 0.84],
        );
    }
}

fn clock(k: &mut Kit) {
    socle(k, IRON, BRONZE);
    let y = 0.867;
    hoop(k, y, 0.031, 0.264, 0.053, BRONZE);
    hoop(k, y, 0.062, 0.22, 0.019, GOLD);
    for i in 0..16 {
        let (s, c) = (TAU * i as f32 / 16.).sin_cos();
        k.beam(
            [s * 0.25, y + c * 0.25, 0.],
            [s * 0.303, y + c * 0.303, 0.],
            0.059,
            0.091,
            IRON,
        );
        if i % 2 == 0 {
            k.beam(
                [0., y, 0.],
                [s * 0.218, y + c * 0.218, 0.],
                0.033,
                0.036,
                BRONZE,
            );
        }
    }
    k.beam([0., y, -0.132], [0., y, 0.137], 0.113, 0.113, GOLD);
    for side in [-1., 1.] {
        k.beam(
            [side * 0.181, 0.372, -0.086],
            [side * 0.045, y, -0.086],
            0.085,
            0.119,
            IRON,
        );
        k.beam(
            [side * 0.166, 0.362, 0.091],
            [side * 0.043, y, 0.091],
            0.041,
            0.044,
            BRONZE,
        );
        k.boxed([side * 0.159, 0.419, 0.119], [0.062, 0.062, 0.032], GOLD);
    }
}
