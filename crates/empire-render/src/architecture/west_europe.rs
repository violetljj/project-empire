//! Secondary volumes around the Aegis hall: jetties, stavework and dressed stone.
use super::{Kit, Site};

type Color = [f32; 3];
const OAK: Color = [0.117, 0.063, 0.035];
const END: Color = [0.247, 0.137, 0.070];
const SHALE: Color = [0.112, 0.111, 0.105];
const TILE: Color = [0.165, 0.171, 0.173];
const LIME: Color = [0.408, 0.355, 0.273];
const ASHLAR: Color = [0.270, 0.234, 0.184];
const RYE: Color = [0.410, 0.251, 0.100];
const BRASS: Color = [0.52, 0.291, 0.082];
const SHADE: Color = [0.035, 0.023, 0.016];

// A roofed bay with open framing, rather than a second solid house in the yard.
fn bay(k: &mut Kit, at: [f32; 2], span: [f32; 2], eave: f32, pitch: f32, roof: Color) {
    let [x, z] = at;
    let [w, d] = span;
    let t = (w * 0.085).clamp(0.044, 0.094);
    for side in [-1., 1.] {
        let u = x + side * w * 0.384;
        for v in [z - d * 0.37, z + d * 0.37] {
            k.boxed([u, eave * 0.5, v], [t, eave, t], OAK);
            k.boxed([u, 0.091, v], [t * 1.54, 0.18, t * 1.54], ASHLAR);
        }
        k.beam(
            [u, eave - w * 0.248, z + d * 0.37],
            [x + side * w * 0.16, eave, z + d * 0.37],
            t * 0.65,
            t * 0.72,
            END,
        );
    }
    k.boxed([x, eave, z], [w * 0.94, t, d * 0.86], OAK);
    // The plank ends and the two slopes are different materials. Broad courses
    // hold up at strategy distance; the rafters continue under the overhang.
    let y = eave + t * 0.4;
    for side in [-1., 1.] {
        let u = z + side * d * 0.47;
        k.face(
            &[
                [x - side * w * 0.49, y, u],
                [x + side * w * 0.49, y, u],
                [x, y + pitch, u],
            ],
            END,
        );
        let p = |f: f32, v: f32| {
            [
                x + side * w * 0.5 * (1. - f),
                y + pitch * f,
                z + side * d * v,
            ]
        };
        for (i, light) in [0.89, 1.06, 0.95, 1.03].into_iter().enumerate() {
            let a = i as f32 * 0.25;
            let b = a + 0.25;
            k.face(
                &[p(a, 0.5), p(a, -0.5), p(b, -0.5), p(b, 0.5)],
                roof.map(|v| v * light),
            );
        }
    }
    k.boxed(
        [x, eave + t * 0.4 + pitch, z],
        [t, t * 0.77, d + 0.041],
        END,
    );
    for sign in [-1., 1.] {
        k.beam(
            [x, eave + pitch + t * 0.36, z + d * 0.501],
            [x + w * 0.495 * sign, eave + t * 0.33, z + d * 0.501],
            t * 0.82,
            t,
            OAK,
        );
    }
}

// Seat the louvres on a measured ridge. The lower box penetrates both slopes.
fn vent(k: &mut Kit, s: &Site, x: f32, z: f32, r: f32, rise: f32) {
    let y = s.roof(x, z);
    let h = rise * 0.55;
    k.boxed(
        [x, y + h * 0.5 - r * 0.60, z],
        [r * 1.53, h + r * 1.25, r * 1.69],
        OAK,
    );
    k.boxed([x, y + h * 0.57, z], [r * 1.57, h * 0.59, r * 1.72], SHADE);
    for f in [0.38, 0.70] {
        k.boxed([x, y + h * f, z], [r * 1.72, 0.039, r * 1.837], END);
    }
    for dx in [-0.71, 0.71] {
        for dz in [-0.8, 0.8] {
            k.boxed(
                [x + r * dx, y + h * 0.48, z + r * dz],
                [r * 0.22, h, r * 0.22],
                END,
            );
        }
    }
    k.taper(
        [x, y + h, z],
        [r * 2.3, r * 2.33],
        [r * 0.38, r * 0.68],
        rise - h,
        TILE,
    );
    k.boxed([x, y + rise, z], [r * 0.45, 0.041, r * 0.76], BRASS);
}

