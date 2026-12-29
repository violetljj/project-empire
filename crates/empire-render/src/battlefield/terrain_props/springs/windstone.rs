//! Two families of aeolian rock and a third, low cut for the shoreline.
use super::{ACROSS, DOWN, Fan, Rng, Spring, plane};
use crate::battlefield::ground_height;
use crate::wonders::{OPEN_POOL, mirror_pool};
use bevy::prelude::*;
use std::f32::consts::TAU;

// Each hard bed stands proud of the softer silt below it. The second
// profile is a scarp, not a cone: a long back, broken brow and sheared top.
const CAP: &[[f32; 3]] = &[
    [-0.08, 1.14, 0.33],
    [0.070, 1.07, 0.68],
    [0.23, 0.94, 0.87],
    [0.30, 0.89, 0.96],
    [0.33, 0.82, 0.78],
    [0.39, 0.75, 0.65],
    [0.42, 0.79, 0.86],
    [0.54, 0.74, 0.97],
    [0.66, 0.57, 0.84],
    [0.69, 0.55, 0.66],
    [0.715, 0.67, 0.81],
    [0.75, 0.75, 1.02],
    [0.84, 0.73, 0.96],
    [0.89, 0.61, 0.73],
    [0.94, 0.58, 1.01],
    [1., 0.36, 1.03],
];
const SCARP: &[[f32; 3]] = &[
    [-0.1, 1.12, 0.35],
    [0.072, 1.02, 0.62],
    [0.24, 0.97, 0.93],
    [0.27, 0.89, 0.73],
    [0.32, 0.91, 1.06],
    [0.36, 0.78, 0.77],
    [0.49, 0.70, 0.76],
    [0.52, 0.65, 0.59],
    [0.54, 0.76, 1.03],
    [0.60, 0.75, 0.96],
    [0.63, 0.66, 0.84],
    [0.72, 0.64, 0.88],
    [0.76, 0.61, 0.57],
    [0.78, 0.68, 0.92],
    [0.84, 0.69, 0.99],
    [0.90, 0.58, 0.87],
    [0.94, 0.52, 1.02],
    [1., 0.29, 1.06],
];
const BAR: &[[f32; 3]] = &[
    [-0.1, 1.13, 0.3],
    [0.23, 1.04, 0.71],
    [0.47, 0.95, 0.92],
    [0.62, 0.81, 0.78],
    [0.72, 0.85, 1.04],
    [0.93, 0.63, 1.08],
    [1., 0.37, 1.03],
];

#[derive(Clone, Copy)]
struct Slab {
    p: Vec2, // world xz
    half: Vec2,
    high: f32,
    lean: f32,
    cap: bool,
}

