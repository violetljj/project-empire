//! Small, hand-joined props. Everything uses the existing opaque courtyard
//! batch, including cut ends of boards and open spokes on the cart.
use super::{MeshBuilder, Site};
use bevy::prelude::*;

const OAK: Vec3 = Vec3::new(0.39, 0.247, 0.14);
const ASH: Vec3 = Vec3::new(0.67, 0.48, 0.305);
const IRON: Vec3 = Vec3::new(0.24, 0.225, 0.206);
const LINEN: Vec3 = Vec3::new(0.84, 0.73, 0.50);
const MADDER: Vec3 = Vec3::new(0.64, 0.194, 0.093);

impl Site {
    fn beam(&self, m: &mut MeshBuilder, a: [f32; 3], b: [f32; 3], r: f32, c: Vec3) {
        self.bar(
            m,
            self.point(a[0], a[1], a[2]),
            self.point(b[0], b[1], b[2]),
            r,
            c,
        );
    }
    pub(in super::super) fn paling(&self, m: &mut MeshBuilder) {
        let slatted = self.random(4) < 0.62;
        let wood = ASH.lerp(OAK, self.random(11) * 0.5);
        for i in 0..3 {
            let x = i as f32 * 0.70 - 0.70;
            let h = 0.40 + 0.066 * self.random(16 + i);
            self.beam(m, [x, -0.055, 0.], [x + 0.012, h, 0.], 0.046, OAK * 1.28);
            self.beam(
                m,
                [x + 0.012, h - 0.018, 0.],
                [x + 0.012, h + 0.015, 0.],
                0.052,
                wood * 1.10,
            );
            if i < 2 {
                let low = x - 0.039;
                let high = x + 0.746;
                for h in [0.12, 0.297] {
                    self.beam(
                        m,
                        [low, h, -0.038],
                        [high, h - 0.011, -0.038],
                        0.027,
                        wood * 0.95,
                    );
                }
                if slatted {
                    for j in 0..4 {
                        let mid = x + 0.134 + j as f32 * 0.144;
                        let h = 0.31 + 0.052 * self.random(i * 4 + j + 29);
                        let z = 0.001;
                        let a = self.point(mid - 0.049, h, z);
                        let b = self.point(mid + 0.049, h, z);
                        let c = self.point(mid + 0.056, 0.052, z);
                        let d = self.point(mid - 0.043, 0.052, z);
                        let tint = wood * (0.88 + 0.23 * self.random(62 + i * 4 + j));
                        m.quad(a, d, c, b, tint);
                        m.tri(a, b, self.point(mid, h + 0.048, z), tint * 1.08);
                    }
                } else {
                    self.beam(
                        m,
                        [x + 0.025, 0.114, 0.008],
                        [x + 0.69, 0.299, 0.008],
                        0.019,
                        wood * 1.10,
                    );
                }
            }
        }
        for i in 0..5 {
            let x = i as f32 * 0.168 - 0.68;
            let r = 0.086 + 0.053 * self.random(42 + i);
            let bloom = if i == 1 || i == 3 {
                Some(if self.random(20) > 0.6 {
                    MADDER
                } else {
                    LINEN * 1.12
                })
            } else {
                None
            };
            self.rosette(m, self.point(x, 0., 0.043), r, 89 + i, bloom);
        }
    }

    fn wheel(&self, m: &mut MeshBuilder, z: f32) {
        let hub = Vec3::new(-0.17, 0.219, z);
        let point = |i: usize, r: f32| {
            let (s, c) = (i as f32 * std::f32::consts::TAU / 12.).sin_cos();
            (hub + Vec3::new(c, s, 0.) * r).to_array()
        };
        for i in 0..12 {
            self.beam(m, point(i, 0.206), point(i + 1, 0.206), 0.022, ASH * 0.92);
            self.beam(m, point(i, 0.229), point(i + 1, 0.229), 0.009, IRON);
            if i % 2 == 0 {
                self.beam(m, hub.to_array(), point(i, 0.194), 0.012, ASH);
            }
        }
        self.beam(
            m,
            [-0.17, 0.219, z],
            [-0.17, 0.219, z + 0.043 * z.signum()],
            0.047,
            OAK,
        );
    }

