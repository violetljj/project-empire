//! Rooted meadow leaves, panicles and field flowers in rest space.
use super::{Blades, Stream, Vec3};

impl Blades {
    pub(super) fn tuft(
        &mut self,
        root: Vec3,
        rng: &mut Stream,
        height: f32,
        tone: Vec3,
        flower: Option<Vec3>,
    ) {
        let breeze = Vec3::new(0.32, 0., 0.17) * height;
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
            let edge = Vec3::Y.cross(d) * height * rng.range(0.044, 0.083);
            let knee = start + lean * 0.29 + Vec3::Y * (rise * 0.69 + height * age * 0.10);
            let leaf = tone * rng.range(0.87, 1.12);
            let fine = self.detail && i % 2 == 0;
            if fine {
                let turn = (edge * 0.62 + d * (edge.length() * 0.37)) * (1. - 0.35 * age);
                self.triangle(
                    root,
                    [start - edge, start + edge, knee - turn],
                    leaf,
                    [0.37, 0.46, 0.81],
                );
                self.triangle(
                    root,
                    [start + edge, knee + turn, knee - turn],
                    leaf,
                    [0.46, 0.96, 0.81],
                );
                self.triangle(
                    root,
                    [knee - turn, knee + turn, tip],
                    leaf,
                    [0.81, 0.96, 1.38],
                );
            } else {
                self.triangle(
                    root,
                    [start - edge, start + edge, tip],
                    leaf,
                    [0.37, 0.52, 1.29],
                );
            }
        }
        // Fine, occasional seed stalks break the clipped lawn silhouette.
        if self.detail && flower.is_none() && height > 0.136 && rng.unit() < 0.042 {
            let top = breeze * 1.52 + Vec3::Y * height * 1.21;
            let head = top + Vec3::Y * 0.056 + breeze * 0.56;
            let side = Vec3::new(0.0038, 0., -0.0038);
            self.triangle(
                root,
                [-side, side, top - side * 0.58],
                tone,
                [0.33, 0.45, 1.],
            );
            self.triangle(
                root,
                [side, top + side * 0.58, top - side * 0.58],
                tone,
                [0.45, 1.1, 1.],
            );
            self.triangle(
                root,
                [top - side * 2.2, top + side * 2.2, head],
                Vec3::new(0.532, 0.48, 0.262),
                [0.77, 1., 1.22],
            );
        }
        let Some(petal) = flower else { return };
        let at = Vec3::Y * height * 1.12 + breeze;
        let side = Vec3::new(0.004, 0., -0.004);
        self.triangle(root, [-side, side, at], tone, [0.31, 0.34, 1.]);
        let r = height * rng.range(0.092, 0.168);
        for i in 0..5 {
            let (s, c) = (phi + i as f32 * 1.257).sin_cos();
            let ray = Vec3::new(s, 0.29, c) * r;
            let w = ray.cross(Vec3::Y) * 0.54;
            self.triangle(
                root,
                [at, at + ray - w, at + ray + w],
                petal,
                [0.73, 1.14, 1.02],
            );
        }
        self.triangle(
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
