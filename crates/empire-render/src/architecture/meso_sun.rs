//! Sun courts: battered limestone, projecting painted table courses, pierced roof combs.
//! Keep the processional axis empty; the GLBs carry the stairs and the stateful shrines.
use super::{Kit, Site};

const LIME: [f32; 3] = [0.592, 0.509, 0.376];
const COURSE: [f32; 3] = [0.338, 0.302, 0.24];
const OXIDE: [f32; 3] = [0.432, 0.077, 0.036];
const JADE: [f32; 3] = [0.042, 0.239, 0.171];
const HONEY: [f32; 3] = [0.57, 0.297, 0.05];
const SHADE: [f32; 3] = [0.067, 0.049, 0.034];
const REED: [f32; 3] = [0.382, 0.247, 0.098];

// Break up a horizontal parapet with a stepped openwork crest. Leave sky between
// the teeth rather than painting a row of dark squares onto solid masonry.
fn comb(k: &mut Kit, [x, y, z]: [f32; 3], w: f32, h: f32, paint: [f32; 3]) {
    let t = w * 0.146;
    k.boxed([x, y + 0.084 * h, z], [w, h * 0.17, t], COURSE);
    for i in -2..=2 {
        let offset = i as f32;
        let rise = h * (0.84 - 0.242 * offset.abs());
        k.boxed([x + offset * w * 0.198, y + 0.157 * h + rise * 0.5, z], [0.127 * w, rise, t * 0.74], paint);
    }
    k.boxed([x, y + 0.673 * h, z], [0.562 * w, 0.134 * h, t * 0.86], LIME);
    k.boxed([x, y + 0.92 * h, z], [0.251 * w, 0.142 * h, t], HONEY);
}

// A solid sloping talud meets a vertical painted tablero. The narrow side
// returns continue across the back so it still reads in a rotated camera.
fn plinth(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], paint: [f32; 3]) {
    k.taper([x, 0., z], [w, d], [w * 0.77, d * 0.77], h * 0.746, COURSE);
    k.boxed([x, h * 0.763, z], [w * 0.89, h * 0.113, d * 0.89], LIME);
    k.boxed([x, h * 0.869, z], [w * 0.856, h * 0.115, d * 0.856], paint);
    k.boxed([x, h * 0.963, z], [w * 0.942, h * 0.08, d * 0.942], LIME);
}

// Low rectangular portico; the lintel casts a real shadow into the bays.
fn loggia(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], bays: usize, paint: [f32; 3]) {
    let t = (w / bays as f32 * 0.246).min(d * 0.289);
    for i in 0..=bays {
        let px = x + w * 0.815 * (i as f32 / bays as f32 - 0.5);
        for pz in [z - 0.327 * d, z + 0.327 * d] {
            k.taper([px, 0., pz], [t * 1.15, t * 1.15], [t, t], 0.843 * h, LIME);
        }
    }
    k.boxed([x, 0.85 * h, z], [w, 0.137 * h, d], COURSE);
    k.boxed([x, 0.926 * h, z], [w * 0.983, 0.081 * h, d * 0.985], paint);
    k.boxed([x, 0.987 * h, z], [w * 1.012, 0.063 * h, d * 1.032], LIME);
}

// Four-pitch reed roofs belong to everyday work, not to the stone sanctuaries.
fn shade(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3]) {
    let t = w.min(d) * 0.103;
    for side in [-1., 1.] {
        for end in [-1., 1.] {
            k.boxed([x + 0.37 * w * side, h * 0.5, z + 0.374 * d * end], [t, h, t], SHADE);
        }
    }
    k.boxed([x, h, z], [w * 1.021, t, d * 1.021], SHADE);
    k.taper([x, h, z], [w, d], [w * 0.53, d * 0.11], w.min(d) * 0.49, REED);
}

