//! Fjord settlements: turf cuts, split ridgeboards and tarred stave construction.
use super::{Kit, Site};

const TAR: [f32; 3] = [0.078, 0.042, 0.022];
const OAK: [f32; 3] = [0.215, 0.115, 0.052];
const CUT: [f32; 3] = [0.346, 0.202, 0.093];
const SOD: [f32; 3] = [0.124, 0.163, 0.062];
const SHAKE: [f32; 3] = [0.114, 0.088, 0.064];
const ROCK: [f32; 3] = [0.235, 0.236, 0.208];

// Cross-gable at right angles to the existing longhouse. The front bargeboards
// actually cross above the ridge; leaving the front open gives a deep shadow.
fn porch(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], turf: bool) {
    let r = w * if turf { 0.39 } else { 0.56 };
    let t = 0.077 * w;
    let front = z + d * 0.5;
    for side in [-1., 1.] {
        let post = x + side * 0.389 * w;
        for end in [-1., 1.] {
            k.boxed([post, h * 0.5, z + end * 0.36 * d], [t, h, t], OAK);
        }
        k.beam([x + side * w * 0.51, h, front], [x - side * 0.123 * w, h + 1.24 * r, front], t, t, CUT);
        k.beam([post, h * 0.63, front - d * 0.14], [x + side * w * 0.139, h, front - d * 0.14], t, t, OAK);
    }
    k.boxed([x, h, z], [w * 1.03, t, d * 1.04], TAR);
    k.gable([x, h, z], w, d, r, if turf { SOD } else { SHAKE });
    k.boxed([x, h + r, z], [t, t, d * 1.08], OAK);
}

// A single pitch, high at the back. The cut end of the turf sits on a timber lip.
fn pent(k: &mut Kit, [x, z]: [f32; 2], [w, d, h]: [f32; 3], roof: [f32; 3]) {
    let (back, front) = (z - 0.5 * d, z + 0.5 * d);
    let t = w.min(d) * 0.095;
    let peak = h + d * 0.41;
    let (a, b) = (x - w * 0.5, x + w * 0.5);
    k.face(&[[a, peak, back], [a, h, front], [b, h, front], [b, peak, back]], roof);
    for side in [-1., 1.] {
        let p = x + side * 0.424 * w;
        k.beam([p, peak, back], [p, h, front], t, t, OAK);
        for (y, end) in [(peak, back), (h, front)] {
            k.boxed([p, y * 0.5, end], [t, y, t], TAR);
        }
    }
    k.boxed([x, h, front], [w, t, t], CUT);
}

// One rising stack of successively narrower hipped eaves. Sink the bottom
// chamber into the old pitched roof rather than perching it on the ridge.
fn stave(k: &mut Kit, s: &Site, [x, z]: [f32; 2], span: f32, stages: usize) {
    let mut a = span;
    let mut y = s.roof(x, z) * 0.82;
    k.boxed([x, y * 0.5, z], [a * 0.69, y, a * 0.69], TAR);
    for _ in 0..stages {
        k.taper([x, y, z], [a, a], [a * 0.53, a * 0.53], a * 0.33, SHAKE);
        y += a * 0.33;
        k.boxed([x, y + 0.11 * a, z], [a * 0.51, 0.23 * a, a * 0.51], OAK);
        for side in [-1., 1.] {
            k.boxed([x + side * 0.116 * a, y + a * 0.11, z + a * 0.256], [a * 0.115, a * 0.174, a * 0.024], TAR);
        }
        y += 0.215 * a;
        a *= 0.739;
    }
    k.taper([x, y, z], [a, a], [a * 0.13, a * 0.13], a * 0.84, TAR);
    k.drum([x, y + 0.80 * a, z], 0.067 * a, 0.042 * a, 0.26 * a, 6, CUT);
}

fn landing(k: &mut Kit, x: f32, z: f32, w: f32) {
    for i in 0..3 {
        let n = i as f32;
        let h = w * (0.159 - 0.04 * n);
        k.boxed([x, h * 0.5, z + n * w * 0.117], [w * (1. + n * 0.052), h, w * 0.119], ROCK);
    }
}

