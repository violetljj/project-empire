//! Shared lathe for animals with a continuous shaded coat. These meshes
//! are cached per species and pose; a change in pose only swaps handles.
use bevy::{
    asset::RenderAssetUsages,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};
use std::f32::consts::TAU;

#[derive(Default)]
pub(super) struct Skin {
    pub(super) p: Vec<[f32; 3]>,
    pub(super) c: Vec<[f32; 4]>,
    pub(super) triangles: Vec<u32>,
}

impl Skin {
    // All rails close on the first vertex instead of a duplicated seam.
    pub(super) fn rings(&mut self, n: usize, rows: usize, f: impl Fn(usize, f32) -> (Vec3, Vec3)) {
        let base = self.p.len();
        for j in 0..rows {
            for i in 0..n {
                let (pt, col) = f(j, TAU * i as f32 / n as f32);
                self.p.push(pt.to_array());
                self.c.push(col.extend(1.).to_array());
                if j > 0 {
                    let a = base + (j - 1) * n + i;
                    let b = base + (j - 1) * n + (i + 1) % n;
                    self.triangles
                        .extend([a, b, a + n, b, b + n, a + n].map(|k| k as u32));
                }
            }
        }
    }

    pub(super) fn oval(&mut self, at: Vec3, r: Vec3, turn: Quat, dye: Vec3, n: usize) {
        let m = n / 2;
        self.rings(n, m + 1, |i, a| {
            let (s, c) = a.sin_cos();
            let (y, w) = ((i as f32 / m as f32 - 0.5) * 3.10).sin_cos();
            let u = turn * (r * Vec3::new(s * w, y, c * w));
            (at + u, dye * (0.83 + 0.16 * y))
        });
    }

    pub(super) fn finish(self) -> Mesh {
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        );
        mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, self.p);
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, self.c);
        mesh.insert_indices(Indices::U32(self.triangles));
        mesh.compute_area_weighted_normals();
        mesh
    }
}
