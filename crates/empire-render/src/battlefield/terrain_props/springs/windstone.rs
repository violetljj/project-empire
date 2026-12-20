//! Two families of aeolian rock and a third, low cut for the shoreline.
use super::{ACROSS, DOWN, Fan, Rng, Spring, plane};
use bevy::prelude::*;
use std::f32::consts::TAU;

// Section coordinates: height, radius, light retained by the seam. A soft,
// eroded neck under hard caprock, or thin leaning blades with a broken crown.
const CAP: &[[f32; 3]] = &[
    [-0.08, 1.19, 0.32],
    [0.12, 1.07, 0.49],
    [0.27, 0.84, 0.83],
    [0.36, 0.91, 0.91],
    [0.395, 0.88, 1.08],
    [0.45, 0.73, 0.61],
    [0.70, 0.56, 0.55],
    [0.76, 0.68, 0.67],
    [0.79, 0.93, 0.75],
    [0.87, 0.95, 0.95],
    [0.95, 0.90, 1.16],
    [1., 0.68, 1.12],
];
const FIN: &[[f32; 3]] = &[
    [-0.1, 1.16, 0.35],
    [0.11, 1.05, 0.55],
    [0.34, 0.94, 0.88],
    [0.46, 0.76, 0.74],
    [0.495, 0.83, 1.08],
    [0.73, 0.68, 0.82],
    [0.84, 0.55, 1.05],
    [0.97, 0.4, 1.1],
    [1., 0.18, 1.14],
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
            FIN
        };
        let sides = if low { 8 } else { 15 };
        let yaw = rng.range(-0.48, 0.48);
        let axis = Vec2::from_angle(yaw).rotate(ACROSS);
        let slope = if low {
            0.10
        } else if self.cap {
            0.05
        } else {
            -0.26
        };
        let face = Vec3::new(0.69, 0.44, 0.31).lerp(Vec3::new(1.19, 0.91, 0.67), rng.float());
        let mut rays = Vec::with_capacity(sides);
        for i in 0..sides {
            let a = TAU * (i as f32 + rng.range(-0.26, 0.26)) / sides as f32;
            let (s, c) = a.sin_cos();
            // A cleaved cross-section rather than a round column.
            let chip = rng.range(0.78, 1.08);
            let ray = (axis * self.half.x * c.signum() * c.abs().powf(0.73)
                + axis.perp() * self.half.y * s.signum() * s.abs().powf(0.71))
                * chip;
            rays.push((ray, (c * slope + rng.range(-0.07, 0.07)) * self.high, chip));
        }
        let mut ring = Vec::with_capacity(sides);
        let mut last: Vec<Vec3> = Vec::with_capacity(sides);
        let mut prev = 0.;
        for &[h, radius, value] in layers {
            for &(ray, dip, _) in &rays {
                let dir = ray * radius * rng.range(0.95, 1.05) + ACROSS * (self.lean * h);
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
                    self.high * h + dip * h.sqrt()
                };
                ring.push(plane(p - pool.centre, y));
            }
            if !last.is_empty() {
                let shade = if h < 0.15 {
                    Vec3::new(0.33, 0.46, 0.40)
                } else if h > 0.93 {
                    face.lerp(Vec3::new(1.47, 1.28, 0.97), 0.52)
                } else if (0.38..0.50).contains(&h) {
                    face * Vec3::new(0.93, 0.68, 0.58)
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
                Vec3::new(1.41, 1.22, 0.93),
                [1., 1., 0.9],
            );
        }
    }
}

// Sketch each skyline before cutting the stone. Left-to-right x, depth,
// half-width, height, shear. None of these solids changes the shore trace.
type Profile = [f32; 5];
const NEEDLES: &[Profile] = &[
    [-1.51, -2.02, 0.91, 3.97, 0.72],
    [-0.56, -2.38, 0.52, 2.56, 0.58],
    [-2.52, -1.28, 0.52, 1.75, 0.45],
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
    [-1.92, -1.92, 0.68, 2.78, -0.72],
    [0.24, -2.43, 0.88, 1.8, -0.74],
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
    let profile = [NEEDLES, TABLES, FOLD, STRAND][district];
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
    let w = rng.range(0.19, 0.52) * (0.66 + 0.34 * fade);
    Slab {
        p,
        half: Vec2::new(w, w * 1.35),
        high: w * rng.range(0.23, 0.54),
        lean: 0.04,
        cap: false,
    }
    .carve(pool, stone, rng);
}
