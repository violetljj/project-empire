//! Two fixed topologies, one private mesh per effect batch. Only grow the
//! index prefix when a new puff or ribbon appears. The two vertex sets trade
//! places so the producer can refill yesterday's allocation next frame.
use bevy::mesh::{Indices, VertexAttributeValues as V};
use bevy::prelude::*;

const FAN: [u32; 24] = [
    0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5, 0, 5, 6, 0, 6, 7, 0, 7, 8, 0, 8, 1,
];
const RIBBON: [u32; 6] = [0, 1, 2, 1, 3, 2];

fn topology(mesh: &mut Mesh, vertices: usize, stride: usize, pattern: &[u32]) {
    debug_assert!(vertices.is_multiple_of(stride));
    if mesh.indices().is_none() {
        mesh.insert_indices(Indices::U16(Vec::new()));
    }
    let ix = mesh.indices_mut().expect("effect index buffer initialized");
    let pieces = vertices / stride;
    let end = pieces * pattern.len();
    match ix {
        Indices::U16(v) => v.truncate(end),
        Indices::U32(v) => v.truncate(end),
    }
    // Bevy promotes to U32 when the batch outgrows the short format.
    let first = ix.len() / pattern.len();
    ix.extend((first..pieces).flat_map(|i| pattern.iter().map(move |j| (i * stride) as u32 + j)));
}

pub(crate) fn upload(
    meshes: &mut Assets<Mesh>,
    handle: &Handle<Mesh>,
    positions: &mut Vec<[f32; 3]>,
    colours: &mut Vec<[f32; 4]>,
    uv: Option<&mut Vec<[f32; 2]>>,
) {
    let mesh = meshes.get(handle).expect("live effect mesh");
    let n = positions.len();
    debug_assert_eq!(n, colours.len());
    // Check before get_mut: a Modified event alone triggers extraction,
    // packing and upload even for a stationary contact or paused spark.
    if matches!(mesh.attribute(Mesh::ATTRIBUTE_POSITION), Some(V::Float32x3(v)) if v == positions)
        && matches!(mesh.attribute(Mesh::ATTRIBUTE_COLOR), Some(V::Float32x4(v)) if v == colours)
        && uv.as_ref().is_none_or(
            |u| matches!(mesh.attribute(Mesh::ATTRIBUTE_UV_0), Some(V::Float32x2(v)) if v == *u),
        )
    {
        positions.clear();
        colours.clear();
        if let Some(u) = uv {
            u.clear();
        }
        return;
    }
    let mut mesh = meshes.get_mut(handle).expect("live effect mesh");
    if let Some(u) = uv {
        debug_assert_eq!(n, u.len());
        topology(&mut mesh, n, 9, &FAN);
        if let Some(V::Float32x3(v)) = mesh.attribute_mut(Mesh::ATTRIBUTE_NORMAL) {
            v.resize(n, [0., 1., 0.]);
        } else {
            mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; n]);
        }
        if let Some(V::Float32x2(v)) = mesh.attribute_mut(Mesh::ATTRIBUTE_UV_0) {
            std::mem::swap(v, u);
            u.clear();
        } else {
            mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, std::mem::take(u));
        }
    } else {
        topology(&mut mesh, n, 4, &RIBBON);
    }
    if let Some(V::Float32x3(v)) = mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION) {
        std::mem::swap(v, positions);
        positions.clear();
    } else {
        mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, std::mem::take(positions));
    }
    if let Some(V::Float32x4(v)) = mesh.attribute_mut(Mesh::ATTRIBUTE_COLOR) {
        std::mem::swap(v, colours);
        colours.clear();
    } else {
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, std::mem::take(colours));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::{asset::RenderAssetUsages, mesh::PrimitiveTopology};

    #[test]
    fn changes_in_count_uv_and_colour_survive_buffer_exchange() {
        let mut meshes = Assets::default();
        let handle = meshes.add(Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        ));
        let (mut p, mut c, mut u) = (Vec::new(), Vec::new(), Vec::new());
        for (fans, tint, seed) in [
            (2, 1., 0.),
            (2, 1., 0.),
            (2, 1., 2.),
            (2, 0., 2.),
            (1, 1., 0.),
            (3, 0., 1.),
        ] {
            let n = fans * 9;
            p.resize(n, [1.; 3]);
            u.resize(n, [seed; 2]);
            c.resize(n, [tint; 4]);
            upload(&mut meshes, &handle, &mut p, &mut c, Some(&mut u));
            assert!(p.is_empty() && u.is_empty() && c.is_empty());
            let mesh = meshes.get(&handle).expect("live");
            assert_eq!(
                mesh.attribute(Mesh::ATTRIBUTE_COLOR),
                Some(&V::Float32x4(vec![[tint; 4]; n]))
            );
            assert_eq!(
                mesh.attribute(Mesh::ATTRIBUTE_UV_0),
                Some(&V::Float32x2(vec![[seed; 2]; n]))
            );
            assert_eq!(
                mesh.attribute(Mesh::ATTRIBUTE_NORMAL)
                    .expect("effect stream")
                    .len(),
                n
            );
            let expected = (0..n)
                .step_by(9)
                .flat_map(|v| (0..8).flat_map(move |i| [v, v + 1 + i, v + 1 + (i + 1) % 8]));
            assert!(mesh.indices().expect("effect stream").iter().eq(expected));
        }
    }

    #[test]
    fn ribbons_cross_the_short_index_boundary_and_shrink_back() {
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        );
        for n in [4, 65540, 8] {
            topology(&mut mesh, n, 4, &RIBBON);
            assert!(
                mesh.indices()
                    .expect("effect stream")
                    .iter()
                    .eq((0..n)
                        .step_by(4)
                        .flat_map(|v| [v, v + 1, v + 2, v + 1, v + 3, v + 2]))
            );
        }
    }
}
