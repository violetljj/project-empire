//! Bent linen and smooth skins. Shared, indexed silhouettes with normals
//! from the whole surface. Cloth, timber and skins keep their own swatches.
use super::{Kit, Pigment};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

impl Kit {
    /// V goes from the tied edge down to the free hem. The cloth turns
    /// the corner over a real rail rather than meeting a separate fringe.
    pub(crate) fn linen(
        &mut self,
        cols: usize,
        rows: usize,
        cut: impl Fn(usize, usize) -> (Vec3, Vec3),
    ) {
        self.warped(cols, rows, [0.54, 0.54, 0.42, 0.42], cut);
    }

    /// Weathered relief or moss cushions: the same shared grid, but the
    /// surface follows the pitted stone swatch rather than the fabric.
    pub(crate) fn relief(
        &mut self,
        cols: usize,
        rows: usize,
        cut: impl Fn(usize, usize) -> (Vec3, Vec3),
    ) {
        self.warped(cols, rows, [0.068, 0.527, 0.337, 0.128], cut);
    }

    /// Continuous planks need grain along their curved length, not on
    /// a succession of disconnected, planar facets.
    pub(crate) fn strake(
        &mut self,
        cols: usize,
        course: usize,
        cut: impl Fn(usize, usize) -> (Vec3, Vec3),
    ) {
        let base = 0.046 + 0.081 * (course % 5) as f32;
        self.warped(cols, 2, [0.039, base, 0.41, 0.043], cut);
    }

    pub(super) fn warped(
        &mut self,
        cols: usize,
        rows: usize,
        [u, v, span, drop]: [f32; 4],
        cut: impl Fn(usize, usize) -> (Vec3, Vec3),
    ) {
        let start = self.points.len();
        let stride = cols + 1;
        for j in 0..=rows {
            for i in 0..=cols {
                let (pos, dye) = cut(i, j);
                self.points.push(pos.to_array());
                self.colours.push(dye.extend(1.).to_array());
                self.uvs.push([
                    u + span * i as f32 / cols as f32,
                    v + drop * j as f32 / rows as f32,
                ]);
                if i > 0 && j > 0 {
                    let a = (start + (j - 1) * stride + i - 1) as u32;
                    let b = a + stride as u32;
                    self.indices.extend([a, b, a + 1, a + 1, b, b + 1]);
                }
            }
        }
        let at = |i| Vec3::from(self.points[i]);
        for j in 0..=rows {
            for i in 0..=cols {
                let k = start + j * stride + i;
                let across = at(k + usize::from(i < cols)) - at(k - usize::from(i > 0));
                let down =
                    at(k + stride * usize::from(j < rows)) - at(k - stride * usize::from(j > 0));
                let n = down.cross(across).normalize_or(Vec3::Y);
                self.normals.push(n.to_array());
                self.tangents
                    .push(across.normalize_or(Vec3::X).extend(-1.).to_array());
            }
        }
    }

    /// Nine lengths of flax, sewn together along the warp. Weak tension
    /// at an unbound front edge produces a rounded, double-stitched valance.
    pub(crate) fn awning(
        &mut self,
        dye: Pigment,
        width: f32,
        rail: Vec3,
        eave: Vec3,
        bands: usize,
    ) {
        let flax = Vec3::new(0.761, 0.607, 0.375);
        let tint = Vec3::from(dye);
        let course = [0., 0.085, 0.27, 0.51, 0.74, 0.90, 0.983, 1.];
        self.linen(bands * 6, 10, |i, j| {
            let u = i as f32 / (bands * 6) as f32;
            let v = course[j.min(7)];
            let t = (i % 6) as f32 / 6.;
            let crest = (t * PI).sin();
            let stroke = ((i / 6).min(bands - 1) as f32 * 4.37).cos();
            let base = rail.lerp(eave, v);
            let sail = (u * PI).sin();
            let fold = 0.007 * (TAU * t).sin() + 0.004 * (u * 19. + v * 2.74).sin();
            let mut pos = base
                + Vec3::new(
                    width * (u - 0.5),
                    -0.033 * (v * PI).sin() - 0.009 * sail
                        + (fold - 0.006 * crest) * (0.61 + 0.39 * v),
                    0.,
                );
            let mut paint = if (i / 6).is_multiple_of(2) {
                tint
            } else {
                flax
            };
            if i.is_multiple_of(6) {
                // Small selvage at the point the two strokes meet.
                paint = (tint + flax) * 0.39;
            }
            let shade = 1. + 0.041 * stroke - 0.087 * (v * PI).sin() + 0.028 * crest;
            if j > 7 {
                let hanging = [0., 0.36, 0.864, 1.][j - 7];
                pos.y -= hanging * (0.057 + 0.048 * crest + 0.006 * sail);
                pos.z += 0.014 + (0.006 + 1.24 * fold) * hanging + 0.004 * crest;
                paint *= 0.74 + 0.12 * crest;
                if j == 9 {
                    paint *= 0.67;
                }
                if j == 10 {
                    paint = flax * 0.93;
                }
            }
            (pos, paint * shade)
        });
    }

    // Keep the lower half inside its basket but turn the shoulder into the
    // light. A dimple and a warm blush on one cheek, not identical half-orbs.
    pub(crate) fn pome(&mut self, centre: Vec3, r: f32, phase: f32, dye: Pigment) {
        const SIDES: usize = 7;
        let base = self.points.len() as u32;
        let skin = Vec3::from(dye);
        for (j, (height, radius, rise)) in [
            (-0.37, 0.79, -0.47),
            (0.16, 1., 0.07),
            (0.78, 0.684, 0.76),
            (0.943, 0.302, 0.992),
        ]
        .into_iter()
        .enumerate()
        {
            for i in 0..SIDES {
                let a = TAU * i as f32 / SIDES as f32 + phase;
                let (z, x) = a.sin_cos();
                let radial = Vec3::new(x, 0., z);
                let cheek = (a + 0.4 * phase).sin();
                let ring = radius * (0.972 + 0.059 * (3. * a).cos());
                let pos = centre + r * (radial * ring + Vec3::Y * (height + 0.056 * cheek));
                let normal = (radial * radius + Vec3::Y * rise).normalize();
                let colour = skin * (0.832 + 0.151 * cheek + 0.21 * height)
                    + Vec3::new(0.09, 0.061, 0.014) * (height * cheek).max(0.);
                self.points.push(pos.to_array());
                self.normals.push(normal.to_array());
                self.tangents
                    .push(Vec3::Y.cross(radial).extend(1.).to_array());
                self.colours.push(colour.extend(1.).to_array());
                self.uvs.push([0.75 - 0.042 * z, 0.75 + 0.042 * height]);
                if j > 0 {
                    let a = base + ((j - 1) * SIDES + i) as u32;
                    let b = base + ((j - 1) * SIDES + (i + 1) % SIDES) as u32;
                    let c = a + SIDES as u32;
                    let d = b + SIDES as u32;
                    self.indices.extend([a, c, d, a, d, b]);
                }
            }
        }
        let top = self.points.len() as u32;
        self.points.push((centre + 0.786 * r * Vec3::Y).to_array());
        self.normals.push(Vec3::Y.to_array());
        self.tangents.push(Vec3::X.extend(1.).to_array());
        self.colours.push((skin * 0.26).extend(1.).to_array());
        self.uvs.push([0.75, 0.79]);
        let cap = top - SIDES as u32;
        for i in 0..SIDES as u32 {
            self.indices
                .extend([top, cap + (i + 1) % SIDES as u32, cap + i]);
        }
    }
}
