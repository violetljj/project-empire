//! A cool trading court: inhabited roof terraces, vaulted arcades, shade cloth
//! and water channels. The town's original wells and entrances stay open.
use super::{Kit, Site};
use bevy::prelude::Vec3;
use std::f32::consts::PI;

type Paint = [f32; 3];
const EARTH: Paint = [0.437, 0.263, 0.121];
const SAND: Paint = [0.57, 0.399, 0.228];
const LIME: Paint = [0.695, 0.589, 0.431];
const REVEAL: Paint = [0.123, 0.064, 0.026];
const CEDAR: Paint = [0.177, 0.079, 0.031];
const MADDER: Paint = [0.351, 0.091, 0.046];
const LINEN: Paint = [0.592, 0.463, 0.299];
const GLAZE: Paint = [0.042, 0.155, 0.151];

// Open arcades, including their intrados. The horizontal band takes up the
// spandrel above the arch. No dark painted "door" blocking the view through.
fn arcade(k: &mut Kit, at: [f32; 2], span: [f32; 2], h: f32, count: usize) {
    let [x, z] = at;
    let [w, d] = span;
    let bay = w / count as f32;
    let t = (bay * 0.19).min(0.19);
    let r = (bay - t) * 0.50;
    let crown = h - 0.082;
    let rise = (r * 1.172).min(h * 0.41);
    let spring = crown - rise;
    let back = z - d * 0.5;
    let front = z + d * 0.5;
    for i in 0..=count {
        let u = x - w * 0.5 + bay * i as f32;
        k.boxed([u, crown * 0.5, z], [t, crown, d], EARTH);
        k.boxed([u, spring - 0.019, z], [t * 1.29, 0.093, d + 0.043], SAND);
        if i == count {
            break;
        }
        // A projecting key and two layers of render articulate the arch even
        // when foreshortening turns its top into the dominant visible plane.
        k.taper(
            [u + bay * 0.5, crown - rise * 0.194, front],
            [t * 0.64, 0.043],
            [t * 0.91, 0.068],
            rise * 0.239,
            SAND,
        );
        let edge = |j: usize, z: f32| {
            let a = j as f32 * PI / 8.;
            [
                u + bay * 0.5 - r * a.cos(),
                spring + rise * 0.904 * a.sin(),
                z,
            ]
        };
        for j in 0..8 {
            let [a, b, c, d] = [
                edge(j, front),
                edge(j + 1, front),
                edge(j + 1, back),
                edge(j, back),
            ];
            let color = if j == 3 || j == 4 { SAND } else { EARTH };
            k.face(&[a, b, [b[0], crown, front], [a[0], crown, front]], color);
            k.face(&[c, d, [d[0], crown, back], [c[0], crown, back]], EARTH);
            k.face(&[d, c, b, a], SAND);
        }
    }
    k.boxed([x, h - 0.044, z], [w + t + 0.055, 0.118, d + 0.088], LIME);
    k.boxed([x, h - 0.111, front + 0.009], [w + t, 0.038, 0.043], GLAZE);
    k.boxed(
        [x, h + 0.019, front - 0.024],
        [w + t + 0.028, 0.042, 0.086],
        SAND,
    );
}

// Clay wind scoop: thick square shaft and four recessed, divided air slots.
fn scoop(k: &mut Kit, s: &Site, x: f32, z: f32, w: f32, h: f32) {
    let y = s.roof(x, z);
    let top = y + h;
    k.taper(
        [x, y - 0.125, z],
        [w * 1.078, w * 1.078],
        [w * 0.886, w * 0.886],
        h * 0.54 + 0.125,
        EARTH,
    );
    k.boxed(
        [x, top - h * 0.228, z],
        [w * 0.758, h * 0.471, w * 0.758],
        REVEAL,
    );
    for i in [-1., 1.] {
        for j in [-1., 1.] {
            k.boxed(
                [x + i * w * 0.39, top - h * 0.229, z + j * w * 0.39],
                [w * 0.196, h * 0.504, w * 0.196],
                SAND,
            );
        }
    }
    for [a, b] in [[1., 0.126], [0.126, 1.]] {
        k.boxed(
            [x, top - h * 0.227, z],
            [a * w * 0.92, h * 0.468, b * w * 0.92],
            SAND,
        );
    }
    for level in [top, top - h * 0.471] {
        k.boxed([x, level, z], [w * 1.159, 0.078, w * 1.159], LIME);
    }
}

