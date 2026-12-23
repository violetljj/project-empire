//! Closed tapered stock. Profiles are convex and clockwise in (side, Y),
//! where side = Y × span. Lay the grain along each member, not across it.
use bevy::{
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};

pub(super) struct Section<'a> {
    pub start: Vec3,
    pub end: Vec3,
    pub side: Vec3,
    pub profile: &'a [(f32, f32)],
    pub scales: [f32; 2],
    pub dye: u8,
    pub light: f32,
}

#[derive(Default)]
pub(super) struct Parts {
    lo: Vec3,
    hi: Vec3,
    p: Vec<[f32; 3]>,
    normal: Vec<[f32; 3]>,
    tangent: Vec<[f32; 4]>,
    colour: Vec<[f32; 4]>,
    uv: Vec<[f32; 2]>,
    corner: Vec<[f32; 2]>,
    indices: Vec<u32>,
}

impl Parts {
    pub fn new(points: &[[f32; 3]]) -> Self {
        let (lo, hi) = super::bounds(points);
        Self {
            lo,
            hi,
            ..default()
        }
    }

    pub fn add(&mut self, section: Section) -> bool {
        let Section {
            start,
            end,
            side,
            profile,
            scales,
            dye,
            light,
        } = section;
        let ring = |centre: Vec3, scale: f32| {
            profile
                .iter()
                .map(|&(s, y)| centre + (side * s + Vec3::Y * y) * scale)
                .collect::<Vec<Vec3>>()
        };
        let a = ring(start, scales[0]);
        let mut b = ring(end, scales[1]);
        if a.iter()
            .chain(&b)
            .any(|p| !p.cmpge(self.lo).all() || !p.cmple(self.hi).all())
        {
            return false;
        }
        for i in 0..a.len() {
            let j = (i + 1) % a.len();
            self.face(&[a[i], b[i], b[j], a[j]], dye, light);
        }
        self.face(&a, dye, light * 0.68);
        b.reverse();
        self.face(&b, if dye == 2 { 3 } else { dye }, light * 0.86);
        true
    }

    fn face(&mut self, points: &[Vec3], dye: u8, light: f32) {
        let origin = points[0];
        let u = (points[1] - origin).normalize();
        let n = u.cross(points[2] - origin).normalize();
        let v = n.cross(u);
        let first = self.p.len() as u32;
        let tile = Vec2::new((dye % 6) as f32, (dye / 6) as f32);
        let offset = origin.dot(Vec3::new(2.37, 7.81, 4.66)).sin();
        let centre = tile + Vec2::splat(0.5) + Vec2::new(0.16, -0.13) * offset;
        let shade = light * (1. + 0.20 * n.y.min(0.));
        let mid = points.iter().copied().sum::<Vec3>() / points.len() as f32;
        for (i, &p) in points.iter().enumerate() {
            let xy = Vec2::new((p - mid).dot(u), (p - mid).dot(v));
            // Swatch 8 contains courses of flat tiles. The raised caps are
            // single fired pieces, so use the interior of ONE clay tile.
            let sample = if dye == 8 {
                tile + Vec2::new(0.59, 0.43) + xy * 0.16
            } else {
                centre + xy.clamp(Vec2::splat(-0.20), Vec2::splat(0.20))
            };
            self.p.push(p.to_array());
            self.normal.push(n.to_array());
            self.tangent.push(u.extend(1.).to_array());
            let tint = if dye == 8 {
                // A narrow occlusion gradient beneath the next cap. The exposed
                // mouth is wider; vary the firing across the roof, not per face.
                let seam = if points.len() == 4 && (i == 0 || i == 3) {
                    0.59
                } else {
                    1.
                };
                [shade * seam, shade * seam, shade * seam, 1.]
            } else {
                [shade, shade, shade, 1.]
            };
            self.colour.push(tint);
            self.uv.push((sample / 6.).to_array());
            let mut corner = if points.len() == 4 {
                [[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]][i]
            } else {
                [0., 0.]
            };
            // Separate curved ridge stock from the flat, stacked tile sheet.
            if dye == 8 {
                corner[0] += 4.;
            }
            self.corner.push(corner);
            if i >= 2 {
                self.indices
                    .extend([first, first + i as u32 - 1, first + i as u32]);
            }
        }
    }

    pub fn append(self, mesh: &mut Mesh) {
        if self.indices.is_empty() {
            return;
        }
        let details = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.p)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normal)
            .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, self.tangent)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colour)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uv)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, self.corner)
            .with_inserted_indices(Indices::U32(self.indices));
        // fit has checked the full six-stream layout before this append.
        mesh.merge(&details).expect("matching Ford vertex streams");
    }
}
