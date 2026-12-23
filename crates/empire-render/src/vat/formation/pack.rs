//! Keep only the vertices a distant drawing can actually fetch. Reorder
//! the streams together by first use, never the animation track IDs they
//! contain. Derive the remap once per kind, not on each wheel gesture.
use bevy::mesh::{Indices, Mesh, VertexAttributeValues as V};

pub(super) fn referenced(mesh: &mut Mesh) {
    let count = mesh.count_vertices();
    let Some(indices) = mesh.indices() else {
        return;
    };
    if count > 65536
        || indices.is_empty()
        || mesh.attributes().any(|(_, v)| {
            v.len() != count
                || !matches!(
                    v,
                    V::Float32x2(_)
                        | V::Float32x3(_)
                        | V::Float32x4(_)
                        | V::Uint32(_)
                        | V::Uint8x4(_)
                        | V::Uint32x4(_)
                )
        })
    {
        return;
    }
    let list: Vec<_> = indices.iter().collect();
    if list.iter().any(|&v| v >= count) {
        return;
    }
    let mut remap = vec![None; count];
    let mut order = Vec::with_capacity(count);
    let mut compact = Vec::with_capacity(indices.len());
    let grouped = if mesh.primitive_topology() == bevy::mesh::PrimitiveTopology::TriangleList {
        adjacent(&list, count)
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
    fn gather<T: Copy>(v: &mut Vec<T>, order: &[usize]) {
        *v = order.iter().map(|&i| v[i]).collect();
    }
    for (_, values) in mesh.attributes_mut() {
        match values {
            V::Float32x2(v) => gather(v, &order),
            V::Float32x3(v) => gather(v, &order),
            V::Float32x4(v) => gather(v, &order),
            V::Uint32(v) => gather(v, &order),
            V::Uint8x4(v) => gather(v, &order),
            V::Uint32x4(v) => gather(v, &order),
            _ => unreachable!("stream layout checked above"),
        }
    }
    mesh.insert_indices(Indices::U16(compact));
}

// Walk one connected patch at a time. Adjacent faces can then reuse the
// expensive animated vertex within a GPU batch. No sorting by position:
// a coincident seam with a different normal or VAT track is a separate
// vertex. Build the incidence list once in flat storage, not per vertex.
fn adjacent(list: &[usize], count: usize) -> Vec<usize> {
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
    fn interleaved_islands_regroup_without_flipping_or_losing_faces() {
        let mut list = Vec::new();
        for i in 0..24 {
            list.extend([0, i + 1, i + 2, 32, i + 34, i + 33]);
        }
        list.extend([0, 1, 2, 0, 1, 1]);
        let grouped = adjacent(&list, 64);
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
