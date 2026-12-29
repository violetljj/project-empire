//! Demountable camp fittings. Larch, undyed felt and red bindings; no masonry.
use super::{Kit, Site};
use bevy::prelude::Vec3;
use std::f32::consts::TAU;

type Dye = [f32; 3];
const WOOL: Dye = [0.556, 0.464, 0.315];
const FELT: Dye = [0.323, 0.228, 0.143];
const RED: Dye = [0.277, 0.073, 0.035];
const LARCH: Dye = [0.144, 0.077, 0.039];
const REED: Dye = [0.332, 0.204, 0.093];
const CORD: Dye = [0.386, 0.273, 0.144];
const DARK: Dye = [0.056, 0.031, 0.019];

// A continuous two-pitch cloth over a bowed spine. The seams share vertices;
// the trough is lower between poles and each tied end has a real overhang.
fn tilt(k: &mut Kit, at: [f32; 2], span: [f32; 2], h: f32, cloth: Dye) {
    let [x, z] = at;
    let [w, d] = span;
    let p = |u: f32, v: f32| {
        let lift = (1. - v.abs()) * d * 0.228;
        [
            x + u * w * 0.50,
            h + lift - (1. - u * u) * w * 0.077,
            z + v * d * 0.5,
        ]
    };
    for side in [-1., 1.] {
        let tip = p(side, 0.);
        k.beam([x + side * w * 0.462, 0.026, z], tip, 0.062, 0.064, LARCH);
        k.boxed([tip[0], tip[1], z], [0.081, 0.108, 0.083], RED);
        for end in [-1., 1.] {
            let knot = p(side, end);
            k.beam(
                [x + side * w * 0.43, 0.04, z + end * d * 0.422],
                knot,
                0.045,
                0.046,
                REED,
            );
            k.beam(knot, tip, 0.038, 0.035, LARCH);
        }
    }
    // Let the red edging turn down over the eave. Keep a tight fold
    // at the ridge; long felt panels belly slightly between the ties.
    let felt = Vec3::from(cloth);
    let edging = Vec3::from(RED);
    k.linen(16, 10, |i, j| {
        let u = i as f32 * 0.125 - 1.;
        let v: f32 = [-1., -0.78, -0.4, -0.086, 0., 0.086, 0.4, 0.78, 1., 1., 1.][j];
        let hang = [0., 0.74, 1.][j.saturating_sub(8)];
        let bow = (1. - u * u) * (v.abs() * TAU * 0.5).sin();
        let ripple = (u * 2. * TAU + 1.13 * v).cos();
        let mut pt = Vec3::from(p(u, v));
        pt.x += 0.022 * u;
        pt.y += 0.028 - (0.019 + 0.006 * ripple) * bow - hang * (0.078 + 0.009 * ripple);
        pt.z += 0.023 * v + hang * (0.009 + 0.007 * ripple);
        let col = if j == 10 {
            Vec3::from(REED)
        } else if j == 9 || i == 0 || i == 16 {
            edging
        } else if i.is_multiple_of(4) {
            felt * 0.78
        } else {
            felt * (1. - 0.12 * u * u + 0.052 * ripple)
        };
        (pt, col)
    });
}

