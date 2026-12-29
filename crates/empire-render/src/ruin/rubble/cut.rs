//! Flat-shaded fracture surfaces. Keep the timber's bright exposed end grain,
//! and break the corners off the old ashlar rather than piling up cubes.
use super::finish::{ASH, GRAIN, MUD, STONE, uv};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;

#[derive(Default)]
pub(super) struct Cut {
    points: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    uvs: Vec<[f32; 2]>,
    indices: Vec<u32>,
}

impl Cut {
    pub(super) fn finish(self) -> Mesh {
        self.mesh(RenderAssetUsages::RENDER_WORLD)
    }

    pub(super) fn mesh(self, usage: RenderAssetUsages) -> Mesh {
        Mesh::new(PrimitiveTopology::TriangleList, usage)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.points)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uvs)
            .with_inserted_indices(Indices::U32(self.indices))
    }

    pub(super) fn face<const N: usize>(&mut self, points: [Vec3; N], rgb: Vec3) {
        self.surface(points, rgb, MUD, 1.);
    }

    fn surface<const N: usize>(&mut self, points: [Vec3; N], rgb: Vec3, swatch: Vec2, shadow: f32) {
        let start = self.points.len() as u32;
        let Some(n) = (points[1] - points[0]).cross(points[N - 1] - points[0]).try_normalize() else {
            return;
        };
        self.points.extend(points.map(|p| p.to_array()));
        self.normals.extend([n.to_array(); N]);
        let corners = [Vec2::ZERO, Vec2::X, Vec2::ONE, Vec2::Y];
        let split =
            [Vec2::X, Vec2::new(1., 0.58), Vec2::new(0.67, 1.), Vec2::Y, Vec2::new(0., 0.46), Vec2::new(0.25, 0.)];
        let layout = if N == 6 { &split[..] } else { &corners[..N] };
        for (i, &st) in layout.iter().enumerate() {
            self.uvs.push(uv(swatch, st));
            let light = if i < 2 { shadow } else { 1. };
            self.colours.push((rgb * light).extend(1.).to_array());
        }
        for k in 2..N as u32 {
            self.indices.extend([start, start + k - 1, start + k]);
        }
    }

    /// A contoured ground stain; mask the edge with vertex alpha, not
    /// transparent smoke cards suspended above the neighbouring road.
    pub(super) fn patch(&mut self, corners: [(Vec3, Vec4, Vec2); 4]) {
        let start = self.points.len() as u32;
        for (p, rgba, st) in corners {
            self.uvs.push(uv(ASH, st));
            self.points.push(p.to_array());
            self.normals.push(Vec3::Y.to_array());
            self.colours.push(rgba.to_array());
        }
        self.indices.extend([0, 1, 2, 0, 2, 3].map(|i| start + i));
    }

    /// Six unequal chips on a slanted split. Scale the two ends differently
    /// so even the silhouette from a grazing camera has a broken arris.
    pub(super) fn spall(&mut self, at: Vec3, turn: Quat, extent: Vec3, colour: Vec3) {
        let notch = (extent.x * 571.).fract();
        let foot = [(-0.94, -0.64), (0.44, -1.), (1., -0.39), (0.91, 0.78), (-0.12 - notch * 0.41, 1.), (-1., 0.45)];
        let point = |q| at + turn * (extent * q * 0.5);
        let base = foot.map(|(x, z)| point(Vec3::new(x, -1., z)));
        let mut top = foot.map(|(x, z)| point(Vec3::new(x * 0.71 + 0.15 * notch, 0.75 - 0.39 * x, z * 0.69)));
        let swatch = if colour.x > colour.y * 1.55 { MUD } else { STONE };
        let mut middle = foot.map(|(x, z)| point(Vec3::new(x * 0.98, 0.43 - 0.42 * x, z * 0.93)));
        middle[3] -= turn * Vec3::Y * (extent.y * notch * 0.21);
        for i in 0..6 {
            let j = (i + 1) % 6;
            let tint = [0.71, 1.08, 0.85, 0.76, 0.97, 0.78][i];
            self.surface([base[j], base[i], middle[i], middle[j]], colour * tint, swatch, 0.23);
            self.surface([middle[j], middle[i], top[i], top[j]], colour * (tint + 0.19), MUD, 0.66);
        }
        self.face(base, colour * 0.58);
        top.reverse();
        self.surface(top, colour * 1.13, swatch, 0.61);
    }

    /// The long dimension follows the grain. Two torn fibres protrude past
    /// a jagged, newly exposed face, while the underside is almost charcoal.
    pub(super) fn beam(&mut self, a: Vec3, b: Vec3, width: f32, wood: Vec3) {
        let Some(axis) = (b - a).try_normalize() else { return };
        let guide = if axis.y.abs() > 0.96 { Vec3::X } else { Vec3::Y };
        let right = guide.cross(axis).normalize() * (width * 0.5);
        let up = axis.cross(right);
        let section = [-right - up, right - up, right + up, -right + up];
        let mut base = section.map(|p| a + p);
        let end = [0.31, -0.18, 0.1, -0.32];
        let tip: [_; 4] = std::array::from_fn(|i| b + section[i] + axis * width * end[i]);
        let grain = wood * 1.3 + Vec3::new(0.42, 0.19, 0.048);
        for i in 0usize..4 {
            let j = (i + 1) % 4;
            self.surface([base[i], base[j], tip[j], tip[i]], wood * [0.58, 0.89, 1.19, 1.][i], GRAIN, 0.36);
            self.face([tip[i], tip[j], b - axis * width * 0.38], grain * (0.6 + i as f32 * 0.13));
            if i.is_multiple_of(2) {
                let root = tip[i].lerp(tip[j], 0.38);
                let splinter = tip[i] + (axis * width + section[i] * 0.15) * 0.82;
                self.face([tip[i], root, splinter], wood * 1.37);
                self.face([tip[i], splinter, tip[i].lerp(b, 0.33)], grain);
            }
        }
        base.reverse();
        self.face(base, wood * 0.54);
    }
}
