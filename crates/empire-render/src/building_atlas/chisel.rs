//! Fit solid joinery to the settled faces of a Ford building. Work once per
//! shared mesh, not per instance. The exporter splits every polygon at UV
//! seams, so roof adjacency is by position, never by vertex index.
mod stock;

use bevy::{
    mesh::{PrimitiveTopology, VertexAttributeValues::*},
    prelude::*,
};
use std::collections::BTreeMap;
use stock::{Parts, Section};

#[derive(Clone, Copy)]
struct Edge {
    a: Vec3,
    b: Vec3,
    normal: Vec3,
    rise: f32,
}

impl Edge {
    fn dress(self, neighbour: Option<Self>, parts: &mut Parts) {
        let Self { a, b, normal, rise } = self;
        let along = b - a;
        let length = along.length();
        let steps = |pitch: f32| (length / pitch).round().max(1.) as usize;
        let side = Vec3::Y.cross(along).normalize();
        if let Some(other) = neighbour {
            // Only the shared crest between two opposing pitches. The
            // many diagonal and horizontal seams in one slope stay bare.
            if rise >= -0.04 || other.rise >= -0.04 || normal.xz().dot(other.normal.xz()) > -0.10 {
                return;
            }
            // Half-round tiles lap like cups. The wider end covers the
            // neck of its neighbour, leaving a narrow dark reveal.
            let n = steps(0.235);
            for i in 0..n {
                let start = a.lerp(b, i as f32 / n as f32);
                let end = a.lerp(b, (i + 1) as f32 / n as f32);
                let scale = 1. + 0.046 * grain(start);
                parts.add(Section {
                    start: start - along.normalize() * 0.009,
                    end: end + along.normalize() * 0.007,
                    side,
                    profile: &[
                        (-0.090, -0.031),
                        (-0.081, 0.030),
                        (-0.041, 0.072),
                        (0., 0.082),
                        (0.041, 0.072),
                        (0.081, 0.030),
                        (0.090, -0.031),
                    ],
                    scales: [scale * 0.86, scale * 1.10],
                    dye: 8,
                    light: 0.84 + 0.10 * grain(end),
                });
            }
            return;
        }

        // Open lower edges only, including the inner ring of the market.
        let out = -side;
        if rise <= 0.036 || out.dot(normal) < 0.14 {
            return;
        }
        let n = steps(0.30);
        let pitch = (out.dot(normal) / normal.y).min(0.86);
        for i in 0..n {
            let mid = a.lerp(b, (i as f32 + 0.5) / n as f32);
            let cut = grain(mid);
            // A sloped seat mortised into the soffit and a chamfered
            // end below the fascia. Shorten rather than cross a plot edge.
            for projection in [0.106 + 0.012 * cut, 0.041, 0.007] {
                let axis = out - Vec3::Y * (pitch * 0.74);
                let seat = mid - Vec3::Y * 0.089;
                if parts.add(Section {
                    start: seat - axis * 0.144,
                    end: seat + axis * projection,
                    side: Vec3::Y.cross(out),
                    profile: &[
                        (-0.048, -0.026),
                        (-0.048, 0.051),
                        (0.048, 0.051),
                        (0.048, -0.026),
                        (0.024, -0.050),
                        (-0.024, -0.050),
                    ],
                    scales: [1., 0.91 + cut * 0.05],
                    dye: 2,
                    light: 0.78 + 0.10 * cut,
                }) {
                    break;
                }
            }
        }
    }
}

fn grain(p: Vec3) -> f32 {
    p.dot(Vec3::new(13.19, 11.7, 17.87)).sin()
}

fn bounds(points: &[[f32; 3]]) -> (Vec3, Vec3) {
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = -lo;
    for &p in points {
        lo = lo.min(Vec3::from(p));
        hi = hi.max(Vec3::from(p));
    }
    (lo, hi)
}

fn sill(parts: &mut Parts, recess: &[[f32; 3]], pane: &[[f32; 3]]) {
    let (lo, hi) = bounds(pane);
    let (back, front) = bounds(recess);
    let mut seat = (lo + hi) * 0.5;
    let size = hi - lo;
    let width = size.xz().max_element();
    // The shade box projects a little beyond its tar backing. Use this
    // offset rather than the building origin: courts have inward windows.
    let reveal = (seat - (back + front) * 0.5).with_y(0.);
    if !(0.25..0.69).contains(&width)
        || !(0.35..0.86).contains(&size.y)
        || size.xz().min_element() > 0.020
        || !(0.012..0.029).contains(&reveal.length())
    {
        return;
    }
    let out = reveal.normalize();
    seat += out * (0.5 * size.xz().min_element());
    seat.y = lo.y - 0.021;
    let axis = out.cross(Vec3::Y);
    let span = axis * (width * 0.5 + 0.077);
    // Pitched weatherboard rests on two short triangular consoles.
    if !parts.add(Section {
        start: seat - span,
        end: seat + span,
        side: out,
        profile: &[
            (-0.03, 0.017),
            (0.096, 0.002),
            (0.096, -0.026),
            (0.075, -0.043),
            (-0.03, -0.043),
        ],
        scales: [1., 1.],
        dye: 3,
        light: 0.86,
    }) {
        return;
    }
    for offset in [-0.40, 0.40] {
        let foot = seat + axis * (offset * width);
        parts.add(Section {
            start: foot - axis * 0.032,
            end: foot + axis * 0.032,
            side: out,
            profile: &[
                (-0.036, -0.033),
                (0.068, -0.033),
                (0.068, -0.059),
                (-0.010, -0.143),
                (-0.036, -0.143),
            ],
            scales: [1., 1.],
            dye: 2,
            light: 0.70,
        });
    }
}

