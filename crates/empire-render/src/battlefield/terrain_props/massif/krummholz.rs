//! Stunted mountain firs have their own scale and wind habit. Give each
//! bough a lit spine, bent tips and air between the sprays. Share a single
//! coverage-mipped sheet with the alpine juniper and the scree heath.
use super::Rng;
use bevy::{
    asset::RenderAssetUsages,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};
use std::f32::consts::TAU;

mod tracery;
pub(super) fn atlas() -> Image {
    tracery::paint()
}

#[derive(Default)]
pub(super) struct ThicketMesh {
    points: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    uvs: Vec<[f32; 2]>,
    triangles: Vec<u32>,
}

impl ThicketMesh {
    fn vertex(&mut self, p: Vec3, n: Vec3, ink: Vec3, uv: Vec2) {
        self.points.push(p.to_array());
        self.normals.push(n.normalize_or(Vec3::Y).to_array());
        self.colours.push(ink.extend(1.).to_array());
        self.uvs.push(uv.to_array());
    }

    fn bole(&mut self, root: Vec3, axis: Vec3, r: f32) {
        // Sample the central vein, not the edge of a transparent leaf.
        let centre = Vec2::splat(0.25);
        let bark = Vec3::new(0.16, 0.083, 0.032);
        let base = self.points.len() as u32;
        for i in 0..5 {
            let d = Vec2::from_angle(i as f32 * TAU / 5.);
            let n = Vec3::new(d.x, 0., d.y);
            self.vertex(root + n * r, n, bark * 0.69, centre);
            self.vertex(root + axis + n * r * 0.12, n, bark, centre);
            let a = base + i * 2;
            let b = base + ((i + 1) % 5) * 2;
            self.triangles.extend([a, a + 1, b + 1, a, b + 1, b]);
        }
    }

    /// Each section gives the centre of the shoot and its half-width.
    /// The crown normals sweep outwards; a strongly lit, flat plane would
    /// be visible all the way up the cliff even through a detailed mask.
    fn branch<const N: usize>(
        &mut self,
        rows: [(Vec3, Vec3); N],
        face: Vec3,
        tint: Vec3,
        cell: Vec2,
    ) {
        let start = self.points.len() as u32;
        for (j, (c, spread)) in rows.into_iter().enumerate() {
            let t = j as f32 / (N - 1) as f32;
            let n = face + Vec3::Y * (0.84 - 0.41 * t);
            let side = spread.normalize_or_zero();
            for sign in [-1., 1.] {
                let uv = cell * 0.5 + Vec2::new(0.25 + sign * 0.241, 0.009 + 0.482 * t);
                let value = 0.58 + 0.58 * t + 0.035 * sign;
                self.vertex(c + spread * sign, n + side * sign * 0.38, tint * value, uv);
            }
            if j > 0 {
                let a = start + 2 * (j as u32 - 1);
                self.triangles
                    .extend([a, a + 1, a + 2, a + 1, a + 3, a + 2]);
            }
        }
    }

