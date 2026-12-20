//! Street-side furnishings. One low-slung composition per plot, baked into
//! the settlement batch. All lengths below are in tiles; colours are sRGB.
use super::super::ground_height;
use super::{Lot, MeshBuilder, Paint, verges};
use bevy::math::{Vec2, Vec3};

const OAK: Vec3 = Vec3::new(0.47, 0.325, 0.204);
const GOLD: Vec3 = Vec3::new(0.81, 0.578, 0.246);
const LINEN: Vec3 = Vec3::new(0.89, 0.825, 0.683);
const MADDER: Vec3 = Vec3::new(0.685, 0.279, 0.169);
const INDIGO: Vec3 = Vec3::new(0.275, 0.437, 0.558);
const HERB: Vec3 = Vec3::new(0.408, 0.537, 0.196);

fn grain(seed: u32) -> f32 {
    let n = seed.wrapping_mul(0x9e3779b9);
    let n = (n ^ (n >> 16)).wrapping_mul(0x85ebca6b);
    (n >> 8) as f32 / 16_777_216.
}

struct Court {
    origin: Vec3,
    x: Vec3,
    z: Vec3,
    scale: f32,
    seed: u32,
}

impl Court {
    fn point(&self, x: f32, y: f32, z: f32) -> Vec3 {
        self.origin + (self.x * x + self.z * z) * self.scale + Vec3::Y * y
    }

    fn noise(&self, salt: u32) -> f32 {
        grain(self.seed.wrapping_add(salt))
    }

    fn stake(&self, out: &mut MeshBuilder, x: f32, z: f32, h: f32, r: f32) {
        let a = self.point(x, -0.061, z);
        let b = self.point(x + 0.024 * (x * 13. + z).sin(), h, z);
        let u = self.x * r;
        let v = self.z * r;
        for (side, along, shade) in [(u, v, 0.8), (v, -u, 1.), (-u, -v, 0.87), (-v, u, 0.95)] {
            out.quad(
                a + side - along,
                b + side - along,
                b + side + along,
                a + side + along,
                OAK * shade,
            );
        }
        out.quad(b - u - v, b - u + v, b + u + v, b + u - v, OAK * 1.41);
    }

    // Woven double hurdle with a broken return, so the yard stays accessible.
    fn hurdle(&self, out: &mut MeshBuilder) {
        for j in 0..=5 {
            let x = j as f32 * 0.35 - 0.875;
            let h = 0.292 + 0.085 * self.noise(j + 18);
            self.stake(out, x, 0.357, h, 0.026);
        }
        for row in 0..3 {
            let y = 0.047 + row as f32 * 0.077;
            for j in 0_u32..5 {
                let corner = |n: u32, h: f32| {
                    let bend = if (n + row).is_multiple_of(2) {
                        0.037
                    } else {
                        -0.037
                    };
                    self.point(
                        n as f32 * 0.35 - 0.875,
                        y + h + 0.016 * self.noise(n + 6),
                        0.357 + bend,
                    )
                };
                out.quad(
                    corner(j, 0.),
                    corner(j + 1, 0.),
                    corner(j + 1, 0.064),
                    corner(j, 0.064),
                    OAK * (1.01 + 0.37 * self.noise(j + row * 9)),
                );
            }
            for side in [-0.875, 0.875] {
                let end = if side > 0. { -0.23 } else { 0.027 };
                out.quad(
                    self.point(side, y, 0.357),
                    self.point(side, y, end),
                    self.point(side, y + 0.066, end),
                    self.point(side, y + 0.072, 0.357),
                    OAK * (1. + 0.127 * row as f32),
                );
            }
        }
        self.stake(out, -0.875, 0.027, 0.284, 0.027);
        self.stake(out, 0.875, -0.23, 0.32, 0.027);
    }