fn stela(k: &mut Kit, [x, z]: [f32; 2], h: f32) {
    let w = h * 0.455;
    k.taper([x, 0., z], [1.33 * w, 1.18 * w], [w, 0.823 * w], 0.253 * h, COURSE);
    k.taper([x, 0.25 * h, z], [w, 0.535 * w], [0.83 * w, 0.503 * w], 0.684 * h, LIME);
    k.boxed([x, 0.934 * h, z], [1.055 * w, 0.137 * h, 0.742 * w], OXIDE);
    k.boxed([x, 0.679 * h, z + 0.261 * w], [0.402 * w, 0.237 * h, 0.055 * w], JADE);
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    let (w, d, h) = (s.w, s.d, s.h);
    match role {
        "harbor_fort" => {
            plinth(k, [-0.236 * w, -0.202 * d], [0.343 * w, 0.323 * d, 1.354 * h], OXIDE);
            comb(k, [-0.236 * w, 1.334 * h, -0.202 * d], 0.297 * w, 0.219 * h, JADE);
        }
        "mining_camp" => stela(k, [-0.185 * w, -0.304 * d], 1.573 * h),
        "farm" => loggia(k, [-0.282 * w, -0.38 * d], [0.334 * w, 0.168 * d, 0.982 * h], 2, OXIDE),
        "barracks" => {
            comb(k, [-0.203 * w, s.roof(-0.203 * w, -0.244 * d) - 0.069, -0.244 * d], 0.353 * w, 0.51 * h, OXIDE)
        }
        "dock" => stela(k, [0.235 * w, -0.287 * d], 1.522 * h),
        _ => {}
    }
    match role {
        "town_center" => {
            let stage = match s.variant {
                "dark" => 0,
                "feudal" => 1,
                _ => 2,
            };
            for side in [-1., 1.] {
                plinth(k, [side * 0.337 * w, 0.19 * d], [0.19 * w, 0.241 * d, h * 0.333], OXIDE);
            }
            if stage > 0 {
                comb(
                    k,
                    [0., s.roof(0., -0.15 * d) - 0.028, -0.15 * d],
                    0.301 * w,
                    w * (0.13 + 0.044 * stage as f32),
                    JADE,
                );
            }
        }
        "house" => {
            let offset = if s.variant == "v3" { 0.189 } else { -0.288 };
            if s.variant == "tier3" {
                loggia(k, [-0.307 * w, 0.198 * d], [0.202 * w, 0.33 * d, 0.464 * h], 1, OXIDE);
            } else if s.variant == "tier1" {
                plinth(k, [-0.299 * w, 0.212 * d], [0.25 * w, 0.33 * d, h * 0.271], COURSE);
            } else {
                shade(k, [offset * w, 0.203 * d], [0.278 * w, 0.272 * d, h * 0.352]);
            }
        }
        "wonder" => {
            let z = -0.157 * d;
            let y = s.roof(0., z) - 0.031;
            let a = 0.349 * w;
            k.taper([0., y, z], [a, 0.258 * d], [a * 0.848, 0.201 * d], 0.105 * w, LIME);
            k.boxed([0., y + 0.048 * w, z + 0.119 * d], [0.088 * w, 0.107 * w, 0.027 * d], SHADE);
            k.boxed([0., y + 0.107 * w, z], [a * 0.955, 0.023 * w, 0.242 * d], OXIDE);
            comb(k, [0., y + 0.116 * w, z], a * 0.954, 0.191 * w, JADE);
            for side in [-1., 1.] {
                stela(k, [0.255 * w * side, 0.315 * d], 0.16 * w);
            }
        }
        "sun_pyramid" => {
            // The construction stages are gameplay states. Nothing above the
            // first terrace: no invented tiers on a bare or incomplete platform.
            for side in [-1., 1.] {
                stela(k, [0.239 * w * side, 0.389 * d], 0.176 * w);
            }
        }
        "castle" => {
            // Emphasise the foot of the existing stair, not a second summit.
            for side in [-1., 1.] {
                plinth(k, [0.202 * w * side, 0.405 * d], [0.13 * w, 0.157 * d, 0.156 * h], JADE);
            }
        }
        "monastery" => {
            comb(k, [0., s.roof(0., -0.15 * d) - 0.02, -0.15 * d], 0.324 * w, 0.242 * w, OXIDE);
            for x in [-0.257 * w, 0.257 * w] {
                stela(k, [x, 0.281 * d], 0.32 * w);
            }
        }
        "university" => {
            loggia(k, [-0.313 * w, 0.214 * d], [0.211 * w, 0.408 * d, 0.46 * h], 1, JADE);
            loggia(k, [0.294 * w, 0.231 * d], [0.183 * w, 0.36 * d, 0.39 * h], 1, JADE);
        }
        "guild_hall" => loggia(k, [-0.014 * w, 0.152 * d], [0.64 * w, 0.23 * d, 0.536 * h], 3, OXIDE),
        "treasury_vault" => {
            plinth(k, [-0.305 * w, 0.148 * d], [0.277 * w, 0.35 * d, 0.565 * h], JADE);
            comb(k, [-0.305 * w, 0.556 * h, 0.148 * d], 0.201 * w, 0.117 * w, OXIDE);
        }
        "market" => {
            shade(k, [-0.255 * w, 0.208 * d], [0.363 * w, 0.312 * d, h * 0.402]);
            shade(k, [0.203 * w, 0.239 * d], [0.299 * w, 0.262 * d, h * 0.319]);
        }
        "barracks" => loggia(k, [0.194 * w, -0.207 * d], [0.414 * w, 0.433 * d, 0.716 * h], 2, OXIDE),
        "war_camp" => shade(k, [0.245 * w, -0.198 * d], [0.378 * w, 0.342 * d, 0.461 * h]),
        "archery_range" => {
            plinth(k, [0.16 * w, -0.327 * d], [0.56 * w, 0.23 * d, 0.431 * h], OXIDE);
            stela(k, [0.357 * w, -0.33 * d], 0.835 * h);
        }
        "stable" => shade(k, [0.257 * w, -0.067 * d], [0.307 * w, 0.634 * d, 0.504 * h]),
        "obsidian_forge" => {
            plinth(k, [-0.225 * w, 0.146 * d], [0.418 * w, 0.334 * d, 0.376 * h], SHADE);
            shade(k, [-0.225 * w, 0.146 * d], [0.427 * w, 0.336 * d, 0.636 * h]);
        }
        "siege_workshop" => loggia(k, [-0.223 * w, 0.19 * d], [0.403 * w, 0.411 * d, 0.659 * h], 1, COURSE),
        "arsenal" => plinth(k, [0.308 * w, 0.055 * d], [0.29 * w, 0.531 * d, 0.714 * h], OXIDE),
        "blacksmith" | "steam_foundry" => shade(k, [-0.247 * w, 0.171 * d], [0.402 * w, 0.378 * d, 0.439 * h]),
        "mill" => plinth(k, [-0.283 * w, 0.177 * d], [0.291 * w, 0.373 * d, 0.47 * h], COURSE),
        "farm" => shade(k, [0.314 * w, -0.331 * d], [0.245 * w, 0.221 * d, 0.425 * h]),
        "lumber_camp" => shade(k, [0.209 * w, -0.201 * d], [0.432 * w, 0.293 * d, 0.403 * h]),
        "mining_camp" => plinth(k, [0.266 * w, -0.16 * d], [0.342 * w, 0.478 * d, 0.535 * h], JADE),
        "granary" => loggia(k, [-0.237 * w, 0.23 * d], [0.319 * w, 0.323 * d, 0.41 * h], 1, HONEY),
        "dock" | "iron_rail_depot" => shade(k, [-0.281 * w, 0.079 * d], [0.297 * w, 0.414 * d, 0.503 * h]),
        "keep_tower" | "watch_tower" => {
            // Broad battered attic with a pierced, stepped profile. The stone ends
            // sit on the old corner piers instead of disappearing behind them.
            let eave = h * 0.866;
            k.taper([0., eave, 0.], [w * 0.759, d * 0.75], [w * 0.579, d * 0.513], h * 0.181, COURSE);
            k.boxed([0., h * 1.044, 0.], [w * 0.758, h * 0.078, d * 0.635], OXIDE);
            if role == "keep_tower" {
                for x in [-0.224, 0.224] {
                    comb(k, [x * w, h * 1.079, 0.], 0.353 * w, h * 0.36, JADE);
                }
            } else {
                comb(k, [0., h * 1.079, 0.], 0.693 * w, h * 0.405, JADE);
            }
        }
        "outpost" => {
            shade(k, [0., 0.], [0.881 * w, 0.852 * d, 0.965 * h]);
            k.boxed([0., h * 1.321, 0.], [0.538 * w, 0.066 * h, 0.134 * d], OXIDE);
        }
        "harbor_fort" => loggia(k, [-0.155 * w, -0.107 * d], [0.574 * w, 0.482 * d, 0.921 * h], 2, JADE),
        "stone_bastion" => {
            // A stepped platform at the back leaves the front stair visible.
            plinth(k, [0., -0.191 * d], [0.554 * w, 0.39 * d, 1.167 * h], JADE);
            comb(k, [0., 1.151 * h, -0.191 * d], 0.452 * w, 0.411 * h, OXIDE);
            for side in [-1., 1.] {
                plinth(k, [side * 0.356 * w, 0.168 * d], [0.231 * w, 0.499 * d, 0.721 * h], OXIDE);
            }
        }
        "palisade_gate" | "stone_gate" => loggia(k, [0., 0.], [0.781 * w, 0.341 * d, 1.14 * h], 1, OXIDE),
        "stone_wall" | "palisade_wall" => {
            plinth(k, [0., 0.01 * d], [0.391 * w, 0.33 * d, 1.054 * h], JADE);
            comb(k, [0., 1.044 * h, 0.], 0.343 * w, 0.398 * h, OXIDE);
        }
        _ => {}
    }
}
