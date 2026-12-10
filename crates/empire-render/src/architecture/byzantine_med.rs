//! Brick arches under warm lime render. The great domes are already on the
//! source buildings: frame them with lower courts, apses and entrance porches.
use super::{Kit, Site};
use std::f32::consts::PI;

const MARBLE: [f32; 3] = [0.595, 0.54, 0.432];
const LIME: [f32; 3] = [0.471, 0.407, 0.316];
const BRICK: [f32; 3] = [0.302, 0.097, 0.051];
const TILE: [f32; 3] = [0.397, 0.116, 0.058];
const BRASS: [f32; 3] = [0.516, 0.307, 0.084];
const OAK: [f32; 3] = [0.167, 0.087, 0.038];

// A real opening, not a black decal. Each arch has a soffit, two spandrels
// and a shared impost at the spring line. All bays meet under one hipped roof.
fn arcade(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], bays: usize) {
    let pitch = w / bays as f32;
    let r = pitch * 0.404;
    let rise = r.min(h * 0.538);
    let spring = h - rise;
    let t = 0.202 * pitch;
    let (back, front) = (z - d * 0.5, z + d * 0.5);
    for i in 0..=bays {
        let pier = x - 0.5 * w + i as f32 * pitch;
        k.boxed([pier, 0.5 * spring, z], [t, spring, d], MARBLE);
        k.boxed([pier, 0.963 * spring, z], [1.24 * t, 0.136 * spring, d * 1.1], BRICK);
        if i == bays {
            break;
        }
        let edge = |i: usize| {
            let (s, c) = (PI * i as f32 / 8.).sin_cos();
            [pier + pitch * 0.5 - c * r, spring + s * rise]
        };
        for j in 0..8 {
            let [a, lo] = edge(j);
            let [b, hi] = edge(j + 1);
            let top = h + 0.057 * pitch;
            k.face(&[[a, lo, front], [b, hi, front], [b, top, front], [a, top, front]], LIME);
            k.face(&[[a, lo, back], [a, top, back], [b, top, back], [b, hi, back]], LIME);
            k.face(&[[a, lo, back], [b, hi, back], [b, hi, front], [a, lo, front]], BRICK);
        }
        // Solid returns above the piers close the spring-to-eave gap.
        for offset in [0.048, 0.952] {
            let y = h + 0.057 * pitch;
            k.boxed([pier + pitch * offset, (spring + y) * 0.5, z], [pitch * 0.096, y - spring, d], LIME);
        }
    }
    for end in [-1., 1.] {
        let y = h + 0.057 * pitch;
        k.boxed(
            [x + end * (w * 0.5 + t * 0.25), (spring + y) * 0.5, z],
            [t * 0.5, y - spring, d],
            LIME,
        );
    }
    k.boxed([x, h + 0.055 * pitch, z], [w + t * 1.38, 0.081 * pitch, d * 1.22], MARBLE);
    k.taper(
        [x, h + 0.087 * pitch, z],
        [w + t * 1.61, d * 1.34],
        [w * 0.86, d * 0.082],
        d * 0.415,
        TILE,
    );
}

// A projecting polygonal apse with a narrow red string course and oxidised
// gold collar. It reads as a lower satellite volume, never a replacement dome.
fn apse(k: &mut Kit, [x, z]: [f32; 2], r: f32, h: f32, vaulted: bool) {
    k.drum([x, 0., z], r, r * 0.96, h, 10, LIME);
    k.drum([x, 0.741 * h, z], r * 0.99, r * 0.99, 0.074 * h, 10, BRICK);
    k.drum([x, 0.954 * h, z], r, r * 1.075, 0.103 * h, 10, MARBLE);
    if vaulted {
        k.dome([x, h * 1.05, z], r * 1.036, 0.793 * r, 10, TILE);
        k.drum([x, h * 1.05 + 0.733 * r, z], 0.133 * r, 0.082 * r, 0.184 * r, 8, BRASS);
    } else {
        k.drum([x, 1.05 * h, z], r * 1.112, r * 0.162, r * 0.548, 10, TILE);
    }
}

