//! Turned oak, striped canvas and baskets of produce. Local +Z faces the lane.
use super::Job;
use crate::architecture::{Kit, Stock};
use bevy::prelude::Vec3;
use std::f32::consts::TAU;
type C = [f32; 3];
const OAK: C = [0.215, 0.090, 0.036];
const END: C = [0.433, 0.244, 0.098];
const WICKER: C = [0.555, 0.325, 0.126];
const WHITE: C = [0.865, 0.706, 0.411];
const DARK: C = [0.061, 0.036, 0.023];
pub(super) const SILK: [C; 8] = [
    [0.056, 0.183, 0.312],
    [0.57, 0.078, 0.026],
    [0.031, 0.28, 0.272],
    [0.258, 0.079, 0.027],
    [0.048, 0.32, 0.357],
    [0.67, 0.211, 0.036],
    [0.316, 0.046, 0.164],
    [0.605, 0.161, 0.038],
];
const GOODS: [C; 4] = [[0.730, 0.050, 0.012], [0.415, 0.567, 0.056], [0.965, 0.407, 0.020], [0.233, 0.073, 0.213]];

fn basket(k: &mut Kit, x: f32, z: f32, y: f32, r: f32, fruit: C) {
    let rim = [
        (0., 0.72, OAK),
        (0.08, 0.774, END),
        (0.177, 0.812, OAK),
        (0.293, 0.851, END),
        (0.411, 0.896, OAK),
        (0.551, 0.934, END),
        (0.639, 0.987, WICKER),
        (0.71, 1.035, WICKER),
        (0.77, 1., END),
        (0.752, 0.917, OAK),
        (0.583, 0.851, DARK),
    ];
    k.turned(Vec3::new(x, y, z), 13, &rim.map(|(h, w, c)| (r * h, r * w, c)));
    for i in 0..13 {
        let (u, v) = (TAU * i as f32 / 13.).sin_cos();
        let side = |w: f32, h: f32| [x + u * r * w, y + r * h, z + v * r * w];
        k.beam(side(0.74, 0.04), side(1.01, 0.746), 0.007, 0.006, WICKER);
    }
    for i in 0..8 {
        let phase = x * 9.13 + i as f32 * 2.481;
        let (a, b) = (TAU * i as f32 / 7. + x).sin_cos();
        let q = if i == 7 { 0.125 } else { 0.598 + 0.031 * phase.cos() };
        let h = if i == 7 { 0.854 } else { 0.712 + 0.048 * phase.sin() };
        let centre = Vec3::new(x, y, z) + r * Vec3::new(a * q, h, b * q);
        k.pome(centre, r * (0.293 + 0.032 * phase.sin()), phase, fruit.map(|v| v * (0.884 + 0.169 * a)));
    }
}

