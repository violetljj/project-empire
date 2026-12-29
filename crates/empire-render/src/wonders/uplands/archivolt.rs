//! The surviving arch has three bonded rings: intrados, deep voussoirs
//! and a narrow outer drip. The break steps back through the rings and
//! exposes the depth of the core. No keystone or span above the road.
use super::{BED, Kit, STONE, creepers, mortar, quad};
use bevy::prelude::*;

#[derive(Clone, Copy)]
struct Block {
    dir: f32,
    start: f32,
    end: f32,
    inner: f32,
    outer: f32,
    face: f32,
    wear: f32,
}

impl Block {
    // Within a block u runs to the outside of the arch and t uphill.
    fn at(self, u: f32, t: f32, z: f32) -> Vec3 {
        let radius = self.inner + (self.outer - self.inner) * u;
        let (sn, cs) = (self.start + (self.end - self.start) * t).sin_cos();
        Vec3::new(self.dir * (2.71 - radius * cs), 2.676 + radius * sn, z)
    }

    // Trim all four corners in the plane of the bed. The shear on the
    // exposed end changes with depth, leaving an oblique face in the sun.
    fn outline(self, z: f32, lift: f32, broken: bool) -> [Vec3; 8] {
        let e = self.wear;
        let fracture = if broken { 1. } else { 0. };
        let shear = fracture * (0.27 + z * 0.37 + e * 0.099);
        let shoulder = fracture * (0.113 - z * 0.138);
        let u = lift / (self.outer - self.inner);
        let t = lift / (self.inner * (self.end - self.start));
        // Some joints have lost a flake halfway through the block.
        // Vary the chamfer through depth, not just on the front plane.
        let flake = (0.071 - z.abs() * 0.167).max(0.);
        let a = 0.104 + 0.048 * e + flake * (1. + e);
        let b = 0.098 - 0.052 * e + flake * (1. - e);
        let mut ring = [
            (u + a, t),
            (1. - u - b, t),
            (1. - u, t + b),
            (1. - u, 1. - t - shear - b),
            (1. - u - a - 0.087 * fracture, 1. - t - shear),
            (u + b + 0.105 * fracture, 1. - t + shoulder),
            (u, 1. - t + shoulder - a - 0.14 * fracture),
            (u, t + a),
        ]
        .map(|(x, y)| self.at(x, y, z));
        // mortar() winds from the back ring along the depth of the block.
        if self.dir < 0. {
            ring.reverse();
        }
        ring
    }

    fn lay(self, k: &mut Kit, pigment: Vec3, broken: bool) {
        let bevel = (self.outer - self.inner).min(self.inner * (self.end - self.start)) * 0.11;
        let back = self.outline(-0.439, bevel * 0.53, broken);
        let waist = self.outline(0.052 + 0.173 * self.wear, 0., broken);
        let edge = self.outline(self.face - bevel, 0., broken);
        let mut front = self.outline(self.face, bevel, broken);
        k.hewn(&back.map(|p| p.to_array()), (pigment * 0.66).to_array());
        mortar(k, back, waist, pigment * 0.813);
        mortar(k, waist, edge, pigment * if broken { 1.16 } else { 0.89 });
        mortar(k, edge, front, pigment * 1.19);
        front.reverse();
        k.hewn(&front.map(|p| p.to_array()), pigment.to_array());
    }

