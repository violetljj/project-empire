//! Small fittings built on the local two-axis frame of a surveyed yard.
use super::{MeshBuilder, Site, Use};
use bevy::prelude::*;

const OAK: Vec3 = Vec3::new(0.44, 0.275, 0.163);
const WILLOW: Vec3 = Vec3::new(0.72, 0.51, 0.29);
const CHALK: Vec3 = Vec3::new(0.91, 0.84, 0.66);
const CLAY: Vec3 = Vec3::new(0.64, 0.31, 0.18);
const LEAF: Vec3 = Vec3::new(0.29, 0.49, 0.19);
const INDIGO: Vec3 = Vec3::new(0.235, 0.37, 0.59);

impl Site {
    pub(super) fn bar(&self, m: &mut MeshBuilder, a: Vec3, b: Vec3, r: f32, c: Vec3) {
        let d = (b - a).normalize_or(Vec3::Y);
        let across = if d.y.abs() > 0.85 {
            self.right
        } else {
            Vec3::Y
        };
        let x = d.cross(across).normalize_or(self.out) * r * self.scale;
        let y = d.cross(x);
        let rim = [x + y, -x + y, -x - y, x - y];
        for i in 0..4 {
            let u = rim[i];
            let v = rim[(i + 1) % 4];
            m.quad(a + u, a + v, b + v, b + u, c * (0.86 + 0.08 * i as f32));
        }
        let [p, q, s, t] = rim.map(|v| b + v);
        m.quad(p, q, s, t, c * 1.18);
    }
    pub(super) fn pot(&self, m: &mut MeshBuilder, at: Vec3, r: f32, tint: Vec3) {
        let size = r * self.scale;
        let ring = |i: usize| {
            let (s, c) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
            (self.right * s + self.out * c) * size
        };
        let level = |u: Vec3, h: f32, width: f32| at + u * width + Vec3::Y * size * h;
        for i in 0..8 {
            let a = ring(i);
            let b = ring(i + 1);
            for (h, k, j, l, v) in [
                (-0.23, 0.64, 0.88, 1., 0.9),
                (0.88, 1., 1.13, 0.87, 1.),
                (1.13, 0.87, 1.28, 0.94, 1.24),
            ] {
                m.quad(
                    level(a, h, k),
                    level(b, h, k),
                    level(b, j, l),
                    level(a, j, l),
                    tint * v,
                );
            }
            m.tri(
                level(a, 1.28, 0.94),
                level(b, 1.28, 0.94),
                at + Vec3::Y * size,
                tint * 0.39,
            );
        }
    }

    pub(super) fn rosette(
        &self,
        m: &mut MeshBuilder,
        at: Vec3,
        r: f32,
        n: u32,
        petal: Option<Vec3>,
    ) {
        let size = r * self.scale;
        for i in 0..9 {
            let (s, c) = (2.4 * i as f32 + self.random(30 + n) * 5.).sin_cos();
            let dir = self.right * c + self.out * s;
            let axis = dir.cross(Vec3::Y) * size * 0.28;
            let reach = (0.76 + self.random(i + n * 13) * 0.49) * size;
            let fold = at + (dir * 0.42 + Vec3::Y * 0.47) * reach;
            let tip = at + (dir * 0.86 + Vec3::Y * (0.24 + 0.7 * self.random(56 + i + n))) * reach;
            let tint = LEAF.lerp(Vec3::new(0.56, 0.665, 0.27), self.random(i + 64 + n) * 0.73);
            m.tri(at, fold - axis, tip, tint * 0.78);
            m.tri(at, tip, fold + axis, tint);
            if let Some(bloom) = petal
                && i < 4
            {
                let top = at + (dir * 0.62 + Vec3::Y * 1.11) * reach;
                m.tri(at, at + axis * 0.17, top, LEAF);
                let bud = top + Vec3::Y * size * 0.16;
                let x = self.right * size * 0.28;
                let z = self.out * size * 0.29;
                m.tri(top + x, bud, top + z, bloom);
                m.tri(top + z, bud, top - x, bloom * 0.93);
                m.tri(top - x, bud, top - z, bloom * 0.81);
                m.tri(top - z, bud, top + x, bloom * 0.91);
            }
        }
    }