fn booth(k: &mut Kit, x: f32, dye: C) {
    for sign in [-1., 1.] {
        let p = x + sign * 0.47;
        k.turned(
            Vec3::new(p, 0., -0.32),
            10,
            &[
                (-0.045, 0.037, DARK),
                (0.071, 0.036, END),
                (0.085, 0.032, OAK),
                (0.645, 0.029, END),
                (0.673, 0.037, OAK),
                (1.061, 0.024, DARK),
                (1.101, 0.029, END),
                (1.118, 0.019, END),
            ],
        );
        k.beam([p, 0.61, -0.32], [p, 0.948, 0.153], 0.035, 0.031, OAK);
        k.beam([p, 1.013, -0.347], [p, 0.938, 0.159], 0.033, 0.031, END);
        for z in [0.067, 0.317] {
            k.boxed([p, 0.136, z], [0.056, 0.36, 0.055], OAK);
        }
    }
    for i in 0..3 {
        k.boxed([x, 0.309, 0.072 + i as f32 * 0.113], [1.105, 0.039, 0.109], END);
    }
    for i in 0..4 {
        k.boxed([x, 0.067 + 0.061 * i as f32, 0.319], [1.016, 0.055, 0.036], if i == 3 { END } else { OAK });
    }
    // The low points between seams clear both edges of the tie beam.
    k.boxed([x, 1.006, -0.32], [1.138, 0.046, 0.044], DARK);
    k.boxed([x, 0.963, 0.156], [1.125, 0.037, 0.039], OAK);
    // The forward rail sits just under the bend, never through the roof.
    // The structural lining stays on the frame and casts shade over the
    // display. A lighter outer fly billows above it (life/craft/canvas).
    k.linen(8, 5, |i, j| {
        let u = i as f32 / 8.;
        let v = j as f32 / 5.;
        let y = 1.059 - 0.067 * v - 0.132 * v * (1. - v);
        (Vec3::new(x + (u - 0.5) * 1.056, y, -0.339 + 0.537 * v), Vec3::from(WHITE) * 0.52)
    });
    for (y, z) in [(0.951, 0.214), (1.034, -0.389)] {
        k.beam([x - 0.561, y, z], [x + 0.561, y, z], 0.031, 0.031, OAK);
        for s in [-1., 1.] {
            let peg = x + s * 0.548;
            let seat = if z > 0. { 0.152 } else { -0.32 };
            k.beam([peg, y, seat], [peg, y, z], 0.025, 0.039, END);
            k.boxed([peg, y, z], [0.028, 0.049, 0.046], WICKER);
        }
    }
    for side in [-1., 1.] {
        let p = x + side * 0.477;
        k.beam([p, 0.946, 0.154], [p, 1.027, 0.294], 0.025, 0.025, END);
        k.beam([p, 1.042, -0.32], [p, 1.108, -0.392], 0.023, 0.031, END);
    }
    k.beam([x - 0.558, 1.017, 0.289], [x + 0.558, 1.017, 0.289], 0.018, 0.022, OAK);
    // A knotted braid of dry bulbs and a hanging brass scale frame
    // the stall. They hang from the front beam, not the fabric.
    for sign in [-1., 1.] {
        let p = x + sign * 0.456;
        let end = if sign < 0. { 0.668 } else { 0.768 };
        k.beam([p, 0.958, 0.156], [p, end, 0.156], 0.009, 0.009, END);
        for j in 0..4 {
            let v = 0.88 + j as f32 * 0.02;
            k.drum([p, v, -0.32], 0.042, 0.04, 0.015, 8, WICKER);
        }
        if sign < 0. {
            for j in 0..10 {
                let a = j as f32 * 2.4;
                let height = 0.861 - 0.022 * j as f32;
                let at = Vec3::new(p + a.cos() * 0.028, height, 0.156 + a.sin() * 0.029);
                k.beam([p, height + 0.034, 0.156], at.to_array(), 0.008, 0.007, WICKER);
                k.pome(at, 0.024 + 0.003 * a.cos(), a, WHITE);
            }
        } else {
            k.beam([p - 0.156, 0.747, 0.156], [p + 0.088, 0.786, 0.156], 0.016, 0.019, WICKER);
            k.drum([p + 0.077, 0.695, 0.156], 0.027, 0.011, 0.093, 8, DARK);
            for i in 0..3 {
                let (a, b) = (TAU * i as f32 / 3.).sin_cos();
                k.beam([p - 0.156, 0.747, 0.156], [p - 0.156 + a * 0.083, 0.576, 0.156 + b * 0.083], 0.005, 0.004, END);
            }
            k.inlay(Stock::Brass, |k| {
                let gold = [0.556, 0.263, 0.054];
                k.turned(
                    Vec3::new(p - 0.156, 0.552, 0.156),
                    14,
                    &[
                        (0., 0.044, END),
                        (0.014, 0.073, WICKER),
                        (0.022, 0.090, gold),
                        (0.029, 0.091, WICKER),
                        (0.029, 0.084, gold),
                        (0.009, 0.046, OAK),
                    ],
                );
            });
        }
    }
    for (i, &c) in GOODS.iter().enumerate() {
        basket(k, x - 0.396 + i as f32 * 0.264, 0.223, 0.33, 0.118, c);
    }
    k.linen(8, 7, |i, j| {
        let u = i as f32 / 8.;
        let v = [0., 0.09, 0.195, 0.53, 0.74, 0.80, 0.85, 1.][j];
        let bend = (u * 13.95 + v * 1.32).sin();
        let pos = Vec3::new(
            x - 0.404 + u * 0.264 + v * v * 0.012,
            0.339 - 0.279 * v + 0.008 * bend * v,
            if j == 0 { 0.268 } else { 0.366 + 0.011 * bend * v },
        );
        let c = if j == 5 { WHITE } else { dye };
        (pos, Vec3::from(c) * (0.74 + 0.093 * bend + 0.18 * u))
    });
}