    // An exposed joint isn't a guillotine cut. The last voussoir has a
    // torn crown: a sliver remains on one cheek and there is a deep bite
    // through the other. The underside is still seated on the previous bed.
    fn torn(self, k: &mut Kit, c: Vec3, tall: bool) {
        let crown = if tall {
            [
                [0.78, 1.13, 0.97, 0.64, 0.43],
                [0.91, 1.36, 1.12, 0.51, 0.57],
                [0.67, 0.89, 0.48, 0.28, 0.31],
                [1.18, 1.41, 0.84, 0.55, 0.18],
                [0.71, 0.76, 0.62, 0.40, 0.12],
            ]
        } else {
            [
                [0.23, 0.59, 0.61, 1.04, 0.82],
                [0.31, 0.78, 0.64, 1.28, 1.11],
                [0.14, 0.46, 0.36, 0.79, 0.68],
                [0.58, 0.81, 0.53, 0.49, 0.35],
                [0.36, 0.74, 0.43, 0.27, 0.28],
            ]
        };
        let sample = |i: usize, j: usize, top: bool| {
            let u = [0.015, 0.277, 0.413, 0.744, 0.989][i];
            let z = [-0.43, -0.19, 0.079, self.face - 0.073, self.face][j];
            let h = crown[j][i];
            if top {
                let chip = (i as f32 * 4.74 + j as f32 * 2.01).sin();
                self.at(0.026 + u * 0.915 + 0.043 * chip, h, z - 0.026 * chip)
            } else {
                self.at(u, 0.013, z)
            }
        };
        let slab = |k: &mut Kit, mut corners: [Vec3; 4], light: f32| {
            if self.dir < 0. {
                corners.reverse();
            }
            k.hewn(&corners.map(|p| p.to_array()), (c * light).to_array());
        };
        for (j, row) in crown[..4].iter().enumerate() {
            for (i, &height) in row[..4].iter().enumerate() {
                let piece = |a, b| sample(i + a, j + b, true);
                let frost = 0.84 + 0.27 * height + 0.14 * (i as f32 * 11.13 - j as f32 * 8.25).cos();
                slab(
                    k,
                    [piece(0, 0), piece(1, 0), piece(1, 1), piece(0, 1)],
                    frost,
                );
            }
        }
        // Perimeter returns share every position of the cut surface.
        for n in 0..4 {
            for (a, b, light) in [
                ((n, 4), (n + 1, 4), 1.06),
                ((n + 1, 0), (n, 0), 0.73),
                ((4, n + 1), (4, n), 0.88),
                ((0, n), (0, n + 1), 0.81),
            ] {
                let p = |(i, j), up| sample(i, j, up);
                slab(k, [p(a, false), p(a, true), p(b, true), p(b, false)], light);
            }
        }
        slab(
            k,
            [
                sample(0, 0, false),
                sample(0, 4, false),
                sample(4, 4, false),
                sample(4, 0, false),
            ],
            0.59,
        );
    }

    // A recessed course of green stone with a worn fillet on one side.
    // Do not continue a clean decorative stripe over the broken end.
    fn ribbon(self, k: &mut Kit, seed: f32) {
        let z = self.face + 0.006;
        let start = 0.108 + 0.039 * seed;
        let end = 0.919 - 0.061 * seed;
        let mut line = |a: f32, b: f32, lo, hi, dye: Vec3| {
            let mut p = [
                self.at(a, lo, z),
                self.at(a, hi, z),
                self.at(b, hi, z),
                self.at(b, lo, z),
            ];
            if self.dir < 0. {
                p.reverse();
            }
            k.hewn(&p.map(|v| v.to_array()), dye.to_array());
        };
        line(
            0.601,
            0.808,
            start,
            end,
            Vec3::new(0.045, 0.101, 0.087) * (1. + 0.31 * seed),
        );
        line(
            0.545,
            0.598,
            start,
            end - 0.19 * seed.abs(),
            Vec3::new(0.298, 0.226, 0.113),
        );
    }

    // Set a bed of mortar back inside the joint. A fracture at the
    // summit should show the stone behind, not a line of bright sky.
    fn bed(self, k: &mut Kit, run: f32) {
        let face = |t| {
            [
                (-0.064, -0.317),
                (0.117, -0.317),
                (0.117, 0.314),
                (-0.064, 0.314),
            ]
            .map(|(u, z)| self.at(u, t, z))
        };
        mortar(k, face(0.078), face(run), BED * 0.69);
    }

