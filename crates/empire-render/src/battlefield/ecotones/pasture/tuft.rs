//! Rooted meadow leaves, panicles and field flowers in rest space.
use super::{Blades, Stream, Vec3};

impl Blades {
    pub(super) fn tuft(
        &mut self,
        root: Vec3,
        rng: &mut Stream,
        height: f32,
        tone: Vec3,
        lean: Vec3,
        flower: Option<Vec3>,
    ) {
        let breeze = lean * height;
        let phi = rng.unit() * std::f32::consts::TAU;
        let n = if self.detail { 6 } else { 5 };
        // A tuft has a bent crown, blades of different ages and a buried,
        // *broad* sheath; never a pinched bottom with a diamond at mid-height.
        for i in 0..n {
            let (s, c) = (phi + i as f32 * 2.4).sin_cos();
            let d = Vec3::new(s, 0., c);
            let age = rng.unit();
            let start = d * height * rng.range(0.04, 0.39);
            let rise = height * (1.03 - 0.56 * age);
            let lean = breeze + d * height * (0.20 + 0.73 * age);
            let tip = start + Vec3::Y * rise + lean;
            let edge = Vec3::Y.cross(d) * height * rng.range(0.077, 0.116);
            let knee = start + lean * 0.29 + Vec3::Y * (rise * 0.69 + height * age * 0.10);
            let leaf = tone * rng.range(0.87, 1.12);
            let fine = self.detail && i % 2 == 0;
            if fine {
                let turn = (edge * 0.69 + d * (edge.length() * 0.33)) * (1. - 0.35 * age);
                self.strip(
                    root,
                    [start - edge, start + edge, knee - turn, knee + turn, tip],
                    leaf,
                    [0.34, 0.46, 0.77, 0.99, 1.21],
                );
            } else {
                self.strip(
                    root,
                    [start - edge, start + edge, tip],
                    leaf,
                    [0.34, 0.46, 1.18],
                );
            }
        }
        // Fine, occasional seed stalks break the clipped lawn silhouette.
        if flower.is_none() && height > 0.208 && rng.unit() < 0.23 {
            let top = breeze * 1.18 + Vec3::Y * height * 1.08;
            let head = top + Vec3::Y * 0.071 + breeze * 0.47;
            let side = Vec3::new(0.0038, 0., -0.0038);
            self.strip(
                root,
                [-side, side, top - side * 0.58, top + side * 0.58],
                tone,
                [0.33, 0.45, 1., 1.1],
            );
            self.strip(
                root,
                [top - side * 2.8, top + side * 2.8, head],
                tone.lerp(Vec3::new(0.757, 0.639, 0.384), 0.74),
                [0.69, 1., 1.21],
            );
        }
        let Some(petal) = flower else { return };
        let at = Vec3::Y * height * 1.12 + breeze;
        let side = Vec3::new(0.004, 0., -0.004);
        self.strip(root, [-side, side, at], tone, [0.31, 0.34, 1.]);
        let r = height * rng.range(0.111, 0.177);
        for i in 0..5 {
            let (s, c) = (phi + i as f32 * 1.257).sin_cos();
            let ray = Vec3::new(s, 0.29, c) * r;
            let w = ray.cross(Vec3::Y) * 0.54;
            self.strip(
                root,
                [at, at + ray - w, at + ray + w],
                petal,
                [0.73, 1.14, 1.02],
            );
        }
        self.strip(
            root,
            [
                at + Vec3::X * r * 0.44,
                at + Vec3::Z * r * 0.43,
                at - (Vec3::X + Vec3::Z) * r * 0.32,
            ],
            Vec3::new(0.99, 0.63, 0.08),
            [1.; 3],
        );
    }
}
