//! Group adjacent triangles once per kind so camera and light passes can
//! reuse transformed vertices. Compact vertex streams without ever
//! renumbering the animation track IDs they contain.
use bevy::mesh::{Indices, Mesh, VertexAttributeValues as V};
mod cache;

/// LOD0 is also the vertex source for the authored lower tiers. Bring
/// neighbouring faces together without renumbering or dropping any vertices.
pub(in crate::vat) fn group_faces(mesh: &mut Mesh, mounted: bool) {
    if mesh.primitive_topology() != bevy::mesh::PrimitiveTopology::TriangleList {
        return;
    }
    let count = mesh.count_vertices();
    let Some(indices) = mesh.indices_mut() else {
        return;
    };
    let list: Vec<_> = indices.iter().collect();
    if list.iter().any(|&i| i >= count) {
        return;
    }
    let grouped = adjacent(&list, count, mounted);
    // Each index came from this same buffer, so it fits its original width.
    match indices {
        Indices::U16(buf) => buf.iter_mut().zip(grouped).for_each(|(i, v)| *i = v as u16),
        Indices::U32(buf) => buf.iter_mut().zip(grouped).for_each(|(i, v)| *i = v as u32),
    }
}

pub(super) fn referenced(mesh: &mut Mesh) {
    if let Some(compact) = mesh.indices().and_then(|indices| gathered(mesh, indices)) {
        *mesh = compact;
    }
}

/// Build a tier directly from the prepared VAT streams. The source has no
/// skin, morph targets or compressed positions (see vat_mesh). Do not
/// clone all near vertices and faces just to throw most of them away.
pub(in crate::vat) fn gathered(mesh: &Mesh, indices: &Indices) -> Option<Mesh> {
    remapped(mesh, indices, true)
}

/// Walk the existing near draw exactly once; never change winding, face
/// order, seam membership or animation identifiers. Far LODs already do
/// this while gathering their vertices from the original near attributes.
pub(super) fn first_use(mesh: &mut Mesh) {
    if let Some(compact) = mesh
        .indices()
        .and_then(|indices| remapped(mesh, indices, false))
    {
        *mesh = compact;
    }
}

fn remapped(mesh: &Mesh, indices: &Indices, regroup: bool) -> Option<Mesh> {
    let count = mesh.count_vertices();
    if count > 65536 || indices.is_empty() || mesh.attributes().any(|(_, v)| v.len() != count) {
        return None;
    }
    let list: Vec<_> = indices.iter().collect();
    if list.iter().any(|&v| v >= count) {
        return None;
    }
    let mut remap = vec![None; count];
    let mut order = Vec::with_capacity(count);
    let mut compact = Vec::with_capacity(indices.len());
    let grouped =
        if regroup && mesh.primitive_topology() == bevy::mesh::PrimitiveTopology::TriangleList {
            adjacent(&list, count, false)
        } else {
            list
        };
    for i in grouped {
        let index = remap[i].get_or_insert_with(|| {
            let next = order.len() as u16;
            order.push(i);
            next
        });
        compact.push(*index);
    }
    fn gather<T: Copy>(v: &[T], order: &[usize]) -> Vec<T> {
        order.iter().map(|&i| v[i]).collect()
    }
    let mut result = Mesh::new(mesh.primitive_topology(), mesh.asset_usage);
    result.enable_raytracing = mesh.enable_raytracing;
    for (attribute, values) in mesh.attributes() {
        let values = match values {
            V::Float32x2(v) => V::Float32x2(gather(v, &order)),
            V::Float32x3(v) => V::Float32x3(gather(v, &order)),
            V::Float32x4(v) => V::Float32x4(gather(v, &order)),
            V::Uint32(v) => V::Uint32(gather(v, &order)),
            V::Uint8x4(v) => V::Uint8x4(gather(v, &order)),
            V::Unorm8x4(v) => V::Unorm8x4(gather(v, &order)),
            V::Uint32x4(v) => V::Uint32x4(gather(v, &order)),
            _ => return None,
        };
        result.insert_attribute(*attribute, values);
    }
    Some(result.with_inserted_indices(Indices::U16(compact)))
}

