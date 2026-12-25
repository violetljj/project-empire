//! Local skylight occlusion on cached, still models. Orthographic depth
//! plates baked from five directions. Nothing allocated at draw time.
use bevy::mesh::VertexAttributeValues::{Float32x3, Float32x4};
use bevy::prelude::*;

pub(crate) fn bake(mesh: &mut Mesh) {
    let (Some(Float32x3(vertices)), Some(Float32x3(normals)), Some(indices)) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
        mesh.indices(),
    ) else {
        return;
    };
    if vertices.len() < 12 {
        return;
    }
    let points: Vec<_> = vertices.iter().copied().map(Vec3::from).collect();
    let mut light = vec![0.; points.len()];
    let mut plate = vec![f32::NEG_INFINITY; SIDE * SIDE];
    let mut projected = vec![Vec3::ZERO; points.len()];
    let faces: Vec<_> = indices.iter().collect();
    for dir in [Vec3::Y, Vec3::X, -Vec3::X, Vec3::Z, -Vec3::Z] {
        let up = (dir + Vec3::new(0.19, 0.69, 0.27)).normalize();
        let u = up.cross(Vec3::Y).normalize();
        let v = up.cross(u);
        let mut low = Vec3::splat(f32::INFINITY);
        let mut high = -low;
        for (q, p) in projected.iter_mut().zip(&points) {
            *q = Vec3::new(u.dot(*p), v.dot(*p), up.dot(*p));
            low = low.min(*q);
            high = high.max(*q);
        }
        let factor = (SIDE - 3) as f32 / (high - low).truncate().max_element().max(0.04);
        for q in &mut projected {
            *q = (*q - low) * factor + Vec3::ONE;
        }
        plate.fill(f32::NEG_INFINITY);
        for tri in faces.as_chunks::<3>().0 {
            fill(
                &mut plate,
                projected[tri[0]],
                projected[tri[1]],
                projected[tri[2]],
            );
        }
        for ((p, normal), value) in projected.iter().zip(normals).zip(&mut light) {
            let n = Vec3::from(*normal);
            let q = *p + Vec3::new(n.dot(u), n.dot(v), n.dot(up)) * 0.84;
            let k = q.y.round() as usize * SIDE + q.x.round() as usize;
            let cover = plate[k] - q.z;
            let exposure = (0.57 + n.dot(up) * 0.43) * ((cover - 1.05) * 0.57).clamp(0., 1.);
            *value += exposure;
        }
    }
    if let Some(Float32x4(colours)) = mesh.attribute_mut(Mesh::ATTRIBUTE_COLOR) {
        for (c, occluded) in colours.iter_mut().zip(light) {
            let shade = (1. - 0.17 * occluded).max(0.41);
            c[0] *= shade;
            c[1] *= shade;
            c[2] *= 0.11 + 0.89 * shade;
        }
    }
}

const SIDE: usize = 160;
fn fill(plate: &mut [f32], a: Vec3, b: Vec3, c: Vec3) {
    let lo = a.min(b).min(c).ceil().as_uvec3();
    let hi = a.max(b).max(c).floor().as_uvec3();
    let u = b - a;
    let v = c - a;
    let det = u.truncate().perp_dot(v.truncate());
    if det.abs() < 0.0001 {
        return;
    }
    let inverse = det.recip();
    for y in lo.y..=hi.y {
        for x in lo.x..=hi.x {
            let p = Vec2::new(x as f32, y as f32) - a.truncate();
            let s = p.perp_dot(v.truncate()) * inverse;
            let t = u.truncate().perp_dot(p) * inverse;
            if s >= 0. && t >= 0. && s + t <= 1. {
                let at = y as usize * SIDE + x as usize;
                plate[at] = plate[at].max(a.z + s * u.z + t * v.z);
            }
        }
    }
}

#[test]
fn overlap_keeps_highest_surface_for_both_windings() {
    let mut depth = vec![f32::NEG_INFINITY; SIDE * SIDE];
    for (b, c, z) in [(7., 9., 0.2), (9., 7., 1.3), (6., 8., 0.7)] {
        fill(
            &mut depth,
            Vec3::new(1., 1., z),
            Vec3::new(b, 1., z),
            Vec3::new(1., c, z),
        );
    }
    assert_eq!(depth[SIDE * 2 + 2], 1.3);
    assert!(!depth[SIDE * 9 + 9].is_finite());
}
