//! Each bend can cross an atlas seam. Keep the two UV islands separate but
//! join their normals; never average the ends of two different coloured gores.
use bevy::{
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};

use super::{Cut, Shell};

#[derive(Clone, Copy)]
pub(super) struct Thread {
    pub p: Vec3,
    tint: Vec4,
    uv: Vec2,
    occlusion: Vec2,
}

impl Shell<'_> {
    pub(super) fn thread(&self, i: usize, cut: Cut) -> Thread {
        Thread {
            p: Vec3::from(self.p[i]),
            tint: Vec4::from(self.dye[i]),
            uv: Vec2::from(self.uv[i]),
            // Ford's second stream denotes square-cut timber. Never put
            // that bevel on a seam. The older atlas uses it for occlusion.
            occlusion: if cut == Cut::Gallery {
                Vec2::from(self.uv1[i])
            } else {
                Vec2::ZERO
            },
        }
    }
}

impl Thread {
    pub(super) fn mix(self, end: Self, f: f32) -> Self {
        Self {
            p: self.p.lerp(end.p, f),
            tint: self.tint.lerp(end.tint, f),
            uv: self.uv.lerp(end.uv, f),
            occlusion: self.occlusion.lerp(end.occlusion, f),
        }
    }

    pub(super) fn shade(mut self, light: Vec3) -> Self {
        self.tint *= light.extend(1.);
        self
    }
}

#[derive(Default)]
pub(super) struct Cloth {
    p: Vec<[f32; 3]>,
    n: Vec<[f32; 3]>,
    t: Vec<[f32; 4]>,
    uv: Vec<[f32; 2]>,
    uv1: Vec<[f32; 2]>,
    dye: Vec<[f32; 4]>,
    faces: Vec<u32>,
}

impl Cloth {
    /// Front faces run down the cloth first, then across the bolt. Restore
    /// the tangent frame from the actual bent surface and its own UV field:
    /// in the source the hem can be packed at 90 degrees to the canopy.
    pub(super) fn patch<const W: usize, const H: usize>(
        &mut self,
        warp: [f32; W],
        rows: [f32; H],
        back: bool,
        join: bool,
        at: impl Fn(usize, usize, f32, f32) -> Thread,
    ) {
        let start = self.p.len();
        let grid = std::array::from_fn::<_, H, _>(|j| {
            std::array::from_fn::<_, W, _>(|i| at(i, j, warp[i], rows[j]))
        });
        for (j, row) in grid.iter().enumerate() {
            for (i, sample) in row.iter().enumerate() {
                let left = row[i.saturating_sub(1)];
                let right = row[(i + 1).min(W - 1)];
                let above = grid[j.saturating_sub(1)][i];
                let below = grid[(j + 1).min(H - 1)][i];
                let dx = right.p - left.p;
                let dy = below.p - above.p;
                let du = right.uv - left.uv;
                let dv = below.uv - above.uv;
                let side = if back { -1. } else { 1. };
                let sign = du.perp_dot(dv).signum();
                let mut normal = dy.cross(dx).normalize_or_zero() * side;
                if join && j == 0 {
                    let prev = start - W + i;
                    normal = (normal + Vec3::from(self.n[prev])).normalize_or_zero();
                    self.n[prev] = normal.to_array();
                    let t = Vec4::from(self.t[prev]);
                    self.t[prev] = tangent(t.truncate(), normal, t.w);
                }
                self.p.push(sample.p.to_array());
                self.n.push(normal.to_array());
                self.t.push(tangent(
                    (dx * dv.y - dy * du.y) * sign,
                    normal,
                    -side * sign,
                ));
                self.uv.push(sample.uv.to_array());
                self.uv1.push(sample.occlusion.to_array());
                self.dye.push(sample.tint.to_array());
                if i == 0 || j == 0 {
                    continue;
                }
                let d = (start + j * W + i) as u32;
                let b = d - 1;
                let c = d - W as u32;
                let a = c - 1;
                self.faces.extend(if back {
                    [a, c, b, b, c, d]
                } else {
                    [a, b, c, b, d, c]
                });
            }
        }
    }

    pub(super) fn finish(self, shell: &[[f32; 3]]) -> Option<Mesh> {
        // The plot, silhouette bounds and party-wall rules are unchanged.
        let (lo, hi) = shell.iter().fold(
            (Vec3::splat(f32::INFINITY), Vec3::splat(f32::NEG_INFINITY)),
            |(lo, hi), &p| (lo.min(Vec3::from(p)), hi.max(Vec3::from(p))),
        );
        for (i, &p) in self.p.iter().enumerate() {
            let p = Vec3::from(p);
            if !p.cmpge(lo).all()
                || !p.cmple(hi).all()
                || !Vec3::from(self.n[i]).is_normalized()
                || !Vec4::from(self.t[i]).truncate().is_normalized()
            {
                return None;
            }
        }
        Some(
            Mesh::new(PrimitiveTopology::TriangleList, default())
                .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.p)
                .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.n)
                .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, self.t)
                .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uv)
                .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, self.uv1)
                .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.dye)
                .with_inserted_indices(Indices::U32(self.faces)),
        )
    }
}

fn tangent(direction: Vec3, normal: Vec3, handedness: f32) -> [f32; 4] {
    (direction - normal * normal.dot(direction))
        .normalize_or_zero()
        .extend(handedness)
        .to_array()
}
