//! The guild builds in fired brick, scarfed timber and folded slate. The yards
//! stay open for the original waterwheels, bellows, cart paths and loading cranes.
use super::{Kit, Site};

const BRICK: [f32; 3] = [0.279, 0.081, 0.038];
const ASH: [f32; 3] = [0.268, 0.243, 0.212];
const SLATE: [f32; 3] = [0.073, 0.091, 0.106];
const OAK: [f32; 3] = [0.155, 0.078, 0.034];
const HEART: [f32; 3] = [0.246, 0.135, 0.063];
const COPPER: [f32; 3] = [0.393, 0.173, 0.07];
const TAR: [f32; 3] = [0.055, 0.038, 0.026];

// The counting-house oriel steps out over two stone corbels. A clipped hip
// and short copper ridge leave a quite different profile from the big hall.
fn oriel(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3]) {
    let t = w.min(d) * 0.096;
    k.taper([x, 0., z], [0.735 * w, 0.694 * d], [0.638 * w, 0.601 * d], h * 0.574, BRICK);
    for side in [-1., 1.] {
        let px = x + side * 0.277 * w;
        k.beam(
            [px, 0.339 * h, z + d * 0.249],
            [px, h * 0.545, z + d * 0.466],
            t * 1.33,
            t * 1.14,
            ASH,
        );
    }
    k.boxed([x, 0.551 * h, z], [0.916 * w, 0.097 * h, 0.925 * d], OAK);
    k.boxed([x, 0.77 * h, z], [0.848 * w, 0.371 * h, 0.851 * d], HEART);
    k.boxed([x, 0.785 * h, z + d * 0.429], [0.687 * w, 0.206 * h, t * 0.459], TAR);
    for i in -1..=1 {
        k.boxed(
            [x + w * 0.194 * i as f32, 0.764 * h, z + 0.449 * d],
            [t * 0.71, 0.35 * h, t * 0.6],
            OAK,
        );
    }
    k.boxed([x, h * 0.968, z], [0.953 * w, 0.069 * h, 0.979 * d], COPPER);
    k.taper([x, h, z], [w, d], [w * 0.467, d * 0.255], w * 0.304, SLATE);
    k.taper(
        [x, h + w * 0.303, z],
        [w * 0.473, d * 0.271],
        [0.044 * w, 0.21 * d],
        w * 0.222,
        SLATE,
    );
}

// Roof the loading stage, but don't close off the street. The ridge continues
// beyond the gable as a short timber lift under a triangular frame.
fn loft(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], lift: bool) {
    let t = w.min(d) * 0.091;
    let top = h + 0.435 * w;
    let front = z + 0.5 * d;
    for side in [-1., 1.] {
        let px = x + side * 0.397 * w;
        for end in [-1., 1.] {
            let pz = z + end * 0.381 * d;
            k.taper([px, 0., pz], [1.73 * t, 1.73 * t], [1.38 * t, 1.38 * t], 0.341 * h, BRICK);
            k.boxed([px, 0.654 * h, pz], [t, 0.688 * h, t], OAK);
        }
        k.beam(
            [px, h * 0.624, front - 0.119 * d],
            [x + side * 0.106 * w, h, front - 0.119 * d],
            t,
            t,
            HEART,
        );
        k.beam([x + side * 0.511 * w, h, front], [x, top, front], t, t, COPPER);
    }
    k.boxed([x, h, z], [1.021 * w, t, d * 1.04], TAR);
    k.gable([x, h, z], w, d, top - h, SLATE);
    if lift {
        k.beam(
            [x, top - 0.094 * w, z],
            [x, top - 0.094 * w, front + 0.212 * d],
            t * 1.14,
            t * 1.14,
            HEART,
        );
        k.beam([x, h, front], [x, top - 0.094 * w, front + 0.139 * d], t, t, OAK);
        k.boxed([x, top - 0.214 * w, front + 0.181 * d], [t * 0.36, 0.246 * w, t * 0.36], TAR);
    }
}