    fn wash(&self, out: &mut MeshBuilder) {
        let left = 1.077 + self.noise(25) * 0.218;
        let right = 0.994 + self.noise(8) * 0.174;
        let point = |u: f32, drop: f32, drift: f32| {
            let bow = 4. * u * (1. - u);
            self.point(
                1.804 * u - 0.902,
                left + (right - left) * u - 0.205 * bow - drop,
                0.027 + 0.101 * u + drift,
            )
        };
        for (x, h, z) in [(-0.902, left, 0.027), (0.902, right, 0.128)] {
            self.stake(out, x, z, h + 0.099, 0.031);
        }
        for i in 0..12 {
            let a = i as f32 / 12.;
            let b = (i + 1) as f32 / 12.;
            out.quad(
                point(a, 0., 0.),
                point(b, 0., 0.),
                point(b, 0.023, 0.),
                point(a, 0.023, 0.),
                OAK * 0.77,
            );
        }
        let dye = if self.noise(46) > 0.48 {
            INDIGO
        } else {
            MADDER
        };
        let cloth = if self.noise(63) > 0.5 {
            [
                (0.058, 0.26, 0.445, dye),
                (0.36, 0.32, 0.59, LINEN),
                (0.746, 0.167, 0.327, LINEN * 0.84),
            ]
        } else {
            [
                (0.077, 0.162, 0.353, LINEN),
                (0.309, 0.211, 0.425, dye),
                (0.591, 0.315, 0.558, LINEN),
            ]
        };
        for (start, width, len, color) in cloth {
            let edge = |i: u32, t: f32| {
                let f = i as f32 / 6.;
                let wave = (i as f32 * 2.57 + start * 14.).sin();
                point(
                    start + width * f + t * (0.024 + 0.009 * wave),
                    t * (len + 0.026 * wave) + 0.027 * (f * std::f32::consts::PI).sin(),
                    t * (0.052 + 0.051 * wave) + 0.014,
                )
            };
            for i in 0..6 {
                let shade = [0.76, 0.88, 1.05, 0.92, 0.81, 0.99][i as usize];
                for (a, b, dye) in [
                    (0., 0.83, color),
                    (0.83, 0.914, color * 0.53 + GOLD * 0.47),
                    (0.914, 1., color),
                ] {
                    out.quad(
                        edge(i, a),
                        edge(i + 1, a),
                        edge(i + 1, b),
                        edge(i, b),
                        dye * shade,
                    );
                }
            }
        }
    }

    // A leaf rosette read from above, with loose flowers above the darkest foliage.
    fn herbs(&self, out: &mut MeshBuilder, center: Vec3, n: u32, flower: bool) {
        let h = 0.179 + 0.137 * self.noise(n);
        for j in 0..6 {
            let (s, c) = (j as f32 * 2.402 + n as f32).sin_cos();
            let axis = self.x * c + self.z * s;
            let across = (self.z * c - self.x * s) * 0.063;
            let rim = center + axis * 0.091 + Vec3::Y * (h * 0.66);
            let tip = center + axis * (0.142 + 0.043 * self.noise(n + j)) + Vec3::Y * h;
            let leaf = HERB * (0.75 + self.noise(n + j * 18) * 0.48);
            out.tri(center, rim + across, rim - across, leaf * 0.82);
            out.tri(rim - across, rim + across, tip, leaf * 1.19);
        }
        if flower {
            let bloom = if self.noise(n + 8) < 0.5 {
                MADDER * 1.21
            } else {
                GOLD * 1.16
            };
            for j in 0..3 {
                let (s, c) = (n as f32 + 2.1 * j as f32).sin_cos();
                let top = center
                    + Vec3::Y * (h + 0.041 * self.noise(n + j))
                    + (self.x * c + self.z * s) * 0.065;
                let u = self.x * 0.052;
                let v = self.z * 0.047;
                out.tri(center, top - u * 0.43, top + u * 0.43, HERB);
                out.quad(top - u, top + v, top + u, top - v, bloom);
            }
        }
    }

    fn garden(&self, out: &mut MeshBuilder) {
        self.hurdle(out);
        for j in 0..2 {
            let z = -0.186 + 0.326 * j as f32;
            let end = |x: f32, v: f32| self.point(x, 0.067 - v.abs() * 0.39, z + v);
            for v in [-0.148, 0.] {
                out.quad(
                    end(-0.804, v),
                    end(-0.804, v + 0.148),
                    end(0.804, v + 0.148),
                    end(0.804, v),
                    OAK * 0.64,
                );
            }
            for i in 0..5 {
                let n = 77 + i + 5 * j;
                let p = self.point((i as f32 - 2.) * 0.316, 0.028, z + self.noise(n) * 0.072);
                self.herbs(out, p, n, self.noise(n + 5) > 0.545);
            }
        }
    }