// A woven canopy with a sag between the two transverse rails. Separate
// supports keep it freestanding where the caravan ground has no rear wall.
fn awning(k: &mut Kit, at: [f32; 2], span: [f32; 2], h: f32, dye: Paint) {
    let [x, z] = at;
    let [w, d] = span;
    let p = |t: f32, v: f32| {
        [
            x + w * (t - 0.5),
            h + d * (0.271 * (1. - v) - 0.137 * (v * PI).sin()),
            z + d * (v - 0.5),
        ]
    };
    for end in [0., 1.] {
        k.beam(p(0.0, end), p(1., end), 0.047, 0.049, CEDAR);
        for i in [0.045, 0.955] {
            let q = p(i, end);
            k.beam([q[0], 0.032, q[2]], q, 0.055, 0.055, CEDAR);
        }
    }
    // The cloth rolls over the two rails. A narrow, flat woven border
    // here, rather than the deep scallops on the western shopfronts.
    let flax = Vec3::from(LINEN);
    let stripe = Vec3::from(dye);
    k.linen(20, 9, |i, j| {
        let u = i as f32 * 0.05;
        let v = [0., 0., 0.19, 0.47, 0.73, 0.91, 1., 1., 1., 1.][j];
        let fall = [0., 0.31, 0.76, 1.][j.saturating_sub(6)];
        let selvage = (PI * (i % 4) as f32 * 0.25).sin();
        let crease = (u * 9. * PI + v * 1.17).cos();
        let mut pt = Vec3::from(p(u, v));
        pt.y += 0.031 + (0.005 * crease - 0.009 * selvage) * (PI * v).sin()
            - fall * (0.085 + 0.008 * selvage);
        pt.z += if j == 0 {
            -0.036
        } else {
            0.032 + fall * (0.012 + crease * 0.008)
        };
        let panel = if i.is_multiple_of(4) {
            (flax + stripe) * 0.39
        } else if (i / 4).is_multiple_of(2) {
            flax
        } else {
            stripe
        };
        let tint = match j {
            8 => stripe * 0.62,
            9 => flax * 0.85,
            _ => panel * (0.93 + 0.065 * selvage + 0.039 * crease),
        };
        (pt, tint)
    });
}

fn cistern(k: &mut Kit, x: f32, z: f32, r: f32, y: f32) {
    k.drum([x, y, z], r * 0.849, r, 0.201, 10, SAND);
    k.drum([x, y + 0.189, z], r * 1.05, r * 1.05, 0.057, 10, LIME);
    k.drum([x, y + 0.246, z], r * 0.821, r * 0.821, 0.012, 10, GLAZE);
}

fn shrine(k: &mut Kit, s: &Site, at: [f32; 2], r: f32) {
    let [x, z] = at;
    let y = s.roof(x, z);
    k.drum(
        [x, y - 0.092, z],
        r * 1.073,
        r * 1.024,
        r * 0.33 + 0.092,
        10,
        SAND,
    );
    k.drum(
        [x, y + r * 0.263, z],
        r * 1.042,
        r * 1.042,
        r * 0.083,
        10,
        GLAZE,
    );
    k.dome([x, y + r * 0.342, z], r, r * 0.817, 12, LIME);
}

fn court(k: &mut Kit, s: &Site) {
    // Bridge the gap at the back of the well court. The later original GLBs
    // already have a second domed trading room on the front-right plot.
    match s.variant {
        "castle" => {
            arcade(k, [0.947, -0.654], [1.303, 0.553], 1.603, 2);
            shrine(k, s, [-0.224, -1.34], 0.249);
        }
        "feudal" => arcade(k, [0.904, -0.674], [1.082, 0.432], 1.34, 2),
        _ => awning(k, [1.028, -0.371], [0.99, 0.738], 0.942, MADDER),
    }
}

fn dwelling(k: &mut Kit, s: &Site) {
    // The rooftop drying rail, changing stair and rear dome occupy different
    // corners on the three middle-class houses.
    match s.variant {
        "tier1" => cistern(k, 0.481, 0.602, 0.209, 0.062),
        "tier3" => scoop(k, s, 0.413, -0.619, 0.301, 0.782),
        "v2" => awning(k, [0.374, -0.481], [0.626, 0.417], 1.335, EARTH),
        "v3" => cistern(k, 0.427, 0.583, 0.18, 0.065),
        _ => scoop(k, s, 0.509, -0.527, 0.282, 0.592),
    }
}

