//! Round the longest chords of curved panels. A new edge knot has two
//! source tracks; UV boundaries, sharp creases, grips and soles stay intact.
use super::*;

#[derive(Clone, Copy)]
struct Knot {
    ends: [usize; 2],
    normal: Vec3,
    point: Vec3,
    form: [u32; 4],
}

fn candidate(p: Vec3, q: Vec3, a: Vec3, b: Vec3) -> Option<Vec3> {
    // Cubic Hermite midpoint with both tangent vectors projected into
    // their respective tangent planes. Reject grazing slivers and folds.
    let d = q - p;
    let len = d.length();
    if !(0.014..0.135).contains(&len) || !(0.32..0.96).contains(&a.dot(b)) {
        return None;
    }
    let (l, r) = (a.dot(d), b.dot(d));
    if l * r > 0. || l.abs().max(r.abs()) > 0.72 * len {
        return None;
    }
    let arc = (b * r - a * l) * 0.105;
    (arc.length_squared() > 0.00085_f32.powi(2)).then(|| arc.clamp_length_max(0.0045))
}

fn split(out: &mut Vec<u32>, tri: [u32; 3], edges: [Option<u32>; 3]) {
    let [a, b, c] = tri;
    match edges {
        [None, None, None] => out.extend(tri),
        [Some(x), Some(y), Some(z)] => out.extend([a, x, z, x, b, y, z, y, c, x, y, z]),
        _ => {
            // Rotate to the first split after a whole edge.
            for k in 0..3 {
                if let Some(x) = edges[k]
                    && edges[(k + 2) % 3].is_none()
                {
                    let [a, b, c] = [k, (k + 1) % 3, (k + 2) % 3].map(|i| tri[i]);
                    if let Some(y) = edges[(k + 1) % 3] {
                        out.extend([a, x, c, x, y, c, x, b, y]);
                    } else {
                        out.extend([a, x, c, x, b, c]);
                    }
                    break;
                }
            }
        }
    }
}

