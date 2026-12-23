//! Edge coordinates for the dry-material faces in ford_bake.py. Each
//! polygon has its own loops, with the U axis pointing down the timber.
//! Mark only rectangular quads. Never shade the triangulation diagonal,
//! a fan inside a round shield or a seam across a draped canopy.
use super::{Mesh, VertexAttributeValues};
use bevy::prelude::*;

pub(super) fn mark(mesh: &mut Mesh) {
    if mesh.contains_attribute(Mesh::ATTRIBUTE_UV_1) {
        return;
    }
    let (Some(VertexAttributeValues::Float32x2(uv)), Some(indices)) =
        (mesh.attribute(Mesh::ATTRIBUTE_UV_0), mesh.indices())
    else {
        return;
    };
    // Disconnected faces are contiguous and have private UV corners.
    // Only the two vertices on a diagonal appear twice in a quad.
    let mut faces = vec![0u8; uv.len()];
    for i in indices.iter() {
        let Some(hits) = faces.get_mut(i) else { return };
        *hits = hits.saturating_add(1);
    }
    let mut edges = vec![[0., 0.]; uv.len()];
    {
        let mut triangles = indices.iter();
        let mut first = 0;
        let mut last = 0;
        let mut count = 0;
        while let (Some(a), Some(b), Some(c)) =
            (triangles.next(), triangles.next(), triangles.next())
        {
            let hi = a.max(b).max(c);
            let lo = a.min(b).min(c);
            if count == 0 || lo > last || hi < first {
                first = lo;
                last = hi;
                count = 1;
                continue;
            }
            first = first.min(lo);
            last = last.max(hi);
            count += 1;
            if count != 2
                || last - first != 3
                || faces[first..=last]
                    .iter()
                    .copied()
                    .map(u32::from)
                    .sum::<u32>()
                    != 6
            {
                continue;
            }
            let quad = &uv[first..=last];
            let (min, max) = quad
                .iter()
                .map(|&v| Vec2::from(v))
                .fold((Vec2::ONE, Vec2::ZERO), |(lo, hi), p| {
                    (lo.min(p), hi.max(p))
                });
            let size = max - min;
            if size.min_element() < 1e-5 {
                continue;
            }
            let corners =
                std::array::from_fn::<_, 4, _>(|i| ((Vec2::from(quad[i]) - min) / size) * 2. - 1.);
            if corners.iter().all(|v| v.abs().min_element() > 0.98) {
                edges[first..=last].copy_from_slice(&corners.map(|v| v.to_array()));
            }
        }
    }
    mesh.insert_attribute(Mesh::ATTRIBUTE_UV_1, edges);
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::{Indices, PrimitiveTopology};
    #[test]
    fn a_diagonal_is_not_a_board_edge_and_a_triangle_is_not_a_board() {
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(
                Mesh::ATTRIBUTE_UV_0,
                vec![
                    [0.1, 0.2],
                    [0.1, 0.1],
                    [0.3, 0.1],
                    [0.3, 0.2],
                    [0., 0.],
                    [1., 0.],
                    [0., 1.],
                ],
            )
            .with_inserted_indices(Indices::U16(vec![0, 1, 2, 0, 2, 3, 4, 5, 6]));
        mark(&mut mesh);
        let Some(VertexAttributeValues::Float32x2(edges)) = mesh.attribute(Mesh::ATTRIBUTE_UV_1)
        else {
            panic!()
        };
        assert_eq!(edges[0], [-1., 1.]);
        assert_eq!(Vec2::from(edges[0]) + Vec2::from(edges[2]), Vec2::ZERO);
        assert_eq!(edges[4..], [[0.; 2]; 3]);
    }
}
