//! Bevy 0.20 rounds small index allocations up to whole slots. Its
//! dedicated path maps exactly len bytes at creation. An odd number
//! of u16 indices would create an invalid buffer (e.g. a triangulated cap).
//! Widen only the extracted copy. Never append a fake triangle, change
//! CPU collision data, or force all the small draws to use wide indices.
use bevy::{
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
    render::{
        mesh::{RenderMesh, allocator::MeshAllocatorSettings},
        render_asset::ExtractedAssets,
    },
};

pub(super) fn prepare(
    settings: Res<MeshAllocatorSettings>,
    mut uploads: ResMut<ExtractedAssets<RenderMesh>>,
) {
    let threshold = settings.large_threshold.min(settings.max_slab_size);
    for (_, mesh) in &mut uploads.extracted {
        let topology = mesh.primitive_topology();
        if let Some(indices) = mesh.indices_mut() {
            align(indices, topology, threshold);
        }
    }
}

fn align(indices: &mut Indices, topology: PrimitiveTopology, threshold: u64) {
    let Indices::U16(narrow) = indices else {
        return;
    };
    let len = narrow.len() as u64;
    if len.is_multiple_of(2) || (len * 2).next_multiple_of(4) < threshold {
        return;
    }
    let strip = matches!(
        topology,
        PrimitiveTopology::TriangleStrip | PrimitiveTopology::LineStrip
    );
    *indices = Indices::U32(
        narrow
            .iter()
            .map(|&i| {
                if strip && i == u16::MAX {
                    u32::MAX
                } else {
                    u32::from(i)
                }
            })
            .collect(),
    );
}

#[test]
fn only_an_odd_dedicated_upload_changes_and_strip_restarts_survive() {
    use PrimitiveTopology::*;
    let narrow = || Indices::U16(vec![3, u16::MAX, 7]);
    let mut small = narrow();
    align(&mut small, TriangleList, 9);
    assert!(matches!(small, Indices::U16(_)));
    let mut wide = narrow();
    align(&mut wide, TriangleList, 8);
    assert!(matches!(wide,Indices::U32(ref v) if v==&[3,65535,7]));
    let mut strip = narrow();
    align(&mut strip, TriangleStrip, 8);
    assert!(matches!(strip,Indices::U32(ref v) if v==&[3,u32::MAX,7]));
    let mut even = Indices::U16(vec![3, 2, 7, 3, 7, 8]);
    align(&mut even, TriangleList, 8);
    assert!(matches!(even, Indices::U16(_)));
}