fn battered(k: &mut Kit, x: f32, z: f32, r: f32, h: f32) {
    k.taper(
        [x, 0.02, z],
        [r, r * 0.993],
        [r * 0.601, r * 0.597],
        h,
        EARTH,
    );
    k.boxed([x, h, z], [r * 0.706, 0.072, r * 0.718], LIME);
}

// A visible rill between the plots. Its low edges do not shade the water.
fn rill(k: &mut Kit, x: f32, z: f32, len: f32) {
    k.boxed([x, 0.111, z], [0.112, 0.037, len], GLAZE);
    for dx in [-0.081, 0.081] {
        k.boxed([x + dx, 0.107, z], [0.052, 0.128, len], SAND);
    }
}

// At the head of the channel the bucket hangs outside a reed shelter. The
// short, weighted end of the lifting pole rests over the shaded work space.
fn irrigation(k: &mut Kit) {
    rill(k, 1.186, -0.076, 2.269);
    cistern(k, 1.17, 1.082, 0.255, 0.058);
    let z = -1.119;
    awning(k, [0.376, z], [1.113, 0.652], 1.064, EARTH);
    for v in [z - 0.207, z + 0.207] {
        k.taper(
            [0.904, 0.055, v],
            [0.151, 0.18],
            [0.087, 0.11],
            1.363,
            EARTH,
        );
        k.boxed([0.904, 1.387, v], [0.141, 0.113, 0.157], SAND);
    }
    k.beam(
        [0.904, 1.413, z - 0.29],
        [0.904, 1.413, z + 0.29],
        0.075,
        0.078,
        CEDAR,
    );
    k.beam([0.501, 1.246, z], [1.411, 1.731, z], 0.079, 0.072, CEDAR);
    k.drum([0.587, 1.189, z], 0.106, 0.124, 0.147, 7, MADDER);
    k.beam([1.342, 1.698, z], [1.342, 0.573, z], 0.033, 0.031, CEDAR);
    k.drum([1.342, 0.374, z], 0.083, 0.117, 0.211, 8, CEDAR);
    k.drum([1.342, 0.554, z], 0.119, 0.119, 0.043, 8, SAND);
}

// A projecting polygonal pier with two stepped shoulders, continuous from
// the toe of the mudbrick wall to its parapet, not a turret set on top.
fn pier(k: &mut Kit) {
    let (x, z) = (-0.207, -0.193);
    k.drum([x, 0.03, z], 0.309, 0.218, 1.224, 8, EARTH);
    k.drum([x, 1.251, z], 0.219, 0.267, 0.119, 8, SAND);
    k.drum([x, 1.367, z], 0.269, 0.259, 0.071, 8, LIME);
    k.drum([x, 1.433, z], 0.241, 0.216, 0.107, 8, EARTH);
    k.boxed([x, 1.588, z - 0.051], [0.268, 0.111, 0.189], SAND);
    k.taper(
        [0.322, 0.03, 0.231],
        [0.299, 0.438],
        [0.169, 0.182],
        0.859,
        EARTH,
    );
    k.boxed([0.322, 0.891, 0.231], [0.203, 0.086, 0.223], LIME);
}