    pub(in super::super) fn dray(&self, m: &mut MeshBuilder) {
        self.beam(m, [-0.17, 0.219, -0.293], [-0.17, 0.219, 0.293], 0.03, IRON);
        for sign in [-1., 1.] {
            self.wheel(m, 0.288 * sign);
            let z = 0.22 * sign;
            for j in 0..3 {
                let y = 0.316 + 0.079 * j as f32;
                self.beam(
                    m,
                    [-0.61, y, z],
                    [0.197, y, z],
                    0.038,
                    ASH * (0.85 + 0.09 * j as f32),
                );
            }
            for x in [-0.557, 0.129] {
                self.beam(m, [x, 0.24, z * 0.84], [x, 0.542, z * 0.84], 0.022, OAK);
            }
            self.beam(
                m,
                [-0.588, 0.253, z * 0.68],
                [0.206, 0.253, z * 0.68],
                0.024,
                OAK,
            );
            self.beam(
                m,
                [0.17, 0.253, z * 0.68],
                [0.67, 0.124, z * 0.66],
                0.023,
                ASH,
            );
            self.beam(
                m,
                [0.36, 0.19, z * 0.68],
                [0.40, -0.05, z * 0.68],
                0.023,
                OAK,
            );
        }
        for j in 0..3 {
            let y = 0.323 + 0.077 * j as f32;
            self.beam(m, [-0.567, y, -0.21], [-0.567, y, 0.21], 0.036, OAK * 1.18);
        }
        self.beam(m, [0.168, 0.297, -0.21], [0.168, 0.297, 0.21], 0.036, OAK);
        for i in 0..5 {
            let z = (i as f32 - 2.) * 0.079;
            self.beam(m, [-0.573, 0.288, z], [0.158, 0.288, z], 0.039, ASH * 0.92);
        }
        let c = if self.random(5) > 0.5 {
            MADDER
        } else {
            Vec3::new(0.235, 0.37, 0.54)
        };
        let fold = |u: f32, v: f32| {
            self.point(
                -0.43 + 0.422 * u,
                0.566 - 0.215 * v + 0.019 * (u * 12.).cos(),
                0.246 + v * 0.037,
            )
        };
        for j in 0..6 {
            let a = j as f32 / 6.;
            let b = (j + 1) as f32 / 6.;
            let p = fold(a, 0.);
            let q = fold(b, 0.);
            m.quad(
                p,
                p - self.out * 0.397 * self.scale,
                q - self.out * 0.397 * self.scale,
                q,
                c * 1.07,
            );
            for (u, v, tint) in [(0., 0.72, c), (0.72, 0.81, LINEN), (0.81, 1., c)] {
                m.quad(fold(a, u), fold(a, v), fold(b, v), fold(b, u), tint);
            }
        }
    }

    // A sealed tun and an open grain measure rather than two copies of
    // the same drum. The hoop shoulders are rows of the wall itself: the
    // bands cannot sink through a bulging stave, even on a small pitch.
    pub(in super::super) fn bales(&self, m: &mut MeshBuilder) {
        let steel = Vec3::new(0.22, 0.231, 0.237);
        let oak = Vec3::new(0.547, 0.347, 0.212);
        let rim = Vec3::new(0.725, 0.519, 0.309);
        self.staves::<18>(
            m,
            -0.247,
            &[
                (-0.037, 0.146, oak * 0.41),
                (0.041, 0.169, oak * 0.73),
                (0.043, 0.175, steel * 0.54),
                (0.063, 0.178, steel),
                (0.067, 0.173, oak * 0.85),
                (0.186, 0.191, oak * 1.11),
                (0.306, 0.176, oak * 0.91),
                (0.308, 0.182, steel * 0.53),
                (0.326, 0.181, steel * 1.24),
                (0.330, 0.174, rim * 0.79),
                (0.381, 0.167, oak * 0.88),
                (0.391, 0.164, rim),
                (0.391, 0.148, rim * 1.12),
                (0.364, 0.146, oak * 0.42),
            ],
        );
        self.head_boards(m);
        self.staves::<14>(
            m,
            0.098,
            &[
                (-0.031, 0.106, OAK * 0.74),
                (0.039, 0.116, ASH * 0.77),
                (0.041, 0.119, OAK * 0.61),
                (0.057, 0.120, OAK * 0.79),
                (0.060, 0.117, ASH),
                (0.207, 0.136, rim),
                (0.210, 0.140, steel * 0.73),
                (0.224, 0.141, steel * 1.22),
                (0.231, 0.138, ASH * 0.76),
                (0.259, 0.141, rim * 1.18),
                (0.262, 0.124, rim),
                (0.233, 0.121, OAK * 0.84),
            ],
        );
        // A heap with an off-centre crown, shadow from the rim and a
        // wooden scoop. Keep its handle within the surveyed 0.49 x 0.23.
        let corn = Vec3::new(0.865, 0.622, 0.249);
        let top = self.point(0.121, 0.294, -0.018);
        m.surface::<14>(3, true, Some((top, corn * 1.14)), |i, j| {
            let a = i as f32 * std::f32::consts::TAU / 14.;
            let (s, c) = a.sin_cos();
            let q = self.random(i as u32 + j as u32 * 17);
            let (r, y, g) = [
                (0.123, 0.237, 0.74),
                (0.107, 0.25, 1.),
                (0.063, 0.276, 1.09),
            ][j];
            (
                self.point(0.098 + r * c, y + q * 0.009, r * s),
                corn * (g - 0.12 + 0.22 * q),
            )
        });
        self.beam(
            m,
            [0.059, 0.249, -0.039],
            [0.047, 0.306, -0.055],
            0.028,
            ASH * 1.09,
        );
        self.beam(
            m,
            [0.047, 0.297, -0.055],
            [0.024, 0.401, -0.11],
            0.012,
            OAK * 1.19,
        );
        let at = self.point(0.348, 0., 0.052);
        self.pot(m, at, 0.100, Vec3::new(0.679, 0.375, 0.244));
        self.rosette(
            m,
            at + Vec3::Y * self.scale * 0.105,
            0.122,
            29,
            Some(LINEN * 1.15),
        );
    }