mod ridges;
use ridges::{keel, loft};

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    let (w, d, h) = (s.w, s.d, s.h);
    match role {
        "town_center" | "mead_hall" | "guild_hall" | "barracks" => {
            // The longhouse roof is centred behind the forecourt, running along X.
            let (center, z, a) = match role {
                "barracks" => (-0.548, -0.783, 0.827),
                "mead_hall" => (0., -0.14, 1.157),
                _ => (0., -0.12 * d, 0.422 * w),
            };
            let ridge = s.roof(center, z);
            let size = a * 0.75;
            k.boxed([center, ridge - 0.025, z], [2. * a, 0.103 * size, 0.104 * size], TAR);
            for f in [-1., 1.] {
                k.beam(
                    [center + f * (a - 0.302 * size), ridge, z],
                    [center + f * (a + 0.092 * size), ridge + 0.27 * size, z],
                    0.103 * size,
                    0.088 * size,
                    OAK,
                );
                k.beam(
                    [center + f * (a + 0.061 * size), ridge + 0.228 * size, z],
                    [center + f * (a - 0.031 * size), ridge + 0.409 * size, z],
                    0.081 * size,
                    0.098 * size,
                    CUT,
                );
            }
        }
        "dock" => loft(k, [-w * 0.24, 0.70 * h, -d * 0.204], 0.285 * w, 0.342 * d, 0.414 * h),
        "farm" => {
            // Steep rick cover, with an open smoke gap between the rakes.
            porch(k, [-0.304 * w, -0.227 * d], [0.292 * w, 0.357 * d, h * 0.802], false);
        }
        _ => {}
    }
    match role {
        "town_center" => {
            porch(k, [-0.025 * w, 0.267 * d], [0.238 * w, 0.322 * d, 0.50 * h], true);
            if s.variant != "dark" {
                stave(k, s, [-0.242 * w, -0.126 * d], 0.27 * w, if s.variant == "castle" { 2 } else { 1 });
            }
        }
        "house" => {
            let side = if s.variant == "v3" { 1. } else { -1. };
            if s.variant == "tier3" {
                porch(k, [0.238 * w, 0.234 * d], [0.30 * w, 0.353 * d, h * 0.416], true);
            } else {
                let width = if s.variant == "tier1" { 0.232 } else { 0.346 };
                pent(k, [side * 0.245 * w, 0.241 * d], [width * w, 0.276 * d, h * 0.315], SOD);
            }
        }
        "mead_hall" => {
            landing(k, 0., 0.305 * d, 0.404 * w);
            for x in [-0.334 * w, 0.334 * w] {
                pent(k, [x, 0.232 * d], [0.227 * w, 0.292 * d, 0.338 * h], SHAKE);
            }
        }
        "runestone_circle" => {
            // The low outer stones stay legible around one cleft, asymmetrical pair.
            for (x, a) in [(-0.115, 0.49), (0.037, 0.346)] {
                k.taper([w * x, 0., -0.274 * d], [0.149 * w, 0.116 * d], [0.085 * w, 0.074 * d], w * a, ROCK);
            }
        }
        "wonder" => {
            stave(k, s, [0., -0.119 * d], 0.364 * w, 3);
            for x in [-0.314 * w, 0.314 * w] {
                porch(k, [x, 0.171 * d], [0.217 * w, 0.347 * d, 0.533 * h], false);
            }
        }
        "monastery" => stave(k, s, [0., -0.119 * d], 0.317 * w, 2),
        "university" => {
            stave(k, s, [0.248 * w, -0.12 * d], 0.203 * w, 1);
            pent(k, [-0.148 * w, 0.252 * d], [0.488 * w, 0.255 * d, 0.387 * h], SHAKE);
        }
        "guild_hall" => porch(k, [0.173 * w, 0.222 * d], [0.334 * w, 0.424 * d, h * 0.568], false),
        "treasury_vault" => {
            k.taper([0.283 * w, 0., 0.18 * d], [0.321 * w, 0.394 * d], [0.268 * w, 0.346 * d], 0.421 * h, ROCK);
            k.gable([0.283 * w, 0.41 * h, 0.18 * d], 0.34 * w, 0.412 * d, 0.25 * h, SOD);
        }
        "castle" => {
            // Preserve the circular wall, grass roof and off-centre tall look-out.
            landing(k, 0., 0.391 * d, 0.24 * w);
            for sign in [-1., 1.] {
                k.beam(
                    [sign * 0.181 * w, 0.02, 0.44 * d],
                    [sign * 0.115 * w, 0.238 * h, 0.37 * d],
                    0.042 * w,
                    0.05 * d,
                    OAK,
                );
            }
        }
        "market" => {
            pent(k, [-0.233 * w, 0.262 * d], [0.422 * w, 0.25 * d, 0.376 * h], SHAKE);
            pent(k, [0.278 * w, 0.26 * d], [0.297 * w, 0.294 * d, 0.296 * h], SOD);
        }
        "stable" => pent(k, [0.293 * w, 0.046 * d], [0.32 * w, 0.615 * d, 0.373 * h], SOD),
        "barracks" => porch(k, [0.212 * w, -0.149 * d], [0.32 * w, 0.536 * d, 0.50 * h], true),
        "war_camp" => pent(k, [0.214 * w, -0.141 * d], [0.367 * w, 0.389 * d, 0.323 * h], SHAKE),
        "archery_range" => pent(k, [0.062 * w, -0.359 * d], [0.74 * w, 0.194 * d, 0.638 * h], SOD),
        "arsenal" => porch(k, [-0.26 * w, 0.156 * d], [0.317 * w, 0.396 * d, 0.461 * h], false),
        "siege_workshop" => porch(k, [0.266 * w, 0.06 * d], [0.342 * w, 0.677 * d, 0.67 * h], false),
        "blacksmith" | "steam_foundry" => pent(k, [-0.237 * w, 0.143 * d], [0.413 * w, 0.352 * d, 0.405 * h], SHAKE),
        "farm" => pent(k, [0.292 * w, -0.298 * d], [0.263 * w, 0.22 * d, 0.322 * h], SOD),
        "lumber_camp" => pent(k, [0.254 * w, -0.083 * d], [0.345 * w, 0.558 * d, 0.337 * h], SHAKE),
        "mining_camp" => porch(k, [0.268 * w, -0.199 * d], [0.335 * w, 0.32 * d, 0.429 * h], true),
        "mill" => pent(k, [-0.255 * w, 0.216 * d], [0.355 * w, 0.376 * d, 0.383 * h], SHAKE),
        "granary" => {
            landing(k, -0.172 * w, 0.247 * d, 0.377 * w);
            porch(k, [-0.172 * w, 0.193 * d], [0.319 * w, 0.351 * d, 0.453 * h], false);
        }
        "dock" | "iron_rail_depot" => porch(k, [-0.212 * w, 0.124 * d], [0.275 * w, 0.415 * d, 0.435 * h], false),
        "keep_tower" => {
            stave(k, s, [0., 0.], 0.73 * w, 2);
            landing(k, 0., 0.369 * d, 0.421 * w);
        }
        "watch_tower" => loft(k, [0., h * 0.827, 0.], w * 0.964, 0.767 * d, h * 0.376),
        "outpost" => {
            porch(k, [0., -0.036 * d], [0.907 * w, 0.776 * d, h * 0.964], true);
            keel(k, 0., h * 0.964 + 0.35 * w, -0.036 * d, w * 0.948, d * 0.784);
        }
        "harbor_fort" => {
            loft(k, [-0.214 * w, h * 0.877, -0.184 * d], 0.446 * w, 0.47 * d, 0.391 * h);
            pent(k, [0.159 * w, 0.103 * d], [0.493 * w, 0.483 * d, 0.689 * h], SHAKE);
        }
        "stone_bastion" => {
            porch(k, [0., -0.022 * d], [0.56 * w, 0.714 * d, 0.89 * h], true);
            keel(k, 0., h * 0.89 + w * 0.217, -0.022 * d, w * 0.66, d * 0.738);
        }
        "stone_gate" | "palisade_gate" => porch(k, [0., 0.], [0.629 * w, 0.368 * d, 0.878 * h], role == "stone_gate"),
        "palisade_wall" | "stone_wall" => {
            // Dark continuous coping with pale pegged ends.
            k.boxed([0., h * 0.927, -0.028 * d], [w * 0.984, 0.076, w * 0.171], TAR);
            for sign in [-1., 1.] {
                k.boxed([sign * 0.303 * w, h * 0.755, 0.], [0.104, 0.964 * h, 0.128], OAK);
                k.taper([sign * 0.303 * w, 1.219 * h, 0.], [0.177, 0.212], [0.043, 0.048], 0.202 * h, CUT);
                k.beam(
                    [sign * 0.334 * w, 0.01, 0.267 * d],
                    [sign * 0.264 * w, 0.65 * h, 0.013 * d],
                    0.066 * w,
                    0.068 * w,
                    OAK,
                );
            }
        }
        _ => {}
    }
}