    fn urns(&self, m: &mut MeshBuilder) {
        for (i, x, r) in [(0, -0.218, 0.124), (1, 0.031, 0.096), (2, 0.23, 0.075)] {
            let p = self.point(x, 0., 0.041 * (i as f32 - 1.));
            self.pot(m, p, r, CLAY * (1. - 0.1 * i as f32));
            let colour = if self.random(i + 55) < 0.5 {
                Vec3::new(0.91, 0.25, 0.19)
            } else {
                CHALK
            };
            self.rosette(m, p + Vec3::Y * r * self.scale, 1.48 * r, i, Some(colour));
        }
    }

    fn kitchen(&self, m: &mut MeshBuilder) {
        for z in [-0.23, 0.23] {
            for y in [0.006, 0.084] {
                self.bar(
                    m,
                    self.point(-0.68, y, z),
                    self.point(0.68, y, z),
                    0.037,
                    OAK * 1.2,
                );
            }
        }
        for x in [-0.65, 0., 0.65] {
            self.bar(
                m,
                self.point(x, 0.046, -0.23),
                self.point(x, 0.046, 0.23),
                0.051,
                OAK,
            );
        }
        m.quad(
            self.point(-0.64, 0.076, -0.2),
            self.point(-0.64, 0.076, 0.2),
            self.point(0.64, 0.076, 0.2),
            self.point(0.64, 0.076, -0.2),
            OAK * 0.52,
        );
        for j in 0..2 {
            for i in 0..6 {
                let colour = (i < 2).then_some(if j == 0 {
                    CHALK
                } else {
                    Vec3::new(0.92, 0.41, 0.13)
                });
                self.rosette(
                    m,
                    self.point(-0.52 + 0.21 * i as f32, 0.073, -0.098 + 0.19 * j as f32),
                    0.14 + self.random(9 + i) * 0.049,
                    i + j * 6,
                    colour,
                );
            }
        }
        for i in 0..3 {
            let x = 0.075 + i as f32 * 0.227;
            self.bar(
                m,
                self.point(x, 0., -0.19),
                self.point(x + 0.04, 0.53, -0.14),
                0.015,
                WILLOW,
            );
            self.rosette(
                m,
                self.point(x, 0.22, -0.12),
                0.114,
                i,
                Some(Vec3::new(0.78, 0.16, 0.07)),
            );
        }
    }
    fn rail(&self, m: &mut MeshBuilder) {
        for i in 0..2 {
            let x = -0.281 + i as f32 * 0.562;
            self.bar(
                m,
                self.point(x, -0.062, 0.),
                self.point(x + 0.022, 0.32 + self.random(i) * 0.079, 0.),
                0.037,
                OAK * 1.17,
            );
            if i == 0 {
                for j in 0..2 {
                    let y = 0.109 + 0.137 * j as f32;
                    self.bar(
                        m,
                        self.point(x - 0.047, y, 0.023),
                        self.point(x + 0.61, y - 0.025, 0.023),
                        0.027,
                        WILLOW * 0.82,
                    );
                }
            }
            self.rosette(
                m,
                self.point(x, 0., 0.064),
                0.125,
                i,
                (i == 0).then_some(CHALK),
            );
        }
    }

    fn linen(&self, m: &mut MeshBuilder) {
        let line = |x: f32| self.point(x, 0.74 + 0.22 * x * x, -0.062);
        for x in [-0.69, 0.69] {
            self.bar(
                m,
                self.point(x, -0.068, -0.06),
                line(x) + Vec3::Y * 0.044,
                0.026,
                OAK,
            );
        }
        for i in 0..8 {
            let x = -0.69 + 1.38 * i as f32 / 8.;
            self.bar(m, line(x), line(x + 1.38 / 8.), 0.007, WILLOW);
        }
        for (i, (start, end, drop, c)) in [
            (-0.625, -0.26, 0.44, CHALK),
            (-0.21, 0.09, 0.32, INDIGO),
            (0.13, 0.59, 0.51, CHALK * 0.91),
        ]
        .into_iter()
        .enumerate()
        {
            let pt = |u: f32, v: f32| {
                let x = start + (end - start) * u;
                let curl = (u * 12. + i as f32).sin();
                line(x)
                    + self.scale
                        * (self.out * (0.024 * curl + v * v * 0.12) + self.right * 0.047 * v
                            - Vec3::Y * v * (drop + 0.013 * curl))
            };
            for j in 0..9 {
                let u = j as f32 / 9.;
                let v = (j + 1) as f32 / 9.;
                for (a, b, k) in [(0., 0.82, 1.), (0.82, 0.91, 0.62), (0.91, 1., 1.)] {
                    m.quad(pt(u, a), pt(u, b), pt(v, b), pt(v, a), c * k);
                }
            }
        }
        self.pot(m, self.point(-0.52, 0., 0.092), 0.139, WILLOW);
    }

