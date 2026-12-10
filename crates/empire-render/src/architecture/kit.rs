//! A cutting list with local pigments and surface projections. Only the authored additions go here: the original UVs,
//! baked shadows, timber grain and player-dye mask stay on the glTF. One indexed draw
//! for the whole list, regardless of the number of courses, tiles and beams.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use std::f32::consts::{FRAC_PI_2, TAU};

type Point = [f32; 3];
type Pigment = [f32; 3];

#[derive(Default)]
pub(crate) struct Kit {
    pub(super) points: Vec<Point>,
    normals: Vec<Point>,
    uvs: Vec<[f32; 2]>,
    tangents: Vec<[f32; 4]>,
    colours: Vec<[f32; 4]>,
    pub(super) indices: Vec<u32>,
}

impl Kit {
    pub(crate) fn finish(self) -> Mesh {
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uvs)
            .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, self.tangents)
            .with_inserted_indices(Indices::U32(self.indices))
    }

    pub(crate) fn face(&mut self, outline: &[Point], colour: Pigment) {
        // A cone or a sloping gable can end in a point. Collapse its edge before
        // triangulation; doing this also keeps the normal well defined at the apex.
        let start = self.points.len();
        for &p in outline {
            if self.points.len() == start || self.points.last() != Some(&p) {
                self.points.push(p);
            }
        }
        if self.points.len() > start + 1 && self.points.last() == Some(&self.points[start]) {
            self.points.pop();
        }
        let p = &self.points[start..];
        if p.len() < 3 {
            self.points.truncate(start);
            return;
        }
        let a = Vec3::from(p[0]);
        let Some(n) = (Vec3::from(p[1]) - a).cross(Vec3::from(p[p.len() - 1]) - a).try_normalize() else {
            self.points.truncate(start);
            return;
        };
        let top = p.iter().map(|v| v[1]).fold(f32::NEG_INFINITY, f32::max);
        let plane = super::surfaces::Plane::new(n, p, colour);
        for &pos @ [_, y, _] in p {
            self.uvs.push(plane.uv(pos));
            self.tangents.push(plane.tangent());
            // A short contact-darkening gradient, never a city-wide height gradient.
            let light = 1.0 - (top - y).min(0.42) * 0.30 - (0.17 - y).clamp(0., 0.17);
            self.normals.push(n.to_array());
            self.colours.push([colour[0] * light, colour[1] * light, colour[2] * light, 1.]);
        }
        for i in 2..p.len() {
            self.indices.extend([start as u32, (start + i - 1) as u32, (start + i) as u32]);
        }
    }

    fn join(&mut self, low: &[Point], high: &[Point], c: Pigment) {
        for i in 0..low.len() {
            let j = (i + 1) % low.len();
            self.face(&[low[i], high[i], high[j], low[j]], c);
        }
    }

    fn solid(&mut self, low: &[Point], high: &mut [Point], c: Pigment) {
        self.join(low, high, c);
        self.face(low, c);
        high.reverse();
        self.face(high, c);
    }

    pub(crate) fn taper(&mut self, [x, y, z]: Point, bottom: [f32; 2], top: [f32; 2], rise: f32, c: Pigment) {
        let rect = |[w, d]: [f32; 2], level: f32| {
            let (a, b) = (w * 0.5, d * 0.5);
            [[x - a, level, z - b], [x + a, level, z - b], [x + a, level, z + b], [x - a, level, z + b]]
        };
        self.solid(&rect(bottom, y), &mut rect(top, y + rise), c);
    }

    pub(crate) fn boxed(&mut self, [x, y, z]: Point, [w, h, d]: Point, c: Pigment) {
        self.taper([x, y - h * 0.5, z], [w, d], [w, d], h, c);
    }

    pub(crate) fn gable(&mut self, base: Point, width: f32, depth: f32, rise: f32, c: Pigment) {
        self.taper(base, [width, depth], [0., depth], rise, c);
    }

    pub(crate) fn beam(&mut self, a: Point, b: Point, width: f32, depth: f32, c: Pigment) {
        let (a, b) = (Vec3::from(a), Vec3::from(b));
        let Some(axis) = (b - a).try_normalize() else { return };
        let reference = if axis.z.abs() < 0.95 { Vec3::Z } else { Vec3::Y };
        let side = axis.cross(reference).normalize();
        let (u, v) = (side * width * 0.5, side.cross(axis) * depth * 0.5);
        let rect = |p: Vec3| [p - u - v, p + u - v, p + u + v, p - u + v].map(|v| v.to_array());
        self.solid(&rect(a), &mut rect(b), c);
    }

    pub(crate) fn drum(&mut self, base: Point, bottom_r: f32, top_r: f32, rise: f32, n: usize, c: Pigment) {
        let [x, y, z] = base;
        self.solid(&ring([x, y, z], bottom_r, n), &mut ring([x, y + rise, z], top_r, n), c);
    }

    pub(crate) fn dome(&mut self, [x, y, z]: Point, radius: f32, height: f32, n: usize, c: Pigment) {
        let mut low = ring([x, y, z], radius, n);
        let steps = (n / 3).clamp(3, 6);
        for i in 1..=steps {
            let (sin, cos) = (FRAC_PI_2 * i as f32 / steps as f32).sin_cos();
            let high = ring([x, y + height * sin, z], if i == steps { 0. } else { radius * cos }, n);
            self.join(&low, &high, c);
            low = high;
        }
    }
}

fn ring([x, y, z]: Point, r: f32, n: usize) -> Vec<Point> {
    (0..n)
        .map(|i| {
            let (s, b) = (TAU * (i as f32 + 0.5) / n as f32).sin_cos();
            [x + r * b, y, z + r * s]
        })
        .collect()
}
