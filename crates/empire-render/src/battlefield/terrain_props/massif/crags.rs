//! Divide a finished cliff, not the sculpt. The sculptor can share normals,
//! tangent frames and pigment across the entire ridge. Only its draw is local.
use bevy::{
    mesh::{Indices, PrimitiveTopology, VertexAttributeValues as V},
    prelude::*,
};
use std::collections::BTreeMap;

pub(super) fn fragments(mesh: Mesh) -> Vec<Mesh> {
    if mesh.count_vertices() < 12_000 {
        return vec![mesh];
    }
    split(&mesh, 8.).unwrap_or_else(|| vec![mesh])
}

// Sort triangles by their centroid, but never clip an overhanging triangle
// against its cell. Bevy derives each AABB from the actual three corners.
fn split(mesh: &Mesh, side: f32) -> Option<Vec<Mesh>> {
    let V::Float32x3(points) = mesh.attribute(Mesh::ATTRIBUTE_POSITION)? else {
        return None;
    };
    if mesh.primitive_topology() != PrimitiveTopology::TriangleList || points.is_empty() {
        return None;
    }
    let indices = mesh.indices();
    let n = indices.map_or(points.len(), Indices::len);
    if !n.is_multiple_of(3) || n > u32::MAX as usize {
        return None;
    }
    let mut bins = BTreeMap::<(i32, i32), Vec<u32>>::new();
    let mut group = |face: [u32; 3]| {
        let position = face.map(|i| Vec3::from_array(points[i as usize]));
        let mid = (position[0] + position[1] + position[2]).xz();
        let cell = (mid / (3. * side)).floor().as_ivec2();
        bins.entry((cell.x, cell.y)).or_default().extend(face);
    };
    match indices {
        Some(Indices::U32(data)) => {
            for &f in data.as_chunks::<3>().0 {
                group(f);
            }
        }
        Some(Indices::U16(data)) => {
            for &f in data.as_chunks::<3>().0 {
                group(f.map(u32::from));
            }
        }
        None => {
            for i in (0..n as u32).step_by(3) {
                group([i, i + 1, i + 2]);
            }
        }
    }
    if bins.len() < 2 {
        return None;
    }

    // Compact within a cell; a vertex on a boundary may occur in two
    // different cells, but never changes value or welds across a hard edge.
    let mut remap = vec![u32::MAX; if indices.is_some() { points.len() } else { 0 }];
    let mut pieces = Vec::with_capacity(bins.len());
    let mut order = Vec::new();
    for mut batch in bins.into_values() {
        let mut piece = Mesh::new(mesh.primitive_topology(), mesh.asset_usage);
        piece.enable_raytracing = mesh.enable_raytracing;
        order.clear();
        if indices.is_some() {
            for id in &mut batch {
                let old = *id;
                let slot = &mut remap[old as usize];
                if *slot == u32::MAX {
                    *slot = order.len() as u32;
                    order.push(old);
                }
                *id = *slot;
            }
            for &id in &order {
                remap[id as usize] = u32::MAX;
            }
            piece.insert_indices(Indices::U32(batch));
            piece.compress_indices();
        } else {
            order = batch;
        }
        for (key, data) in mesh.attributes() {
            fn choose<T: Copy>(v: &[T], order: &[u32]) -> Vec<T> {
                order.iter().map(|&i| v[i as usize]).collect()
            }
            let values = match data {
                V::Float32x2(v) => V::Float32x2(choose(v, &order)),
                V::Float32x3(v) => V::Float32x3(choose(v, &order)),
                V::Float32x4(v) => V::Float32x4(choose(v, &order)),
                _ => return None,
            };
            piece.insert_attribute(*key, values);
        }
        pieces.push(piece);
    }
    Some(pieces)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn triangles_retain_every_attribute_and_winding_at_the_seam() {
        let source = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_POSITION,
                vec![
                    [0., 0., 0.],
                    [1., 0., 3.],
                    [14., 0., 0.],
                    [14., 1., 8.],
                    [14., 1., 8.],
                ],
            )
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_UV_0,
                vec![[0., 1.], [2., 3.], [4., 5.], [6., 7.], [8., 9.]],
            );
        let faces = [0, 1, 2, 2, 1, 3, 2, 1, 4];
        for indices in [
            Indices::U16(faces.to_vec()),
            Indices::U32(faces.map(u32::from).to_vec()),
        ] {
            let full = source.clone().with_inserted_indices(indices);
            let bins = split(&full, 8.).expect("two spatial groups");
            assert_eq!(bins.len(), 2);
            let expanded: Vec<_> = bins
                .iter()
                .flat_map(|b| {
                    let Some(V::Float32x2(uv)) = b.attribute(Mesh::ATTRIBUTE_UV_0) else {
                        panic!("uv")
                    };
                    b.indices().expect("indexed").iter().map(|i| uv[i])
                })
                .collect();
            assert_eq!(expanded, faces.map(|i| [2. * i as f32, 2. * i as f32 + 1.]));
        }
    }
}
