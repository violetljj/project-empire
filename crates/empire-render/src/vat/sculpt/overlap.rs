//! A short-range, bind-space contact term. Integrate the solid angle
//! of nearby folds over the visible hemisphere, once per shared mesh.
//! Keep the radius short enough not to paint a sword onto the tunic.
use super::*;
use std::f32::consts::PI;

const RANGE: f32 = 0.039;
const END: usize = usize::MAX;

struct Patch {
    centre: Vec3,
    normal: Vec3,
    area: f32,
    next: usize,
}

fn cover(ray: Vec3, n: Vec3, patch: &Patch) -> f32 {
    let d2 = ray.length_squared();
    if d2 >= RANGE * RANGE || d2 < 1e-9 {
        return 0.;
    }
    let front = ray.dot(n);
    if front <= 0. {
        return 0.;
    }
    // Thin cloth can show the same material on both sides. A near
    // tangent triangle blocks less sky than one facing the sample.
    let weight = (front * ray.dot(patch.normal).abs() / d2).min(1.);
    weight * (1. - d2 / (RANGE * RANGE)) * patch.area / (PI * d2 + patch.area)
}

pub(super) fn bake(mesh: &Mesh, stream: &mut [[u32; 4]]) {
    let (Some(V::Float32x3(p)), Some(V::Float32x3(n)), Some(Indices::U32(tris))) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
        mesh.indices(),
    ) else {
        return;
    };
    // Restrict the grid to the edited parts, not the reach of a lance.
    let mut lo = Vec3::splat(f32::MAX);
    let mut hi = Vec3::splat(f32::MIN);
    for (v, code) in p.iter().zip(stream.iter()) {
        if code[0] == 0 {
            continue;
        }
        lo = lo.min(Vec3::from(*v));
        hi = hi.max(Vec3::from(*v));
    }
    let size = (hi - lo) / RANGE;
    if size.max_element() > 72. || size.min_element() < 0. {
        return;
    }
    let origin = lo - Vec3::splat(RANGE * 1.5);
    let [w, h, d] = (size.as_uvec3() + UVec3::splat(4))
        .to_array()
        .map(|v| v as usize);
    let plane = w * h;
    let cell = |point: Vec3| {
        let [x, y, z] = ((point - origin) / RANGE)
            .as_uvec3()
            .to_array()
            .map(|v| v as usize);
        x + w * y + plane * z
    };
    let mut heads = vec![END; plane * d];
    let mut faces = Vec::with_capacity(tris.len() / 3);
    for f in tris.as_chunks::<3>().0 {
        if f.iter().all(|&j| stream[j as usize][0] == 0) {
            continue;
        }
        let [a, b, c] = [0, 1, 2].map(|j| Vec3::from(p[f[j] as usize]));
        let centre = (a + b + c) / 3.;
        if !centre.cmpge(lo - RANGE).all() || !centre.cmple(hi + RANGE).all() {
            continue;
        }
        let cross = (b - a).cross(c - a);
        let len = cross.length();
        if len < 1e-8 {
            continue;
        }
        let index = cell(centre);
        let next = std::mem::replace(&mut heads[index], faces.len());
        faces.push(Patch {
            centre,
            normal: cross / len,
            area: 0.5 * len,
            next,
        });
    }
    for (i, code) in stream.iter_mut().enumerate() {
        if code[0] == 0 {
            continue;
        }
        let point = Vec3::from(p[i]);
        let normal = Vec3::from(n[i]);
        let first = cell(point) - 1 - w - plane;
        let mut obscured = 0.;
        for z in [0, plane, 2 * plane] {
            for y in [0, w, 2 * w] {
                let base = first + y + z;
                for &start in &heads[base..base + 3] {
                    let mut j = start;
                    while j != END {
                        let f = &faces[j];
                        obscured += cover(f.centre - point, normal, f);
                        j = f.next;
                    }
                }
            }
        }
        let amount = (1. - 1. / (1. + 1.8 * obscured)).clamp(0., 1.);
        code[3] |= ((amount * 65535.).round() as u32) << 16;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_a_near_facing_fold_hides_the_sky() {
        let f = Patch {
            centre: Vec3::ZERO,
            normal: Vec3::Y,
            area: 0.0002,
            next: END,
        };
        assert_eq!(cover(-Vec3::Y * 0.01, Vec3::Y, &f), 0.);
        assert_eq!(cover(Vec3::Y * 0.06, Vec3::Y, &f), 0.);
        assert!(cover(Vec3::Y * 0.01, Vec3::Y, &f) > 0.2);
    }
}