// A small, closed baggage tent. The darker skirt and overlapped flaps make
// it legible as a low store, rather than a smaller copy of the council ger.
fn baggage(k: &mut Kit, at: [f32; 2], floor: f32, r: f32, h: f32) {
    let [x, z] = at;
    let neck = floor + h * 0.61;
    k.drum([x, floor, z], r * 0.92, r, h * 0.61, 9, FELT);
    k.drum(
        [x, neck - h * 0.136, z],
        r * 1.015,
        r * 1.02,
        h * 0.114,
        9,
        RED,
    );
    k.drum([x, neck, z], r * 1.073, r * 0.68, h * 0.202, 9, WOOL);
    k.drum(
        [x, neck + h * 0.201, z],
        r * 0.687,
        r * 0.218,
        h * 0.19,
        9,
        WOOL,
    );
    k.drum(
        [x, floor + h - 0.01, z],
        r * 0.262,
        r * 0.272,
        0.055,
        9,
        LARCH,
    );
    // Bound seams follow the two changes of pitch. A narrow ribbon on a
    // facet line is enough; no extra poles sticking through the crown.
    for i in [0, 2, 4, 6, 8] {
        let (sin, cos) = (TAU * (i as f32 + 0.5) / 9.).sin_cos();
        let panel = |level: f32, width: f32, side: f32| {
            let r = (width + 0.009) * r;
            [
                x + r * cos - side * sin,
                neck + h * level + 0.005,
                z + r * sin + side * cos,
            ]
        };
        for (a, b, lo, hi) in [(0., 0.202, 1.073, 0.687), (0.202, 0.391, 0.687, 0.221)] {
            k.face(
                &[
                    panel(a, lo, -0.009),
                    panel(a, lo, 0.009),
                    panel(b, hi, 0.009),
                    panel(b, hi, -0.009),
                ],
                REED,
            );
        }
    }
    k.boxed(
        [x, floor + h * 0.30, z + r * 0.927],
        [r * 0.66, h * 0.52, 0.042],
        DARK,
    );
    k.boxed(
        [x + r * 0.07, floor + h * 0.36, z + r * 0.955],
        [r * 0.55, h * 0.419, 0.029],
        WOOL,
    );
}

// Flexible hurdles can wrap a stock pen or sit across an exposed yard.
fn hurdle(k: &mut Kit, a: [f32; 2], b: [f32; 2], h: f32, drape: bool) {
    let at = |t: f32, y: f32| [a[0] + (b[0] - a[0]) * t, y, a[1] + (b[1] - a[1]) * t];
    for t in [0., 0.50, 1.] {
        k.beam(at(t, 0.026), at(t, h + 0.096), 0.065, 0.068, LARCH);
        k.boxed(at(t, h + 0.018), [0.073, 0.053, 0.073], RED);
    }
    for y in [h * 0.52, h] {
        k.beam(at(-0.041, y), at(1.041, y), 0.061, 0.054, REED);
    }
    if drape {
        let end = |t: f32, y: f32| {
            let [x, y, z] = at(t, y);
            [x + (a[1] - b[1]) * 0.064, y, z + (b[0] - a[0]) * 0.064]
        };
        k.face(
            &[
                at(0.092, h + 0.019),
                at(0.416, h + 0.019),
                end(0.416, h * 0.43),
                end(0.092, h * 0.34),
            ],
            WOOL,
        );
        k.face(
            &[
                end(0.092, h * 0.34),
                end(0.416, h * 0.43),
                end(0.416, h * 0.314),
                end(0.092, h * 0.218),
            ],
            RED,
        );
    }
}

fn guy(k: &mut Kit, s: &Site, from: [f32; 2], to: [f32; 2]) {
    let [x, z] = to;
    let y = s.roof(from[0], from[1]);
    let foot = s.roof(x, z).min(0.77);
    k.beam(
        [x, (foot - 0.027).max(0.), z],
        [x, foot + 0.252, z],
        0.052,
        0.056,
        LARCH,
    );
    k.beam(
        [from[0], y - 0.022, from[1]],
        [x, foot + 0.196, z],
        0.027,
        0.027,
        CORD,
    );
    k.boxed([x, foot + 0.19, z], [0.068, 0.056, 0.066], RED);
}

fn council(k: &mut Kit, s: &Site) {
    let (r, height) = match s.variant {
        "castle" => (0.54, 1.316),
        "feudal" => (0.47, 1.028),
        _ => (0.394, 0.833),
    };
    // On the early ger this is ground level. The later khan's tent has two
    // successive high wagon decks; never bury the satellite below those.
    let floor = s.roof(-1.371, -1.323);
    baggage(k, [-1.371, -1.323], floor - 0.012, r, height);
    for side in [-1., 1.] {
        guy(k, s, [side * 0.81, 0.742], [side * 1.60, 1.455]);
    }
    if s.variant == "castle" {
        baggage(
            k,
            [1.377, -1.367],
            s.roof(1.377, -1.367) - 0.019,
            0.413,
            1.016,
        );
    }
}

