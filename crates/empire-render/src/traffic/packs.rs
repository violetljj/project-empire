//! Single-draw freight in the worker's back socket (+Z towards the chest).
//! Keep the material break-up large enough to read from the RTS camera.
use super::Kit;
use std::f32::consts::TAU;

type Triple = [f32; 3];
const HIDE: Triple = [0.095, 0.043, 0.018];
const OAK: Triple = [0.19, 0.083, 0.027];
const HEMP: Triple = [0.57, 0.36, 0.15];
const BRASS: Triple = [0.62, 0.30, 0.056];

pub(super) fn meshes(fill: f32) -> [Kit; 4] {
    let stage = if fill < 0.5 {
        0
    } else if fill < 0.82 {
        1
    } else {
        2
    };
    [firewood(stage), creel(stage), ore(stage), blocks(stage)]
}

// Cut a ribbon from a series of cross-sections. The scaffold material
// is two-sided, so we need neither a duplicate lining nor hidden end caps.
fn band<const N: usize>(k: &mut Kit, path: [Triple; N], width: f32, dye: Triple) {
    let edges = path.map(|[x, y, z]| [[x - width * 0.5, y, z], [x + width * 0.5, y, z]]);
    for pair in edges.windows(2) {
        let [[a, b], [c, d]] = [pair[0], pair[1]];
        k.face(&[a, c, d, b], dye);
    }
}

fn harness() -> Kit {
    let mut k = Kit::default();
    k.taper([0., -0.066, -0.004], [0.109, 0.023], [0.146, 0.025], 0.145, HIDE);
    for side in [-1., 1.] {
        let x = |v: f32| v * side;
        band(
            &mut k,
            [
                [x(0.043), 0.047, -0.017],
                [x(0.056), 0.096, 0.002],
                [x(0.058), 0.122, 0.032],
                [x(0.058), 0.123, 0.077],
                [x(0.055), 0.10, 0.108],
                [x(0.052), 0.066, 0.122],
                [x(0.051), 0.043, 0.096],
            ],
            0.021,
            HIDE,
        );
        k.boxed([x(0.056), 0.096, 0.002], [0.024, 0.008, 0.008], BRASS);
    }
    k
}