// Unlike the shallow tiled court, this is a full-depth barrel-vaulted hall.
// The soffit, brick voussoirs and upper shell share the same spring line.
fn barrel(k: &mut Kit, [x, z]: [f32; 2], [w, d, spring]: [f32; 3]) {
    let (back, front) = (z - d * 0.5, z + d * 0.5);
    let point = |step: usize, r: f32, z: f32| {
        let (s, c) = (PI * step as f32 / 10.).sin_cos();
        [x - r * c, spring + r * s, z]
    };
    for i in 0..10 {
        let rib = |r| [point(i, r, back), point(i, r, front), point(i + 1, r, front), point(i + 1, r, back)];
        let [a, b, c, d] = rib(0.5 * w);
        let [e, f, g, h] = rib(0.39 * w);
        k.face(&[a, b, c, d], TILE);
        k.face(&[e, h, g, f], BRICK);
        let key = if i == 4 || i == 5 { MARBLE } else { LIME };
        k.face(&[f, g, c, b], key);
        k.face(&[e, a, d, h], key);
    }
    for side in [-1., 1.] {
        let px = x + side * 0.445 * w;
        k.boxed([px, spring * 0.5, z], [0.11 * w, spring, d], LIME);
        k.boxed([px, spring * 0.956, z], [0.149 * w, 0.106 * spring, d * 1.04], BRICK);
        k.taper([px, 0., z], [0.192 * w, d * 1.064], [0.141 * w, d * 1.04], spring * 0.249, MARBLE);
    }
}

// The harbour light and the upper galleries have daylight between the drum
// and the cap. A tapering, banded octagon carries the open ring of piers.
fn lantern(k: &mut Kit, [x, z]: [f32; 2], r: f32, h: f32) {
    k.drum([x, 0., z], r * 1.17, r * 0.843, h * 0.689, 8, LIME);
    for y in [0.287, 0.589] {
        let a = r * (1.195 - 0.472 * y);
        k.drum([x, h * y, z], a, a, 0.041 * h, 8, BRICK);
    }
    k.drum([x, 0.677 * h, z], r * 0.846, r * 1.17, h * 0.071, 8, MARBLE);
    for i in 0..6 {
        let (s, c) = (i as f32 * PI / 3.).sin_cos();
        k.boxed(
            [x + c * r * 0.809, 0.874 * h, z + s * r * 0.809],
            [r * 0.245, h * 0.26, r * 0.245],
            LIME,
        );
    }
    k.drum([x, h * 0.988, z], r * 1.139, r * 1.122, h * 0.049, 8, BRICK);
    k.dome([x, h * 1.032, z], r * 1.084, r * 0.862, 8, TILE);
    k.drum([x, h * 1.032 + r * 0.81, z], r * 0.18, r * 0.09, r * 0.308, 6, BRASS);
}

