//! The arched cards in artisan_nature_sprays have three pairs of vertices;
//! simplified birches and pines drop the middle pair. Preserve the midrib,
//! UVs, alpha test and branch attachment across all views and shadow passes.
use super::{Crown, Mesh, VertexAttributeValues};
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;

pub(super) struct Profile {
    stride: usize,
    needle: bool,
}

// Reject different topology, including regional fan meshes. Require both
// paired UVs and triangles confined to one strip; never weld by proximity.
fn stride(mesh: &Mesh) -> Option<usize> {
    let VertexAttributeValues::Float32x2(uv) = mesh.attribute(Mesh::ATTRIBUTE_UV_0)? else {
        return None;
    };
    if mesh.primitive_topology() != PrimitiveTopology::TriangleList
        || mesh.has_morph_targets()
        || mesh.contains_attribute(Mesh::ATTRIBUTE_JOINT_INDEX)
        || !matches!(mesh.attribute(Mesh::ATTRIBUTE_POSITION), Some(VertexAttributeValues::Float32x3(points)) if points.len()==uv.len())
    {
        return None;
    }
    let indices = mesh.indices()?;
    [6, 4].into_iter().find(|&n| {
        uv.len().is_multiple_of(n)
            && indices.len() == uv.len() / n * (n - 2) * 3
            && uv.chunks_exact(n).all(|strip| {
                strip
                    .as_chunks::<2>()
                    .0
                    .iter()
                    .all(|pair| pair[0][0] < pair[1][0] && pair[0][1] == pair[1][1])
                    && strip[0][1] > strip[n - 1][1]
            })
            && indices
                .iter()
                .step_by(3)
                .zip(indices.iter().skip(1).step_by(3))
                .zip(indices.iter().skip(2).step_by(3))
                .all(|((a, b), c)| a / n == b / n && a / n == c / n)
    })
}

fn stem(row: &[[f32; 3]]) -> Vec3 {
    (Vec3::from(row[0]) + Vec3::from(row[1])) * 0.5
}

// An oak's long bent spray becomes two staggered fans of four vertices
// each, still four triangles in total. Root and tip are unchanged. Both
// fans use the source swatch; the new midribs meet inside the old arch.
// Never remap meshes with additional data streams or a tangent-space map.
fn fork_oak(mesh: &mut Mesh) -> bool {
    if mesh.attributes().any(|(attr, _)| {
        ![
            Mesh::ATTRIBUTE_POSITION,
            Mesh::ATTRIBUTE_UV_0,
            Mesh::ATTRIBUTE_NORMAL,
            Mesh::ATTRIBUTE_COLOR,
            Mesh::ATTRIBUTE_TANGENT,
        ]
        .contains(attr)
    }) {
        return false;
    }
    let (
        Some(VertexAttributeValues::Float32x3(positions)),
        Some(VertexAttributeValues::Float32x2(uv)),
    ) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_UV_0),
    )
    else {
        return false;
    };
    let count = positions.len() / 6;
    if count > u16::MAX as usize / 8 {
        return false;
    }
    let mut points = Vec::with_capacity(count * 8);
    let mut coords = Vec::with_capacity(count * 8);
    let mut faces = Vec::with_capacity(count * 12);
    for (strip, tex) in positions
        .as_chunks::<6>()
        .0
        .iter()
        .zip(uv.as_chunks::<6>().0)
    {
        let root = stem(strip);
        let tip = stem(&strip[4..]);
        let path = tip - root;
        let mid = stem(&strip[2..]);
        let length = path.length();
        let roll = mid.dot(Vec3::new(17.3, 11.9, 3.5)).sin();
        let across = (Vec3::from(strip[3]) - mid).normalize_or_zero();
        let up = path.cross(across).normalize_or_zero();
        let branch = mid + path * (0.071 + 0.08 * roll) + across * (length * 0.19 * roll);
        let bud = root.lerp(mid, 0.73) - across * (length * 0.04 * roll);
        for (a, b, dir, scale) in [
            (
                root,
                branch,
                (across + up * 0.54).normalize_or_zero(),
                0.202,
            ),
            (bud, tip, (across - up * 0.56).normalize_or_zero(), 0.189),
        ] {
            let w = dir * (length * scale);
            let k = points.len() as u16;
            points.extend([a - w, a + w, b - w * 0.86, b + w * 0.86].map(|v| v.to_array()));
            // The two shoots are neighbours, not copies of one another.
            // Alternate columns only for the four-swatch atlas.
            let mut swatch = [tex[0], tex[1], tex[4], tex[5]];
            if a == bud && tex[1][0] - tex[0][0] == 0.5 {
                let offset = if tex[0][0] == 0. { 0.5 } else { -0.5 };
                for uv in &mut swatch {
                    uv[0] += offset;
                }
            }
            coords.extend(swatch);
            faces.extend([k, k + 1, k + 2, k + 2, k + 1, k + 3]);
        }
    }
    // finish() derives both normals and colour for the final topology.
    mesh.remove_attribute(Mesh::ATTRIBUTE_TANGENT);
    mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, points);
    mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, coords);
    mesh.insert_indices(Indices::U16(faces));
    true
}

