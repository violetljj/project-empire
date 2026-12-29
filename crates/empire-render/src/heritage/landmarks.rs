//! The foremost plinth of each town. Keep a readable outline even where
//! the gilding is only one pixel across at the default camera.
use super::*;
use std::f32::consts::TAU;

pub(super) fn carve(k: &mut Casting, style: Tradition) {
    match style {
        Tradition::Aegis => warden(k),
        Tradition::Jade => wardens::watch_drum(k),
        Tradition::Steppe => wardens::wolf(k),
        Tradition::North => prow(k),
        Tradition::Oasis => fountain(k),
        Tradition::Sun => calendar(k),
        Tradition::Purple => dolphins(k),
        Tradition::Forge => clock(k),
    }
}

use super::metalwork::{plinth as socle, sweep};
fn warden(k: &mut Casting) {
    socle(k, MARBLE, BRONZE);
    let patina = PATINA.tint(0.72);
    for s in [-1., 1.] {
        let x = 0.076 * s;
        let step = s * 0.031;
        sweep(
            k,
            [
                [x + step * 0.55, 0.397, 0.099 - step],
                [x, 0.412, 0.048 - step],
                [x, 0.426, -step],
                [x, 0.491, -0.009 - step],
                [x, 0.541, 0.],
                [x * 0.8, 0.667, 0.],
            ],
            [0.016, 0.037, 0.043, 0.036, 0.047, 0.053],
            Vec3::X,
            BRONZE.tint(0.69),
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
        k.dome(shoulder, 0.076, 0.057, 12, patina);
        k.drum([0.106 * s, 0.927, 0.], 0.079, 0.077, 0.024, 12, GOLD);
        k.pin(hand, [0.039, 0.037, 0.033], BRONZE);
        let cheek = [
            [s * 0.053, 1.003, 0.052],
            [s * 0.076, 1.057, 0.036],
            [s * 0.069, 1.094, 0.052],
            [s * 0.014, 1.073, 0.081],
        ];
        k.face(&cheek, PATINA);
        k.beam(cheek[3], cheek[0], 0.011, 0.012, GOLD);
    }
    super::metalwork::cuirass(k, patina);
    k.drum([0., 0.963, 0.], 0.062, 0.079, 0.126, 12, IRON.tint(0.54));
    k.drum([0., 1.081, 0.], 0.079, 0.084, 0.028, 12, BRONZE);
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
    k.drum([-0.186, 0.38, 0.079], 0.014, 0.015, 0.858, 9, BRONZE);
    for h in [0.395, 0.876, 1.201] {
        k.drum([-0.186, h, 0.079], 0.022, 0.021, 0.047, 9, GOLD);
    }
    // Leaf-point and ridge of the lance, not a hexagonal cone.
    for s in [-1., 1.] {
        let tip = [-0.186, 1.393, 0.079];
        let edge = [-0.186 + s * 0.044, 1.284, 0.079];
        let heel = [-0.186, 1.228, 0.079];
        for z in [0.094, 0.064] {
            let rib = [-0.186, 1.271, z];
            k.face(&[tip, edge, rib], GOLD);
            k.face(&[heel, rib, edge], BRONZE);
        }
    }
    super::metalwork::escutcheon(k, patina);
}

fn prow(k: &mut Casting) {
    socle(k, ASH, BRONZE);
    k.taper([0., 0.36, 0.], [0.361, 0.219], [0.29, 0.16], 0.657, SLATE);
    // The inlaid keel winds once around the mast. Set every tip onto
    // the raked face of the stele rather than floating bars out in front.
    let knot = |x, h: f32| [x, h, 0.115 - 0.045 * (h - 0.36)];
    let stem = knot(0., 0.436);
    k.beam(knot(0., 0.961), stem, 0.018, 0.022, BRONZE);
    for sign in [-1., 1.] {
        let path = [
            stem,
            knot(0.087 * sign, 0.56),
            knot(-0.089 * sign, 0.79),
            knot(0.052 * sign, 0.939),
            knot(0.091 * sign, 0.893),
        ];
        for pair in path.windows(2) {
            k.beam(pair[0], pair[1], 0.021, 0.013, GOLD);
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
        let horn = [
            neck[4],
            [side * 0.186, 1.249, -0.041],
            [side * 0.162, 1.294, -0.101],
            [side * 0.167, 1.339, -0.122],
        ];
        sweep(k, horn, [0.028, 0.022, 0.012, 0.002], Vec3::X, BRONZE);
        let eye = [side * 0.288, 1.195, 0.07];
        k.beam(neck[4], eye, 0.023, 0.026, GOLD);
        k.beam(neck[3], [side * 0.253, 1.093, 0.149], 0.041, 0.033, BRONZE);
        k.beam([side * 0.253, 1.093, 0.149], neck[6], 0.013, 0.014, GOLD);
    }
}

fn fountain(k: &mut Casting) {
    k.drum([0., -0.032, 0.], 0.22, 0.218, 0.162, 10, ASH);
    k.drum([0., 0.13, 0.], 0.214, 0.221, 0.151, 12, JADE);
    k.drum([0., 0.28, 0.], 0.223, 0.223, 0.044, 12, MARBLE);
    k.drum([0., 0.323, 0.], 0.196, 0.196, 0.008, 12, POOL);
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
        sweep(
            k,
            [
                [s * 0.118, 0.631, 0.],
                [s * 0.139, 0.625, 0.031],
                [s * 0.148, 0.573, 0.047],
                [s * 0.154, 0.479, 0.058],
                [s * 0.158, 0.317, 0.065],
            ],
            [0.012, 0.010, 0.008, 0.007, 0.006],
            Vec3::X,
            WATER,
        );
    }
}

fn calendar(k: &mut Casting) {
    socle(k, MARBLE, JADE);
    k.taper([0., 0.371, 0.], [0.38, 0.244], [0.241, 0.164], 0.374, RED);
    let y = 0.904;
    hoop(k, y, 0.046, 0.259, 0.119, JADE);
    hoop(k, y, 0.077, 0.233, 0.06, BRONZE);
    hoop(k, y, 0.094, 0.158, 0.081, IRON);
    hoop(k, y, 0.112, 0.097, 0.096, GOLD);
    // Chiselled sun rays, large and small. Drop the outline of each
    // kite into the jade backing. It is not a toothed iron clock wheel.
    for i in 0..16 {
        let (s, c) = (TAU * i as f32 / 16.).sin_cos();
        let at = |r, u, z| [s * r + c * u, y + c * r - s * u, z];
        let edge = if i % 2 == 0 { 0.313 } else { 0.268 };
        let tip = at(edge, 0., 0.009);
        let boss = at(0.22, 0., 0.1);
        let heel = at(0.166, 0., 0.047);
        for side in [-1., 1.] {
            let neck = at(0.227, side * 0.041, 0.049);
            k.face(&[tip, neck, boss], GOLD);
            k.face(&[heel, boss, neck], if i % 2 == 0 { RED } else { BRONZE });
            k.face(&[tip, at(0.23, 0., -0.055), neck], BRONZE);
            let ridge = at(0.13, side * 0.016, 0.10);
            k.face(&[ridge, at(0.158, 0., 0.075), at(0.095, 0., 0.124)], MARBLE);
        }
    }
    for s in [-1., 1.] {
        let brow = [s * 0.079, y + 0.043, 0.12];
        let eye = [s * 0.046, y + 0.017, 0.113];
        k.beam([0., y + 0.032, 0.128], brow, 0.013, 0.027, BRONZE);
        k.face(&[brow, [s * 0.015, y - 0.006, 0.116], eye], IRON);
        k.face(
            &[
                [0., y + 0.034, 0.124],
                [s * 0.023, y - 0.019, 0.117],
                [0., y - 0.011, 0.151],
            ],
            BRONZE,
        );
        k.beam(
            [s * 0.19, 0.382, 0.],
            [s * 0.255, 0.756, 0.],
            0.057,
            0.122,
            JADE,
        );
        k.beam(
            [0., y - 0.041, 0.117],
            [s * 0.037, y - 0.049, 0.112],
            0.012,
            0.016,
            RED,
        );
    }
}

fn dolphins(k: &mut Casting) {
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
        k.pin(arc[3], [0.064, 0.058, 0.064], PATINA);
        k.pin([side * 0.117, 0.999, 0.048], [0.012, 0.011, 0.010], IRON);
        // Edge and belly of the two fins curl back into the spring.
        for (root, lead, rake, point) in [
            (
                arc[2],
                [0.219, 0.989, -0.062],
                [0.203, 0.862, -0.086],
                [0.29, 0.921, -0.136],
            ),
            (
                arc[1],
                [0.193, 0.792, 0.018],
                [0.171, 0.719, 0.027],
                [0.249, 0.629, 0.109],
            ),
        ] {
            let reflect = |[x, y, z]: [f32; 3]| [x * side, y, z];
            let (a, b, tip) = (reflect(lead), reflect(rake), reflect(point));
            let fold = Vec3::from(a).lerp(Vec3::from(tip), 0.42) + Vec3::Z * 0.017;
            k.face(&[root, a, fold.to_array(), b], BRONZE);
            k.face(&[a, tip, fold.to_array()], GOLD);
            k.face(&[b, fold.to_array(), tip], PATINA);
        }
        sweep(
            k,
            [
                arc[5],
                [0.051 * side, 0.849, 0.149],
                [0.039 * side, 0.731, 0.159],
                [0.033 * side, 0.558, 0.166],
            ],
            [0.012, 0.009, 0.007, 0.006],
            Vec3::X,
            WATER,
        );
    }
}

fn clock(k: &mut Casting) {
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