fn forge(k: &mut Kit) {
    let steel = [0.143, 0.154, 0.155];
    k.banded(
        Vec3::new(0., 0., 0.13),
        14,
        &[
            (-0.048, 0.131, DARK),
            (0.031, 0.128, OAK),
            (0.123, 0.119, DARK),
            (0.126, 0.126, steel),
            (0.132, 0.126, DARK),
            (0.155, 0.126, steel),
            (0.158, 0.116, OAK),
            (0.188, 0.115, END),
            (0.194, 0.109, END),
        ],
        |dye| (dye == steel).then_some(Stock::Steel),
    );
    k.inlay(Stock::Steel, |k| anvil(k, steel));
    hearth(k);
    // A recessed water surface inside the rim. Staves used to project
    // above the old cap like the teeth of a comb.
    let tub = Vec3::new(0.397, 0., 0.09);
    k.banded(
        tub,
        14,
        &[
            (-0.049, 0.099, DARK),
            (0.025, 0.109, steel),
            (0.029, 0.116, DARK),
            (0.046, 0.119, steel),
            (0.049, 0.114, OAK),
            (0.161, 0.132, steel),
            (0.165, 0.14, DARK),
            (0.179, 0.142, steel),
            (0.184, 0.135, END),
            (0.213, 0.139, OAK),
            (0.215, 0.125, DARK),
            (0.181, 0.12, DARK),
        ],
        |dye| (dye == steel).then_some(Stock::Steel),
    );
    for i in 0..14 {
        let (s, c) = (TAU * i as f32 / 14.).sin_cos();
        let ray = Vec3::new(s, 0., c);
        let a = tub + ray * 0.112 + Vec3::Y * 0.049;
        let b = tub + ray * 0.131 + Vec3::Y * 0.155;
        let half = Vec3::Y.cross(ray) * 0.002;
        k.face(&[a - half, a + half, b + half, b - half].map(|p| p.to_array()), DARK);
    }
    let mut water = [[0.; 3]; 14];
    for (i, p) in water.iter_mut().enumerate() {
        let (x, z) = (TAU * i as f32 / 14.).sin_cos();
        *p = (tub + Vec3::new(x * 0.124, 0.193, z * 0.124)).to_array();
    }
    k.inlay(Stock::Glaze, |k| k.face(&water, [0.041, 0.102, 0.115]));
}

// The smith brings the billet in his tongs (+0.29 in his frame, -0.16
// from the bench). Keep the striking face at 0.330, clear of a second,
// fixed billet. Only the bar in the fire stays when the smith leaves.
fn anvil(k: &mut Kit, steel: C) {
    let worn = [0.265, 0.27, 0.269];
    let scale = [0.047, 0.052, 0.052];
    let waist = [
        (0.187, 0.098, 0.061, 0.019, scale),
        (0.199, 0.098, 0.061, 0.019, worn),
        (0.204, 0.092, 0.057, 0.017, steel),
        (0.217, 0.066, 0.046, 0.014, steel),
        (0.231, 0.059, 0.042, 0.012, scale),
        (0.257, 0.059, 0.042, 0.012, steel),
        (0.276, 0.072, 0.044, 0.014, steel),
        (0.288, 0.101, 0.049, 0.013, scale),
        (0.301, 0.148, 0.057, 0.009, steel),
        (0.313, 0.148, 0.057, 0.009, scale),
        (0.316, 0.149, 0.059, 0.008, steel),
        (0.325, 0.149, 0.059, 0.008, worn),
        (0.330, 0.144, 0.054, 0.007, worn),
    ];
    let outline = |(y, w, d, b, _): (f32, f32, f32, f32, C)| {
        [(b - w, d), (w - b, d), (w, d - b), (w, b - d), (w - b, -d), (b - w, -d), (-w, b - d), (-w, d - b)]
            .map(|(x, z)| [x, y, z + 0.13])
    };
    for pair in waist.windows(2) {
        let low = outline(pair[0]);
        let high = outline(pair[1]);
        for i in 0..8 {
            let j = (i + 1) % 8;
            k.face(&[low[i], low[j], high[j], high[i]], pair[0].4);
        }
    }
    k.face(&outline(waist[waist.len() - 1]), worn);
    k.face(
        &[[-0.125, 0.331, 0.127], [-0.095, 0.331, 0.127], [-0.095, 0.331, 0.098], [-0.125, 0.331, 0.098]],
        [0.013, 0.012, 0.012],
    );
    // The flanks of the horn flow into the web, while its top line
    // continues level with the table rather than pointing down.
    let horn = [
        (0.057, 0.292, 0.032, 0.039),
        (0.099, 0.295, 0.032, 0.047),
        (0.149, 0.3, 0.028, 0.046),
        (0.187, 0.306, 0.021, 0.033),
        (0.221, 0.312, 0.014, 0.019),
        (0.27, 0.322, 0.003, 0.003),
    ];
    for span in horn.windows(2) {
        let at = |j: usize, i: usize| {
            let (x, h, rise, width) = span[j];
            let (s, c) = (TAU * (i % 10) as f32 / 10.).sin_cos();
            [x, h + c * rise, 0.13 + s * width]
        };
        for i in 0..10 {
            let dye = if i == 0 || i == 9 { worn } else { steel };
            k.face(&[at(0, i), at(0, i + 1), at(1, i + 1), at(1, i)], dye);
        }
    }
    let point = std::array::from_fn::<_, 10, _>(|i| {
        let (s, c) = (TAU * i as f32 / 10.).sin_cos();
        [0.27, 0.322 + c * 0.003, 0.13 + s * 0.003]
    });
    k.face(&point, worn);
    for x in [-0.071, 0.071] {
        for z in [0.092, 0.168] {
            k.drum([x, 0.201, z], 0.012, 0.01, 0.015, 6, scale);
        }
    }
}

