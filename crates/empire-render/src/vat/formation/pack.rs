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
    let mut remap = vec![None; count];
    let mut order = Vec::with_capacity(count);
    let mut compact = Vec::with_capacity(indices.len());
    for i in indices.iter() {
        let Some(slot) = remap.get_mut(i) else {
            return;
        };
        let index = slot.get_or_insert_with(|| {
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::{ATTRIBUTE_VAT_ID, sculpt, stride};
    use bevy::{asset::RenderAssetUsages, mesh::PrimitiveTopology};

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
