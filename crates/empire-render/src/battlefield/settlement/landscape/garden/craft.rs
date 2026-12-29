//! Small fittings built on the local two-axis frame of a surveyed yard.
use super::{MeshBuilder, Site, Use};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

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
        // Wheel-thrown clay: dark foot, swelling shoulder, a strip
        // of slip at the rolled lip and a shadow just inside the neck.
        let profile = [
            (-0.23, 0.61, 0.55),
            (0.15, 0.84, 0.79),
            (0.71, 1., 1.),
            (1.06, 0.84, 0.92),
            (1.19, 0.91, 1.12),
            (1.28, 0.90, 1.31),
            (1.25, 0.74, 0.74),
        ];
        let hollow = at + Vec3::Y * size;
        m.surface::<12>(profile.len(), true, Some((hollow, tint * 0.32)), |i, j| {
            let (s, c) = (TAU * i as f32 / 12.).sin_cos();
            let (h, r, gain) = profile[j];
            let p = at + ((self.right * c + self.out * s) * r + Vec3::Y * h) * size;
            (p, tint * gain)
        });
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
        let phase = self.random(30 + n) * 5.;
        for i in 0..8 {
            let (s, c) = (2.4 * i as f32 + phase).sin_cos();
            let dir = self.right * c + self.out * s;
            let axis = dir.cross(Vec3::Y) * size * 0.28;
            let reach = (0.76 + self.random(i + n * 13) * 0.49) * size;
            let fold = at + (dir * 0.42 + Vec3::Y * 0.47) * reach;
            let tip = at + (dir * 0.86 + Vec3::Y * (0.24 + 0.7 * self.random(56 + i + n))) * reach;
            let tint = LEAF.lerp(Vec3::new(0.56, 0.665, 0.27), self.random(i + 64 + n) * 0.73);
            // The concave crease faces the sky, not the inside of the pot.
            m.tri(at, tip, fold - axis, tint * 0.78);
            m.tri(at, fold + axis, tip, tint);
            if let Some(bloom) = petal
                && i < 3
            {
                let centre = at + (dir * 0.47 + Vec3::Y * 0.972) * reach;
                let across = axis * 0.063;
                m.quad(
                    at - across,
                    at + across,
                    centre + across,
                    centre - across,
                    LEAF,
                );
                // Cup five lobes round one pollen-coloured vertex. Use
                // the pot's indexed rings for continuous light; the former
                // four flat triangles made every flower a square pyramid.
                let r = size * (0.222 + 0.074 * self.random(i + n * 7 + 83));
                let pollen = Vec3::new(0.98, 0.658, 0.195);
                m.surface::<10>(1, true, Some((centre, pollen)), |j, _| {
                    let angle = TAU * j as f32 / 10. + phase;
                    let (a, b) = angle.sin_cos();
                    let (width, curl, value) = if j % 2 == 0 {
                        (1., 0.37, 1.14)
                    } else {
                        (0.54, 0.048, 0.84)
                    };
                    let petal = (dir * b + dir.cross(Vec3::Y) * a) * width;
                    (
                        centre + (petal + Vec3::Y * (curl - 0.325 * b)) * r,
                        bloom * value,
                    )
                });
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
            // The top fold follows the line: wind only lifts the free edge.
            m.surface::<11>(7, false, None, |k, j| {
                let u = k as f32 / 10.;
                let v = [0., 0.071, 0.42, 0.79, 0.86, 0.92, 1.][j];
                let x = start + (end - start) * u;
                let curl = (u * 12. + i as f32 - v * 1.23).sin();
                let wind = 0.006 + v * (0.031 * curl + v * 0.105);
                let p = line(x)
                    + self.scale
                        * (self.out * wind + self.right * 0.047 * v
                            - Vec3::Y * v * (drop + 0.012 * curl));
                let band = [0.69, 1.02, 0.97, 1., 0.57, 1., 0.88][j];
                (p, c * (band + 0.048 * v * curl))
            });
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
                    self.point(x, y + 0.019, z),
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
        // A taut edge over each rail, a slack centre and a scalloped
        // double hem. Fold lighting now crosses the former panel seams.
        m.surface::<37>(9, false, None, |i, j| {
            let u = i as f32 / 36.;
            let v = [0., 0.029, 0.298, 0.587, 0.83, 0.954, 1., 1., 1.][j];
            let hang = [0., 0.72, 1.][j.saturating_sub(6)];
            let bow = (PI * (i % 4) as f32 * 0.25).sin();
            let fold = (TAU * u * 9.).sin();
            let sag = (0.038 + 0.009 * bow) * (v * PI).sin();
            let y = 1.175 - 0.17 * v - sag - 0.007 * (u * PI).sin();
            let p = self.point(
                (u - 0.5) * 1.61,
                y - hang * (0.062 + 0.041 * bow),
                v * 0.66 - 0.32 + hang * (0.012 + 0.009 * fold),
            );
            let fill = if i.is_multiple_of(4) {
                (dye + CHALK) * 0.397
            } else if (i / 4).is_multiple_of(2) {
                dye
            } else {
                CHALK
            };
            let gain = 1. - sag * 1.33 + 0.039 * fold - 0.12 * hang;
            (p, if j == 8 { WILLOW } else { fill * gain })
        });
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
            for j in 0..7 {
                let phase = (i * 7 + j) as f32 * 2.39;
                let (u, h, z) = if j < 6 {
                    (
                        (j % 3) as f32 * 0.117 - 0.117,
                        0.522,
                        0.049 + 0.115 * (j / 3) as f32,
                    )
                } else {
                    (0.056 * phase.cos().signum(), 0.598, 0.104)
                };
                let r = (0.058 + 0.003 * phase.cos()) * self.scale;
                let foot = self.point(x + u, h, z + 0.005 * phase.sin());
                m.produce(
                    foot,
                    r,
                    r * [1.88, 1.74, 2.02][i],
                    phase,
                    c * (0.92 + 0.093 * phase.sin()),
                );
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