    fn mill(&self, out: &mut MeshBuilder) {
        self.hurdle(out);
        for i in 0..6 {
            let x = (i % 3) as f32 * 0.39 - 0.48 + self.noise(i + 3) * 0.064;
            let z = if i < 3 { 0.128 } else { -0.183 };
            let height = 0.399 + self.noise(41 + i) * 0.288;
            let sack = LINEN * (0.64 + self.noise(28 + i) * 0.198);
            let edge = |k: u32, t: f32, r: f32| {
                let (s, c) = (std::f32::consts::TAU * (k % 6) as f32 / 6. + i as f32).sin_cos();
                self.point(
                    x + r * c + 0.064 * t * t,
                    t * height - 0.033,
                    z + r * s * 0.88,
                )
            };
            for k in 0..6 {
                for (a, r, b, r2, color) in [
                    (0., 0.148, 0.426, 0.19, sack * 0.73),
                    (0.426, 0.19, 0.843, 0.061, sack),
                    (0.843, 0.061, 0.893, 0.058, OAK),
                    (0.893, 0.058, 1., 0.091, sack * 1.086),
                ] {
                    out.quad(
                        edge(k, a, r),
                        edge(k, b, r2),
                        edge(k + 1, b, r2),
                        edge(k + 1, a, r),
                        color,
                    );
                }
                out.tri(
                    edge(k, 1., 0.091),
                    edge(k, 1.05, 0.),
                    edge(k + 1, 1., 0.091),
                    GOLD,
                );
            }
        }
        self.herbs(out, self.point(0.678, 0., -0.167), 91, true);
    }
}

impl Court {
    fn market(&self, out: &mut MeshBuilder) {
        // Short greengrocer's table. Slanted parasol only covers one end.
        for x in [-0.69, 0.69] {
            for z in [-0.229, 0.229] {
                self.stake(out, x, z, 0.414, 0.047);
            }
        }
        for i in 0..4 {
            let z = i as f32 * 0.16 - 0.32;
            let p = |x: f32, t: f32| self.point(x, 0.433, z + t);
            out.quad(
                p(-0.835, 0.),
                p(-0.835, 0.157),
                p(0.835, 0.157),
                p(0.835, 0.),
                OAK * (1. + self.noise(i) * 0.34),
            );
        }
        for z in [-0.32, 0.32] {
            out.quad(
                self.point(-0.835, 0.351, z),
                self.point(0.835, 0.351, z),
                self.point(0.835, 0.467, z),
                self.point(-0.835, 0.467, z),
                OAK,
            );
        }
        for (i, col) in [HERB, GOLD, MADDER].into_iter().enumerate() {
            let x = (i as f32 - 1.) * 0.535;
            for j in 0_u32..5 {
                let a = x + if j.is_multiple_of(2) { -0.109 } else { 0.109 };
                let z = (j / 2) as f32 * 0.163 - 0.162;
                let peak = self.point(a, 0.649 - 0.078 * self.noise(j), z);
                let foot = |k: u32| {
                    let (s, c) = (std::f32::consts::TAU * (k % 5) as f32 / 5.).sin_cos();
                    self.point(a + c * 0.147, 0.438, z + s * 0.139)
                };
                for k in 0..5 {
                    out.tri(
                        foot(k),
                        peak,
                        foot(k + 1),
                        col * (0.93 + self.noise(j + k) * 0.29),
                    );
                }
            }
        }
        let x = if self.noise(2) > 0.5 { 0.38 } else { -0.38 };
        self.stake(out, x, -0.165, 1.433, 0.027);
        let peak = self.point(x, 1.405, -0.165);
        let dye = if self.noise(78) > 0.5 { MADDER } else { INDIGO };
        let edge = |k: u32, t: f32, r: f32| {
            let (s, c) = (std::f32::consts::TAU * (k % 10) as f32 / 10.).sin_cos();
            self.point(x + c * r, t + s * r * 0.149, -0.165 + s * r)
        };
        for i in 0_u32..10 {
            let color = if i.is_multiple_of(2) { LINEN } else { dye };
            let a = edge(i, 1.154, 0.579);
            let b = edge(i + 1, 1.154, 0.579);
            out.tri(a, peak, b, color);
            out.quad(
                a,
                b,
                edge(i + 1, 1.071, 0.574),
                edge(i, 1.071, 0.574),
                color * 0.8,
            );
        }
    }
}