// An open pentice; its high edge overlaps the wall or the existing lintel.
fn pentice(k: &mut Kit, at: [f32; 2], span: [f32; 2], h: f32, roof: Color) {
    let [x, z] = at;
    let [w, d] = span;
    let drop = d * 0.41;
    for sign in [-1., 1.] {
        let u = x + sign * w * 0.412;
        k.boxed([u, h * 0.5, z + d * 0.85], [0.068, h, 0.070], OAK);
        k.beam([u, h + drop, z], [u, h, z + d], 0.069, 0.066, END);
        k.beam(
            [u, h - 0.233, z + d * 0.85],
            [u, h + drop * 0.5, z + d * 0.39],
            0.048,
            0.049,
            OAK,
        );
    }
    k.boxed([x, h, z + d], [w, 0.071, 0.058], OAK);
    let p = |f: f32, u: f32| [x + w * u, h + 0.023 + drop * (1. - f), z + d * f];
    for (i, light) in [1.03, 0.93, 1.08, 0.91].into_iter().enumerate() {
        let a = i as f32 * 0.25;
        let b = a + 0.25;
        k.face(
            &[p(a, -0.5), p(b, -0.5), p(b, 0.5), p(a, 0.5)],
            roof.map(|v| v * light),
        );
    }
}

// A stair turret rises out of an occupied corner, never in front of the portico.
fn stair(k: &mut Kit, x: f32, z: f32, r: f32, h: f32) {
    k.drum([x, 0.018, z], r * 0.97, r * 0.89, h, 8, ASHLAR);
    k.drum([x, h - 0.15, z], r * 0.91, r * 1.08, 0.155, 8, LIME);
    k.drum([x, h, z], r * 1.20, r * 0.84, r * 0.29, 8, TILE);
    k.drum([x, h + r * 0.29, z], r * 0.86, 0.018, r * 1.66, 8, SHALE);
    for y in [h * 0.5, h * 0.81] {
        k.boxed([x, y, z + r * 0.87], [r * 0.28, r * 0.77, r * 0.105], SHADE);
    }
}

fn scallop(k: &mut Kit, x: f32, z: f32, h: f32, w: f32) {
    for i in 0..5 {
        let left = x + w * (i as f32 * 0.2 - 0.5);
        let right = left + w * 0.2;
        let c = if i % 2 == 0 { RYE } else { LIME };
        k.face(
            &[
                [left, h, z],
                [right, h, z],
                [right, h - 0.10, z + 0.32],
                [left, h - 0.10, z + 0.32],
            ],
            c,
        );
        k.face(
            &[
                [left, h - 0.10, z + 0.32],
                [right, h - 0.10, z + 0.32],
                [(left + right) * 0.5, h - 0.20, z + 0.32],
            ],
            c,
        );
    }
    for side in [-1., 1.] {
        let u = x + side * w * 0.46;
        k.beam(
            [u, h - 0.04, z - 0.055],
            [u, h - 0.114, z + 0.33],
            0.041,
            0.045,
            OAK,
        );
    }
}

// The long sleeping loft faces the street across the ridge, not down it.
fn dormer(k: &mut Kit, s: &Site, z: f32) {
    let x = -0.91;
    let y = s.roof(x, z);
    k.boxed([x + 0.32, y + 0.031, z], [0.64, 0.329, 0.421], LIME);
    k.taper(
        [x + 0.398, y + 0.194, z],
        [0.959, 0.536],
        [0.957, 0.],
        0.211,
        SHALE,
    );
    k.boxed([x - 0.008, y + 0.083, z], [0.027, 0.179, 0.261], SHADE);
    k.boxed([x - 0.028, y + 0.083, z], [0.041, 0.187, 0.039], END);
    k.boxed([x - 0.018, y - 0.016, z], [0.114, 0.048, 0.464], OAK);
    for side in [-1., 1.] {
        k.beam(
            [x - 0.081, y + 0.187, z + side * 0.277],
            [x - 0.081, y + 0.408, z],
            0.044,
            0.045,
            END,
        );
    }
}

fn dwelling(k: &mut Kit, s: &Site) {
    match s.variant {
        // The turned cottage already opens to +X; keep that entrance clear.
        "v2" => pentice(k, [-0.39, 0.58], [0.61, 0.30], 0.60, END),
        "tier3" => pentice(k, [-0.29, 0.55], [0.77, 0.423], 0.839, TILE),
        "tier1" => {
            // A pair of low woven returns in the otherwise unbounded dooryard.
            for u in [0.28, 0.79] {
                k.boxed([u, 0.208, 0.717], [0.05, 0.397, 0.05], OAK);
            }
            for y in [0.18, 0.294] {
                k.boxed([0.536, y, 0.716], [0.525, 0.066, 0.033], END);
            }
        }
        "v3" => bay(k, [-0.37, 0.715], [0.59, 0.473], 0.742, 0.216, SHALE),
        _ => pentice(k, [-0.315, 0.528], [0.66, 0.389], 0.726, END),
    }
}