    fn staves<const N: usize>(&self, m: &mut MeshBuilder, x: f32, profile: &[(f32, f32, Vec3)]) {
        let grain: [f32; N] = std::array::from_fn(|i| self.random(i as u32 + 87));
        let Some(&(y, _, _)) = profile.last() else {
            return;
        };
        let mouth = self.point(x, y, 0.);
        m.surface::<N>(profile.len(), true, Some((mouth, OAK * 0.39)), |i, j| {
            let (y, r, dye) = profile[j];
            let (s, c) = (std::f32::consts::TAU * i as f32 / N as f32).sin_cos();
            let gain = if i % 2 == 0 {
                1. + 0.147 * grain[i]
            } else {
                0.68 + 0.22 * grain[i]
            };
            (self.point(x + c * r, y, s * r), dye * gain)
        });
    }

    fn head_boards(&self, m: &mut MeshBuilder) {
        // Cut the chords of the lid, leaving the dark backing visible only
        // through the rebates. No radial wedge seams on end grain.
        let (s, c) = (0.44 + 1.43 * self.random(39)).sin_cos();
        let at = |u: f32, y: f32, v: f32| self.point(-0.247 + c * u - s * v, y, s * u + c * v);
        let chord = |u: f32, d: f32| at(u, 0.369, d * (0.145 * 0.145 - u * u).max(0.).sqrt());
        let cuts = [-0.143, -0.118, -0.079, -0.024, 0.032, 0.084, 0.117, 0.143];
        for (i, pair) in cuts.windows(2).enumerate() {
            let a = pair[0] + 0.002;
            let b = pair[1] - 0.002;
            m.quad(
                chord(a, -1.),
                chord(a, 1.),
                chord(b, 1.),
                chord(b, -1.),
                ASH * (0.78 + 0.29 * self.random(i as u32 + 40)),
            );
        }
        self.bar(
            m,
            at(-0.115, 0.378, -0.062),
            at(0.115, 0.378, -0.062),
            0.012,
            OAK * 1.28,
        );
        m.surface::<8>(2, true, Some((at(-0.041, 0.387, 0.067), ASH)), |i, j| {
            let (a, b) = (std::f32::consts::TAU * i as f32 / 8.).sin_cos();
            let (y, r, dye) = [(0.368, 0.024, OAK * 0.5), (0.386, 0.019, ASH * 1.17)][j];
            (at(-0.041 + b * r, y, 0.067 + a * r), dye)
        });
    }

    pub(in super::super) fn armoury(&self, m: &mut MeshBuilder) {
        for x in [-0.49, 0.49] {
            self.beam(m, [x, -0.05, -0.15], [x, 0.631, 0.], 0.034, OAK);
            self.beam(m, [x, -0.05, 0.164], [x, 0.55, 0.], 0.027, ASH);
        }
        for h in [0.1, 0.534] {
            self.beam(m, [-0.576, h, -0.026], [0.576, h, -0.026], 0.034, ASH * 0.9);
        }
        for i in 0..6 {
            let x = i as f32 * 0.132 - 0.39;
            let h = 0.865 + self.random(i + 53) * 0.20;
            self.beam(m, [x, 0., 0.144], [x + 0.066, h, -0.047], 0.014, ASH);
            let tip = self.point(x + 0.071, h + 0.118, -0.072);
            let a = self.point(x + 0.035, h + 0.013, -0.048);
            let b = self.point(x + 0.097, h + 0.013, -0.048);
            let mid = self.point(x + 0.066, h - 0.03, -0.023);
            m.tri(a, mid, tip, IRON * 1.9);
            m.tri(mid, b, tip, LINEN * 0.90);
        }
        let p = |x: f32, y: f32| self.point(x, y, 0.182 - 0.15 * y);
        let face = Vec3::new(0.235, 0.32, 0.441);
        m.quad(
            p(0.11, 0.51),
            p(0.11, 0.19),
            p(0.47, 0.19),
            p(0.47, 0.51),
            face,
        );
        m.tri(p(0.11, 0.19), p(0.29, 0.054), p(0.47, 0.19), face * 0.91);
        self.beam(m, [0.29, 0.074, 0.181], [0.29, 0.51, 0.112], 0.018, LINEN);
    }
}