impl Slab {
    fn carve(self, pool: &Spring, quarry: &mut Fan, rng: &mut Rng) {
        let open = mirror_pool(pool.centre);
        let nearest = self.p.distance(open) - OPEN_POOL;
        if nearest < 0.044 || !pool.wet(self.p) {
            return;
        }
        let low = self.high < 1.;
        let layers = if low {
            BAR
        } else if self.cap {
            CAP
        } else {
            SCARP
        };
        let sides: usize = if low {
            8
        } else if self.high > 1.88 {
            18
        } else {
            14
        };
        let yaw = rng.range(-0.32, 0.16);
        let axis = Vec2::from_angle(yaw).rotate(ACROSS);
        let slope = if low {
            0.18
        } else if self.cap {
            0.122
        } else {
            -0.153
        };
        let face = Vec3::new(0.364, 0.285, 0.236).lerp(Vec3::new(0.891, 0.705, 0.503), rng.float());
        let phase = self.p.dot(Vec2::new(1.867, 2.391));
        // A split on the windward shoulder, not an evenly fluted column.
        // Converge two ribs on the cleft so its shadow remains fine.
        let break_at = sides / 4 + usize::from(phase.sin() > 0.0);
        let mut rays = Vec::with_capacity(sides);
        for i in 0..sides {
            let offset = i as f32 - break_at as f32;
            let pleat = if !low && offset.abs() == 1. {
                -0.45 * offset
            } else {
                0.
            };
            let a = TAU * (i as f32 + pleat + rng.range(-0.16, 0.16)) / sides as f32;
            let (s, c) = a.sin_cos();
            let chip = rng.range(0.78, 1.08);
            let ray = (axis * self.half.x * c.signum() * c.abs().powf(0.78)
                + axis.perp() * self.half.y * s.signum() * s.abs().powf(0.74))
                * chip;
            let cleft = if !low && i == break_at { 1. } else { 0. };
            let dip = (c * slope + rng.range(-0.05, 0.05) - 0.073 * cleft) * self.high;
            rays.push((ray, dip, chip, cleft, (a * 2.0 + phase).sin()));
        }
        let mut ring = Vec::with_capacity(sides);
        let mut last: Vec<Vec3> = Vec::with_capacity(sides);
        let mut prev = 0.;
        for &[h, radius, value] in layers {
            let gust = (phase + 7.4 * h).sin();
            let shoulder = (0.5 + 0.5 * gust) * h;
            for &(ray, dip, _, notch, flute) in &rays {
                let cut = if !self.cap && !low && ray.dot(ACROSS) > 0. {
                    1.0 - 0.29 * h.max(0.)
                } else {
                    1.
                };
                let split = notch * (0.145 + 0.14 * gust + 0.043 * h);
                let peeled = 1. + 0.13 * flute * gust + 0.049 * h * flute - split;
                // Narrow fissures cross a ledge obliquely; they do not split
                // every bed in the same place all the way to the foot.
                let shelf = (flute * 3.2 + h * 16.0 + phase).cos();
                let edge = radius * cut * peeled * (rng.range(0.973, 1.027) + 0.053 * shelf);
                let dir = ray * edge + ACROSS * (self.lean * (h + 0.52 * shoulder));
                // Trim toward the open water on a tangent, not by pushing
                // interior points out onto a ring and inverting the cut.
                let inward = dir.dot((open - self.p) / (nearest + OPEN_POOL));
                let mut p = self.p
                    + if inward > nearest {
                        dir * (nearest / inward)
                    } else {
                        dir
                    };
                // Only the rock's submerged foot reaches the shoal. Trim
                // each spoke on the actual map rather than assuming a circle.
                if !pool.wet(p) {
                    let (mut a, mut b) = (self.p, p);
                    for _ in 0..5 {
                        let mid = (a + b) * 0.5;
                        if pool.wet(mid) {
                            a = mid;
                        } else {
                            b = mid;
                        }
                    }
                    // Retreat from the grid cut by the thickness of the
                    // weathering rind. Otherwise the bank becomes a vertical square.
                    p = self.p.lerp(a, 0.916 + 0.052 * gust * flute);
                }
                let y = if h < 0. {
                    -0.27
                } else {
                    self.high * h
                        + dip * h.min(0.72) / 0.72
                        + self.high * (0.021 * gust * flute + 0.041 * h * h * flute)
                };
                ring.push(plane(p - pool.centre, y));
            }
            if !last.is_empty() {
                let shade = if h < 0.16 {
                    Vec3::new(0.41, 0.42, 0.35)
                } else if h > 0.93 {
                    face.lerp(Vec3::new(0.987, 0.886, 0.719), 0.37)
                } else if (0.38..0.50).contains(&h) {
                    face * Vec3::new(0.92, 0.82, 0.75)
                } else {
                    face
                };
                for i in 0..sides {
                    let j = (i + 1) % sides;
                    let tone = shade * rays[i].2 * (1. - 0.18 * (rays[i].3 + rays[j].3));
                    quarry.face([last[i], ring[i], ring[j]], tone, [prev, value, value]);
                    quarry.face([last[i], ring[j], last[j]], tone, [prev, value, prev]);
                }
            }
            prev = value;
            std::mem::swap(&mut last, &mut ring);
            ring.clear();
        }
        let summit = plane(self.p - pool.centre + ACROSS * self.lean, self.high * 1.01);
        let crown = if pool.wet(summit.xz() + pool.centre) {
            summit
        } else {
            plane(self.p - pool.centre, self.high)
        };
        for i in 0..sides {
            quarry.face(
                [crown, last[(i + 1) % sides], last[i]],
                face.lerp(Vec3::new(0.937, 0.848, 0.679), 0.49),
                [1., 1., 0.9],
            );
        }
    }
}