pub(super) fn round(
    rig: &Rig<'_>,
    frames: &[Option<Basis>],
    offset: u32,
    mesh: &mut Mesh,
    stream: &mut Vec<[u32; 4]>,
) {
    let (
        Some(V::Float32x3(points)),
        Some(V::Uint8x4(masks)),
        Some(V::Uint32(ids)),
        Some(V::Float32x4(colours)),
        Some(indices),
    ) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(stride::MASK),
        mesh.attribute(ATTRIBUTE_VAT_ID),
        mesh.attribute(Mesh::ATTRIBUTE_COLOR),
        mesh.indices(),
    )
    else {
        return;
    };
    let start = points.len();
    let mut edges =
        HashMap::<[usize; 2], (u8, Option<u32>, f32)>::with_capacity(rig.indices.len() / 2);
    let links = |tri: &[u32]| {
        [0, 1, 2].map(|k| {
            let (a, b) = (tri[k] as usize, tri[(k + 1) % 3] as usize);
            [a.min(b), a.max(b)]
        })
    };
    let mut knots = Vec::new();
    for tri in rig.indices.as_chunks::<3>().0 {
        // Bound sag by the shortest altitude on BOTH sides. A trim strip
        // can be much thinner than the arc suggested by its normals.
        let [a, b, c] = [0, 1, 2].map(|k| Vec3::from(points[tri[k] as usize]));
        let longest = a
            .distance_squared(b)
            .max(b.distance_squared(c))
            .max(c.distance_squared(a));
        let safe = 0.115 * (b - a).cross(c - a).length() / longest.sqrt().max(1e-6);
        for edge in links(tri) {
            let entry = edges.entry(edge).or_insert((0, None, safe));
            entry.2 = entry.2.min(safe);
            entry.0 = entry.0.saturating_add(1);
            if entry.0 != 2 {
                continue;
            }
            let [i, j] = edge;
            if (stream[i][0] | stream[j][0]) == 0
                || (ids[i] | ids[j]) >> 24 != 0
                || colours[i][0] != colours[j][0]
                || masks[i][3].abs_diff(masks[j][3]) > 40
                || (masks[i][..2] == [255, 255]) != (masks[j][..2] == [255, 255])
            {
                continue;
            }
            let [p, q] = edge.map(|k| Vec3::from(points[k]));
            if p.y.min(q.y) < 0.025
                || Vec2::from(rig.uv[i]).distance_squared(rig.uv[j].into()) > 0.25
            {
                continue;
            }
            let [a, b] = edge.map(|k| Vec3::from(rig.normals[k]));
            let Some(arc) = candidate(p, q, a, b) else {
                continue;
            };
            let [left, right] = edge.map(|k| rig.joint(k));
            let Some(frame) = frames[if left.1 >= right.1 { left.0 } else { right.0 }] else {
                continue;
            };
            let rest = (Vec3::from(rig.positions[i]) + Vec3::from(rig.positions[j])) * 0.5;
            if entry.2 < 0.00045 {
                continue;
            }
            let point = (p + q) * 0.5 + arc.clamp_length_max(entry.2);
            let form = frame.encode(point - rest, offset + j as u32);
            entry.1 = Some((start + knots.len()) as u32);
            knots.push(Knot {
                ends: edge,
                normal: (a + b).normalize(),
                point,
                form,
            });
        }
    }
    if knots.is_empty() {
        return;
    }
    let mut tris = Vec::with_capacity(indices.len() + 6 * knots.len());
    for tri in rig.indices.as_chunks::<3>().0 {
        split(
            &mut tris,
            [tri[0], tri[1], tri[2]],
            links(tri).map(|e| edges[&e].1),
        );
    }
    // Existing fittings follow the original faces and don't get subdivided.
    tris.extend(indices.iter().skip(rig.indices.len()).map(|i| i as u32));
    macro_rules! append {
        ($attr:expr,$ty:ident,$op:expr) => {
            if let Some(V::$ty(dst)) = mesh.attribute_mut($attr) {
                for &k in &knots {
                    let [a, b] = k.ends.map(|i| dst[i]);
                    dst.push(($op)(k, a, b));
                }
            }
        };
    }
    append!(Mesh::ATTRIBUTE_POSITION, Float32x3, |k: Knot, _, _| k
        .point
        .to_array());
    append!(Mesh::ATTRIBUTE_NORMAL, Float32x3, |k: Knot, _, _| k
        .normal
        .to_array());
    let uv = |_: Knot, a: [f32; 2], b: [f32; 2]| Vec2::from(a).midpoint(b.into()).to_array();
    append!(Mesh::ATTRIBUTE_UV_0, Float32x2, uv);
    append!(Mesh::ATTRIBUTE_UV_1, Float32x2, uv);
    append!(Mesh::ATTRIBUTE_TANGENT, Float32x4, |_, a, _| a);
    append!(Mesh::ATTRIBUTE_COLOR, Float32x4, |_, a, _| a);
    append!(ATTRIBUTE_VAT_ID, Uint32, |_, a, _| a);
    append!(stride::MASK, Uint8x4, |_, a: [u8; 4], b: [u8; 4]| {
        std::array::from_fn(|i| a[i].midpoint(b[i]))
    });
    stream.extend(knots.iter().map(|k| k.form));
    mesh.insert_indices(Indices::U32(tris));
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_edge_pattern_keeps_area_and_winding() {
        let pts = [
            Vec2::ZERO,
            Vec2::X,
            Vec2::Y,
            Vec2::X * 0.5,
            Vec2::splat(0.5),
            Vec2::Y * 0.5,
        ];
        for bits in 0u32..8 {
            let mut tris = Vec::new();
            split(
                &mut tris,
                [0, 1, 2],
                [0, 1, 2].map(|i| (bits & (1 << i) != 0).then_some(i + 3)),
            );
            assert_eq!(tris.len(), 3 + 3 * bits.count_ones() as usize);
            let mut sum = 0.;
            for t in tris.as_chunks::<3>().0 {
                let [a, b, c] = [0, 1, 2].map(|i| pts[t[i] as usize]);
                let area = (b - a).perp_dot(c - a);
                assert!(area > 0.);
                sum += area;
            }
            assert_eq!(sum, 1.);
        }
    }
}