pub(super) fn fit(mesh: &mut Mesh) {
    // UV1 is our own arris channel. A second ready event must not add
    // another layer. Preserve unknown or animated layouts verbatim.
    if mesh.contains_attribute(Mesh::ATTRIBUTE_UV_1)
        || mesh.has_morph_targets()
        || mesh.primitive_topology() != PrimitiveTopology::TriangleList
    {
        return;
    }
    super::arris::mark(mesh);
    let (
        Some(Float32x3(p)),
        Some(Float32x3(normals)),
        Some(Float32x2(uv)),
        Some(Float32x4(_)),
        Some(Float32x4(_)),
        Some(Float32x2(_)),
        Some(indices),
    ) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
        mesh.attribute(Mesh::ATTRIBUTE_UV_0),
        mesh.attribute(Mesh::ATTRIBUTE_TANGENT),
        mesh.attribute(Mesh::ATTRIBUTE_COLOR),
        mesh.attribute(Mesh::ATTRIBUTE_UV_1),
        mesh.indices(),
    )
    else {
        return;
    };
    if mesh.attributes().count() != 6 || mesh.attributes().any(|(_, v)| v.len() != p.len()) {
        return;
    }
    let mut parts = Parts::new(p);
    let mut edges = BTreeMap::<_, Vec<Edge>>::new();
    let swatch = |[u, v]: [f32; 2]| (u * 6.) as u32 + (v * 6.) as u32 * 6;
    // aegis_dyers_craft.window emits two boxes with six private quads
    // each. Check both whole blocks; a shade face alone may be a flue.
    const BOX: usize = 24;
    for i in BOX..p.len().saturating_sub(BOX - 1) {
        if swatch(uv[i]) == 0
            && swatch(uv[i - 1]) == 1
            && uv[i - BOX..i].iter().all(|&v| swatch(v) == 1)
            && uv[i..i + BOX].iter().all(|&v| swatch(v) == 0)
        {
            sill(&mut parts, &p[i - BOX..i], &p[i..i + BOX]);
        }
    }
    {
        let mut iter = indices.iter();
        while let (Some(i), Some(j), Some(k)) = (iter.next(), iter.next(), iter.next()) {
            if i.max(j).max(k) >= p.len() {
                return;
            }
            let dye = swatch(uv[i]);
            let n = Vec3::from(normals[i]);
            if !matches!(dye, 9 | 20 | 25 | 26) || !(0.30..0.995).contains(&n.y) {
                continue;
            }
            let mut face = [i, j, k].map(|index| Vec3::from(p[index]));
            if face.iter().any(|v| v.y < 0.81) {
                continue;
            }
            for _ in 0..3 {
                let [a, b, c] = face;
                face.rotate_left(1);
                let delta = b - a;
                let len = delta.length();
                if !(0.12..=6.).contains(&len) || delta.y.abs() > len * 0.244 {
                    continue;
                }
                let mut key = [a, b].map(|v| v.to_array().map(|x| (x + 0.).to_bits()));
                key.sort_unstable();
                edges.entry(key).or_default().push(Edge {
                    a,
                    b,
                    normal: n,
                    rise: c.y - (a.y + b.y) * 0.5,
                });
            }
        }
    }
    for group in edges.values() {
        match group.as_slice() {
            [e] => e.dress(None, &mut parts),
            [e, other] => e.dress(Some(*other), &mut parts),
            _ => {}
        }
    }
    parts.append(mesh);
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::Indices;

    #[test]
    fn split_roof_gets_one_crest_and_two_tails_without_rewriting_the_shell() {
        // Two slopes with distinct loops at their common ridge, bounded
        // by two more vertices representing a wide base and a tall flue.
        let p = vec![
            [-0.12, 2., 0.],
            [0.12, 2., 0.],
            [0.12, 1., -1.],
            [-0.12, 1., -1.],
            [0.12, 2., 0.],
            [-0.12, 2., 0.],
            [-0.12, 1., 1.],
            [0.12, 1., 1.],
            [-1., 0., -1.5],
            [1., 3., 1.5],
        ];
        let mut n = vec![[0., 0.7, -0.7]; 10];
        n[4..8].fill([0., 0.7, 0.7]);
        let source = vec![0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7];
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, p.clone())
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, n)
            .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, vec![[1., 0., 0., 1.]; 10])
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![[1.; 4]; 10])
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0.58, 0.25]; 10])
            .with_inserted_indices(Indices::U16(source.clone()));
        fit(&mut mesh);
        let len = mesh.count_vertices();
        fit(&mut mesh);
        assert_eq!(mesh.count_vertices(), len);
        assert!(mesh.attributes().all(|(_, v)| v.len() == len));
        let Some(Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
            panic!()
        };
        let Some(Float32x3(normals)) = mesh.attribute(Mesh::ATTRIBUTE_NORMAL) else {
            panic!()
        };
        assert_eq!(&points[..p.len()], p.as_slice());
        assert_eq!(bounds(points), bounds(&p));
        let idx: Vec<_> = mesh.indices().unwrap().iter().collect();
        assert_eq!(idx.len(), source.len() + 3 * (24 + 2 * 20));
        for tri in idx[source.len()..].as_chunks::<3>().0 {
            let [a, b, c] = [tri[0], tri[1], tri[2]].map(|i| Vec3::from(points[i]));
            assert!(
                (b - a)
                    .cross(c - a)
                    .normalize()
                    .dot(Vec3::from(normals[tri[0]]))
                    > 0.999
            );
        }
    }
}
