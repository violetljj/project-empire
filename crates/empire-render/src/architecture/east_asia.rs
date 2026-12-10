//! The ward is axial. Tile caps, lacquered frames and court walls run on the
//! grid, leaving the central stair, ward axis and original hall readable.
use super::{Kit, Site};

type Paint = [f32; 3];
const TILES: Paint = [0.099, 0.111, 0.109];
const RIDGE: Paint = [0.193, 0.195, 0.174];
const PINE: Paint = [0.140, 0.067, 0.035];
const RED: Paint = [0.294, 0.065, 0.030];
const CLAY: Paint = [0.377, 0.282, 0.166];
const LIME: Paint = [0.502, 0.439, 0.328];
const STONE: Paint = [0.285, 0.269, 0.224];
const GILT: Paint = [0.534, 0.278, 0.074];

// Hipped cover measured to the posts below. Separate corner fans pull the
// eave upwards at both ends; the central field retains a shallow swept fall.
fn eaves(k: &mut Kit, center: [f32; 3], span: [f32; 2], rise: f32) {
    let [x, y, z] = center;
    let [a, b] = span.map(|r| r * 0.5);
    let lip = rise * 0.24;
    let t = (rise * 0.17).clamp(0.035, 0.071);
    for side in [-1., 1.] {
        let point = |u: f32, v: f32| {
            let lift = if u.abs() > 0.8 { lip * (1. - v) } else { 0. };
            [
                x + u * a * (1. - 0.46 * v),
                y + rise * v * (0.41 + 0.59 * v) + lift,
                z + side * b * (1. - v),
            ]
        };
        for (u, v) in [(-1., -0.641), (-0.641, 0.641), (0.641, 1.)] {
            let start = point(u, 0.);
            let end = point(v, 0.);
            k.beam(start, end, t, t, RIDGE);
            for (lo, hi) in [(0., 0.44), (0.44, 1.)] {
                k.face(
                    &[point(u, lo), point(v, lo), point(v, hi), point(u, hi)],
                    TILES,
                );
            }
        }
        // The ceramic rolls narrow toward the ridge. Their fold follows the
        // same break as the tile bed instead of slicing across the swept plane.
        let rolls = if a > 0.89 { 7 } else { 5 };
        for i in 0..rolls {
            let u = (i as f32 / (rolls - 1) as f32 - 0.5) * 1.152;
            let p = |t: f32, delta: f32| {
                let [x, y, z] = point(u, t);
                [x + delta, y + 0.009, z]
            };
            for (a, b) in [(0., 0.44), (0.44, 1.)] {
                k.face(
                    &[p(a, -0.013), p(a, 0.013), p(b, 0.011), p(b, -0.011)],
                    RIDGE,
                );
            }
        }
        for sign in [-1., 1.] {
            let tip = point(sign, 1.);
            let mid = point(sign, 0.44);
            let tail = point(sign, 0.);
            let cheek = [x + sign * a, y, z];
            k.face(&[tip, mid, cheek], TILES);
            k.face(&[mid, tail, cheek], TILES);
            k.beam(tip, mid, t, t, RIDGE);
            k.beam(mid, tail, t, t, RIDGE);
        }
    }
    k.boxed([x, y + rise, z], [a * 1.24, t * 1.48, t * 1.7], RIDGE);
    for side in [-1., 1.] {
        k.beam(
            [x + side * a * 0.515, y + rise, z],
            [x + side * a * 0.685, y + rise + lip, z],
            t * 1.24,
            t * 1.4,
            RIDGE,
        );
    }
}

// Timber frame with a clear centre. End outriggers pick up the sloping corners.
fn lintel(k: &mut Kit, at: [f32; 2], level: f32, w: f32, depth: f32, rise: f32) {
    let [x, z] = at;
    let t = (w * 0.063).clamp(0.054, 0.108);
    for sign in [-1., 1.] {
        let u = x + sign * w * 0.343;
        k.boxed([u, level * 0.5, z], [t, level, t], RED);
        k.boxed([u, 0.135, z], [t * 2., 0.25, t * 2.], STONE);
        k.boxed(
            [u, level - t * 1.3, z],
            [t * 1.79, t * 1.29, depth * 0.67],
            RED,
        );
        k.boxed(
            [u, level - t * 0.52, z],
            [w * 0.227, t, depth * 0.271],
            PINE,
        );
    }
    k.boxed(
        [x, level - 0.046, z],
        [w * 0.866, 0.106, depth * 0.296],
        RED,
    );
    k.boxed(
        [x, level - 0.131, z + depth * 0.157],
        [w * 0.303, 0.172, 0.054],
        PINE,
    );
    k.boxed(
        [x, level - 0.188, z + depth * 0.186],
        [w * 0.283, 0.028, 0.026],
        GILT,
    );
    eaves(k, [x, level, z], [w, depth], rise);
}