    pub(super) fn fir(&mut self, rng: &mut Rng, root: Vec3, size: f32, larch: bool, lean: Vec3) {
        let stress = lean.length();
        let height = size * (1. - 0.35 * stress);
        let axis = (Vec3::new(rng.range(-0.045, 0.077), 1., rng.range(-0.073, 0.04))
            + lean * 0.215)
            * height;
        let green = if larch {
            Vec3::new(0.29, 0.177, 0.041).lerp(Vec3::new(0.621, 0.368, 0.081), rng.float())
        } else {
            Vec3::new(0.039, 0.106, 0.077).lerp(Vec3::new(0.155, 0.231, 0.069), rng.float().powi(2))
        };
        self.bole(root, axis * 0.975, height * 0.021);
        let base = Vec3::new(0.017, 0.051, 0.041);
        let fullness = height * rng.range(0.213, 0.339);
        let count = if size > 1. { 76 } else { 47 };
        let yaw = rng.range(0., TAU);
        // Keep whorls independent of the slope cull below: pruning one
        // buried spray should not roll another seed for its neighbours.
        for j in 0..count {
            let t = (j as f32 + rng.float()) / count as f32;
            // Clusters of shoots originate at distinct whorls, with
            // projected gaps between the lower collars. Avoid a regular
            // spiral of identical, upward-facing triangular cards.
            let lift = (t * 8. + yaw).fract() - 0.5;
            let start = root + axis * (0.15 + t * 0.816 - lift * 0.058 * (1. - t));
            let d = Vec2::from_angle(yaw + j as f32 * 2.39996 + rng.range(-0.23, 0.23));
            let nose = Vec3::new(d.x, 0., d.y);
            // Keep the underside ragged, but grow a denser collar on the
            // inside of the whorl so the crown reads as one tree from afar.
            let reach = 0.97 + 0.11 * d.x - 0.074 * d.y;
            let run = fullness * (1. - t).powf(0.639) * rng.range(0.62, 1.247) * reach;
            let fan = nose.cross(Vec3::Y) * run * rng.range(0.33, 0.582);
            let dy = Vec3::Y * height;
            let sag = (if larch { 0.129 } else { 0.092 } - 0.157 * t) * rng.range(0.32, 1.23);
            let tip = start + nose * run - dy * sag;
            let colour = base.lerp(green, 0.47 + 0.53 * t) * rng.range(0.69, 1.37);
            let roll = rng.range(-0.063, 0.048);
            let skew = rng.range(-0.25, 0.26);
            // Only discard a spray after taking its samples. This preserves
            // every neighbouring root. The omitted, buried foliage pays for
            // the exposed slate lip on the higher faces.
            if stress > 0.117 && (j % 7 == 3 || nose.dot(lean) < -0.39 + 0.13 * t) {
                continue;
            }
            let knee = start.lerp(tip, 0.51) + dy * (0.017 + 0.021 * t + 0.34 * roll) + fan * skew;
            let spread = fan + dy * roll * (1. - t);
            let end = tip + dy * (0.022 + t * t * 0.012) + fan * (skew * 0.33);
            let cell = if larch || j % 4 == 2 {
                Vec2::X
            } else {
                Vec2::ZERO
            };
            self.branch(
                [
                    (start, spread * 0.51),
                    (knee, spread),
                    (end, fan * 0.46 - dy * roll * (1. - t)),
                ],
                nose,
                colour,
                cell,
            );
        }
    }

    pub(super) fn juniper(&mut self, rng: &mut Rng, root: Vec3, height: f32) {
        let axis = Vec3::new(rng.range(0.03, 0.11), 1., rng.range(-0.1, 0.08)) * height;
        self.bole(root, axis * 0.8, height * 0.039);
        let green = Vec3::new(0.19, 0.212, 0.067);
        for j in 0..3 {
            let t = j as f32 / 3.;
            let mid = root + axis * (0.17 + t * 0.56);
            let span = height * (1. - 0.73 * t) * 0.61;
            let yaw = rng.range(0., TAU);
            for i in 0..14 {
                let a = yaw + i as f32 * TAU / 14.;
                let d = Vec3::new(a.cos(), 0., a.sin());
                let len = span * rng.range(0.57, 1.26);
                let lift = height * rng.range(0.22, 0.52);
                let dye = green * rng.range(0.59, 1.31) * (0.65 + 0.8 * t);
                let side = d.cross(Vec3::Y) * len * 0.44;
                let top = mid + d * len + Vec3::Y * lift;
                self.branch(
                    [
                        (mid, side * 0.59),
                        (mid.lerp(top, 0.48) + axis * 0.091, side),
                        (top, side * 0.65),
                    ],
                    d,
                    dye,
                    Vec2::Y,
                );
            }
        }
    }

    pub(super) fn heath(&mut self, rng: &mut Rng, root: Vec3, height: f32) {
        let gold = Vec3::new(0.688, 0.424, 0.08);
        let colour = Vec3::new(0.215, 0.281, 0.05).lerp(gold, rng.float().powi(2));
        for j in 0..28 {
            let a = Vec2::from_angle(j as f32 * 2.4);
            let d = Vec3::new(a.x, 0., a.y);
            let high = height * rng.range(0.36, 1.05);
            let side = d.cross(Vec3::Y) * high * 0.21;
            let origin = root + d * rng.range(0., 0.064);
            let end = origin + (d * rng.range(0.39, 1.16) + Vec3::Y * rng.range(0.62, 1.13)) * high;
            let tint = colour * rng.range(0.89, 1.55);
            self.branch([(origin, side * 0.7), (end, side)], d, tint, Vec2::ONE);
        }
    }

    pub(super) fn finish(self) -> Mesh {
        Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uvs)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
        .with_inserted_indices(Indices::U32(self.triangles))
    }
}
