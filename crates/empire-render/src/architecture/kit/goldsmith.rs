//! Turned and chased fittings. A round object needs unbroken highlights
//! around its circumference, not a separate flat-shaded prism at each step.
use super::{Kit, Pigment, Point, Stock, TAU};
use bevy::prelude::*;

pub(crate) struct Fitting {
    pub points: Vec<Point>,
    pub normals: Vec<Point>,
    pub colours: Vec<[f32; 4]>,
    pub indices: Vec<u32>,
    pub finish: Vec<[f32; 2]>,
}

impl Kit {
    /// Bottom to top: height, radius, pigment for the course above.
    /// Rolled lips and beads are real profiles. The two coincident rings
    /// at a step have different slopes; the lip casts its own shadow.
    pub(crate) fn turned(&mut self, base: Vec3, sides: usize, profile: &[(f32, f32, Pigment)]) {
        self.banded(base, sides, profile, |_| None);
    }

    /// Separate continuous bands, including the two caps. Select the stock
    /// from the authored palette before any lighting is baked into the mesh.
    pub(crate) fn banded(
        &mut self,
        base: Vec3,
        sides: usize,
        profile: &[(f32, f32, Pigment)],
        stock: impl Fn(Pigment) -> Option<Stock>,
    ) {
        let (Some(&(low, bottom, under)), Some(&(high, top, cap))) =
            (profile.first(), profile.last())
        else {
            return;
        };
        let circle = |i: usize| {
            let (z, x) = (TAU * (i % sides) as f32 / sides as f32).sin_cos();
            Vec3::new(x, 0., z)
        };
        for pair in profile.windows(2) {
            let (a, r, dye) = pair[0];
            let (b, s, _) = pair[1];
            let edge = Vec2::new(b - a, r - s).normalize_or_zero();
            if edge == Vec2::ZERO {
                continue;
            }
            let start = self.points.len() as u32;
            let scale = 0.43 / (r.max(s) * TAU).max((b - a).abs()).max(1.);
            for i in 0..=sides {
                let radial = circle(i);
                let n = radial * edge.x + Vec3::Y * edge.y;
                // Circumferential grain and a UV seam. Both its positions
                // and normals coincide exactly, even on a gilded rim.
                let u = i as f32 / sides as f32;
                let tangent = Vec3::Y.cross(radial).extend(1.);
                for (y, radius, shade) in [(a, r, 0.89), (b, s, 1.)] {
                    self.points
                        .push((base + radial * radius + Vec3::Y * y).to_array());
                    self.normals.push(n.to_array());
                    self.colours
                        .push((Vec3::from(dye) * shade).extend(1.).to_array());
                    self.tangents.push(tangent.to_array());
                    self.uvs.push([
                        0.25 + (0.5 - u) * TAU * radius * scale,
                        0.25 + (y - 0.5 * (a + b)) * scale,
                    ]);
                }
                if i > 0 {
                    let j = start + 2 * (i as u32 - 1);
                    self.indices.extend([j, j + 1, j + 3, j, j + 3, j + 2]);
                }
            }
            if let Some(material) = stock(dye) {
                self.finish_patch(start as usize, material);
            }
        }
        for (y, r, colour, upwards) in [(low, bottom, under, false), (high, top, cap, true)] {
            if r <= 0. {
                continue;
            }
            let mut rim: Vec<_> = (0..sides)
                .map(|i| (base + circle(i) * r + Vec3::Y * y).to_array())
                .collect();
            if upwards {
                rim.reverse();
            }
            let start = self.points.len();
            self.face(&rim, colour);
            if let Some(material) = stock(colour) {
                self.finish_patch(start, material);
            }
        }
    }

    /// A tapered embossed quill with a rolled edge and bright centre rib.
    /// Its arch and the split, unequal vanes remain legible in silhouette.
    pub(crate) fn pinion(
        &mut self,
        root: Vec3,
        end: Vec3,
        bend: Vec3,
        width: f32,
        [recess, field, gilt]: [Pigment; 3],
    ) {
        // Roll a narrow raised rib into the face. The longitudinal
        // curves share vertices so the sun travels down each vane,
        // rather than jumping between four flat plates.
        let cross = [
            (-1., 0., recess),
            (-0.82, 0.31, gilt),
            (-0.29, 0.42, field),
            (-0.102, 0.51, field),
            (0., 0.69, gilt),
            (0.105, 0.49, field),
            (0.71, 0.26, field),
            (0.93, 0.18, gilt),
            (1., 0., recess),
            (0., -0.33, recess),
            (-1., 0., recess),
        ];
        let rail = [
            (0., 0.52),
            (0.18, 0.83),
            (0.37, 1.),
            (0.578, 0.93),
            (0.757, 0.71),
            (0.912, 0.31),
            (1., 0.011),
        ];
        self.warped(
            cross.len() - 1,
            rail.len() - 1,
            [0.696, 0.61, 0.062, 0.28],
            |i, j| {
                let (t, span) = rail[j];
                let (x, relief, dye) = cross[i];
                let forward = (end - root + bend * (4. - 8. * t)).normalize_or(Vec3::X);
                let side = Vec3::Z.cross(forward).normalize_or(Vec3::Y);
                let front = forward.cross(side);
                let centre = root.lerp(end, t) + bend * (4. * t * (1. - t));
                let pos = centre + (side * x + front * relief) * (width * span);
                (pos, Vec3::from(dye) * (0.68 + 0.49 * t))
            },
        );
    }

    /// Bare hardware in the standard and street batches has no UV map.
    /// Feed metal and roughness through UV0 instead, with 2 as a tag
    /// outside the [0,1] range of the adjacent silk. Infer the finish
    /// before ambient occlusion is applied to the vertex pigments.
    pub(crate) fn fitting(self) -> Fitting {
        let finish = self
            .colours
            .iter()
            .map(|&[r, g, b, _]| {
                if g > b * 2.55 && r > 0.245 && g > 0.089 {
                    [2.78, if r > 0.57 { 0.32 } else { 0.46 }] // gilding and rubbed brass
                } else if b > r * 1.25 && g > 0.052 {
                    [2.19, 0.31] // blue-green cloisonné
                } else if r.max(g).max(b) < 0.075 && b > r * 0.60 {
                    [2.58, 0.52] // blackened iron
                } else {
                    [2., 0.88] // stone, cord or wood
                }
            })
            .collect();
        Fitting {
            points: self.points,
            normals: self.normals,
            colours: self.colours,
            indices: self.indices,
            finish,
        }
    }
}