// The palace has three full original roof stages. Tension lines open out
// into the gaps between the four lower courts; no extra cap on its lantern.
fn palace(k: &mut Kit, s: &Site) {
    for i in 0..6 {
        let a = TAU * i as f32 / 6.;
        let (u, v) = a.sin_cos();
        guy(
            k,
            s,
            [u * 1.097, -0.409 + v * 1.084],
            [u * 2.389, -0.376 + v * 2.185],
        );
    }
    for side in [-1., 1.] {
        hurdle(k, [side * 0.75, 2.317], [side * 1.717, 2.042], 0.741, false);
    }
}

fn hearth(k: &mut Kit, s: &Site) {
    let r = match s.variant {
        "tier1" => 0.462,
        "tier3" => 0.681,
        _ => 0.597,
    };
    // Leave the smoke crown and the horsehair standard to the GLB.
    for side in [-1., 1.] {
        guy(k, s, [side * r * 0.81, -r * 0.712], [side * 0.82, -0.809]);
    }
    match s.variant {
        "tier1" => hurdle(k, [0.338, 0.553], [0.829, 0.307], 0.316, false),
        "tier3" => tilt(k, [0.64, 0.647], [0.593, 0.564], 1.186, WOOL),
        _ => hurdle(k, [-0.783, 0.382], [-0.464, 0.798], 0.487, true),
    }
}

fn rope_gallery(k: &mut Kit, s: &Site) {
    let y = s.h * 0.666;
    for side in [-1., 1.] {
        let x = side * s.w * 0.478;
        k.beam(
            [x * 0.55, y + 0.324, -0.213],
            [x, y - 0.085, -0.334],
            0.051,
            0.049,
            REED,
        );
        k.beam(
            [x * 0.50, y + 0.342, 0.223],
            [x, y - 0.085, 0.33],
            0.049,
            0.049,
            REED,
        );
        k.beam(
            [x, y - 0.085, -0.334],
            [x, y - 0.085, 0.33],
            0.058,
            0.092,
            RED,
        );
        k.face(
            &[
                [x * 0.55, y + 0.324, -0.213],
                [x * 0.50, y + 0.342, 0.223],
                [x, y - 0.085, 0.33],
                [x, y - 0.085, -0.334],
            ],
            FELT,
        );
    }
}

// Two bent larch hoops carry stitched felt clear of the lintel and its banner.
fn gate_cloth(k: &mut Kit, h: f32) {
    let p = |t: f32, z: f32| {
        let (sin, cos) = (t * 1.37).sin_cos();
        [0.498 * sin, h - 0.053 + 0.413 * cos + z.abs() * 0.09, z]
    };
    for i in 0..8 {
        let t = i as f32 * 0.25 - 1.;
        for z in [-0.344, 0.431] {
            k.beam(p(t, z), p(t + 0.25, z), 0.042, 0.043, LARCH);
        }
    }
    k.linen(24, 6, |i, j| {
        let t = i as f32 / 12. - 1.;
        let z = [-0.381, -0.31, -0.171, 0., 0.194, 0.393, 0.469][j];
        let (s, c) = (t * 1.37).sin_cos();
        let edge = t.abs();
        let piping = if j == 0 || j == 6 { 0.005 } else { 0. };
        let mut pt = Vec3::from(p(t, z));
        pt += Vec3::new(s, c, 0.) * (0.033 + 0.017 * edge.powi(6) + piping);
        let colour = if edge > 0.76 || piping > 0. {
            RED
        } else if edge < 0.26 {
            FELT
        } else {
            WOOL
        };
        let seam = if i.is_multiple_of(3) { 0.81 } else { 1. };
        (pt, Vec3::from(colour) * seam)
    });
    for side in [-1., 1.] {
        let foot = [side * 0.431, h - 0.284, 0.004];
        for z in [-0.344, 0.431] {
            k.beam(foot, p(side, z), 0.064, 0.061, REED);
        }
        k.beam(p(side, -0.36), p(side, 0.444), 0.063, 0.071, LARCH);
    }
}