// Four uneven billets with bark, a cut bevel and an off-centre heart.
// All have the same slight cant so the coils run taut around the stack.
fn firewood(stage: usize) -> Kit {
    let mut k = harness();
    let cant = |x: f32, y: f32, z: f32| [x, y + x * 0.079, z];
    for (y, z, r, a, b, dye) in [
        (0.031, -0.051, 0.032, -0.189, 0.154, [0.164, 0.073, 0.024]),
        (-0.030, -0.051, 0.030, -0.166, 0.197, [0.105, 0.049, 0.022]),
        (0.026, -0.108, 0.028, -0.158, 0.181, [0.115, 0.044, 0.018]),
        (-0.032, -0.109, 0.032, -0.201, 0.165, [0.180, 0.079, 0.029]),
    ]
    .into_iter()
    .take([1, 2, 4][stage])
    {
        let y = if stage == 0 { 0. } else { y };
        let length = [0.79, 0.91, 1.][stage];
        let (a, b) = (a * length, b * length);
        let section = |x: f32, scale: f32| -> [Triple; 8] {
            std::array::from_fn(|i| {
                let (s, c) = (TAU * i as f32 / 8.).sin_cos();
                cant(x, y + r * scale * c, z + r * scale * s + 0.004 * (1. - scale))
            })
        };
        let (l, h) = (section(a, 1.), section(b, 1.));
        for i in 0..8 {
            let j = (i + 1) % 8;
            let light = [0.72, 1.32, 0.94, 0.81, 1.12, 0.69, 1.20, 0.98][i];
            k.face(&[l[i], l[j], h[j], h[i]], dye.map(|v| v * light));
        }
        for (outer, x, sign) in [(l, a, -1.), (h, b, 1.)] {
            let edge = section(x + sign * 0.002, 0.83);
            let mut heart = section(x + sign * 0.002, 0.48);
            for i in 0..8 {
                let j = (i + 1) % 8;
                let mut bark = [outer[i], outer[j], edge[j], edge[i]];
                let mut sap = [edge[i], edge[j], heart[j], heart[i]];
                if sign < 0. {
                    bark.reverse();
                    sap.reverse();
                }
                k.face(&bark, OAK);
                k.face(&sap, [0.73, 0.437, 0.181]);
            }
            if sign < 0. {
                heart.reverse();
            }
            k.face(&heart, [0.48, 0.233, 0.080]);
        }
    }
    let single = [
        [0., -0.017],
        [0.024, -0.027],
        [0.034, -0.051],
        [0.024, -0.075],
        [0., -0.085],
        [-0.024, -0.075],
        [-0.034, -0.051],
        [-0.024, -0.027],
        [0., -0.017],
    ];
    let double = [
        [0.031, -0.017],
        [0.055, -0.027],
        [0.065, -0.051],
        [0.055, -0.075],
        [0.031, -0.085],
        [-0.030, -0.083],
        [-0.053, -0.074],
        [-0.062, -0.051],
        [-0.053, -0.028],
        [-0.030, -0.019],
        [0.031, -0.017],
    ];
    let full = [
        [0.031, -0.017],
        [0.055, -0.027],
        [0.065, -0.051],
        [0.056, -0.109],
        [0.047, -0.129],
        [0.026, -0.139],
        [-0.032, -0.144],
        [-0.057, -0.134],
        [-0.067, -0.109],
        [-0.062, -0.051],
        [-0.053, -0.028],
        [-0.030, -0.019],
        [0.031, -0.017],
    ];
    for side in [-1., 1.] {
        let x = side * 0.082;
        for dx in [-0.0055, 0.0055] {
            let point = |[y, z]: [f32; 2]| cant(x + dx, y, z);
            match stage {
                0 => band(&mut k, single.map(point), 0.010, HEMP),
                1 => band(&mut k, double.map(point), 0.010, HEMP),
                _ => band(&mut k, full.map(point), 0.010, HEMP),
            }
        }
        let tie = if stage == 0 { 0.024 } else { 0.051 };
        let depth = [-0.085, -0.084, -0.142][stage];
        k.beam(cant(x, tie, -0.027), cant(side * 0.048, 0.047, -0.009), 0.016, 0.012, HIDE);
        k.beam(cant(x, -tie, -0.029), cant(side * 0.04, -0.042, -0.009), 0.016, 0.011, HIDE);
        k.beam(cant(x - 0.013, 0.006, depth), cant(x + 0.013, -0.009, depth), 0.013, 0.012, [0.37, 0.19, 0.065]);
    }
    k
}

// Elliptic profiles leave room for the shoulder blades and the swinging arms.
fn profile<const N: usize>(y: f32, rx: f32, rz: f32) -> [Triple; N] {
    std::array::from_fn(|i| {
        let (s, c) = (TAU * (i as f32 + 0.5) / N as f32).sin_cos();
        [rx * c, y, -0.083 + rz * s]
    })
}

fn course<const N: usize>(k: &mut Kit, low: [Triple; N], high: [Triple; N], c: Triple, contrast: f32) {
    for i in 0..N {
        let j = (i + 1) % N;
        let light = if i % 2 == 0 { 1. + contrast } else { 1. - contrast };
        k.face(&[low[i], high[i], high[j], low[j]], c.map(|v| v * light));
    }
}

