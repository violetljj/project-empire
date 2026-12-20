//! Two families of aeolian rock and a third, low cut for the shoreline.
use super::{ACROSS, DOWN, Fan, Rng, Spring, plane};
use crate::battlefield::ground_height;
use bevy::prelude::*;
use std::f32::consts::TAU;

// Each hard bed stands proud of the softer silt below it. The second
// profile is a scarp, not a cone: a long back, broken brow and sheared top.
const CAP: &[[f32; 3]] = &[
    [-0.08, 1.19, 0.34],
    [0.12, 1.07, 0.61],
    [0.26, 0.86, 0.83],
    [0.31, 0.91, 0.90],
    [0.35, 0.93, 0.99],
    [0.39, 0.73, 0.77],
    [0.42, 0.71, 0.59],
    [0.45, 0.76, 0.96],
    [0.68, 0.58, 0.78],
    [0.72, 0.60, 0.59],
    [0.74, 0.81, 0.81],
    [0.78, 0.88, 1.02],
    [0.89, 0.85, 0.96],
    [0.92, 0.82, 0.72],
    [0.94, 0.85, 1.08],
    [1., 0.65, 1.05],
];
const SCARP: &[[f32; 3]] = &[
    [-0.1, 1.12, 0.35],
    [0.12, 1.02, 0.62],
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
    [0.92, 0.62, 0.87],
    [0.96, 0.64, 1.02],
    [1., 0.52, 1.06],
];
const BAR: &[[f32; 3]] = &[
    [-0.1, 1.13, 0.3],
    [0.32, 1.05, 0.61],
    [0.6, 0.93, 0.89],
    [0.86, 0.86, 1.14],
    [1., 0.6, 1.15],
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
        if !pool.wet(self.p) {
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
        let sides = if low { 8 } else { 15 };
        let yaw = rng.range(-0.29, 0.12);
        let axis = Vec2::from_angle(yaw).rotate(ACROSS);
        let slope = if low {
            0.10
        } else if self.cap {
            0.05
        } else {
            -0.083
        };
        let face = Vec3::new(0.52, 0.44, 0.40).lerp(Vec3::new(0.98, 0.83, 0.68), rng.float());
        let mut rays = Vec::with_capacity(sides);
        for i in 0..sides {
            let a = TAU * (i as f32 + rng.range(-0.26, 0.26)) / sides as f32;
            let (s, c) = a.sin_cos();
            // A cleaved cross-section rather than a round column.
            let chip = rng.range(0.78, 1.08);
            let ray = (axis * self.half.x * c.signum() * c.abs().powf(0.54)
                + axis.perp() * self.half.y * s.signum() * s.abs().powf(0.59))
                * chip;
            rays.push((ray, (c * slope + rng.range(-0.027, 0.027)) * self.high, chip));
        }
        let mut ring = Vec::with_capacity(sides);
        let mut last: Vec<Vec3> = Vec::with_capacity(sides);
        let mut prev = 0.;
        for &[h, radius, value] in layers {
            for &(ray, dip, _) in &rays {
                let cut = if !self.cap && !low && ray.dot(ACROSS) > 0. {
                    1.0 - 0.27 * (h * 3.0_f32).floor().max(0.) / 3.
                } else {
                    1.
                };
                let dir = ray * radius * cut * rng.range(0.97, 1.03) + ACROSS * (self.lean * h);
                let mut p = self.p + dir;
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
                    p = a;
                }
                let y = if h < 0. {
                    -0.27
                } else {
                    self.high * h + dip * h.min(0.7) / 0.7
                };
                ring.push(plane(p - pool.centre, y));
            }
            if !last.is_empty() {
                let shade = if h < 0.15 {
                    Vec3::new(0.41, 0.42, 0.35)
                } else if h > 0.93 {
                    face.lerp(Vec3::new(1.06, 0.95, 0.78), 0.38)
                } else if (0.38..0.50).contains(&h) {
                    face * Vec3::new(0.92, 0.82, 0.75)
                } else {
                    face
                };
                for i in 0..sides {
                    let j = (i + 1) % sides;
                    let tone = shade * rays[i].2;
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
                face.lerp(Vec3::new(1.08, 0.96, 0.79), 0.78),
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
            let size = width * rng.range(0.28, 0.63);
            let inner = j < 2;
            Slab {
                p: foot,
                half: Vec2::new(size, size * 0.65),
                high: if inner {
                    slab.high * rng.range(0.18, 0.56)
                } else {
                    size * rng.range(0.45, 0.96)
                },
                lean: lean * 0.24,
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

// A single joint direction runs out from the lower face into the turf.
// Scattered thin sheets, not a new bank wall. The exposed knuckles may rise
// above the water only on deep cells. On land the flake is a shallow print
// draped on the existing ground; its edges and both ends return under it.
fn flake(pool: &Spring, stone: &mut Fan, rng: &mut Rng, p: Vec2, axis: Vec2, size: f32) {
    let width = size * rng.range(0.21, 0.52);
    let crest = rng.range(0.066, 0.19) * size.min(1.);
    let mut prev: Option<[Vec3; 4]> = None;
    let shade = Vec3::new(0.61, 0.56, 0.45).lerp(Vec3::new(0.94, 0.84, 0.66), rng.float());
    // A cleft edge facing across the joint and a long buried trailing edge.
    for (i, t) in [-1_f32, -0.82, -0.46, -0.15, 0.18, 0.49, 0.83, 1.]
        .into_iter()
        .enumerate()
    {
        let breadth = width * (1. - 0.52 * t.abs()) * rng.range(0.77, 1.15);
        let offset = rng.range(-0.22, 0.18) * width;
        let line = [-1., -0.62, 0.34, 1.].map(|s: f32| {
            let local =
                p + axis * (size * (t + rng.range(-0.046, 0.046))) + axis.perp() * (breadth * s + offset);
            let q = pool.centre + local;
            let floor = ground_height(pool.map, q.x, q.y) - pool.surface;
            let h = if i == 0 || i == 7 || s.abs() > 0.9 {
                floor - 0.066
            } else {
                let lift = if s < 0. { 1. } else { 0.57 };
                let ridge = floor + 0.032 * lift;
                if pool.wet(q) {
                    ridge.max(crest * lift * (1. - t.abs() * 0.69))
                } else {
                    ridge
                }
            };
            plane(local, h)
        });
        if let Some(last) = prev {
            for j in 0..3 {
                let coat = [0.73, 1., 0.85][j];
                let a = last[j];
                let b = last[j + 1];
                let c = line[j];
                let d = line[j + 1];
                stone.face([a, b, c], shade * coat, [0.93, 1., 0.96]);
                stone.face([b, d, c], shade * coat, [1., 1., 0.96]);
            }
        }
        prev = Some(line);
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
        let count = [19, 12, 8][i];
        for j in 0..count {
            let t = j as f32 / count as f32;
            let extent = [3.36, 2.23, 1.61][i];
            let size = rng.range(0.32, 1.08) * (1. - t * 0.62);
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
        let dry = ((y - 0.045) * 3.75).clamp(0., 1.);
        let hue = Vec3::new(0.47, 0.59, 0.56).lerp(Vec3::ONE, dry);
        let oxide = ((bed - 0.8) * 6.2).cos().max(0.).powi(5);
        let strata = Vec3::ONE.lerp(Vec3::new(0.94, 0.78, 0.67), oxide);
        let colour = Vec3::new(rgb[0], rgb[1], rgb[2]) * hue * strata;
        *rgb = colour.extend(1.).to_array();
    }
}
