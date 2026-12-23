//! Instance stature and soft, continuous shading over the large curved
//! panels of the human and mounted rigs. Never change a baked vertex ID.
use bevy::{mesh::VertexAttributeValues, prelude::*};
use std::collections::HashMap;

/// A stable variation about the sole. Leave the XZ distances used to
/// measure strides, rein tension and ground travel completely alone.
pub(super) fn stature(id: u32, waist: f32) -> f32 {
    if waist <= 0. {
        return 1.;
    }
    let mut h = (id ^ (id >> 16)).wrapping_mul(0x7feb_352d);
    h = (h ^ (h >> 15)).wrapping_mul(0x846c_a68b);
    let u = (h >> 16) as f32 / 32767.5 - 1.;
    1. + u * if waist > 0.5 { 0.025 } else { 0.045 }
}

// Weight a corner by its angle, not by the number of diagonals in a
// triangulated quad. Reject backward or nearly edge-on faces at a sharp
// brim. Only duplicate corners with the same authored normal share a fan.
fn normals(
    position: &[[f32; 3]],
    bind: &[[f32; 3]],
    indices: impl Iterator<Item = usize>,
    form: &[[u32; 4]],
) -> Vec<Vec3> {
    let count = position.len();
    let mut keys = HashMap::with_capacity(count);
    let mut fan = Vec::with_capacity(count);
    let mut sum = vec![Vec3::ZERO; count];
    for (i, (p, n)) in position.iter().zip(bind).enumerate() {
        let key = (p.map(f32::to_bits), n.map(f32::to_bits));
        fan.push(*keys.entry(key).or_insert(i));
    }
    let mut corners = [0; 3];
    for (i, id) in indices.enumerate() {
        if id >= count {
            return Vec::new();
        }
        corners[i % 3] = id;
        if i % 3 != 2 {
            continue;
        }
        let [a, b, c] = corners.map(|j| Vec3::from(position[j]));
        let area = (b - a).cross(c - a);
        let Some(face) = area.try_normalize() else {
            continue;
        };
        let sine = area.length();
        for (k, (u, v)) in [(b - a, c - a), (c - b, a - b), (a - c, b - c)]
            .into_iter()
            .enumerate()
        {
            let j = corners[k];
            let align = face.dot(Vec3::from(bind[j]));
            if align > 0.52 {
                let angle = sine.atan2(u.dot(v));
                sum[fan[j]] += face * angle;
            }
        }
    }
    bind.iter()
        .zip(fan)
        .map(|(n, i)| {
            let rest = Vec3::from(*n);
            let Some(curve) = sum[i].try_normalize() else {
                return Vec3::ZERO;
            };
            // A recut fan can lean further from its original baked
            // normal. Keep the old twelve-degree limit on untouched
            // geometry, including hands, faces, blades and shield rims.
            let side = curve - rest * rest.dot(curve);
            if form.get(i).is_some_and(|v| v[0] != 0) {
                (side * 0.86).clamp_length_max(0.34)
            } else {
                (side * 0.72).clamp_length_max(0.21)
            }
        })
        .collect()
}

pub(super) fn soften(vat: &mut Mesh) {
    let (
        Some(VertexAttributeValues::Float32x3(position)),
        Some(VertexAttributeValues::Float32x3(bind)),
        Some(indices),
    ) = (
        vat.attribute(Mesh::ATTRIBUTE_POSITION),
        vat.attribute(Mesh::ATTRIBUTE_NORMAL),
        vat.indices(),
    )
    else {
        return;
    };
    if position.len() != bind.len() {
        return;
    }
    let form = match vat.attribute(super::sculpt::FORM) {
        Some(VertexAttributeValues::Uint32x4(codes)) => codes.as_slice(),
        _ => &[],
    };
    let changes = normals(position, bind, indices.iter(), form);
    let Some(VertexAttributeValues::Float32x4(colour)) = vat.attribute_mut(Mesh::ATTRIBUTE_COLOR)
    else {
        return;
    };
    for (c, delta) in colour.iter_mut().zip(changes) {
        // R < 0 is an independently posed fitting with a local frame.
        if c[0] < 0. {
            continue;
        }
        // Only R is read as the team mask. G > 1.5 marks our derived mesh;
        // unmodified atlas colours, including the cheap far mesh, bypass it.
        if delta.length_squared() > 0.0001 {
            *c = [c[0], 2. + delta.x, delta.y, delta.z];
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_sides_of_an_atlas_seam_share_the_rounding_but_not_a_hard_edge() {
        let points = [
            [0., 0., 0.],
            [1., 0., 0.],
            [0., 1., 0.],
            [0., 0., 0.],
            [-1., 0., -0.6],
            [0., 0., 0.],
        ];
        let mut bind = [[0., 0., 1.]; 6];
        bind[5] = [1., 0., 0.];
        let triangles = [0, 1, 2, 3, 2, 4, 5, 1, 2];
        let d = normals(&points, &bind, triangles.into_iter(), &[]);
        let mut form = [[0; 4]; 6];
        form[0][0] = 1;
        form[3][0] = 1;
        let recut = normals(&points, &bind, triangles.into_iter(), &form);
        assert_eq!(recut[0], recut[3]);
        assert!(recut[0].length() > d[0].length() && recut[0].length() < 0.341);
        assert_eq!(recut[4], d[4]);
        assert_eq!(recut[5], Vec3::ZERO);
        assert_eq!(d[0], d[3]);
        assert!(d[0].x < -0.05);
        assert_eq!(d[5], Vec3::ZERO);
        assert!(d.iter().all(|n| n.length() < 0.211));
    }

    #[test]
    fn stature_varies_with_identity_only_on_the_living_rigs() {
        for id in 0..256 {
            assert_eq!(stature(id, 0.), 1.);
            assert!((0.954..1.046).contains(&stature(id, 0.34)));
            assert!((0.974..1.026).contains(&stature(id, 0.62)));
            assert_eq!(stature(id, 0.62), stature(id, 1.02));
        }
        assert_ne!(stature(4, 0.34), stature(5, 0.34));
    }
}