fn pergola(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3]) {
    let t = w.min(d) * 0.094;
    for end in [-1., 1.] {
        let pz = z + end * d * 0.402;
        for side in [-1., 1.] {
            k.boxed([x + side * 0.422 * w, h * 0.5, pz], [t, h, t], LIME);
        }
        k.boxed([x, h, pz], [w, t, t], OAK);
    }
    for i in -2..=2 {
        k.boxed([x + i as f32 * 0.207 * w, h + 0.851 * t, z], [t, 0.91 * t, d], OAK);
    }
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    let (w, d, h) = (s.w, s.d, s.h);
    match role {
        "town_center" => match s.variant {
            "dark" => arcade(k, [-0.234 * w, 0.174 * d], [0.281 * w, 0.206 * d, 0.368 * h], 2),
            "feudal" => apse(k, [0.259 * w, 0.191 * d], 0.12 * w, 0.482 * h, true),
            _ => {
                for side in [-1., 1.] {
                    apse(k, [side * 0.337 * w, -0.189 * d], 0.099 * w, 0.535 * h, true);
                }
                arcade(k, [0., 0.325 * d], [0.233 * w, 0.111 * d, 0.372 * h], 1);
            }
        },
        "house" => match s.variant {
            "tier1" => pergola(k, [-0.248 * w, 0.161 * d], [0.297 * w, 0.263 * d, 0.371 * h]),
            "tier3" => apse(k, [-0.282 * w, -0.169 * d], 0.125 * w, 0.661 * h, false),
            "v2" => pergola(k, [0.239 * w, 0.294 * d], [0.295 * w, 0.217 * d, 0.46 * h]),
            "v3" => arcade(k, [0.169 * w, 0.174 * d], [0.335 * w, 0.17 * d, 0.402 * h], 2),
            _ => arcade(k, [0.114 * w, 0.216 * d], [0.227 * w, 0.196 * d, 0.381 * h], 1),
        },
        "wonder" => {
            // The crossing dome sits between a pierced lantern and a low
            // eastern apse; a deep narthex opens towards the courtyard.
            lantern(k, [-0.334 * w, -0.281 * d], 0.076 * w, 0.87 * h);
            apse(k, [0.348 * w, -0.186 * d], 0.105 * w, 0.593 * h, true);
            barrel(k, [0., 0.25 * d], [0.221 * w, 0.321 * d, 0.269 * h]);
        }
        "monastery" => {
            for side in [-1., 1.] {
                apse(k, [side * 0.271 * w, -0.116 * d], w * 0.132, h * 0.453, false);
            }
        }
        "university" => {
            // A high, vaulted library returns at right angles to the cloister.
            barrel(k, [-0.287 * w, -0.064 * d], [0.288 * w, 0.649 * d, 0.814 * h]);
            arcade(k, [0.059 * w, 0.319 * d], [0.413 * w, 0.119 * d, 0.415 * h], 2);
        }
        "guild_hall" => apse(k, [-0.292 * w, -0.157 * d], 0.136 * w, 0.856 * h, true),
        "treasury_vault" => {
            for side in [-1., 1.] {
                apse(k, [side * 0.292 * w, 0.077 * d], 0.103 * w, 0.671 * h, false);
            }
        }
        "arsenal" => arcade(k, [-0.04 * w, 0.239 * d], [0.38 * w, 0.187 * d, 0.447 * h], 2),
        "market" => arcade(k, [0., -0.063 * d], [0.651 * w, 0.185 * d, 0.941 * h], 3),
        "barracks" => arcade(k, [-0.158 * w, 0.176 * d], [0.391 * w, 0.123 * d, 0.502 * h], 2),
        "theme_barracks" => apse(k, [0.273 * w, -0.219 * d], 0.144 * w, 0.898 * h, true),
        "archery_range" => {
            // Raise one end of the stoa; the long covered yard is still open.
            arcade(k, [0.057 * w, -0.121 * d], [0.6375 * w, 0.149 * d, 0.966 * h], 3);
            apse(k, [-0.339 * w, -0.244 * d], 0.119 * w, 1.185 * h, false);
        }
        "war_camp" => barrel(k, [0.243 * w, -0.179 * d], [0.326 * w, 0.411 * d, 0.582 * h]),
        "stable" => arcade(k, [0.105 * w, 0.212 * d], [0.497 * w, 0.122 * d, 0.531 * h], 3),
        "blacksmith" | "steam_foundry" => {
            // Keep the source kiln mouth and work apron. Continue its existing
            // shoulder as a stepped brick neck rather than another shop roof.
            let (x, z) = (0.233 * w, -0.15 * d);
            let y = s.roof(x, z) - 0.078 * h;
            let r = if role == "blacksmith" { 0.073 * w } else { 0.097 * w };
            k.drum([x, y, z], r, r * 0.607, 0.422 * h, 10, BRICK);
            k.drum([x, y + 0.349 * h, z], r * 0.858, r * 0.79, 0.105 * h, 10, LIME);
            k.drum([x, y + 0.45 * h, z], r * 0.591, r * 0.591, 0.017 * h, 10, [0.048, 0.032, 0.024]);
            barrel(k, [-0.161 * w, 0.116 * d], [0.351 * w, 0.311 * d, 0.499 * h]);
        }
        "siege_workshop" => {
            barrel(k, [0.105 * w, -0.222 * d], [0.442 * w, 0.377 * d, 0.869 * h]);
            arcade(k, [-0.301 * w, 0.086 * d], [0.189 * w, 0.225 * d, 0.575 * h], 1);
        }
        "mill" => pergola(k, [-0.232 * w, 0.204 * d], [0.319 * w, 0.284 * d, 0.399 * h]),
        "lumber_camp" => {
            // Separate drying bays face the stacks; retain a gap to the house.
            for (x, hgt) in [(0.198, 0.861), (0.361, 1.067)] {
                barrel(k, [x * w, -0.139 * d], [0.171 * w, 0.544 * d, hgt * h]);
            }
        }
        "mining_camp" => {
            // A raised stone counting house at the rock face and a low weigh porch.
            apse(k, [-0.329 * w, -0.252 * d], 0.149 * w, 1.161 * h, false);
            arcade(k, [-0.083 * w, 0.132 * d], [0.319 * w, 0.153 * d, 0.575 * h], 1);
        }
        "granary" => arcade(k, [0., 0.176 * d], [0.644 * w, 0.289 * d, 0.497 * h], 2),
        "dock" => {
            // A Pharos at the quay head opposite the hoist, not in the fairway.
            lantern(k, [-0.349 * w, -0.108 * d], 0.102 * w, 1.366 * h);
            barrel(k, [-0.118 * w, -0.188 * d], [0.264 * w, 0.36 * d, 0.521 * h]);
        }
        "iron_rail_depot" => arcade(k, [-0.178 * w, -0.089 * d], [0.421 * w, 0.145 * d, 0.621 * h], 2),
        "aqueduct_cistern" => {
            // Fill the blind west end, leaving the original open channel visible.
            apse(k, [-0.373 * w, -0.223 * d], w * 0.104, h * 1.072, false);
        }
        "olive_estate" => arcade(k, [0.259 * w, -0.265 * d], [0.273 * w, 0.264 * d, 0.686 * h], 1),
        "terraced_vineyard" => pergola(k, [0.083 * w, -0.303 * d], [0.581 * w, 0.212 * d, 0.816 * h]),
        "farm" => pergola(k, [-0.227 * w, -0.264 * d], [0.332 * w, 0.273 * d, 0.984 * h]),
        "castle" => arcade(k, [0., 0.267 * d], [0.41 * w, 0.137 * d, 0.483 * h], 3),
        "theodosian_bastion" => arcade(k, [0., -0.221 * d], [0.298 * w, 0.151 * d, 0.847 * h], 2),
        "harbor_fort" => apse(k, [-0.262 * w, -0.23 * d], w * 0.139, h * 0.912, true),
        "stone_bastion" => {
            for side in [-1., 1.] {
                apse(k, [side * 0.253 * w, -0.262 * d], 0.123 * w, 0.832 * h, false);
            }
        }
        "keep_tower" => apse(k, [0., -0.079 * d], 0.261 * w, h * 0.928, true),
        "watch_tower" => arcade(k, [0.034 * w, 0.264 * d], [0.46 * w, 0.172 * d, 0.434 * h], 1),
        "outpost" => apse(k, [-0.229 * w, 0.121 * d], 0.183 * w, h * 0.535, false),
        "stone_gate" | "palisade_gate" => arcade(k, [0., 0.121 * d], [0.469 * w, 0.231 * d, 0.879 * h], 1),
        "stone_wall" | "palisade_wall" => {
            k.taper([0., 0., 0.157 * d], [0.224 * w, 0.355 * d], [0.188 * w, 0.184 * d], 0.765 * h, LIME);
            k.boxed([0., 0.769 * h, 0.157 * d], [0.223 * w, 0.081 * h, 0.223 * d], BRICK);
        }
        "landmark_feudal_eco" => pergola(k, [-0.019 * w, 0.281 * d], [0.65 * w, 0.194 * d, 0.674 * h]),
        "landmark_feudal_mil" => arcade(k, [0., 0.235 * d], [0.253 * w, 0.145 * d, 0.666 * h], 1),
        "landmark_castle_eco" => {
            for x in [-0.301 * w, 0.301 * w] {
                apse(k, [x, 0.069 * d], 0.097 * w, 0.466 * h, true);
            }
        }
        "landmark_castle_mil" => {
            for x in [-0.321 * w, 0.321 * w] {
                apse(k, [x, -0.144 * d], 0.091 * w, 0.934 * h, false);
            }
        }
        "landmark_imperial_eco" => arcade(k, [0., 0.274 * d], [0.421 * w, 0.108 * d, 0.394 * h], 3),
        "landmark_imperial_mil" => apse(k, [0., -0.137 * d], 0.132 * w, 0.894 * h, true),
        _ => {}
    }
}
