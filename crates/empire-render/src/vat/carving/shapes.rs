use super::*;
use std::f32::consts::{PI, TAU};

fn circle(i: usize, n: usize) -> (f32, f32) {
    let (s, c) = (i as f32 * TAU / n as f32).sin_cos();
    (c, s)
}

impl Carver {
    pub(super) fn strip(&mut self, base: u32, n: u32) {
        for i in 0..n {
            let a = base + i;
            let b = base + (i + 1) % n;
            self.indices.extend([a, b, a + n, b, b + n, a + n]);
        }
    }
    #[allow(clippy::too_many_arguments)] // A local primitive plus its two independent sampling counts.
    pub(super) fn ellipsoid(
        &mut self,
        bone: &str,
        center: Vec3,
        radii: Vec3,
        rotation: Quat,
        rgb: [u8; 3],
        sides: usize,
        rings: usize,
    ) {
        let Some(frame) = self.frame(bone) else {
            return;
        };
        if radii.min_element() <= 0. || sides < 3 || rings < 2 {
            return;
        }
        let pole = self.vertices.len() as u32;
        self.point(
            frame,
            center + rotation * (Vec3::Y * radii),
            rotation * Vec3::Y,
            rgb,
        );
        for ring in 1..rings {
            let (radius, y) = (ring as f32 * PI / rings as f32).sin_cos();
            let start = self.vertices.len() as u32;
            for i in 0..sides {
                let (x, z) = circle(i, sides);
                let v = Vec3::new(x * radius, y, z * radius);
                self.point(
                    frame,
                    center + rotation * (v * radii),
                    rotation * (v / radii).normalize(),
                    rgb,
                );
            }
            if ring > 1 {
                self.strip(start - sides as u32, sides as u32);
            }
        }
        let bottom = self.vertices.len() as u32;
        self.point(
            frame,
            center - rotation * (Vec3::Y * radii),
            rotation * Vec3::NEG_Y,
            rgb,
        );
        let last = bottom - sides as u32;
        for i in 0..sides as u32 {
            let j = (i + 1) % sides as u32;
            self.indices
                .extend([pole, pole + 1 + j, pole + 1 + i, last + i, last + j, bottom]);
        }
    }

    #[allow(clippy::too_many_arguments)] // Each end has its own centre and radius.
    pub(super) fn taper(
        &mut self,
        bone: &str,
        start: Vec3,
        end: Vec3,
        r0: f32,
        r1: f32,
        rgb: [u8; 3],
        sides: usize,
    ) {
        let Some(frame) = self.frame(bone) else {
            return;
        };
        let Some(axis) = (end - start).try_normalize() else {
            return;
        };
        let x = axis.any_orthonormal_vector();
        let y = axis.cross(x);
        let slope = (r0 - r1) / start.distance(end);
        let base = self.vertices.len() as u32;
        for (center, r) in [(start, r0), (end, r1)] {
            for i in 0..sides {
                let (c, s) = circle(i, sides);
                let v = c * x + s * y;
                self.point(frame, center + r * v, (v + slope * axis).normalize(), rgb);
            }
        }
        self.strip(base, sides as u32);
    }

    pub(super) fn triangle(&mut self, bone: &str, points: [Vec3; 3], rgb: [u8; 3]) {
        let Some(frame) = self.frame(bone) else {
            return;
        };
        let [a, b, c] = points;
        let Some(normal) = (b - a).cross(c - a).try_normalize() else {
            return;
        };
        let i = self.vertices.len() as u32;
        for p in points {
            self.point(frame, p, normal, rgb);
        }
        self.indices.extend([i, i + 1, i + 2]);
    }
}