// Sketch each skyline before cutting the stone. Left-to-right x, depth,
// half-width, height, shear. None of these solids changes the shore trace.
type Profile = [f32; 5];
const BLUFF: &[Profile] = &[
    [-1.51, -2.02, 1.15, 3.45, 0.29],
    [-0.56, -2.38, 0.63, 2.42, 0.26],
    [-2.52, -1.28, 0.65, 1.80, 0.25],
    [-1.54, -1.36, 0.97, 1.13, 0.14],
    [1.78, -2.32, 0.7, 0.66, 0.1],
];
const TABLES: &[Profile] = &[
    [1.03, -2.27, 1., 2.96, -0.16],
    [2.07, -1.66, 0.63, 1.74, 0.16],
    [0.02, -2.56, 0.77, 1.45, -0.25],
    [0.38, -1.86, 0.76, 0.62, -0.04],
];
const FOLD: &[Profile] = &[
    [-2.43, -1.13, 0.72, 1.46, -0.28],
    [-1.92, -1.92, 0.79, 2.78, -0.47],
    [0.24, -2.43, 0.88, 1.8, -0.43],
    [0.92, -2.04, 0.34, 1.34, -0.47],
    [1.9, -1.91, 0.83, 0.56, -0.12],
];
const STRAND: &[Profile] = &[
    [2.38, -1.13, 0.93, 2.21, -0.12],
    [1.27, -1.98, 1., 1.21, 0.17],
    [0.10, -2.57, 0.91, 0.76, -0.11],
    [-1.39, -2.51, 0.72, 0.33, 0.1],
];

pub(super) fn outcrop(pool: &Spring, rng: &mut Rng, district: usize) -> Fan {
    let mut stone = Fan::default();
    let profile = [BLUFF, TABLES, FOLD, STRAND][district];
    for &[x, z, width, h, lean] in profile {
        let p = pool.point(x, z);
        let slab = Slab {
            p,
            half: Vec2::new(width, width * rng.range(0.48, 0.79)),
            high: h * rng.range(0.91, 1.07),
            lean,
            cap: matches!(district, 1 | 3),
        };
        slab.carve(pool, &mut stone, rng);
        // Differential erosion: splinter the lower third; a shallow ledge
        // flows out of each cleft toward the water.
        for j in 0..6 {
            let offset = rng.range(-1., 1.);
            let foot = p + ACROSS * (offset * width) + DOWN * rng.range(0.21, 0.59);
            let size = width * rng.range(0.22, 0.58);
            let inner = j < 2;
            Slab {
                p: foot,
                half: Vec2::new(size, size * 0.65),
                high: if inner {
                    slab.high * rng.range(0.26, 0.61)
                } else {
                    size * rng.range(0.32, 0.82)
                },
                lean: lean * if inner { 0.47 } else { 0.14 },
                cap: false,
            }
            .carve(pool, &mut stone, rng);
        }
    }
    stone
}

pub(super) fn ledge(pool: &Spring, stone: &mut Fan, rng: &mut Rng, p: Vec2, fade: f32) {
    let w = rng.range(0.15, 0.49) * (0.66 + 0.34 * fade);
    Slab {
        p,
        half: Vec2::new(w, w * 0.74),
        high: w * rng.range(0.23, 0.54),
        lean: 0.04,
        cap: false,
    }
    .carve(pool, stone, rng);
}

