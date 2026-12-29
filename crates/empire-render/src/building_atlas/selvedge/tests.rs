use super::*;

fn gallery() -> Mesh {
    // One piece of unrelated joinery, two sewn gores, two UV islands per face.
    let mut p = vec![[-1., 0., -1.], [1., 2., 0.], [1., 1., 1.5]];
    let mut n = vec![[0., 0., 1.]; 3];
    let mut uv = vec![[0., 0.]; 3];
    let mut faces = vec![0, 1, 2];
    for bay in 0..2 {
        let x = bay as f32 * 0.16;
        let y = x + 0.16;
        let mut face = |points: &[[f32; 3]], front: bool| {
            for side in [1., -1.] {
                let start = p.len() as u16;
                for i in 0..points.len() {
                    let q = points[if side > 0. { i } else { points.len() - 1 - i }];
                    p.push(q);
                    n.push(if front {
                        [0., 0., side]
                    } else {
                        [0., side, 0.]
                    });
                    uv.push([
                        0.84 + q[0] * 0.1,
                        0.32 + (if front { -q[1] } else { q[2] }) * 0.1,
                    ]);
                    if i >= 2 {
                        let last = start + i as u16;
                        faces.extend([start, last - 1, last]);
                    }
                }
            }
        };
        for (a, b) in [(0., 0.53), (0.53, 1.)] {
            let edge = |x, z| [x, if z == 1. { 0.95 } else { 1.2 - 0.25 * z }, z];
            face(&[edge(x, a), edge(x, b), edge(y, b), edge(y, a)], false);
        }
        face(
            &[
                [x, 0.95, 1.],
                [x, 0.885, 1.014],
                [x + 0.08, 0.833, 1.015],
                [y, 0.885, 1.014],
                [y, 0.95, 1.],
            ],
            true,
        );
    }
    Mesh::new(PrimitiveTopology::TriangleList, default())
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![[0.9, 0.9, 0.9, 1.]; p.len()])
        .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, vec![[1., 0., 0., -1.]; p.len()])
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, p)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, n)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv.clone())
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, uv)
        .with_inserted_indices(Indices::U16(faces))
}

#[test]
fn shared_seam_and_rail_survive_new_fold_and_reversed_lining() {
    let mut mesh = gallery();
    let old = mesh.count_vertices();
    tailor(&mut mesh, Cut::Gallery, &[2], false);
    let now = mesh.count_vertices();
    assert!(now > old);
    assert!(matches!(mesh.indices(), Some(Indices::U16(_))));
    let Some(Float32x3(p)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
        panic!()
    };
    let Some(Float32x3(n)) = mesh.attribute(Mesh::ATTRIBUTE_NORMAL) else {
        panic!()
    };
    let Some(Float32x4(t)) = mesh.attribute(Mesh::ATTRIBUTE_TANGENT) else {
        panic!()
    };
    let indices: Vec<_> = mesh.indices().unwrap().iter().collect();
    assert_eq!(&indices[..3], &[0, 1, 2]);
    assert!(indices[3..].iter().all(|&i| i >= old && i < now));
    let copies = |q| p[old..].iter().filter(|&&point| point == q).count();
    assert_eq!(copies([0.16, 1.2, 0.]), 4);
    assert_eq!(copies([0.16, 0.95, 1.]), 8);
    for &[a, b, c] in indices[3..].as_chunks::<3>().0 {
        let v = Vec3::from(p[b]) - Vec3::from(p[a]);
        let w = Vec3::from(p[c]) - Vec3::from(p[a]);
        let normal = Vec3::from(n[a]);
        assert!(v.cross(w).dot(normal) > 0.);
        assert!(normal.dot(Vec4::from(t[a]).truncate()).abs() < 0.0001);
        assert_eq!(t[a][3].abs(), 1.);
    }
    tailor(&mut mesh, Cut::Gallery, &[2], false);
    assert_eq!(mesh.count_vertices(), now);
}

#[test]
fn missing_bay_or_shared_bracket_keeps_the_original_mesh() {
    let mut mesh = gallery();
    let old = mesh.count_vertices();
    tailor(&mut mesh, Cut::Gallery, &[3], false);
    assert_eq!(mesh.count_vertices(), old);
    mesh.indices_mut().unwrap().extend([0, 1, 3]);
    let count = mesh.indices().unwrap().len();
    tailor(&mut mesh, Cut::Gallery, &[2], false);
    assert_eq!(mesh.count_vertices(), old);
    assert_eq!(mesh.indices().unwrap().len(), count);
}

#[test]
fn the_two_layers_keep_the_same_diagonal_over_a_twist() {
    // With a twist of 0.08, opposite diagonals can cross at the centre
    // despite every corner having the required clearance.
    let mut p = Vec::new();
    let mut uv = Vec::new();
    for j in 0..4 {
        for i in 0..2 {
            for back in [false, true] {
                let mut loop_ = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)];
                if back {
                    loop_.reverse();
                }
                for (a, b) in loop_ {
                    let x = a as f32;
                    let z = b as f32;
                    let lift = if (a + b) % 2 == 0 { 0.08 } else { 0. };
                    let y = 2.16 + 0.17 * z + lift - if back { 0.022 } else { 0. };
                    p.push([x * 0.24, y, 1.3 - z * 0.19]);
                    let tile = if back {
                        Vec2::new(3., 0.)
                    } else {
                        Vec2::new(0., 2.)
                    };
                    uv.push(((tile + Vec2::new(0.2 + x * 0.16, 0.2 + z * 0.12)) / 6.).to_array());
                }
            }
        }
    }
    let shell = Shell {
        p: &p,
        n: &[[0., 1., 0.]; 64],
        uv: &uv,
        uv1: &[[0.; 2]; 64],
        dye: &[[1.; 4]; 64],
    };
    let mut cloth = Cloth::default();
    pavilion::sew(&mut cloth, &shell, &[0, 16, 32, 48]);
    let model = cloth.finish(&[[-1., 0., -1.], [1., 4., 2.]]).expect("sail");
    let Some(Float32x3(p)) = model.attribute(Mesh::ATTRIBUTE_POSITION) else {
        panic!()
    };
    let half = p.len() / 2;
    for (&[x, y, z], &[u, v, w]) in p[..half].iter().zip(&p[half..]) {
        assert_eq!([x, z], [u, w]);
        assert!((y - v - 0.022).abs() < 1e-5);
    }
    let faces: Vec<_> = model.indices().unwrap().iter().collect();
    let (front, back) = faces.split_at(faces.len() / 2);
    for (&[a, b, c], &[d, e, f]) in front.as_chunks::<3>().0.iter().zip(back.as_chunks::<3>().0) {
        assert_eq!([a + half, b + half, c + half], [d, f, e]);
    }
}
