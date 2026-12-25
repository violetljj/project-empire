//! Joinery uses flat normals for masonry. Cloth needs to turn into the light
//! continuously, but only across shallow seams. Weld directions, not actual
//! vertices: UV charts and the painted borders remain independent.
use bevy::mesh::VertexAttributeValues::{Float32x3, Float32x4};
use bevy::prelude::*;
use std::collections::HashMap;

pub(crate) fn polish(mesh: &mut Mesh, cloth: bool) {
    let (Some(Float32x3(p)), Some(Float32x3(n)), Some(Float32x4(t)), Some(Float32x4(c))) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
        mesh.attribute(Mesh::ATTRIBUTE_TANGENT),
        mesh.attribute(Mesh::ATTRIBUTE_COLOR),
    ) else {
        return;
    };
    // Linked buckets avoid allocating a Vec for every tiny ring on a sleeve.
    // This runs once when a shared frame enters the mesh cache, not per actor.
    let mut heads = HashMap::with_capacity(p.len() / 2);
    let mut links = Vec::with_capacity(p.len());
    let keys = p.iter().map(|a| a.map(|x| (x + 0.).to_bits()));
    for (i, key) in keys.clone().enumerate() {
        links.push(heads.insert(key, i));
    }
    let (mut normal, mut tangent, mut pigment) = (n.clone(), t.clone(), c.clone());
    for (i, key) in keys.enumerate() {
        let own = Vec3::from(n[i]);
        let mut sum = own * if cloth { 0.35 } else { 0.85 };
        let mut next = heads.get(&key).copied();
        while let Some(j) = next {
            let other = Vec3::from(n[j]);
            let angle = own.dot(other);
            if angle > 0.34 {
                sum += other;
            } else if angle > -0.12 {
                // Soft roll at a sharp silhouette without melting a brass lip.
                sum += other * if cloth { 0.18 } else { 0.115 };
            }
            next = links[j];
        }
        let rounded = sum.normalize_or(own);
        let u = Vec4::from(t[i]).truncate();
        let projection = (u - rounded * u.dot(rounded)).normalize_or(u);
        normal[i] = rounded.to_array();
        tangent[i] = projection.extend(t[i][3]).to_array();
        let [x, y, z] = p[i];
        let edge = (rounded.y - own.y).clamp(-0.32, 0.32);
        let wash = if cloth {
            // Contact at the collar, cuff and hem comes from seam curvature,
            // not a noise field which would swim with every pose.
            1.02 + edge * 0.41
        } else {
            let stain = (x * 19. + y * 5. - z * 7.).sin() * (y * 21. + z * 25.).cos();
            1.045 + edge * 0.69 + stain * 0.103 - (0.29 - y).max(0.) * 0.32
        };
        for v in &mut pigment[i][..3] {
            *v *= wash;
        }
    }
    mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, normal);
    mesh.insert_attribute(Mesh::ATTRIBUTE_TANGENT, tangent);
    mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, pigment);
}