// A covered lateral walk is deliberately long, low and open between columns.
fn walk(k: &mut Kit, x: f32, z: f32, len: f32, h: f32, width: f32) {
    for v in [-0.413, 0., 0.413] {
        let u = z + len * v;
        k.boxed([x, h * 0.5, u], [0.077, h, 0.082], RED);
        k.boxed([x, 0.14, u], [0.127, 0.206, 0.129], STONE);
        k.boxed([x, h - 0.053, u], [width * 0.754, 0.084, 0.097], PINE);
    }
    k.boxed([x, h, z], [width * 0.66, 0.075, len * 0.98], PINE);
    k.taper(
        [x, h + 0.03, z],
        [width, len],
        [0.025, len - width * 0.65],
        width * 0.319,
        TILES,
    );
    for side in [-1., 1.] {
        for along in [-0.246, 0., 0.246] {
            let v = z + along * len;
            let p = |t: f32, dz: f32| {
                [
                    x + side * ((1. - t) * width * 0.5 + t * 0.0125),
                    h + 0.038 + t * width * 0.319,
                    v + dz,
                ]
            };
            k.face(
                &[p(0., -0.014), p(0., 0.014), p(1., 0.012), p(1., -0.012)],
                RIDGE,
            );
        }
    }
    k.boxed(
        [x, h + 0.033 + width * 0.319, z],
        [0.07, 0.067, len - width * 0.47],
        RIDGE,
    );
}

fn screen(k: &mut Kit, at: [f32; 2], w: f32, h: f32, plaster: Paint) {
    let [x, z] = at;
    k.boxed([x, h * 0.50, z], [w, h, 0.115], plaster);
    k.boxed([x, 0.131, z], [w + 0.043, 0.22, 0.146], STONE);
    for u in [x - w * 0.462, x + w * 0.462] {
        k.boxed([u, h * 0.544, z], [0.125, h * 1.08, 0.158], plaster);
        k.boxed([u, h * 1.10, z], [0.164, 0.068, 0.211], RIDGE);
    }
    k.taper(
        [x, h, z],
        [w + 0.058, 0.237],
        [w - 0.04, 0.023],
        0.092,
        TILES,
    );
}

fn court(k: &mut Kit, s: &Site) {
    let late = s.variant == "castle";
    let early = s.variant == "dark";
    for side in [-1., 1.] {
        let x = side * 1.691;
        if early {
            screen(k, [side * 1.34, 1.45], 0.792, 0.593, CLAY);
        } else {
            walk(k, x, 0.722, 0.984, if late { 1.003 } else { 0.825 }, 0.535);
        }
    }
    if late {
        // An open lintel between the two flanking standards, never a third hall.
        lintel(k, [0., 1.575], 1.232, 1.623, 0.64, 0.372);
    }
}

fn domestic(k: &mut Kit, s: &Site) {
    match s.variant {
        "tier1" => screen(k, [-0.58, 0.837], 0.631, 0.396, CLAY),
        "v2" => screen(k, [0.622, 0.777], 0.584, 0.462, LIME),
        "v3" => walk(k, -0.819, 0.138, 0.836, 0.688, 0.336),
        "tier3" => lintel(k, [-0.207, 0.766], 0.825, 1.017, 0.403, 0.231),
        _ => {
            // Clear the double door on the right-hand bay.
            screen(k, [-0.471, 0.762], 0.818, 0.509, LIME);
            k.boxed([-0.471, 0.368, 0.825], [0.381, 0.196, 0.038], PINE);
            k.boxed([-0.471, 0.368, 0.844], [0.322, 0.136, 0.029], CLAY);
        }
    }
}

fn terrace(k: &mut Kit, at: [f32; 2], distance: f32, base: f32, top: f32) {
    let [x, z] = at;
    for i in 0..=3 {
        let f = i as f32 / 3.;
        let h = (top - base) * f + base;
        let v = z - distance * f;
        k.boxed([x, h * 0.504, v], [0.098, h, 0.103], STONE);
        k.boxed([x, h + 0.015, v], [0.138, 0.081, 0.14], LIME);
    }
    k.beam(
        [x, base - 0.04, z],
        [x, top - 0.04, z - distance],
        0.082,
        0.068,
        LIME,
    );
}

