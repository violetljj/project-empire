//! Poultry at millimetre scale. A continuous loft follows the bend of each
//! rachis. Rings share exact positions for the final soft-normal pass.
use crate::architecture::Kit;
use bevy::prelude::*;
use std::f32::consts::TAU;

type Dye = [f32; 3];
const SPUR: Dye = [0.93, 0.38, 0.045];
const SEAL: Dye = [0.84, 0.021, 0.009];
const IRIS: Dye = [0.006, 0.003, 0.002];
const DOWN: Dye = [1., 0.86, 0.61];

struct Rig<'a> {
    kit: &'a mut Kit,
    scale: f32,
}

impl Rig<'_> {
    // Width and depth follow a local anatomical frame, not fixed world axes.
    fn curve<const N: usize>(&mut self, path: [Vec3; 3], radii: Vec2, profile: &[(f32, f32)], dye: Dye) {
        let [a, m, b] = path;
        let ref_axis = if (b - a).normalize_or_zero().x.abs() > 0.78 {
            Vec3::Y
        } else {
            Vec3::X
        };
        let mut last = [(a * self.scale).to_array(); N];
        let mut old = 0.;
        for &(t, r) in profile {
            let left = a.lerp(m, t);
            let right = m.lerp(b, t);
            let centre = left.lerp(right, t);
            let axis = (right - left).normalize_or_zero();
            let v = axis.cross(ref_axis).normalize_or_zero();
            let u = v.cross(axis);
            let ring: [[f32; 3]; N] = std::array::from_fn(|i| {
                let (s, c) = (TAU * i as f32 / N as f32).sin_cos();
                ((centre + (u * (radii.x * c) + v * (radii.y * s)) * r) * self.scale).to_array()
            });
            let shade = dye.map(|v| v * (0.76 + 0.26 * (t + old) * 0.5));
            for i in 0..N {
                let j = (i + 1) % N;
                self.kit.face(&[last[i], last[j], ring[j], ring[i]], shade);
            }
            last = ring;
            old = t;
        }
    }
    fn round(&mut self, a: Vec3, b: Vec3, w: f32, d: f32, dye: Dye) {
        self.curve::<12>(
            [a, (a + b) * 0.5, b],
            Vec2::new(w, d),
            &[
                (0.046, 0.42),
                (0.15, 0.73),
                (0.29, 0.92),
                (0.46, 1.),
                (0.63, 0.953),
                (0.79, 0.786),
                (0.905, 0.56),
                (0.977, 0.286),
                (1., 0.),
            ],
            dye,
        );
    }
    fn plume(&mut self, a: Vec3, b: Vec3, w: f32, d: f32, dye: Dye) {
        self.curve::<7>(
            [a, (a + b) * 0.5, b],
            Vec2::new(w, d),
            &[(0.15, 0.72), (0.38, 1.), (0.68, 0.87), (0.90, 0.54), (1., 0.)],
            dye,
        );
    }
    fn face(&mut self, head: Vec3, peck: f32, bird: u8, tint: Dye) {
        let forward = Vec3::new(0., -peck, 1. - peck * 0.71).normalize();
        let up = forward.cross(Vec3::X);
        let chick = bird == 2;
        let size = if chick { 1.51 } else { 1. };
        let p = |x: f32, y: f32, z: f32| head + (Vec3::X * x + up * y + forward * z) * size;
        self.round(p(0., 0., -44.), p(0., 1., 40.), 35. * size, 39. * size, tint);
        let point = if chick { 50. } else { 64. };
        self.curve::<9>(
            [p(0., -6., 23.), p(0., -4., point - 7.), p(0., -15., point)],
            Vec2::new(15., 10.) * size,
            &[(0.12, 1.), (0.43, 0.95), (0.76, 0.61), (1., 0.)],
            SPUR,
        );
        self.plume(
            p(0., -16., 21.),
            p(0., -16., point - 3.),
            13. * size,
            5. * size,
            [0.67, 0.217, 0.022],
        );
        for s in [-1., 1.] {
            let radius = if chick { 8.4 } else { 6.4 };
            let eye = p(s * 30.5, 5., 11.);
            if !chick {
                self.round(
                    p(s * 25., -6., -6.),
                    p(s * 26., -5., 26.),
                    9.,
                    20.,
                    [0.68, 0.056, 0.016],
                );
                self.round(
                    p(s * 10., -16., 19.),
                    p(s * 12., if bird == 0 { -63. } else { -47. }, 10.),
                    8.,
                    13.,
                    SEAL,
                );
            } else {
                self.plume(p(s * 27., -11., 0.), p(s * 23., -14., 22.), 9., 9., [1., 0.48, 0.16]);
            }
            let r = radius * size;
            self.round(eye - up * r, eye + up * r, 0.84 * r, r, IRIS);
            let light = eye + Vec3::X * (s * r * 0.61) + forward * r * 0.31 + up * r * 0.41;
            self.plume(
                light - up * 0.24 * r,
                light + up * 0.24 * r,
                0.23 * r,
                0.23 * r,
                [1.; 3],
            );
        }
        if chick {
            for side in [-1., 1.] {
                self.plume(p(4. * side, 28., -7.), p(7. * side, 42., -17.), 8., 9., DOWN);
            }
        } else {
            let m = if bird == 0 { 1. } else { 0.46 };
            self.round(p(0., 30., -37.), p(0., 31., 28.), 9., 17. * m, SEAL);
            for (z, h) in [(-24., 30.), (-11., 41.), (3., 38.), (16., 26.)] {
                self.plume(p(0., 29., z), p(0., 33. + m * h, z - 9. * m), 8., 10., SEAL);
            }
        }
    }
    fn tail(&mut self, base: Vec3, bird: u8) {
        if bird == 2 {
            return;
        }
        for j in -3..=3 {
            let s = j as f32 / 3.;
            let h = s.abs();
            let (m, tip, dye) = if bird == 0 {
                // Long sickle feathers arch above shorter bronze-green coverts.
                (
                    Vec3::new(s * 36., 210. - 111. * h, -70.),
                    Vec3::new(s * 48., 37. - 34. * h, -157. + 67. * h),
                    [0.013 + 0.01 * h, 0.165 - 0.103 * h, 0.118 - 0.015 * h],
                )
            } else {
                (
                    Vec3::new(s * 31., 39., -51.),
                    Vec3::new(s * 44., 92. - 47. * h, -80. + 30. * h),
                    [0.86 - 0.26 * h, 0.68 - 0.22 * h, 0.42 - 0.14 * h],
                )
            };
            self.curve::<8>(
                [base + Vec3::X * (16. * s), base + m, base + tip],
                Vec2::new(13., 12.),
                &[
                    (0.1, 0.7),
                    (0.21, 1.),
                    (0.36, 1.18),
                    (0.49, 1.12),
                    (0.62, 1.),
                    (0.73, 0.89),
                    (0.81, 0.75),
                    (0.91, 0.51),
                    (0.967, 0.28),
                    (1., 0.),
                ],
                dye,
            );
        }
    }
    fn wing(&mut self, body: Vec3, s: f32, flap: Option<f32>, bird: u8, dye: Dye) {
        let joint = body + Vec3::new(47. * s, 19., 45.);
        let (tip, fan) = match flap {
            Some(stroke) => (
                body + Vec3::new(172. * s, 93. * stroke, -24.),
                Vec3::new(-35. * s, -31., -89.),
            ),
            None => (body + Vec3::new(61. * s, 29., -114.), Vec3::new(-4. * s, -45., 23.)),
        };
        let flight = match bird {
            0 => [0.015, 0.097, 0.093],
            1 => [0.71, 0.515, 0.313],
            _ => [1., 0.689, 0.198],
        };
        for j in 0..6 {
            let t = j as f32 / 5.;
            self.plume(
                joint + Vec3::new(7. * s, -23. * t, -19.),
                tip + fan * t,
                11.,
                15.,
                flight.map(|v| v * (1.1 - 0.29 * t)),
            );
        }
        self.round(joint, tip.lerp(joint, 0.17) + fan * 0.6, 25., 37., dye);
        for j in 0..5 {
            let t = j as f32 / 4.;
            self.plume(
                joint + Vec3::new(16. * s, 6. - 29. * t, 0.),
                joint.lerp(tip, 0.71) + fan * t + Vec3::X * (15. * s),
                11.,
                15.,
                dye.map(|v| v * (1.15 - t * 0.34)),
            );
        }
    }
    fn foot(&mut self, heel: Vec3, hock: Vec3, hip: Vec3, dye: Dye) {
        self.round(hip, hock, 21., 23., dye);
        self.curve::<8>(
            [hock + Vec3::Y * 11., hock.lerp(heel, 0.6), heel - Vec3::Y * 4.],
            Vec2::splat(6.),
            &[(0.09, 1.), (0.4, 0.80), (0.82, 0.66), (0.94, 0.95), (1., 0.)],
            SPUR,
        );
        for toe in [-1.0_f32, 0., 1.] {
            let end = heel + Vec3::new(toe * 17., -2., 38. - toe.abs() * 13.);
            self.plume(heel - Vec3::Z * 3., end, 3.4, 3.5, SPUR);
        }
        self.plume(heel + Vec3::Z * 3., heel - Vec3::Z * 14., 3.5, 3., SPUR);
    }
}