/// Same back socket, suspension and fill line regardless of the produce.
pub(crate) fn wicker(stage: usize) -> (Kit, f32) {
    let mut k = harness();
    let mut last = profile::<12>(-0.085, 0.063, 0.052);
    k.face(&last, OAK);
    for (i, (y, w, d, dye)) in [
        (-0.075, 0.068, 0.056, OAK),
        (-0.049, 0.074, 0.059, [0.32, 0.152, 0.038]),
        (-0.025, 0.080, 0.062, [0.41, 0.220, 0.065]),
        (0., 0.086, 0.065, [0.34, 0.17, 0.044]),
        (0.024, 0.092, 0.068, [0.45, 0.25, 0.082]),
        (0.042, 0.096, 0.070, OAK),
        (0.045, 0.101, 0.074, HEMP),
        (0.058, 0.101, 0.074, [0.50, 0.26, 0.072]),
        (0.061, 0.092, 0.065, HEMP),
    ]
    .into_iter()
    .enumerate()
    {
        let next = profile(y, w, d);
        course(&mut k, last, next, dye, if i % 2 == 0 { 0.14 } else { -0.14 });
        last = next;
    }
    let level = [0.026, 0.046, 0.060][stage];
    let mut floor = profile::<12>(level, 0.092, 0.066);
    floor.reverse();
    k.face(&floor, [0.086, 0.037, 0.012]);
    for (a, b) in profile::<12>(-0.082, 0.065, 0.054).into_iter().zip(profile::<12>(0.044, 0.098, 0.071)) {
        k.beam(a, b, 0.007, 0.007, HEMP);
    }
    (k, level)
}

fn creel(stage: usize) -> Kit {
    let (mut k, level) = wicker(stage);
    for (x, y, z, r, c) in [
        (-0.052, 0.060, -0.100, 0.032, [0.69, 0.046, 0.014]),
        (0.008, 0.060, -0.118, 0.035, [0.91, 0.126, 0.009]),
        (0.056, 0.060, -0.082, 0.034, [0.46, 0.022, 0.018]),
        (0.018, 0.060, -0.042, 0.030, [0.55, 0.31, 0.011]),
        (-0.039, 0.060, -0.047, 0.031, [0.45, 0.015, 0.009]),
        (-0.011, 0.080, -0.077, 0.039, [0.78, 0.044, 0.013]),
    ]
    .into_iter()
    .take([2, 5, 6][stage])
    {
        k.dome([x, y - 0.060 + level, z], r, r, 7, c);
    }
    for side in [-1., 1.] {
        k.beam([side * 0.055, 0.033, -0.03], [side * 0.05, 0.058, 0.], 0.015, 0.01, HIDE);
        if stage < 2 {
            continue;
        }
        let v = |x: f32, y, z| [x * side, y, z];
        let a = v(0.026, 0.083, -0.100);
        let b = v(0.094, 0.112, -0.124);
        let m = v(0.059, 0.104, -0.119);
        k.face(&[a, m, b, v(0.042, 0.10, -0.136)], [0.097, 0.23, 0.024]);
        k.face(&[a, v(0.065, 0.100, -0.088), b, m], [0.24, 0.38, 0.044]);
    }
    k
}