    fn counter(&self, m: &mut MeshBuilder) {
        for x in [-0.69, 0.69] {
            for z in [-0.31, 0.31] {
                let y = if z < 0. { 1.13 } else { 0.97 };
                self.bar(
                    m,
                    self.point(x, -0.05, z),
                    self.point(x, y + 0.045, z),
                    0.028,
                    OAK,
                );
            }
        }
        for (z, y) in [(-0.31, 1.13), (0.31, 0.97)] {
            self.bar(
                m,
                self.point(-0.77, y, z),
                self.point(0.77, y, z),
                0.025,
                WILLOW,
            );
        }
        let dye = if self.random(41) < 0.5 {
            Vec3::new(0.72, 0.23, 0.10)
        } else {
            INDIGO
        };
        let roof = |u: f32, v: f32| {
            let sag = 0.044 * (v * std::f32::consts::PI).sin();
            self.point(
                (u - 0.5) * 1.61,
                1.19 - 0.19 * v - sag - 0.038 * (1. - (u * 2. - 1.).powi(2)),
                v * 0.76 - 0.38,
            )
        };
        for i in 0..9 {
            let a = i as f32 / 9.;
            let b = (i + 1) as f32 / 9.;
            let c = if i % 2 == 0 { dye } else { CHALK };
            for j in 0..5 {
                let u = j as f32 / 5.;
                let v = (j + 1) as f32 / 5.;
                m.quad(roof(a, u), roof(a, v), roof(b, v), roof(b, u), c);
            }
            let p = roof(a, 1.);
            let q = roof(b, 1.);
            let tail = Vec3::Y * 0.084 * self.scale;
            m.quad(p, p - tail, q - tail, q, c * 0.95);
            m.tri(p - tail, p.lerp(q, 0.5) - tail * 1.54, q - tail, c * 0.91);
        }
        for i in 0..6 {
            let h = i as f32 * 0.069;
            self.bar(
                m,
                self.point(-0.65, h, 0.23),
                self.point(0.65, h, 0.23),
                0.033,
                OAK * (1. + 0.11 * (i % 3) as f32),
            );
        }
        for i in 0..3 {
            let x = -0.44 + i as f32 * 0.44;
            self.bar(
                m,
                self.point(x - 0.204, 0.368, 0.11),
                self.point(x + 0.204, 0.368, 0.11),
                0.155,
                WILLOW * 0.86,
            );
            self.bar(
                m,
                self.point(x - 0.208, 0.525, 0.258),
                self.point(x + 0.208, 0.525, 0.258),
                0.022,
                OAK,
            );
            let c = [
                Vec3::new(0.91, 0.18, 0.055),
                Vec3::new(0.96, 0.67, 0.12),
                Vec3::new(0.51, 0.72, 0.15),
            ][i];
            for j in 0..8 {
                let p = self.point(
                    x - 0.14 + (j % 4) as f32 * 0.093,
                    0.523,
                    0.058 + 0.113 * (j / 4) as f32,
                );
                let top = p + Vec3::Y * 0.083 * self.scale;
                let rim = [self.right, self.out, -self.right, -self.out]
                    .map(|v| p + v * 0.059 * self.scale);
                for k in 0..4 {
                    m.tri(rim[k], top, rim[(k + 1) % 4], c)
                }
            }
        }
    }
    pub(super) fn build(&self, mesh: &mut MeshBuilder) {
        match self.kind {
            Use::Pitch(_) => {} // The live crew and its furnishings share a separate lifetime.
            Use::Kitchen => self.kitchen(mesh),
            Use::Linen => self.linen(mesh),
            Use::Rail => self.rail(mesh),
            Use::Pots => self.urns(mesh),
            Use::Produce => self.counter(mesh),
            Use::Paling => self.paling(mesh),
            Use::Dray => self.dray(mesh),
            Use::Bales => self.bales(mesh),
            Use::Armoury => self.armoury(mesh),
        }
    }
}