pub(super) fn build(k: &mut Kit, s: &Site, role: &str) {
    match role {
        "town_center" => court(k, s),
        "house" => dwelling(k, s),
        "market" => scoop(k, s, 0.859, -0.802, 0.448, 0.846),
        "castle" => {
            // Twin battered returns draw the upper door outward into a barbican.
            for side in [-1., 1.] {
                battered(k, side * 0.809, 1.794, 0.514, 1.549);
                battered(k, side * 2.047, 0.418, 0.51, 1.673);
            }
        }
        "monastery" => arcade(k, [-0.036, 1.002], [1.851, 0.248], 0.991, 3),
        "madrasa_dome" => {
            // Keep both bookstand and teaching canopy in view from the court.
            for x in [-1.107, -0.699, -0.291] {
                battered(k, x, 1.079, 0.218, 0.42);
            }
            rill(k, -1.19, 0.426, 0.801);
        }
        "university" => arcade(k, [-0.478, 0.836], [1.101, 0.252], 1.239, 2),
        "wonder" => {
            // A pair of small vaulted galleries beside the central stepped pool.
            for x in [-1.556, 1.556] {
                arcade(k, [x, 1.195], [0.856, 0.566], 1.712, 1);
                k.drum([x, 1.717, 1.195], 0.321, 0.312, 0.081, 10, GLAZE);
                k.dome([x, 1.793, 1.195], 0.308, 0.236, 10, LIME);
            }
        }
        "treasury_vault" => {
            // A short public counting porch stands clear of the metal door
            // behind it, with the original weighing posts outside either jamb.
            arcade(k, [-0.07, 0.861], [1.083, 0.42], 1.506, 1);
            for x in [-0.6115, 0.4715] {
                k.taper(
                    [x, 0.055, 0.985],
                    [0.329, 0.35],
                    [0.201, 0.185],
                    0.724,
                    SAND,
                );
            }
        }
        "barracks" => {
            scoop(k, s, -0.946, -0.884, 0.539, 0.944);
            awning(k, [0.842, 0.945], [0.973, 0.711], 0.895, MADDER);
        }
        "archery_range" => awning(k, [0.972, 0.921], [0.787, 0.648], 0.804, EARTH),
        "stable" => arcade(k, [-0.412, 0.688], [1.369, 0.298], 1.138, 2),
        "blacksmith" => battered(k, 0.921, -0.647, 0.493, 1.255),
        "mill" => {
            // The original windmill is vertical-axis: preserve its open scoop.
            for x in [-0.705, 0.293] {
                battered(k, x, -0.46, 0.263, 1.366);
            }
        }
        "farm" => irrigation(k),
        "lumber_camp" => awning(k, [0.571, -0.511], [0.529, 0.648], 0.762, SAND),
        "mining_camp" => awning(k, [-0.671, 0.411], [0.488, 0.756], 0.902, EARTH),
        "granary" => {
            // A nested pair of footed storage jars beside the open silo doors.
            for (x, z, r) in [(-0.742, 0.371, 0.152), (-0.59, 0.636, 0.129)] {
                k.drum([x, 0.053, z], r * 0.63, r, r * 1.37, 8, EARTH);
                k.drum([x, 0.053 + r * 1.37, z], r, r * 0.489, r * 0.621, 8, MADDER);
                k.drum(
                    [x, 0.051 + r * 1.991, z],
                    r * 0.567,
                    r * 0.608,
                    0.055,
                    8,
                    SAND,
                );
                k.drum(
                    [x, 0.104 + r * 1.991, z],
                    r * 0.453,
                    r * 0.444,
                    0.007,
                    8,
                    REVEAL,
                );
            }
        }
        "dock" => shrine(k, s, [-0.483, -0.912], 0.279),
        "guild_hall" => awning(k, [-0.71, 0.76], [1.087, 0.668], 1.326, GLAZE),
        "arsenal" => arcade(k, [-0.64, 0.695], [1.283, 0.379], 1.103, 2),
        "siege_workshop" => awning(k, [0.846, 0.451], [1.05, 0.849], 1.143, EARTH),
        "war_camp" => cistern(k, 0.497, 0.659, 0.244, 0.066),
        "outpost" => {
            for x in [-0.323, 0.323] {
                k.beam(
                    [x, 0.216, -0.293],
                    [x * 0.794, 1.073, 0.248],
                    0.063,
                    0.058,
                    CEDAR,
                );
            }
        }
        "watch_tower" => {
            for x in [-0.297, 0.297] {
                battered(k, x, 0.236, 0.227, 1.06);
            }
        }
        "keep_tower" => arcade(k, [-0.1, 0.646], [0.736, 0.429], 1.291, 1),
        "harbor_fort" => {
            // The dock's middle arch is a real channel, not a courtyard.
            for x in [-0.651, 0.651] {
                shrine(k, s, [x, -0.105], 0.208);
            }
        }
        "stone_bastion" => battered(k, -0.958, -0.109, 0.485, 1.029),
        "palisade_gate" => awning(k, [0., 0.031], [0.846, 0.413], s.h + 0.06, MADDER),
        "stone_gate" => {
            for side in [-1., 1.] {
                battered(k, side * 0.376, 0.286, 0.196, 0.933);
            }
        }
        "stone_wall" => pier(k),
        "palisade_wall" => {
            for x in [-0.354, 0.354] {
                k.beam([x, 0.087, 0.324], [x, 0.82, -0.033], 0.069, 0.068, CEDAR);
            }
        }
        "caravanserai_palace" => {
            for x in [-0.83, 0.83] {
                scoop(k, s, x, -0.936, 0.371, 0.919);
            }
        }
        "oasis_well" => {
            rill(k, 0.758, 0.316, 0.92);
            cistern(k, 0.71, 0.677, 0.202, 0.059);
        }
        _ => {}
    }
}