// Cornice pendants hang from actual eave returns, not the global highest point.
fn drops(k: &mut Kit, s: &Site, at: [f32; 2], r: f32) {
    let [u, z] = at;
    for x in [-u, u] {
        let y = s.roof(x, z);
        let bottom = y - r * 3.9;
        k.beam([x, y, z], [x, bottom + r, z], 0.028, 0.029, PINE);
        k.drum([x, bottom, z], r, r * 0.48, r * 1.49, 7, GILT);
        k.drum(
            [x, bottom - r * 0.54, z],
            r * 0.32,
            r * 0.3,
            r * 0.59,
            6,
            RED,
        );
    }
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    match role {
        "town_center" => court(k, s),
        "house" => domestic(k, s),
        "castle" => {
            for side in [-1., 1.] {
                walk(k, side * 2.131, 0.017, 2.706, 1.604, 0.558);
            }
        }
        "wonder" => {
            // The round altar already carries three distinct roofs. Carry the
            // stair down through the terraces with paired stone balustrades.
            for x in [-0.703, 0.703] {
                terrace(k, [x, 2.969], 1.62, 0.406, 1.512);
            }
            for x in [-2.379, 2.379] {
                screen(k, [x, 1.924], 0.912, 0.782, LIME);
            }
        }
        "market" => lintel(k, [0., 1.103], 1.252, 1.269, 0.571, 0.315),
        "monastery" => eaves(k, [0.841, 1.429, 0.55], [1.136, 0.837], 0.408),
        "university" => screen(k, [0.077, 1.207], 1.396, 0.529, LIME),
        "imperial_academy" => {
            // On the stone observation platform the bronze sphere needs open sky.
            for x in [-0.643, 0.163] {
                terrace(k, [x, 1.324], 0.607, 0.251, 0.993);
            }
        }
        "pagoda_beacon" => drops(k, s, [0.684, 0.548], 0.076),
        "guild_hall" => eaves(k, [0., 1.398, 0.853], [2.575, 0.561], 0.365),
        "treasury_vault" => lintel(k, [0., 1.046], 1.13, 1.33, 0.516, 0.299),
        "barracks" => walk(k, -1.21, 0.529, 1.351, 0.981, 0.516),
        "archery_range" => walk(k, -1.217, 0.142, 1.077, 0.823, 0.442),
        "stable" => {
            k.boxed([0.71, 0.274, 0.901], [0.571, 0.4, 0.231], PINE);
            k.taper(
                [0.71, 0.464, 0.901],
                [0.556, 0.232],
                [0.429, 0.086],
                0.116,
                [0.441, 0.287, 0.106],
            );
            walk(k, 0.994, 0.428, 0.856, 0.806, 0.478);
        }
        "blacksmith" => screen(k, [-0.449, 0.921], 1.104, 0.442, CLAY),
        "siege_workshop" => walk(k, 1.081, 0.727, 1.116, 1.136, 0.603),
        "arsenal" => lintel(k, [-0.449, 0.809], 1.034, 1.329, 0.588, 0.319),
        "ward_arsenal" => screen(k, [-0.409, 0.787], 0.901, 0.643, CLAY),
        "ward_workshop" => walk(k, 0.776, 0.512, 0.789, 0.872, 0.373),
        "ward_drill" => screen(k, [0.639, 0.27], 0.537, 0.716, CLAY),
        "war_camp" => screen(k, [0.534, 0.669], 0.714, 0.432, CLAY),
        "farm" => {
            // Slotted timber water gates at the front of the two rice paddies.
            for x in [-0.69, 0.69] {
                for side in [-1., 1.] {
                    k.boxed(
                        [x + side * 0.215, 0.224, 1.248],
                        [0.068, 0.431, 0.077],
                        PINE,
                    );
                }
                k.boxed([x, 0.338, 1.24], [0.581, 0.056, 0.081], PINE);
                k.boxed([x, 0.155, 1.24], [0.379, 0.156, 0.069], CLAY);
            }
        }
        "lumber_camp" => walk(k, 0.749, -0.511, 0.826, 0.641, 0.403),
        "mining_camp" => eaves(k, [-0.152, 1.236, 0.203], [1.416, 0.641], 0.212),
        "mill" => screen(k, [-0.478, 0.704], 0.789, 0.421, LIME),
        "granary" => lintel(k, [-0.292, 0.535], 0.777, 0.951, 0.471, 0.213),
        "dock" => lintel(k, [-0.64, 0.724], 1.15, 1.109, 0.573, 0.269),
        "harbor_fort" => screen(k, [0., 0.622], 0.718, 0.78, CLAY),
        "keep_tower" => drops(k, s, [0.743, 0.615], 0.086),
        "watch_tower" | "outpost" => drops(k, s, [s.w * 0.351, s.d * 0.314], 0.066),
        "stone_bastion" => {
            for x in [-0.891, 0.891] {
                screen(k, [x, 0.639], 0.508, 1.419, STONE);
            }
        }
        "stone_gate" => drops(k, s, [0.395, 0.186], 0.042),
        "palisade_gate" => {
            let y = s.roof(0., 0.021);
            k.boxed([0., y, 0.021], [0.83, 0.082, 0.162], RED);
            eaves(k, [0., y + 0.031, 0.021], [0.957, 0.355], 0.153);
        }
        "stone_wall" => {
            // Straight courses allow adjacent wall pieces to meet without
            // repeating little upturned roofs at every one-tile join.
            let y = s.h * 0.858;
            k.taper([0., y, 0.], [0.999, 0.517], [0.999, 0.046], 0.157, TILES);
            k.boxed([0., y + 0.158, 0.], [0.999, 0.044, 0.082], RIDGE);
            for sign in [-1., 1.] {
                for i in 0..7 {
                    let x = (i - 3) as f32 / 7.;
                    k.beam(
                        [x, y, sign * 0.263],
                        [x, y + 0.161, sign * 0.022],
                        0.025,
                        0.028,
                        RIDGE,
                    );
                }
            }
        }
        "palisade_wall" => {
            for x in [-0.339, 0.339] {
                k.beam(
                    [x, 0.038, 0.31],
                    [x, s.h * 0.729, 0.039],
                    0.073,
                    0.077,
                    PINE,
                );
            }
        }
        _ => {}
    }
}