// Slab lean-to with a full-width slanted roof and contrasting rolled leading edge.
fn shed(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], roof: [f32; 3]) {
    let t = w.min(d) * 0.094;
    let a = [x, h + 0.373 * d, z - 0.5 * d];
    let b = [x, h, z + 0.5 * d];
    k.beam(a, b, w, t, roof);
    for side in [-1., 1.] {
        let px = x + side * w * 0.415;
        for [_, y, pz] in [a, b] {
            k.boxed([px, y * 0.5, pz], [t, y, t], OAK);
        }
        k.beam([px, 0.546 * h, b[2]], [px, h + 0.084 * d, z + 0.123 * d], t, t, HEART);
    }
    k.boxed(b, [w * 1.03, 1.09 * t, 1.113 * t], COPPER);
}

fn spur(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3]) {
    k.taper([x, 0., z], [w, d], [0.729 * w, 0.472 * d], 0.814 * h, BRICK);
    k.boxed([x, 0.79 * h, z], [0.864 * w, 0.113 * h, 0.591 * d], ASH);
    k.taper([x, 0.835 * h, z], [0.821 * w, 0.565 * d], [0.63 * w, 0.334 * d], 0.165 * h, SLATE);
}

// A brick end wall rising through a slate roof in three pairs of crow-steps.
// The masonry turns the corner, so the gable still reads from the side.
fn crow_steps(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3]) {
    k.boxed([x, h * 0.5, z], [w * 0.896, h, d * 0.922], BRICK);
    k.gable([x, h, z], w, d, w * 0.547, SLATE);
    for i in 0..4 {
        let width = (1. - i as f32 * 0.253) * w;
        let y = h + i as f32 * 0.165 * w;
        let pz = z + 0.452 * d;
        k.boxed([x, y + 0.062 * w, pz], [width, 0.179 * w, 0.112 * d], BRICK);
        k.boxed([x, y + 0.142 * w, pz], [width + 0.045 * w, 0.047 * w, 0.154 * d], ASH);
    }
    for sign in [-1., 1.] {
        k.boxed(
            [x + sign * 0.154 * w, h * 0.804, z + 0.468 * d],
            [w * 0.16, 0.276 * h, 0.052 * d],
            TAR,
        );
    }
}

