//! Round reliefs, bosses and wheels. Reuse the joinery atlas and bake;
//! only the cross-section carries hard edges, not the circumference.
use super::{Kit, TAU};
use bevy::prelude::*;

impl Kit {
    /// Smooth tapers in any direction, from tiny pegs to mill axles.
    pub(crate) fn dowel(&mut self, a: Vec3, b: Vec3, r: f32, s: f32, c: Vec3) {
        let Some(axis) = (b - a).try_normalize() else {
            return;
        };
        let sides = match r.max(s) {
            radius if radius > 0.28 => 24,
            radius if radius > 0.13 => 16,
            radius if radius > 0.064 => 12,
            _ => 8,
        };
        let start = self.points.len();
        let align = Quat::from_rotation_arc(Vec3::Y, axis);
        self.turned(
            Vec3::ZERO,
            sides,
            &[
                (0., r, c.to_array()),
                (a.distance(b), s, (c * 1.08).to_array()),
            ],
        );
        for i in start..self.points.len() {
            self.points[i] = (a + align * Vec3::from(self.points[i])).to_array();
            self.normals[i] = (align * Vec3::from(self.normals[i])).to_array();
            let [x, y, z, w] = self.tangents[i];
            self.tangents[i] = (align * Vec3::new(x, y, z)).extend(w).to_array();
        }
    }

    /// A beaded hoop in the XY plane. The two lips receive the same
    /// highlight all the way around, without the end caps of twenty boxes.
    pub(crate) fn hoop(&mut self, centre: Vec3, radius: f32, width: f32, c: Vec3) {
        self.bezel(centre, Quat::IDENTITY, radius, Vec2::splat(width), c);
    }

    /// Set both the radial width and the depth of a tilted chased rim.
    /// The crossed reflections on the lip continue all round the dial.
    pub(crate) fn bezel(&mut self, centre: Vec3, frame: Quat, radius: f32, size: Vec2, c: Vec3) {
        let sides = if radius > 1. {
            48
        } else if radius > 0.65 {
            40
        } else if radius > 0.24 {
            28
        } else {
            20
        };
        // (distance from centreline, depth, profile normal, edge burnish)
        let profile = [
            (-0.39, -0.48, -0.51, -0.86, 1.03),
            (0.39, -0.48, 0.51, -0.86, 1.06),
            (0.51, -0.32, 0.98, -0.2, 0.88),
            (0.51, 0.32, 0.98, 0.2, 0.89),
            (0.39, 0.48, 0.51, 0.86, 1.19),
            (-0.39, 0.48, -0.51, 0.86, 1.01),
            (-0.51, 0.28, -0.99, 0.16, 0.71),
            (-0.51, -0.28, -0.99, -0.16, 0.71),
        ];
        let base = self.points.len() as u32;
        let axis = frame * Vec3::Z;
        for i in 0..=sides {
            let u = i as f32 / sides as f32;
            let (y, x) = (TAU * (i % sides) as f32 / sides as f32).sin_cos();
            let radial = frame * Vec3::new(x, y, 0.);
            let tangent = frame * Vec3::new(-y, x, 0.);
            let grain = 0.972 + 0.034 * x + 0.037 * (5. * x - 7. * y).sin();
            for (j, &(r, z, nr, nz, gain)) in profile.iter().enumerate() {
                let p = centre + radial * (radius + size.x * r) + axis * (size.y * z);
                let n = (radial * (nr * size.y) + axis * (nz * size.x)).normalize();
                self.points.push(p.to_array());
                self.normals.push(n.to_array());
                self.tangents.push(tangent.extend(1.).to_array());
                self.colours
                    .push((c * (gain * grain)).extend(1.).to_array());
                self.uvs.push([0.035 + 0.43 * u, 0.183 + j as f32 * 0.013]);
                if i > 0 {
                    let stride = profile.len() as u32;
                    let row = base + (i - 1) * stride;
                    let a = row + j as u32;
                    let b = row + ((j + 1) % profile.len()) as u32;
                    self.indices
                        .extend([a, a + stride, b + stride, a, b + stride, b]);
                }
            }
        }
    }

    /// Polished ribs and the raised features in a carved figure. Use
    /// inverse radii for the normal so even flattened reliefs catch light.
    pub(crate) fn cabochon(&mut self, p: Vec3, radii: Vec3, c: Vec3) {
        let large = radii.max_element() > 0.194;
        let (sides, rows) = if large { (16, 9) } else { (10, 6) };
        let head = self.points.len() as u32;
        let stride = sides + 1;
        for j in 0..=rows {
            let v = j as f32 / rows as f32;
            let (rise, r) = ((v - 0.5) * std::f32::consts::PI).sin_cos();
            for i in 0..=sides {
                let u = i as f32 / sides as f32;
                let (z, x) = (TAU * (i % sides) as f32 / sides as f32).sin_cos();
                let dir = Vec3::new(x * r.max(0.), rise, z * r.max(0.));
                let n = (dir / radii).normalize();
                let t = (Vec3::new(z, 0., -x) * radii).normalize();
                self.points.push((p + dir * radii).to_array());
                self.normals.push(n.to_array());
                self.tangents.push(t.extend(1.).to_array());
                self.uvs.push([0.855 - 0.21 * u, 0.699 + 0.102 * v]);
                self.colours
                    .push((c * (0.79 + v * 0.34)).extend(1.).to_array());
                if i > 0 && j > 0 {
                    let a = head + (j - 1) * stride + i - 1;
                    let b = a + stride;
                    if j < rows {
                        self.indices.extend([a, b, b + 1]);
                    }
                    if j > 1 {
                        self.indices.extend([a, b + 1, a + 1]);
                    }
                }
            }
        }
    }
}