pub(super) fn shape(species: &Crown, mesh: &mut Mesh, simple: bool) -> Option<Profile> {
    let ratio = match species {
        Crown::Oak => 0.60,
        Crown::Birch => 0.53,
        Crown::Pine => 0.58,
        _ => return None,
    };
    let mut stride = stride(mesh)?;
    if simple && matches!(species, Crown::Oak) && stride == 6 && fork_oak(mesh) {
        stride = 4;
    }
    let needle = matches!(species, Crown::Pine);
    let VertexAttributeValues::Float32x3(points) = mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION)?
    else {
        return None;
    };
    for strip in points.chunks_exact_mut(stride) {
        let root = stem(strip);
        let tip = stem(&strip[stride - 2..]);
        // Cap the width in units of twig length, rather than multiplying
        // on every fog reset. Already slender sprays keep their shape.
        let length = root.distance(tip);
        if length < 0.001 {
            continue;
        }
        let variation = tip.dot(Vec3::new(12.1, 31.9, 23.7)).sin();
        let width = length * (ratio + 0.099 * variation);
        for (i, pair) in strip.as_chunks_mut::<2>().0.iter_mut().enumerate() {
            let centre = stem(pair);
            let taper = if stride == 4 {
                1.13
            } else {
                [0.74, 1.0, 0.65][i]
            };
            let half = (Vec3::from(pair[1]) - centre).clamp_length_max(0.5 * width * taper);
            pair[0] = (centre - half).to_array();
            pair[1] = (centre + half).to_array();
        }
    }
    Some(Profile { stride, needle })
}

impl Profile {
    // Think of the whole crown as a light volume, then roll the two
    // sides of each spray apart. Don't expose the flat card normal.
    pub(super) fn light(
        &self,
        points: &[[f32; 3]],
        normals: &mut [[f32; 3]],
        colours: &mut [[f32; 4]],
    ) {
        for (j, strip) in points.chunks_exact(self.stride).enumerate() {
            let tip = stem(&strip[self.stride - 2..]);
            let path = (tip - stem(strip)).normalize_or_zero();
            let phase = tip.dot(Vec3::new(31.8, 7.3, 18.7)).sin();
            let flush = (0.5 + 0.34 * phase + path.y * 0.28).clamp(0., 1.);
            let colour = if self.needle {
                Vec3::new(0.74, 0.85, 0.91).lerp(Vec3::new(1.07, 1.07, 1.02), flush)
            } else {
                Vec3::new(0.60, 0.85, 0.99).lerp(Vec3::new(1.18, 1.14, 1.07), flush)
            };
            for (i, p) in strip.iter().enumerate() {
                let at = j * self.stride + i;
                let along = (i / 2) as f32 / (self.stride / 2 - 1) as f32;
                let side = (Vec3::from(*p) - stem(&strip[i & !1..])).normalize_or_zero();
                let normal = Vec3::from(normals[at]) + side * 0.33 + path * (0.13 + 0.21 * along);
                normals[at] = normal.with_y(normal.y.max(0.13)).normalize().to_array();
                let light = 0.73 + along * (0.51 + 0.19 * flush);
                let rgb = Vec4::from(colours[at]).truncate() * colour * light;
                colours[at] = rgb.extend(1.).to_array();
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn oak_fans_share_a_triangle_budget_and_keep_the_attachment() {
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_POSITION,
                vec![
                    [-0.4, 0., 0.],
                    [0.4, 0., 0.],
                    [-0.5, 0.5, 0.1],
                    [0.5, 0.5, 0.1],
                    [-0.4, 1., 0.],
                    [0.4, 1., 0.],
                ],
            )
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_UV_0,
                vec![
                    [0., 1.],
                    [0.5, 1.],
                    [0., 0.74],
                    [0.5, 0.74],
                    [0., 0.5],
                    [0.5, 0.5],
                ],
            )
            .with_inserted_indices(Indices::U16(vec![0, 1, 2, 2, 1, 3, 2, 3, 4, 4, 3, 5]));
        let mut mat = StandardMaterial::default();
        let profile = shape(&Crown::Oak, &mut mesh, true).unwrap();
        assert_eq!(profile.stride, 4);
        assert_eq!(stride(&mesh), Some(4));
        assert_eq!(mesh.indices().unwrap().len(), 12);
        let VertexAttributeValues::Float32x3(points) =
            mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap()
        else {
            panic!()
        };
        assert_eq!(points.len(), 8);
        assert_eq!(stem(points), Vec3::ZERO);
        assert_eq!(stem(&points[6..]), Vec3::Y);
        Crown::Oak.finish(&mut mesh, &mut mat);
        assert_eq!(mesh.count_vertices(), 8);
    }

    #[test]
    fn crown_reload_keeps_the_midrib_and_does_not_thin_it_again() {
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_POSITION,
                vec![[-1., 0., 0.], [1., 0., 0.], [-1., 1., 0.], [1., 1., 0.]],
            )
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_UV_0,
                vec![[0., 1.], [1., 1.], [0., 0.], [1., 0.]],
            )
            .with_inserted_indices(Indices::U16(vec![0, 1, 2, 1, 3, 2]));
        assert!(shape(&Crown::Sakura, &mut mesh, true).is_none());
        shape(&Crown::Birch, &mut mesh, true).unwrap();
        let VertexAttributeValues::Float32x3(points) =
            mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap()
        else {
            panic!()
        };
        assert_eq!(stem(points), Vec3::ZERO);
        assert_eq!(stem(&points[2..]), Vec3::Y);
        assert!(points[1][0] > 0. && points[1][0] < 0.5);
        let once = mesh.clone();
        shape(&Crown::Birch, &mut mesh, true).unwrap();
        assert_eq!(
            once.attribute(Mesh::ATTRIBUTE_POSITION),
            mesh.attribute(Mesh::ATTRIBUTE_POSITION)
        );
    }
}