pub(crate) fn draw(k: &mut Kit, bird: u8, frame: u8) {
    let (scale, breast, neck, wing) = match bird {
        0 => (1.14, [0.086, 0.026, 0.015], [0.96, 0.305, 0.023], [0.48, 0.082, 0.017]),
        1 => (0.98, [0.97, 0.86, 0.70], [0.79, 0.44, 0.147], [1., 0.95, 0.827]),
        _ => (0.55, [1., 0.638, 0.111], [1., 0.819, 0.235], [1., 0.887, 0.426]),
    };
    let mut rig = Rig {
        kit: k,
        scale: 0.001 * scale,
    };
    let peck = if frame < 6 {
        [0., 0., 0.33, 0.67, 0.92, 1.][frame as usize]
    } else {
        0.
    };
    let (step, sweep) = (TAU * (frame % 6) as f32 / 6.).sin_cos();
    let walk = frame >= 6;
    let bob = if walk { 9. * sweep.abs() } else { 0. };
    let body = Vec3::new(0., 115. + bob - 6. * peck, 0.);
    let tail = body + Vec3::new(0., 13. + peck * 21., -62.);
    let bib = body + Vec3::new(0., -16. - peck * 11., 44.);
    let lift = if frame == 1 { 21. } else { 0. };
    let reach = if walk { 9. * sweep } else { 0. };
    let high = match bird {
        0 => 221.,
        1 => 201.,
        _ => 182.,
    };
    let head = Vec3::new(0., high + bob + lift, 85. + reach)
        .lerp(Vec3::new(0., if bird == 2 { 81. } else { 67. }, 154.), peck);
    rig.round(body + Vec3::Z * 102., tail + Vec3::new(0., 15., -58.), 71., 77., breast);
    rig.curve::<14>(
        [
            bib - Vec3::Y * 32.,
            bib.lerp(head, 0.41) + Vec3::Z * 10.,
            head + Vec3::Y * 16.,
        ],
        Vec2::new(57., 60.),
        &[
            (0.11, 0.82),
            (0.23, 1.),
            (0.41, 0.91),
            (0.58, 0.74),
            (0.76, 0.59),
            (0.89, 0.51),
            (1., 0.),
        ],
        neck,
    );
    rig.face(head, peck, bird, neck);
    rig.tail(tail, bird);
    for s in [-1., 1.] {
        rig.wing(body, s, (frame >= 12).then_some(step), bird, wing);
        let x = 27. * s;
        let stride = if walk { 32. * s * step } else { 7. * s };
        let raise = if walk { 24. * (s * sweep).max(0.) } else { 0. };
        let heel = Vec3::new(x, 5. + raise, stride - 5.);
        let hock = Vec3::new(x, 53. + raise * 0.62, stride * 0.4 - 18.);
        rig.foot(heel, hock, body + Vec3::new(x, -14., 4.), breast);
    }
}