fn site(
    lot: Lot,
    paint: &Paint,
    lots: &[Lot],
    center: Vec2,
    normal: Vec2,
    scale: f32,
) -> Option<Court> {
    let axis = -normal.perp();
    let y = ground_height(paint.map, center.x, center.y);
    for u in [0., -0.83, 0.83, -0.41, 0.41] {
        for v in [0., -0.303, 0.303] {
            let p = center + (axis * u + normal * v) * scale;
            if !verges::free(paint, lots, lot, p, 0.12)
                || paint.texel(p)[2] > 95
                || (ground_height(paint.map, p.x, p.y) - y).abs() > 0.062
            {
                return None;
            }
        }
    }
    Some(Court {
        origin: Vec3::new(center.x, y, center.y),
        x: Vec3::new(axis.x, 0., axis.y),
        z: Vec3::new(normal.x, 0., normal.y),
        scale,
        seed: lot.plot.id,
    })
}

pub(super) fn furnish(lot: Lot, paint: &Paint, lots: &[Lot], out: &mut MeshBuilder) {
    if !lot.complete
        || lot.plot.through()
        || !matches!(
            lot.plot.role.as_str(),
            "house" | "market" | "mill" | "granary"
        )
    {
        return;
    }
    if lot.plot.ward {
        // The apron cut into the right wall doubles as a garden or wash yard
        // when there is no shop. No hedge, stake or crate in the walking lane.
        let market = lot.plot.role == "market";
        if !market && lot.plot.role != "house" {
            return;
        }
        let normal = -lot.front.perp();
        let p = lot.centre + normal * if market { 1.237 } else { 0.782 };
        let h = ground_height(paint.map, lot.centre.x, lot.centre.y);
        let c = Court {
            origin: Vec3::new(p.x, h + if market { 0.09 } else { 0.045 }, p.y),
            x: Vec3::new(-lot.front.x, 0., -lot.front.y),
            z: Vec3::new(normal.x, 0., normal.y) * if market { 0.46 } else { 0.45 },
            scale: if market { 0.71 } else { 0.866 },
            seed: crate::houses::address(
                (lot.centre.x * 1000.).round() as i32,
                (lot.centre.y * 1000.).round() as i32,
            ),
        };
        if market {
            c.market(out);
        } else if c.noise(88) < 0.56 {
            c.wash(out);
        } else {
            c.garden(out);
        }
        return;
    }
    let id = lot.plot.id;
    let left = lot.front.perp();
    let side = if grain(id) < 0.5 { left } else { -left };
    let h = lot.plot.half;
    let jitter = grain(id.wrapping_add(21)) - 0.5;
    // Follow the sides, never cross the central strip in front of a doorway.
    // Prefer generous room. Falling back to a short end of the same plot keeps
    // the silhouette legible on dense streets without narrowing the path.
    for scale in [1., 0.77] {
        for (normal, offset) in [
            (side, lot.front * (h.y - 0.524 + jitter * 0.4)),
            (-side, lot.front * (h.y - 0.634 - jitter * 0.4)),
            (side, -lot.front * 0.559),
            (-side, -lot.front * 0.621),
            (-lot.front, side * jitter * 0.7),
        ] {
            let extent = lot.half.dot(normal.abs());
            let center = lot.centre + normal * (extent + 0.356 + scale * 0.381) + offset;
            if let Some(c) = site(lot, paint, lots, center, normal, scale) {
                match lot.plot.role.as_str() {
                    "house" if c.noise(88) < 0.56 => {
                        c.wash(out);
                        for i in 0..3 {
                            c.herbs(
                                out,
                                c.point(0.683 - i as f32 * 0.286, 0., -0.143),
                                45 + i,
                                i != 1,
                            );
                        }
                    }
                    "house" => c.garden(out),
                    "market" => c.market(out),
                    _ => c.mill(out),
                }
                return;
            }
        }
    }
}