// The raised gallery leans out towards the court. Splayed feet and knee braces
// carry the projecting top storey; leave the entire lower span open.
fn jetty(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3]) {
    let t = w.min(d) * 0.113;
    let front = z + 0.484 * d;
    for side in [-1., 1.] {
        let px = x + side * 0.389 * w;
        for end in [-1., 1.] {
            k.beam([px, 0., z + end * 0.344 * d], [px, 0.692 * h, z + end * 0.221 * d], t, t, OAK);
        }
        k.beam([px, 0.299 * h, z + 0.275 * d], [px, 0.663 * h, front], t, t, HEART);
        k.boxed([px, 0.84 * h, z + 0.403 * d], [t, 0.343 * h, t], OAK);
        k.boxed([px, 0.84 * h, z - 0.367 * d], [t, 0.343 * h, t], OAK);
    }
    k.boxed([x, 0.665 * h, z], [w, 0.078 * h, d], HEART);
    k.boxed([x, 0.752 * h, front], [w, 0.158 * h, t], BRICK);
    k.boxed([x, 0.827 * h, front], [w * 1.04, t * 0.645, t * 1.24], COPPER);
    k.boxed([x, h, z], [w * 1.085, t, d * 1.061], TAR);
    k.gable([x, h, z], w * 1.061, d * 1.058, w * 0.407, SLATE);
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    let (w, d, h) = (s.w, s.d, s.h);
    match role {
        "town_center" => match s.variant {
            "dark" => shed(k, [-0.278 * w, 0.176 * d], [0.283 * w, 0.254 * d, 0.313 * h], HEART),
            "feudal" => loft(k, [-0.303 * w, 0.167 * d], [0.224 * w, 0.321 * d, 0.288 * h], false),
            _ => {
                oriel(k, [-0.262 * w, 0.302 * d], [0.222 * w, 0.216 * d, 0.402 * h]);
                loft(k, [0.282 * w, 0.156 * d], [0.204 * w, 0.292 * d, 0.311 * h], false);
            }
        },
        "house" => match s.variant {
            "tier1" => shed(k, [0.271 * w, 0.071 * d], [0.261 * w, 0.308 * d, 0.325 * h], HEART),
            "tier3" => oriel(k, [-0.235 * w, 0.216 * d], [0.256 * w, 0.288 * d, 0.607 * h]),
            "v2" => loft(k, [-0.252 * w, 0.263 * d], [0.247 * w, 0.264 * d, 0.373 * h], false),
            "v3" => shed(k, [0.278 * w, 0.071 * d], [0.309 * w, 0.316 * d, 0.362 * h], SLATE),
            _ => shed(k, [-0.239 * w, 0.291 * d], [0.301 * w, 0.25 * d, 0.337 * h], SLATE),
        },
        "wonder" => {
            // An asymmetrical civic belfry above the east merchant hall. A
            // freestanding timber cage separates the masonry from the spire.
            let (x, z, r) = (0.307 * w, -0.137 * d, 0.087 * w);
            let y = 0.73 * h;
            k.taper([x, 0., z], [2.12 * r, 2.12 * r], [1.703 * r, 1.703 * r], y, BRICK);
            k.boxed([x, y, z], [2.14 * r, 0.198 * r, 2.14 * r], ASH);
            for a in [-0.724, 0.724] {
                for b in [-0.724, 0.724] {
                    k.boxed([x + a * r, y + 0.734 * r, z + b * r], [0.238 * r, 1.494 * r, 0.238 * r], OAK);
                }
            }
            k.drum([x, y + 0.465 * r, z], 0.511 * r, 0.225 * r, 0.966 * r, 8, COPPER);
            k.taper(
                [x, y + 1.386 * r, z],
                [2.491 * r, 2.491 * r],
                [1.387 * r, 1.387 * r],
                0.491 * r,
                SLATE,
            );
            k.drum([x, y + 1.851 * r, z], 0.897 * r, 0.084 * r, 2.407 * r, 8, SLATE);
            k.drum([x, y + 4.212 * r, z], 0.119 * r, 0.014 * r, 0.537 * r, 6, COPPER);
            crow_steps(k, [-0.271 * w, 0.123 * d], [0.181 * w, 0.192 * d, 0.591 * h]);
        }
        "guild_hall" => oriel(k, [0.231 * w, 0.069 * d], [0.244 * w, 0.296 * d, 0.493 * h]),
        "university" => {
            // A high stepped end to the library and a sheltered, elevated
            // passage across the quadrangle, rather than two identical porches.
            crow_steps(k, [0.281 * w, -0.073 * d], [0.248 * w, 0.616 * d, 0.738 * h]);
            jetty(k, [0., 0.167 * d], [0.444 * w, 0.16 * d, 0.417 * h]);
        }
        "monastery" => {
            for z in [-0.319 * d, -0.119 * d, 0.071 * d] {
                spur(k, [0.171 * w, z], [0.143 * w, 0.124 * d, 0.31 * h]);
            }
        }
        "treasury_vault" => loft(k, [-0.079 * w, 0.233 * d], [0.292 * w, 0.308 * d, 0.312 * h], false),
        "market" => oriel(k, [-0.307 * w, -0.143 * d], [0.207 * w, 0.251 * d, 0.326 * h]),
        "mill" => oriel(k, [0.256 * w, -0.069 * d], [0.241 * w, 0.392 * d, 0.509 * h]),
        "farm" => shed(k, [-0.226 * w, -0.29 * d], [0.411 * w, 0.224 * d, 0.297 * h], HEART),
        "granary" => loft(k, [-0.136 * w, 0.257 * d], [0.349 * w, 0.316 * d, 0.423 * h], true),
        "lumber_camp" => shed(k, [0.312 * w, 0.092 * d], [0.225 * w, 0.516 * d, 0.345 * h], HEART),
        "mining_camp" => loft(k, [-0.242 * w, -0.137 * d], [0.348 * w, 0.432 * d, 0.422 * h], true),
        "dock" => {
            jetty(k, [-0.237 * w, -0.091 * d], [0.321 * w, 0.502 * d, 0.766 * h]);
            let peak = [-0.237 * w, 1.018 * h, 0.326 * d];
            k.beam([-0.237 * w, 1.018 * h, -0.091 * d], peak, 0.036 * w, 0.036 * w, HEART);
            k.beam([-0.237 * w, 0.756 * h, 0.137 * d], peak, 0.032 * w, 0.032 * w, OAK);
        }
        "iron_rail_depot" => shed(k, [-0.153 * w, 0.095 * d], [0.375 * w, 0.313 * d, 0.402 * h], SLATE),
        "timber_rail_depot" => {
            // Keep both the towpath and timber running surfaces unobstructed.
            for z in [-0.321 * d, 0.293 * d] {
                k.taper([-0.411 * w, 0., z], [0.118 * w, 0.143 * d], [0.089 * w, 0.094 * d], 0.51 * h, OAK);
            }
            k.boxed([-0.411 * w, 0.43 * h, -0.016 * d], [0.067 * w, 0.111 * h, 0.73 * d], HEART);
        }
        "bellows_foundry" => {
            // Shared by hot and cold states. Leave the mouth and wheel race exposed.
            shed(k, [0.015 * w, -0.315 * d], [0.311 * w, 0.291 * d, 0.466 * h], SLATE);
        }
        "blacksmith" => loft(k, [-0.104 * w, 0.203 * d], [0.244 * w, 0.308 * d, 0.289 * h], true),
        "steam_foundry" => oriel(k, [-0.308 * w, -0.167 * d], [0.234 * w, 0.289 * d, 0.407 * h]),
        "siege_workshop" => shed(k, [-0.232 * w, -0.088 * d], [0.387 * w, 0.236 * d, 0.249 * h], SLATE),
        "arsenal" => oriel(k, [-0.266 * w, -0.131 * d], [0.195 * w, 0.251 * d, 0.51 * h]),
        "guild_armory" => {
            for x in [-0.32 * w, 0.206 * w] {
                spur(k, [x, 0.141 * d], [0.117 * w, 0.218 * d, 0.495 * h]);
            }
        }
        "barracks" => loft(k, [0., -0.271 * d], [0.267 * w, 0.252 * d, 0.431 * h], false),
        "war_camp" => shed(k, [-0.216 * w, -0.29 * d], [0.383 * w, 0.273 * d, 0.368 * h], HEART),
        "stable" => loft(k, [-0.295 * w, 0.101 * d], [0.267 * w, 0.477 * d, 0.397 * h], false),
        "archery_range" => {
            // The short, high east stand overlooks a low, long covered yard.
            jetty(k, [0.268 * w, -0.128 * d], [0.269 * w, 0.514 * d, 0.967 * h]);
            shed(k, [-0.176 * w, -0.069 * d], [0.431 * w, 0.184 * d, 0.322 * h], HEART);
        }
        "castle" => {
            oriel(k, [-0.106 * w, 0.183 * d], [0.172 * w, 0.203 * d, 0.421 * h]);
            for x in [-0.217 * w, 0.212 * w] {
                spur(k, [x, 0.244 * d], [0.083 * w, 0.185 * d, 0.295 * h]);
            }
        }
        "stone_bastion" => {
            for sign in [-1., 1.] {
                spur(k, [sign * 0.161 * w, 0.188 * d], [0.118 * w, 0.297 * d, 0.721 * h]);
            }
        }
        "harbor_fort" => loft(k, [0.198 * w, -0.157 * d], [0.28 * w, 0.31 * d, 0.501 * h], true),
        "outpost" => shed(k, [-0.185 * w, 0.14 * d], [0.403 * w, 0.378 * d, 0.514 * h], HEART),
        "keep_tower" => oriel(k, [-0.171 * w, 0.115 * d], [0.277 * w, 0.299 * d, 0.434 * h]),
        "watch_tower" => spur(k, [-0.261 * w, 0.069 * d], [0.21 * w, 0.291 * d, 0.51 * h]),
        "stone_gate" | "palisade_gate" => loft(k, [0., -0.024 * d], [0.572 * w, 0.396 * d, 0.802 * h], false),
        "stone_wall" | "palisade_wall" => {
            for x in [-0.284 * w, 0.284 * w] {
                spur(k, [x, 0.192 * d], [0.152 * w, 0.321 * d, 0.708 * h]);
            }
        }
        _ => {}
    }
}