fn wall(k: &mut Kit, s: &Site, role: &str) {
    match role {
        "stone_wall" => {
            for x in [-0.302, 0.302] {
                k.taper(
                    [x, 0.015, 0.325],
                    [0.211, 0.315],
                    [0.114, 0.161],
                    s.h * 0.63,
                    ASHLAR,
                );
                k.boxed([x, s.h * 0.634, 0.325], [0.152, 0.083, 0.181], LIME);
            }
        }
        "palisade_wall" => {
            for x in [-0.32, 0.32] {
                k.beam(
                    [x, 0.048, 0.341],
                    [x, s.h * 0.673, 0.039],
                    0.076,
                    0.071,
                    END,
                );
            }
        }
        "stone_gate" => {
            let y = s.roof(0., 0.);
            k.boxed([0., y - 0.061, 0.], [0.766, 0.17, 0.684], ASHLAR);
            k.taper(
                [0., y + 0.022, 0.],
                [0.938, 0.825],
                [0.48, 0.064],
                0.279,
                SHALE,
            );
        }
        _ => k.beam(
            [-0.472, s.h - 0.025, 0.132],
            [0.472, s.h - 0.025, 0.132],
            0.091,
            0.077,
            END,
        ),
    }
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    match role {
        "town_center" => {
            // Recessed merchant stall to the right of the bell hall. Keep both
            // portal banners, the clock dormer and upper gallery unobstructed.
            scallop(k, 1., 1.235, 0.792, 1.206);
            if s.variant == "castle" {
                for x in [-1.40, 0.16] {
                    k.boxed([x, 0.495, 1.66], [0.18, 0.354, 0.184], ASHLAR);
                    k.taper(
                        [x, 0.671, 1.66],
                        [0.235, 0.235],
                        [0.053, 0.053],
                        0.154,
                        LIME,
                    );
                }
            }
        }
        "house" => dwelling(k, s),
        "market" => {
            // Keep the front of the left stall and its cloth open to the square.
            bay(k, [-0.712, -0.883], [1.257, 1.143], 1.779, 0.536, END);
            scallop(k, 0.268, 1.149, 1.302, 0.921);
        }
        "castle" => {
            stair(k, 1.982, 1.516, 0.372, 2.409);
            bay(k, [-1.301, 1.002], [1.023, 0.861], 1.212, 0.53, SHALE);
        }
        "chapter_house" => {
            for x in [-1.046, 1.046] {
                k.taper(
                    [x, 0.032, 0.297],
                    [0.354, 1.078],
                    [0.176, 0.815],
                    1.539,
                    ASHLAR,
                );
                k.gable([x, 1.566, 0.297], 0.354, 1.177, 0.249, TILE);
            }
        }
        "monastery" => bay(k, [0.805, 0.830], [0.931, 1.074], 0.995, 0.552, SHALE),
        "university" => {
            // A low pair of clay flues keeps the brass observatory dominant.
            let (x, z) = (-1.087, -0.65);
            let y = s.roof(x, z);
            k.boxed([x, y + 0.05, z], [0.254, 0.718, 0.505], ASHLAR);
            k.boxed([x, y + 0.412, z], [0.313, 0.095, 0.581], LIME);
            for v in [z - 0.124, z + 0.124] {
                k.drum([x, y + 0.454, v], 0.10, 0.067, 0.201, 7, END);
                k.drum([x, y + 0.638, v], 0.089, 0.089, 0.05, 7, END);
                k.drum([x, y + 0.683, v], 0.057, 0.057, 0.009, 7, SHADE);
            }
        }
        "wonder" => {
            // Small pinnacled stone stops along the nave's existing flying buttresses.
            for side in [-1., 1.] {
                for z in [-1.908, 0.966, 1.802] {
                    let x = side * 2.214;
                    let y = s.roof(x, z).max(1.263);
                    k.taper([x, 0.023, z], [0.329, 0.328], [0.204, 0.204], y, ASHLAR);
                    k.boxed([x, y, z], [0.279, 0.163, 0.279], LIME);
                    k.drum([x, y + 0.077, z], 0.187, 0.009, 0.612, 6, TILE);
                }
            }
        }
        "barracks" => {
            dormer(k, s, -0.66);
            dormer(k, s, 0.18);
        }
        "archery_range" => bay(k, [1.028, -0.914], [0.758, 0.869], 1.087, 0.301, END),
        "stable" => pentice(k, [0.738, 0.81], [1.25, 0.604], 0.984, RYE),
        "blacksmith" => pentice(k, [0.514, 0.513], [1.071, 0.691], 0.939, SHALE),
        "mill" => {
            // The rotor sweeps the front half of the site.
            for side in [-1., 1.] {
                k.beam(
                    [side * 0.841, 0.077, -0.775],
                    [side * 0.372, 1.304, -0.364],
                    0.121,
                    0.105,
                    END,
                );
            }
        }
        "farm" => {
            for (x, z, r) in [(0.976, -1.04, 0.319), (0.452, -1.16, 0.217)] {
                k.drum([x, 0.063, z], r * 0.89, r, 0.331, 9, RYE);
                k.drum([x, 0.394, z], r, 0.044, r * 1.144, 9, [0.497, 0.344, 0.131]);
                k.drum([x, 0.257, z], r * 0.981, r, 0.038, 9, END);
            }
        }
        "lumber_camp" => pentice(k, [-0.536, 0.117], [0.713, 0.59], 0.745, END),
        "mining_camp" => bay(k, [0.613, 0.447], [0.607, 0.877], 0.789, 0.221, END),
        "granary" => pentice(k, [-0.452, 0.369], [0.628, 0.532], 0.996, END),
        "dock" => bay(k, [0.793, -0.917], [0.77, 0.827], 1.214, 0.492, END),
        "guild_hall" => vent(k, s, -0.572, -0.475, 0.275, 0.862),
        "arsenal" => bay(k, [0.986, 0.696], [0.749, 1.154], 1.185, 0.474, END),
        "siege_workshop" => {
            // Raking struts under the long outer edge of the plank roof.
            for z in [-0.931, 0.081] {
                k.boxed([-1.387, 0.696, z], [0.094, 1.392, 0.092], OAK);
                k.beam([-1.475, 1.331, z], [-1.193, 1.672, z], 0.087, 0.086, END);
                k.beam([-1.386, 0.921, z], [-1.068, 1.579, z], 0.055, 0.054, OAK);
            }
            k.boxed([-1.391, 1.369, -0.421], [0.088, 0.116, 1.278], END);
            k.face(
                &[
                    [-1.458, 1.386, -1.061],
                    [-1.458, 1.386, 0.214],
                    [-1.199, 1.716, 0.214],
                    [-1.199, 1.716, -1.061],
                ],
                END,
            );
        }
        "watch_tower" | "outpost" => {
            let h = s.h * if role == "outpost" { 0.61 } else { 0.70 };
            k.boxed([0., h, 0.386], [0.84, 0.087, 0.228], END);
            for x in [-0.32, 0.32] {
                k.beam(
                    [x, h - 0.351, 0.232],
                    [x, h - 0.039, 0.487],
                    0.058,
                    0.058,
                    OAK,
                );
            }
        }
        "keep_tower" => stair(k, 0.617, 0.674, 0.257, s.h * 0.85),
        "harbor_fort" => pentice(k, [-0.169, 0.217], [0.936, 0.533], 1.684, SHALE),
        "treasury_vault" => stair(k, -1.01, -0.657, 0.247, 1.703),
        "war_camp" => bay(k, [0.506, -0.416], [0.713, 0.737], 0.648, 0.34, RYE),
        "stone_bastion" => bay(k, [0.66, -0.522], [0.866, 0.857], 1.66, 0.448, SHALE),
        "palisade_gate" | "stone_gate" | "stone_wall" | "palisade_wall" => wall(k, s, role),
        "jousting_arena" => bay(k, [-1.013, 0.84], [0.805, 1.042], 1.268, 0.662, RYE),
        "warehouse" => pentice(k, [0.54, 0.584], [1.495, 0.718], 1.144, END),
        "trade_waystation" => bay(k, [-0.514, 0.544], [0.695, 0.74], 0.812, 0.313, END),
        "landmark_feudal_eco" => bay(k, [0.968, -0.735], [0.833, 1.062], 1.178, 0.644, END),
        "landmark_feudal_mil" => stair(k, -1.098, -0.927, 0.295, 1.815),
        "landmark_castle_eco" => bay(k, [0.859, 0.773], [0.862, 0.969], 1.295, 0.43, TILE),
        "landmark_castle_mil" => stair(k, 1.06, 0.589, 0.319, 2.849),
        "landmark_imperial_eco" => {
            for x in [-1.383, 1.383] {
                stair(k, x, 1.18, 0.307, 2.149);
            }
        }
        "landmark_imperial_mil" => bay(k, [0., 1.231], [1.235, 0.943], 1.846, 0.804, SHALE),
        _ => {}
    }
}