// Firebrick, blackened coping and a bed of coals. Stones share the
// hewn swatch, not the wood veneer automatically used for thin boards.
fn hearth(k: &mut Kit) {
    let brick = [[0.182, 0.082, 0.041], [0.21, 0.121, 0.064], [0.091, 0.057, 0.039], [0.174, 0.084, 0.049]];
    let centre = Vec3::new(-0.415, 0., -0.092);
    k.boxed((centre + 0.154 * Vec3::Y).to_array(), [0.306, 0.356, 0.341], DARK);
    for row in 0..6 {
        for edge in 0..4 {
            let out = [Vec3::Z, Vec3::X, Vec3::NEG_Z, Vec3::NEG_X][edge];
            let along = Vec3::Y.cross(out);
            let count = if (row + edge) % 2 == 0 { 3 } else { 2 };
            let reach = if count == 3 { 0.181 } else { 0.117 };
            let half = reach / count as f32;
            for i in 0..count {
                let c = Vec3::from(brick[(row * 3 + edge + i) % 4]) * if row == 5 { 0.41 } else { 1. };
                let y = -0.012 + 0.067 * row as f32;
                let mid = centre + Vec3::Y * y + along * (half * (i * 2 + 1) as f32 - reach);
                let corner = |w: f32, z: f32| mid + along * w + out * z;
                let a = half - 0.002;
                let b = [corner(-a, 0.119), corner(a, 0.119), corner(a, 0.181), corner(-a, 0.181)];
                let mut top = b.map(|v| v + Vec3::Y * 0.063);
                for (j, gain) in [0.38, 0.76, 1., 0.73].into_iter().enumerate() {
                    // The solid core masks the inside of all but the lip;
                    // the joint under each bed casts against that backing.
                    if j == 0 && row != 5 || j == 1 && i + 1 < count || j == 3 && i > 0 {
                        continue;
                    }
                    let next = (j + 1) % 4;
                    k.hewn(&[b[j], top[j], top[next], b[next]].map(|p| p.to_array()), (c * gain).to_array());
                }
                if row != 5 {
                    continue;
                }
                top.reverse();
                k.hewn(&top.map(|p| p.to_array()), (c * 1.28).to_array());
            }
        }
    }
    // Fractured crust over a hot core, rather than the same round
    // cobble repeated thirty times along a circular rim.
    k.boxed((centre + Vec3::Y * 0.355).to_array(), [0.251, 0.046, 0.251], [1.094, 0.139, 0.014]);
    for i in 0..17 {
        let t = i as f32 * 2.39996;
        let r = (i as f32 / 16.).sqrt() * 0.107;
        let mid = centre + Vec3::new(t.cos() * r, 0.374 + 0.031 * (1. - r * 7.7), t.sin() * r);
        let heat = if i < 7 { 1. } else { (0.51 + 0.58 * (t * 3.37).sin()).powi(3) };
        let hue = Vec3::splat(0.026).lerp(Vec3::new(2.87, 0.514, 0.049), 0.83 * heat);
        let shoulder = 0.022 + 0.011 * (4.7 * t).sin();
        let ray = |j: usize| {
            let (x, z) = (t + TAU * (j % 5) as f32 / 5.).sin_cos();
            mid + Vec3::new(x * 0.044, -0.012 * (1. - z), z * 0.046)
        };
        let crust = std::array::from_fn::<_, 5, _>(|j| {
            mid.lerp(ray(j), 0.49 + 0.187 * (t + j as f32).sin()) + Vec3::new(0.009, shoulder, 0.008)
        });
        for j in 0..5 {
            let shade = if j <= 1 { 0.35 } else { 1. };
            k.hewn(&[ray(j), ray(j + 1), crust[(j + 1) % 5], crust[j]].map(|p| p.to_array()), (hue * shade).to_array());
        }
        k.hewn(&crust.map(|p| p.to_array()), (hue * (0.17 + 0.32 * t.sin().abs())).to_array());
    }
    // Spare stock heats on the coping, clear of the working surface.
    k.inlay(Stock::Steel, |k| {
        k.beam([-0.229, 0.402, 0.137], [-0.36, 0.397, -0.026], 0.021, 0.024, [0.138, 0.106, 0.096]);
        k.beam([-0.36, 0.397, -0.026], [-0.45, 0.392, -0.137], 0.021, 0.024, [2.17, 0.24, 0.015]);
    });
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
            k.boxed([x + 0.203 * a, 0.119, z + 0.131 * b], [0.029, 0.272, 0.029], OAK);
        }
        for (i, dye) in [OAK, END, [0.319, 0.152, 0.047]].into_iter().enumerate() {
            let y = 0.036 + i as f32 * 0.077;
            k.boxed([x, y, z + 0.153 * a], [0.45, 0.068, 0.017], dye);
            k.boxed([x + 0.224 * a, y, z], [0.018, 0.068, 0.295], dye.map(|v| 0.78 * v));
        }
        k.boxed([x + 0.224 * a, 0.246, z], [0.019, 0.016, 0.295], WICKER);
        for b in [-1., 1.] {
            k.boxed([x + 0.224 * a, 0.231, z + 0.106 * b], [0.019, 0.019, 0.083], OAK);
        }
    }
    // Stagger the load just below the rail. Three larger russets rest
    // in the pockets between the lower fruit. Keep the carrier's side clear.
    k.boxed([x, 0.181, z], [0.421, 0.037, 0.283], DARK);
    for i in 0_i32..15 {
        let a = i as f32 * 2.317;
        let (s, c) = a.sin_cos();
        let (u, h, v) = if i < 12 {
            ((i % 4) as f32 * 0.097 - 0.146, 0.216, (i / 4) as f32 * 0.087 - 0.087)
        } else {
            ((i - 13) as f32 * 0.095, 0.269, if i == 13 { -0.043 } else { 0.043 })
        };
        let at = Vec3::new(x + u + 0.006 * c, h + 0.003 * s, z + v + 0.005 * s);
        let r = 0.047 + 0.003 * c;
        let dye = GOODS[if matches!(i, 0 | 4 | 10 | 13) { 2 } else { 0 }];
        k.pome(at, r, a, dye.map(|v| v * (0.72 + 0.213 * s)));
        if i >= 12 {
            let twig = at + Vec3::Y * (0.761 * r);
            let end = twig + Vec3::new(0.011 * c, 0.026, 0.008 * s);
            k.beam(twig.to_array(), end.to_array(), 0.004, 0.004, OAK);
            let axis = Vec3::new(c, 0., s);
            let fold = end + 0.024 * axis + 0.008 * Vec3::Y;
            let tip = end + 0.051 * axis;
            let rim = 0.013 * axis.cross(Vec3::Y);
            k.face(&[end, fold + rim, tip].map(|p| p.to_array()), [0.107, 0.221, 0.042]);
            k.face(&[end, tip, fold - rim].map(|p| p.to_array()), [0.185, 0.31, 0.054]);
        }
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
            basket(k, if job == Job::Stand { 0.36 } else { 0.45 } + 0.181 * (i as f32 - 1.), -0.281, 0., 0.087, *c);
        }
    }
}

pub(super) fn sparks(k: &mut Kit, frame: u8) {
    let t = (frame + 1) as f32 * 0.115;
    for i in 0..9 {
        let a = i as f32 * 2.4;
        let v = (i % 4) as f32 * 0.131 + 0.427;
        let at = |t: f32| [0.38 * t * a.cos(), 0.36 + v * t - 0.642 * t * t, 0.29 + t * 0.23 * a.sin()];
        k.beam(at(t), at(t - 0.065), 0.008, 0.008, [3.2, 1.105, 0.142]);
    }
}