// The buried joint breaks up into short, differently tilted flakes. Long,
// parallel ribbons read like loose planks against the turf at game scale.
fn flake(pool: &Spring, stone: &mut Fan, rng: &mut Rng, p: Vec2, axis: Vec2, size: f32) {
    const N: usize = 7;
    let along = Vec2::from_angle(rng.range(-0.96, 0.71)).rotate(axis);
    let radius = size * rng.range(0.19, 0.43);
    let width = radius * rng.range(0.48, 0.89);
    let centre = pool.centre + p;
    let footprint = [
        along * radius,
        -along * radius,
        along.perp() * width,
        -along.perp() * width,
    ];
    let in_water = pool.wet(centre)
        && footprint.iter().all(|d| pool.wet(centre + *d))
        && centre.distance(mirror_pool(pool.centre)) > OPEN_POOL + 1.04 * radius;
    let high = if in_water {
        radius * rng.range(0.23, 0.58)
    } else {
        0.
    };
    let colour = Vec3::new(0.37, 0.305, 0.244).lerp(Vec3::new(0.759, 0.673, 0.501), rng.float());
    let ray: [Vec2; N] = std::array::from_fn(|i| {
        let (s, c) = (TAU * (i as f32 + rng.range(-0.15, 0.15)) / N as f32).sin_cos();
        (along * (radius * c) + along.perp() * (width * s)) * rng.range(0.74, 1.03)
    });
    let point = |d: Vec2, t: f32, water: f32| {
        let q = centre + d;
        let bed = ground_height(pool.map, q.x, q.y) - pool.surface;
        let h = if in_water && pool.wet(q) {
            (bed + t).max(water)
        } else {
            bed + t
        };
        plane(p + d, h)
    };
    let foot = ray.map(|d| point(d, -0.078, -0.13));
    let rim = ray.map(|d| {
        let slope = 0.60 - 0.37 * along.dot(d) / radius;
        point(d * 0.76, 0.024 * slope - 0.004, high * slope)
    });
    let plate = ray.map(|d| point(0.45 * d - along * (0.119 * radius), 0.025, 0.937 * high));
    let top = point(-along * (0.204 * radius), 0.031, high);
    for i in 0..N {
        let j = (i + 1) % N;
        for (lo, hi, a, b) in [(&foot, &rim, 0.39, 0.75), (&rim, &plate, 0.75, 0.99)] {
            stone.face([lo[i], hi[i], hi[j]], colour, [a, b, b]);
            stone.face([lo[i], hi[j], lo[j]], colour, [a, b, a]);
        }
        stone.face([plate[i], top, plate[j]], colour, [0.99, 1.06, 0.99]);
    }
}

pub(super) fn wash(pool: &Spring, stone: &mut Fan, rng: &mut Rng, district: usize) {
    // Degree of exposure differs at each spring. Main seam, shore spur
    // and a short isolated return on the opposite side of the pool.
    let bearings = [
        [-2.37, -1.97, 0.51],
        [-1.07, -0.68, 2.83],
        [-2.24, -1.36, 1.86],
        [-0.63, -0.24, -2.52],
    ];
    for (i, angle) in bearings[district].into_iter().enumerate() {
        let dir = Vec2::from_angle(angle).rotate(ACROSS);
        let axis = Vec2::from_angle(rng.range(-0.44, 0.34)).rotate(dir);
        let count = [14, 10, 6][i];
        for j in 0..count {
            let t = j as f32 / count as f32;
            let extent = [3.36, 2.23, 1.61][i];
            let size = rng.range(0.32, 0.91) * (1. - t * 0.54);
            let p = dir * 2.75
                + axis * (extent * t + rng.range(-0.21, 0.18))
                + axis.perp() * rng.range(-0.89, 0.91);
            flake(pool, stone, rng, p, axis, size);
        }
    }
}

// Colour the common bed rather than tinting each stone independently. A
// darker wet toe gives way to a fine, rust-bearing band and dry limestone.
pub(super) fn weather(stone: &mut Fan) {
    for (p, rgb) in stone.xyz.iter().zip(&mut stone.rgb) {
        let [x, y, z] = *p;
        let bed = y + 0.087 * (x - z) + 0.04 * (2.4 * x + z).sin();
        // Mineral line above a deep, wet green toe. This tint is baked
        // into the indexed surface, no extra water or material layer.
        let mark = 0.08 + 0.043 * (x * 4.1 - z * 7.1).sin();
        let dry = ((y - mark) * 4.48).clamp(0., 1.);
        let salt = (1. - 8. * (y - mark - 0.151).abs()).max(0.);
        let hue = Vec3::new(0.244, 0.431, 0.426).lerp(Vec3::ONE, dry);
        let oxide = ((bed - 0.8) * 6.2).cos().max(0.).powi(5);
        let strata = Vec3::ONE.lerp(Vec3::new(0.97, 0.754, 0.63), oxide);
        let stone = Vec3::new(rgb[0], rgb[1], rgb[2]) * hue * strata;
        let colour = stone.lerp(Vec3::new(0.68, 0.648, 0.485), salt * 0.29);
        *rgb = colour.extend(1.).to_array();
    }
}
