//! A shallow set in a timber frame, applied once to the shared static shell.
//! Work in model coordinates: UV seams, sharp normals and meeting faces must
//! agree on a single height. Never jitter individual vertices or touch XZ.
use super::VertexAttributeValues;
use bevy::prelude::*;

pub(super) fn static_roof(role: &str) -> bool {
    // No mechanism, moving rotor, curtain wall, gate or dismantled camp.
    matches!(
        role,
        "town_center"
            | "house"
            | "market"
            | "granary"
            | "stable"
            | "barracks"
            | "archery_range"
            | "guild_hall"
            | "blacksmith"
    )
}

struct Frame {
    half: Vec2,
    spring: f32,
    phase: f32,
}

impl Frame {
    // Measure the main pitched surfaces, not the top of a chimney. A flat
    // terrace or a small detachable furnishing has no rafters to settle.
    fn survey(points: &[[f32; 3]], normals: &[[f32; 3]]) -> Option<Self> {
        let mut half = Vec2::ZERO;
        let mut slopes = Vec::new();
        for (&[x, y, z], n) in points.iter().zip(normals) {
            half = half.max(Vec2::new(x, z).abs());
            if y > 0.96 && (0.44..0.94).contains(&n[1]) {
                slopes.push(y);
            }
        }
        if slopes.len() < 48 || half.min_element() < 0.63 || half.max_element() > 4.8 {
            return None;
        }
        let mid = slopes.len() / 2;
        let (_, h, _) = slopes.select_nth_unstable_by(mid, f32::total_cmp);
        Some(Self {
            half,
            spring: (*h * 0.66).max(0.93),
            phase: (points.len() % 83) as f32 * 0.075,
        })
    }

    // A dip in the unsupported span, a slight difference in bearing at
    // the two corners and a shorter, much smaller waviness in the lip.
    // Return dy and its derivative for the surface's tangent frame.
    fn set(&self, [x, y, z]: [f32; 3]) -> (f32, Vec3) {
        if y <= self.spring {
            return (0., Vec3::ZERO);
        }
        let t = ((y - self.spring) / 0.54).min(1.);
        let fade = t * t * (3. - 2. * t);
        let fall = 6. * t * (1. - t) / 0.54;
        let [u, v] = (Vec2::new(x, z) / self.half).to_array();
        let (a, da) = (x * 3.7 + z * 1.1 + self.phase).sin_cos();
        let (b, db) = (z * 4.4 - x * 1.6 - self.phase).sin_cos();
        let skew = self.phase.cos() * 0.016;
        let bend = 0.022 * (u * u + v * v - 0.92) + skew * (u * v) + 0.011 * u - 0.008 * v
            + 0.009 * a
            + 0.007 * b;
        let dx = (0.044 * u + skew * v + 0.011) / self.half.x + 0.0333 * da - 0.0112 * db;
        let dz = (0.044 * v + skew * u - 0.008) / self.half.y + 0.0099 * da + 0.0308 * db;
        (bend * fade, Vec3::new(dx * fade, bend * fall, dz * fade))
    }
}

pub(super) fn settle(mesh: &mut Mesh) {
    if mesh.has_morph_targets() || mesh.contains_attribute(Mesh::ATTRIBUTE_JOINT_INDEX) {
        return;
    }
    let (
        Some(VertexAttributeValues::Float32x3(points)),
        Some(VertexAttributeValues::Float32x3(normals)),
    ) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
    )
    else {
        return;
    };
    let Some(frame) = Frame::survey(points, normals) else {
        return;
    };
    let Some(VertexAttributeValues::Float32x3(points)) =
        mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION)
    else {
        return;
    };
    let mut gradients = Vec::with_capacity(points.len());
    for p in points {
        let (dy, d) = frame.set(*p);
        p[1] += dy;
        gradients.push(d);
    }
    // J = I + Y d^T. Transform the tangent by J, the normal by J^-T.
    // The shear is small and 1+d.y stays positive; handedness is unchanged.
    if let Some(VertexAttributeValues::Float32x3(normals)) =
        mesh.attribute_mut(Mesh::ATTRIBUTE_NORMAL)
    {
        for (n, &d) in normals.iter_mut().zip(&gradients) {
            if d != Vec3::ZERO {
                let v = Vec3::from_array(*n);
                *n = (v - d * (v.y / (1. + d.y))).normalize_or(v).to_array();
            }
        }
    }
    if let Some(VertexAttributeValues::Float32x4(tangents)) =
        mesh.attribute_mut(Mesh::ATTRIBUTE_TANGENT)
    {
        for (t, &d) in tangents.iter_mut().zip(&gradients) {
            if d != Vec3::ZERO {
                let v = Vec4::from_array(*t).truncate();
                *t = (v + Vec3::Y * d.dot(v))
                    .normalize_or(v)
                    .extend(t[3])
                    .to_array();
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::{asset::RenderAssetUsages, mesh::PrimitiveTopology};

    #[test]
    fn same_set_at_sharp_seams_but_not_on_the_sill() {
        let mut points = vec![[1., 2., 1.]; 56];
        points[0] = [-1., 0.72, 0.75];
        points[1] = [0., 2., 0.88];
        let mut normals = vec![[0., 0.8, 0.6]; 56];
        normals[3] = [0., 0., 1.];
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, points.clone())
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, vec![[1., 0., 0., -1.]; 56]);
        settle(&mut mesh);
        let Some(VertexAttributeValues::Float32x3(out)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION)
        else {
            panic!()
        };
        assert_eq!(out[0], points[0]);
        assert_eq!(out[2], out[3]);
        assert_ne!(out[1], out[2]);
        assert!((out[1][1] - out[2][1]).abs() > 0.004);
        let Some(VertexAttributeValues::Float32x3(ns)) = mesh.attribute(Mesh::ATTRIBUTE_NORMAL)
        else {
            panic!()
        };
        let Some(VertexAttributeValues::Float32x4(ts)) = mesh.attribute(Mesh::ATTRIBUTE_TANGENT)
        else {
            panic!()
        };
        for (i, p) in out.iter().enumerate() {
            assert_eq!((p[0], p[2]), (points[i][0], points[i][2]));
            assert!((p[1] - points[i][1]).abs() < 0.08);
            assert_eq!(ts[i][3], -1.);
            assert!(
                Vec3::from_array(ns[i])
                    .dot(Vec4::from_array(ts[i]).truncate())
                    .abs()
                    < 1e-5
            );
        }
    }
}