    // Only two loaded stones have open cracks. Taper the dark part to a
    // hairline; the chalk lip lies on one bank, not around the whole cut.
    fn split(self, k: &mut Kit) {
        let points = [
            (0.89, 0.34),
            (0.71, 0.51),
            (0.58, 0.47),
            (0.47, 0.64),
            (0.23, 0.71),
        ];
        let ridge = |i: usize| {
            let (u, t) = points[i];
            let p = self.at(u, t, self.face + 0.004);
            let dy = Vec3::Y * (0.016 - 0.0035 * i as f32);
            [p - dy, p, p + dy * 0.63 + Vec3::Z * 0.005]
        };
        for i in 1..points.len() {
            let [a, b, c] = ridge(i - 1);
            let [d, e, f] = ridge(i);
            quad(k, [a, d, e, b], BED * 0.43);
            quad(k, [b, e, f, c], STONE * 1.39);
        }
    }
}

pub(super) fn build(k: &mut Kit, dir: f32, tall: bool) {
    let joints: &[f32] = if tall {
        &[0., 0.148, 0.269, 0.414, 0.551, 0.674, 0.804, 0.896]
    } else {
        &[0., 0.153, 0.278, 0.428]
    };
    for (i, bed) in joints.windows(2).enumerate() {
        let end = i + 2 == joints.len();
        let f = (4.51 * i as f32 + dir).sin();
        let core = Block {
            dir,
            start: bed[0] + 0.003,
            end: bed[1] - 0.003,
            inner: 2.426,
            outer: 2.948,
            face: 0.401 + 0.033 * f,
            wear: f,
        };
        let pale = STONE.lerp(Vec3::new(0.269, 0.234, 0.157), 0.24 + 0.18 * f);
        if end {
            core.torn(k, pale, tall);
            creepers::summit(
                k,
                core.at(0.35, if tall { 0.51 } else { 0.42 }, core.face - 0.03),
                dir,
                tall,
            );
        } else {
            core.lay(k, pale * (0.94 + 0.18 * f), false);
            if i + 3 < joints.len() {
                core.ribbon(k, f);
            }
        }
        if i == 1 || i == 5 {
            core.split(k);
        }
        // A lip chipped right back to its bed near the break. The
        // narrower ring on the inside always stops short of the road.
        let inner = Block {
            inner: 2.219 + 0.017 * f,
            outer: core.inner - 0.008,
            end: core.end - if i + 3 == joints.len() { 0.023 } else { 0. },
            face: 0.484 + 0.025 * f,
            wear: -f,
            ..core
        };
        if !end {
            inner.lay(k, STONE * (1.12 + 0.11 * f), i + 3 == joints.len());
            core.bed(k, 0.938);
        }
        // The weather side of the tall springer shed its moulding first.
        let lip = joints.len() - usize::from(tall);
        if i + 2 < lip {
            let drip = Block {
                inner: core.outer + 0.007,
                outer: 3.144 + 0.022 * f,
                face: 0.461 - 0.018 * f,
                wear: -f,
                ..core
            };
            drip.lay(k, pale * (0.92 - 0.135 * f), i + 3 == lip);
            drip.bed(k, if i + 3 == lip { 0.57 } else { 0.931 });
            if i == 1 || i == 4 {
                let root = drip.at(0.94, 0.77, drip.face - 0.029);
                creepers::frond(k, root, Vec3::new(-dir * 0.24, 0.25, 0.133), f);
            }
        }
        // The shadow in a joint comes from a recessed backing stone.
        // Keep this behind both mouldings, never cap the torn end.
        if i > 0 {
            let joint = |t| {
                [(0.07, -0.346), (0.93, -0.346), (0.93, 0.307), (0.07, 0.307)]
                    .map(|(u, z)| core.at(u, t, z))
            };
            mortar(k, joint(-0.103), joint(0.096), BED * 0.67);
        }
    }
}
