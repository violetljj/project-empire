//! A sloping fan per specimen. Let the broad leaves do most of the work;
//! the flowers only interrupt the silhouette at the top of the fan.
use super::{Brush, Form, Stream, Vec3};
use std::f32::consts::TAU;

fn radial(angle: f32) -> Vec3 {
    let (sin, cos) = angle.sin_cos();
    Vec3::new(cos, 0., sin)
}

impl Brush {
    pub(super) fn sprays(&mut self, form: Form, rng: &mut Stream, winter: bool) {
        let (leaf, light) = match form {
            Form::Sage => (Vec3::new(0.126, 0.284, 0.198), Vec3::new(0.452, 0.59, 0.31)),
            Form::Reedmace => (
                Vec3::new(0.096, 0.255, 0.206),
                Vec3::new(0.57, 0.596, 0.302),
            ),
            _ => (
                Vec3::new(0.217, 0.307, 0.138),
                Vec3::new(0.638, 0.623, 0.237),
            ),
        };
        let sway = Vec3::new(rng.range(-0.047, 0.047), 0., rng.range(0.012, 0.053));
        let phase = rng.range(0., TAU);
        let crest = rng.range(-0.15, 0.15);
        let wet = form == Form::Reedmace;
        for j in 0..3 {
            let x = (j as f32 - 1.) * 0.292 + rng.range(-0.039, 0.039);
            let foot = Vec3::new(x, -0.048, rng.range(-0.111, 0.094));
            let size = 1. - 0.83 * (x - crest).abs();
            let height = size * if wet { 0.451 } else { 0.374 };
            let n = if wet { 7 } else { 5 };
            for k in 0..n {
                let axis = radial(phase + j as f32 * 0.82 + k as f32 * 2.40);
                let age = (k as f32 + rng.unit()) / n as f32;
                let reach = axis * (0.063 + age * 0.133);
                let rise = if wet { 0.93 } else { 0.74 };
                let tip = foot + reach + sway + Vec3::Y * (height * (rise - 0.47 * age));
                let colour = leaf.lerp(light, rng.range(0.51, 0.91) - age * 0.32);
                let width = if wet { 0.024 } else { 0.044 };
                self.blade(
                    foot + reach * 0.12,
                    tip,
                    width * rng.range(0.83, 1.18),
                    colour,
                );
            }
            let tip = foot + Vec3::Y * height + sway + Vec3::X * rng.range(-0.075, 0.075);
            let side = radial(phase + j as f32 * 1.73);
            let stem = side * 0.008;
            let tone = leaf.lerp(light, 0.61);
            self.face(
                [foot - stem, foot + stem, tip - stem],
                tone,
                [0.2, 0.4, 0.88],
                2.,
            );
            self.face(
                [foot + stem, tip + stem, tip - stem],
                tone,
                [0.4, 1.03, 0.88],
                2.,
            );
            if wet {
                self.reedmace(foot, tip, side);
            } else if !winter && form == Form::Umbel {
                self.umbel(tip, phase, size);
            } else if !winter {
                self.sage(foot, tip, phase);
            }
        }
    }

    // Fold each floret in towards a deeper, warm centre. The uneven,
    // cream-coloured cap is readable across the verge at playing distance.
    fn umbel(&mut self, centre: Vec3, phase: f32, size: f32) {
        for i in 0..6 {
            let ray = radial(phase + i as f32 * TAU / 6.);
            let half = ray.cross(Vec3::Y) * (0.039 * size);
            let rim = centre + ray * (size * if i % 2 == 0 { 0.091 } else { 0.069 });
            let fold = rim + Vec3::Y * 0.017;
            let tone = Vec3::new(0.956, 0.807, 0.51);
            self.face([centre, rim - half, fold], tone, [0.57, 0.9, 1.26], 2.);
            self.face([centre, fold, rim + half], tone, [0.57, 1.26, 0.77], 2.);
        }
    }

    fn sage(&mut self, root: Vec3, tip: Vec3, phase: f32) {
        for i in 0..4 {
            let t = i as f32 / 3.;
            let ray = radial(phase + i as f32 * 2.4) * (0.074 - 0.035 * t);
            let mid = root.lerp(tip, 0.62 + 0.36 * t);
            let petal = Vec3::new(0.526, 0.377, 0.607).lerp(Vec3::new(0.82, 0.69, 0.73), t);
            let wing = ray.cross(Vec3::Y) * 0.49;
            for side in [-ray, ray] {
                let lip = mid + side + Vec3::Y * 0.029;
                self.face([mid, lip - wing, lip + wing], petal, [0.43, 0.85, 1.12], 2.);
            }
        }
    }

    // A cylindrical russet seed head with a pale, fine point. Keep the
    // complete stem at the same wind weight as the base of the head.
    fn reedmace(&mut self, root: Vec3, tip: Vec3, side: Vec3) {
        let base = root.lerp(tip, 0.72);
        let shoulder = root.lerp(tip, 0.96);
        let husk = Vec3::new(0.575, 0.362, 0.17);
        let rim = [
            side,
            (-side + 1.73 * side.cross(Vec3::Y)) * 0.5,
            (-side - 1.73 * side.cross(Vec3::Y)) * 0.5,
        ]
        .map(|v| v * 0.023);
        for i in 0..3 {
            let a = rim[i];
            let b = rim[(i + 1) % 3];
            self.face(
                [base + a, base + b, shoulder + a],
                husk,
                [0.49, 0.49, 0.94],
                2.,
            );
            self.face(
                [base + b, shoulder + b, shoulder + a],
                husk,
                [0.49, 0.94, 0.94],
                2.,
            );
            self.face(
                [shoulder + a, shoulder + b, tip + Vec3::Y * 0.023],
                husk,
                [0.96, 1., 1.81],
                2.,
            );
        }
    }
}
