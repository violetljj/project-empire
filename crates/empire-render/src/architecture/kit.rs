//! A cutting list with local pigments and surface projections. Only the authored additions go here: the original UVs,
//! baked shadows, timber grain and player-dye mask stay on the glTF. One indexed draw
//! for the whole list, regardless of the number of courses, tiles and beams.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use std::f32::consts::{FRAC_PI_2, TAU};

mod goldsmith;
mod haberdashery;
mod lapidary;

type Point = [f32; 3];
type Pigment = [f32; 3];

/// A single opaque joinery draw. Painted and turned parts must not
/// inherit the plank, brick or roof panel chosen for their proportions.
/// The tag occupies the unused alpha of each complete patch (finish.wesl).
#[derive(Copy, Clone)]
pub(crate) enum Stock {
    Limestone,
    Brass,
    Steel,
    Glaze,
    Spume,
}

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
    /// Follow the transported grain of a trunk. One indexed ring per
    /// cross-section, sharing the normals through a bend. Keep a seam only
    /// where the bark wraps around the back of the stem.
    pub(crate) fn cambium<const N: usize>(
        &mut self,
        rim: [Vec3; N],
        axis: Vec3,
        taper: f32,
        tint: [Vec3; N],
        swatch: impl Fn(f32) -> [f32; 2],
        previous: Option<u32>,
    ) -> u32 {
        let first = self.points.len() as u32;
        for j in 0..=N {
            let i = j % N;
            let around = rim[(i + 1) % N] - rim[(i + N - 1) % N];
            let radial = axis.cross(around).normalize_or(axis.any_orthonormal_vector());
            let n = (radial + axis * taper).normalize_or(radial);
            let grain = (axis - n * n.dot(axis)).normalize_or(axis);
            let turn = j as f32 / N as f32;
            self.points.push(rim[i].to_array());
            self.normals.push(n.to_array());
            self.tangents.push(grain.extend(1.).to_array());
            self.colours.push(tint[i].extend(1.).to_array());
            self.uvs.push(swatch(turn));
            if j < N
                && let Some(low) = previous
            {
                let a = low + j as u32;
                let b = first + j as u32;
                self.indices.extend([a, b, b + 1, a, b + 1, a + 1]);
            }
        }
        first
    }

    pub(crate) fn finish(self) -> Mesh {
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uvs)
            .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, self.tangents)
            .with_inserted_indices(Indices::U32(self.indices))
    }

    pub(crate) fn inlay(&mut self, stock: Stock, build: impl FnOnce(&mut Self)) {
        let start = self.uvs.len();
        build(self);
        self.finish_patch(start, stock);
    }

    fn finish_patch(&mut self, start: usize, stock: Stock) {
        if start == self.uvs.len() {
            return;
        }
        let (tag, low, size) = match stock {
            Stock::Limestone => (0.75, Vec2::new(0.029, 0.518), Vec2::new(0.442, 0.15)),
            Stock::Brass => (0.375, Vec2::splat(0.538), Vec2::splat(0.413)),
            Stock::Steel => (0.25, Vec2::splat(0.553), Vec2::splat(0.391)),
            Stock::Glaze => (0.125, Vec2::splat(0.584), Vec2::splat(0.338)),
            Stock::Spume => (0.5, Vec2::ZERO, Vec2::ONE),
        };
        for colour in &mut self.colours[start..] {
            colour[3] = tag;
        }
        let cut = &mut self.uvs[start..];
        // Hewn faces already have a metric projection on the lime swatch.
        // Re-projecting into a narrow strip stretched every pore into grain.
        // The wake uses both coordinates as parameters, not a texture patch.
        if matches!(stock, Stock::Spume)
            || (matches!(stock, Stock::Limestone) && cut.iter().all(|&[u, v]| u < 0.5 && (0.5..0.6875).contains(&v)))
        {
            return;
        }
        let (mut a, mut b) = (Vec2::ONE, Vec2::ZERO);
        for &p in cut.iter() {
            let v = Vec2::from(p);
            a = a.min(v);
            b = b.max(v);
        }
        // Fit turned bands and carved caps with *one* positive scale.
        // Vary the spare margin between castings, not within one casting.
        let span = b - a;
        let scale = (size / span.max(Vec2::splat(0.01))).min_element().min(1.);
        let p = Vec3::from(self.points[start]);
        let phase = Vec2::new(p.dot(Vec3::new(5.7, 4.3, 8.7)), p.dot(Vec3::new(8.3, -13.5, 4.8)));
        let at = low + (size - span * scale) * (phase.map(f32::sin) * 0.48 + 0.5);
        for uv in cut {
            *uv = (at + (Vec2::from(*uv) - a) * scale).to_array();
        }
    }

    pub(crate) fn face(&mut self, outline: &[Point], colour: Pigment) {
        self.cut_face(outline, colour, false);
    }

    /// A block carved in the round, not a wall, roof or wooden plank.
    pub(crate) fn hewn(&mut self, outline: &[Point], colour: Pigment) {
        self.cut_face(outline, colour, true);
    }

    fn cut_face(&mut self, outline: &[Point], colour: Pigment, hewn: bool) {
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
        let plane = super::surfaces::Plane::new(n, p, colour, hewn);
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
        let Some(axis) = (b - a).try_normalize() else {
            return;
        };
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