// Walk one connected patch at a time. Adjacent faces can then reuse the
// expensive animated vertex within a GPU batch. No sorting by position:
// a coincident seam with a different normal or VAT track is a separate
// vertex. Build the incidence list once in flat storage, not per vertex.
fn adjacent(list: &[usize], count: usize, mounted: bool) -> Vec<usize> {
    let (faces, tail) = list.as_chunks::<3>();
    if !tail.is_empty() || faces.len() < 32 {
        return list.to_vec();
    }
    let mut start = vec![0; count + 1];
    for &i in list {
        start[i] += 1;
    }
    let mut sum = 0;
    for offset in &mut start {
        sum += *offset;
        *offset = sum;
    }
    let mut incident = vec![0; list.len()];
    for (f, face) in faces.iter().enumerate().rev() {
        for &i in face {
            start[i] -= 1;
            incident[start[i]] = f;
        }
    }

    if mounted {
        return cache::fans(faces, &start, &incident);
    }
    let mut used = vec![false; faces.len()];
    let mut queued = vec![false; count];
    let mut queue = std::collections::VecDeque::new();
    let mut output = Vec::with_capacity(list.len());
    for &seed in list {
        if queued[seed] {
            continue;
        }
        queued[seed] = true;
        queue.push_back(seed);
        while let Some(i) = queue.pop_front() {
            for &f in &incident[start[i]..start[i + 1]] {
                if used[f] {
                    continue;
                }
                used[f] = true;
                output.extend(faces[f]);
                for v in faces[f] {
                    if !queued[v] {
                        queued[v] = true;
                        queue.push_back(v);
                    }
                }
            }
        }
    }
    output
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::{ATTRIBUTE_VAT_ID, sculpt, stride};
    use bevy::{asset::RenderAssetUsages, mesh::PrimitiveTopology};

    #[test]
    fn close_stream_keeps_exact_triangle_and_seam_order() {
        let list: Vec<u32> = (0u32..26)
            .flat_map(|i| [54, i + 1, i, 55, 27 + i, 28 + i])
            .collect();
        let ids: Vec<u32> = (0u32..56).map(|i| 0xa100_0000 | (i / 2)).collect();
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(ATTRIBUTE_VAT_ID, ids.clone())
        .with_inserted_attribute(
            Mesh::ATTRIBUTE_UV_0,
            (0..56).map(|i| [i as f32, 0.]).collect::<Vec<_>>(),
        )
        .with_inserted_indices(Indices::U32(list.clone()));
        first_use(&mut mesh);
        let Some(V::Uint32(new_ids)) = mesh.attribute(ATTRIBUTE_VAT_ID) else {
            panic!()
        };
        let Some(V::Float32x2(uv)) = mesh.attribute(Mesh::ATTRIBUTE_UV_0) else {
            panic!()
        };
        let Some(Indices::U16(indices)) = mesh.indices() else {
            panic!()
        };
        assert_eq!(indices.len(), list.len());
        assert_eq!(indices[..6], [0, 1, 2, 3, 4, 5]);
        for (&i, &source) in indices.iter().zip(&list) {
            assert_eq!(new_ids[i as usize], ids[source as usize]);
            assert_eq!(uv[i as usize], [source as f32, 0.]);
        }
    }

    #[test]
    fn close_faces_reuse_vertices_without_changing_lod_source() {
        // Two interleaved fans, with the second outside the u16 range.
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(ATTRIBUTE_VAT_ID, (0..65562u32).collect::<Vec<_>>());
        let mut list = Vec::new();
        for i in 1..=24 {
            list.extend([0, i, i + 1, 65536, 65536 + i, 65537 + i]);
        }
        mesh.insert_indices(Indices::U32(list.clone()));
        group_faces(&mut mesh, true);
        let Some(Indices::U32(grouped)) = mesh.indices() else {
            panic!("expected original index width");
        };
        assert!(grouped[..72].iter().all(|&i| i < 65536));
        let mut faces = grouped.as_chunks::<3>().0.to_vec();
        let mut original = list.as_chunks::<3>().0.to_vec();
        faces.sort_unstable();
        original.sort_unstable();
        assert_eq!(faces, original);
        assert_eq!(mesh.count_vertices(), 65562);
    }

    #[test]
    fn interleaved_islands_regroup_without_flipping_or_losing_faces() {
        let mut list = Vec::new();
        for i in 0..24 {
            list.extend([0, i + 1, i + 2, 32, i + 34, i + 33]);
        }
        list.extend([0, 1, 2, 0, 1, 1]);
        let grouped = adjacent(&list, 64, false);
        assert!(grouped[..26 * 3].iter().all(|&i| i < 32));
        let sorted = |v: &[usize]| {
            let mut tris = v.as_chunks::<3>().0.to_vec();
            tris.sort_unstable();
            tris
        };
        assert_eq!(sorted(&list), sorted(&grouped));
    }

    #[test]
    fn shared_edges_keep_tracks_flex_masks_and_cover_in_lockstep() {
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(ATTRIBUTE_VAT_ID, vec![60u32, 61, 62, 0x9100003f, 64])
        .with_inserted_attribute(stride::MASK, V::Uint8x4((0..5).map(|i| [i; 4]).collect()))
        .with_inserted_attribute(
            sculpt::FORM,
            V::Uint32x4((0..5).map(|i| [0, 0, 0, i << 16]).collect()),
        )
        .with_inserted_indices(Indices::U32(vec![3, 2, 0, 2, 3, 4]));
        referenced(&mut mesh);
        assert_eq!(mesh.indices(), Some(&Indices::U16(vec![0, 1, 2, 1, 0, 3])));
        assert_eq!(
            mesh.attribute(ATTRIBUTE_VAT_ID),
            Some(&V::Uint32(vec![0x9100003f, 62, 60, 64]))
        );
        assert_eq!(
            mesh.attribute(stride::MASK),
            Some(&V::Uint8x4(vec![[3; 4], [2; 4], [0; 4], [4; 4]]))
        );
        let Some(V::Uint32x4(contact)) = mesh.attribute(sculpt::FORM) else {
            panic!()
        };
        assert_eq!(contact[0], [0, 0, 0, 3 << 16]);
    }
}