// A gathered bag, an open folded collar and a cluster of angular ochre
// nuggets. Dark canvas gives the broken faces a contrasting outline.
fn ore(stage: usize) -> Kit {
    let mut k = harness();
    let level = [0.56, 0.78, 1.0][stage];
    let height = |y: f32| -0.091 + (y + 0.091) * level;
    let mut last = profile::<10>(-0.091, 0.052, 0.041);
    k.face(&last, HIDE);
    for (y, w, d, c) in [
        (-0.068, 0.083, 0.063, [0.123, 0.055, 0.026]),
        (-0.024, 0.094, 0.076, [0.225, 0.111, 0.052]),
        (0.021, 0.078, 0.062, [0.260, 0.15, 0.077]),
        (0.043, 0.063, 0.052, HIDE),
        (0.047, 0.069, 0.057, HEMP),
        (0.057, 0.069, 0.057, HEMP),
        (0.060, 0.065, 0.054, HIDE),
        (0.077, 0.079, 0.068, [0.167, 0.075, 0.026]),
        (0.081, 0.074, 0.063, [0.34, 0.174, 0.087]),
    ] {
        let next = profile(height(y), w, d);
        course(&mut k, last, next, c, 0.18);
        last = next;
    }
    last.reverse();
    k.face(&last, HIDE);
    for side in [-1., 1.] {
        k.beam([side * 0.045, height(0.040), -0.045], [side * 0.050, 0.052, -0.005], 0.025, 0.013, HIDE);
        k.beam([0., height(0.053), -0.140], [side * 0.023, height(0.004), -0.157], 0.008, 0.008, HEMP);
    }
    k.boxed([0., height(0.053), -0.139], [0.022, 0.018, 0.016], [0.43, 0.24, 0.08]);
    for (x, z, w, h) in [
        (-0.039, -0.103, 0.034, 0.033),
        (0.022, -0.114, 0.036, 0.043),
        (0.038, -0.067, 0.034, 0.024),
        (-0.019, -0.055, 0.037, 0.055),
    ]
    .into_iter()
    .take([1, 2, 4][stage])
    {
        let mut base = profile::<5>(height(0.077), w, w * 0.85);
        let mut top = profile::<5>(height(0.077) + h, w * 0.64, w * 0.53);
        for (a, b) in base.iter_mut().zip(top.iter_mut()) {
            a[0] += x;
            a[2] += z + 0.083;
            b[1] += 0.36 * b[0];
            b[0] += 0.89 * x;
            b[2] += z + 0.079;
        }
        course(&mut k, base, top, [0.90, 0.41, 0.026], 0.30);
        top.reverse();
        k.face(&top, [1., 0.70, 0.114]);
    }
    k
}

// A flat pack board with a toe rail and two slabs of blue-grey limestone.
// Offset the corners and break the top edges rather than piling cubes.
fn blocks(stage: usize) -> Kit {
    let mut k = harness();
    k.boxed([0., -0.067, -0.084], [0.23, 0.017, 0.156], OAK);
    k.boxed([0., -0.051, -0.154], [0.222, 0.024, 0.016], HIDE);
    let thickness = if stage == 0 { 0.033 } else { 0.060 };
    for (x, y, w, d, h, dye) in [
        (0.005, -0.059, if stage == 0 { 0.083 } else { 0.11 }, 0.062, thickness, [0.24, 0.27, 0.31]),
        (-0.006, 0.001, 0.094, 0.054, 0.054, [0.38, 0.405, 0.443]),
    ]
    .into_iter()
    .take(if stage == 2 { 2 } else { 1 })
    {
        let ring = |v: f32, t: f32| {
            [[-0.78, -1.], [0.86, -1.], [1., -0.71], [1., 0.57], [0.68, 1.], [-0.83, 1.], [-1., 0.64], [-1., -0.48]]
                .map(|[a, b]| [x + a * (w - t), y + v, -0.081 + b * (d - t)])
        };
        let foot = ring(0., 0.005);
        let low = ring(0.008, 0.);
        let high = ring(h - 0.011, 0.);
        let mut top = ring(h, 0.009);
        k.face(&foot, dye);
        course(&mut k, foot, low, dye.map(|v| 0.6 * v), 0.10);
        course(&mut k, low, high, dye, 0.09);
        course(&mut k, high, top, dye.map(|v| 1.21 * v), 0.14);
        top.reverse();
        k.face(&top, dye);
    }
    for side in [-1., 1.] {
        let x = side * 0.054;
        let top = [-0.023, 0.004, 0.058][stage];
        let depth = if stage == 2 { -0.131 } else { -0.14 };
        band(
            &mut k,
            [
                [x, top, 0.],
                [x, top, -0.033],
                [x, top, depth],
                [x, top - 0.012, depth - 0.011],
                [x, -0.039, -0.165],
                [x, -0.057, -0.165],
                [x, -0.078, -0.164],
                [x, -0.078, -0.009],
                [x, -0.041, 0.],
            ],
            0.018,
            HIDE,
        );
        k.boxed([x, -0.052, -0.165], [0.023, 0.009, 0.008], BRASS);
    }
    k
}