// The scalloped windbreak runs behind the stakes, leaving the team marker visible.
fn windbreak(k: &mut Kit) {
    let seam = |x: f32, h: f32| [x, h, -0.256];
    let crest = [
        seam(-0.46, 1.12),
        seam(-0.298, 1.531),
        seam(0.104, 1.123),
        seam(0.456, 1.237),
    ];
    k.beam(seam(-0.466, 0.514), seam(0.46, 0.514), 0.067, 0.065, LARCH);
    for p in crest {
        k.beam([p[0] * 0.93, 0.034, -0.419], p, 0.072, 0.07, LARCH);
        k.beam([p[0] * 0.92, 0.691, 0.008], p, 0.054, 0.05, REED);
    }
    for pair in crest.windows(2) {
        let (a, b) = (pair[0], pair[1]);
        k.beam(a, b, 0.046, 0.046, CORD);
        k.linen(6, 5, |i, j| {
            let u = i as f32 / 6.;
            let v = [0., 0.06, 0.114, 0.46, 0.83, 1.][j];
            let arc = 4. * u * (1. - u);
            let mut pt = Vec3::from(a).lerp(Vec3::from(b), u);
            pt.y = pt.y * (1. - v) + 0.49 * v - arc * 0.014;
            pt.z += 0.029 + (v * TAU * 0.5).sin() * arc * 0.042;
            let dye = if j <= 1 { RED } else { FELT };
            (pt, Vec3::from(dye) * (0.86 + 0.14 * arc))
        });
    }
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    match role {
        "town_center" => council(k, s),
        "house" => hearth(k, s),
        "wonder" => palace(k, s),
        "market" => {
            baggage(k, [-0.963, 0.906], 0.071, 0.391, 0.827);
            hurdle(k, [-0.433, 1.311], [0.088, 1.257], 0.516, true);
        }
        "khan_ger_fort" => {
            for side in [-1., 1.] {
                guy(k, s, [side * 0.711, -0.012], [side * 1.36, 0.49]);
                hurdle(k, [side * 0.771, 0.91], [side * 1.225, 0.612], 0.609, false);
            }
        }
        "castle" => {
            tilt(k, [0., 1.93], [1.743, 0.863], 2.079, WOOL);
            baggage(k, [-1.11, 1.061], 0.075, 0.529, 1.163);
        }
        "monastery" => {
            // Wind screens frame the already hanging drum and raised rear hall.
            for side in [-1., 1.] {
                hurdle(k, [side * 0.732, 1.131], [side * 1.264, 0.57], 0.766, true);
                guy(k, s, [side * 0.656, 0.023], [side * 1.323, 0.602]);
            }
        }
        "university" => hurdle(k, [0.219, 0.92], [1.326, 0.755], 0.521, true),
        "guild_hall" => tilt(k, [-0.875, -0.69], [1.016, 0.811], 1.227, WOOL),
        "treasury_vault" => baggage(k, [-0.991, -0.644], 0.068, 0.38, 0.939),
        "barracks" => baggage(k, [-1.063, 1.042], 0.081, 0.374, 0.899),
        "archery_range" => tilt(k, [-0.827, 0.916], [1.021, 0.591], 0.887, FELT),
        "stable" => {
            tilt(k, [0.911, -0.382], [0.827, 1.427], 1.103, WOOL);
            hurdle(k, [-1.126, 1.005], [-0.201, 1.052], 0.692, true);
        }
        "war_camp" => hurdle(k, [0.759, -0.711], [0.819, 0.543], 0.57, true),
        "blacksmith" => tilt(k, [0.566, 0.933], [1.176, 0.606], 1.016, FELT),
        "arsenal" => hurdle(k, [-1.132, 0.998], [0.143, 1.182], 0.816, true),
        "siege_workshop" => hurdle(k, [-1.311, 0.919], [-0.357, 1.251], 0.688, true),
        "lumber_camp" => hurdle(k, [-0.835, 0.316], [-0.724, 0.864], 0.614, false),
        "mining_camp" => tilt(k, [0.594, 0.566], [0.604, 0.683], 0.922, WOOL),
        "dock" => hurdle(k, [-0.826, -1.108], [0.087, -1.113], 0.731, true),
        "granary" => tilt(k, [0.652, 0.515], [0.548, 0.571], 0.674, FELT),
        "mill" => {
            for f in [-1., 1.] {
                guy(k, s, [f * 0.401, -0.348], [f * 0.899, -0.828]);
            }
        }
        "warehouse" => hurdle(k, [-0.876, 0.941], [-0.029, 0.926], 0.621, true),
        "trade_waystation" => baggage(k, [-0.605, 0.577], 0.068, 0.30, 0.768),
        "farm" | "ovoo_pasture" => {
            // A bent paddock with a gap toward the central stone mound.
            let w = s.w;
            hurdle(
                k,
                [0.101 * w, 0.374 * w],
                [0.401 * w, 0.165 * w],
                0.513,
                true,
            );
            hurdle(
                k,
                [0.401 * w, 0.165 * w],
                [0.422 * w, -0.312 * w],
                0.511,
                false,
            );
        }
        "keep_tower" | "outpost" | "watch_tower" => rope_gallery(k, s),
        "harbor_fort" => hurdle(k, [-0.632, 0.44], [0.048, 0.774], 1.374, false),
        "stone_bastion" => tilt(k, [-0.742, -0.631], [0.762, 0.903], 1.539, FELT),
        "palisade_gate" => gate_cloth(k, s.h),
        "stone_gate" => {
            let y = s.roof(0., 0.);
            for side in [-1., 1.] {
                k.beam(
                    [side * 0.414, y - 0.189, -0.326],
                    [side * 0.413, y + 0.172, 0.159],
                    0.05,
                    0.056,
                    REED,
                );
            }
            k.face(
                &[
                    [-0.41, y - 0.145, -0.326],
                    [0.41, y - 0.145, -0.326],
                    [0.41, y + 0.179, 0.162],
                    [-0.41, y + 0.179, 0.162],
                ],
                FELT,
            );
        }
        "palisade_wall" => windbreak(k),
        "stone_wall" => {
            let z = 0.442;
            k.beam([-0.419, 0.557, z], [0.419, 0.728, z], 0.089, 0.056, REED);
            for x in [-0.357, 0.357] {
                k.beam([x, 0.056, 0.477], [x, 0.799, z * 0.75], 0.067, 0.073, LARCH);
            }
        }
        "landmark_feudal_eco" => tilt(k, [0.841, -0.828], [0.926, 0.722], 1.111, WOOL),
        "landmark_feudal_mil" => hurdle(k, [0.904, 0.647], [1.334, -0.601], 0.731, true),
        "landmark_castle_eco" => {
            for side in [-1., 1.] {
                guy(k, s, [side * 0.51, -0.022], [side * 1.389, -1.153]);
            }
        }
        "landmark_castle_mil" => tilt(k, [0.848, 0.983], [1.035, 0.677], 1.257, FELT),
        "landmark_imperial_eco" => hurdle(k, [-1.51, 1.587], [-0.439, 1.714], 0.93, true),
        "landmark_imperial_mil" => baggage(k, [-1.161, -1.104], 0.063, 0.554, 1.341),
        _ => {}
    }
}
