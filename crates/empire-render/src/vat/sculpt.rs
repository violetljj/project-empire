//! Reshape the shared render mesh in bind space. Baked tracks still describe
//! the artist's original surface. Reconstruct a short displacement in a
//! moving frame per joint, before locomotion, blends and terrain contact.
use super::{ATTRIBUTE_VAT_ID, stride};
use bevy::{
    gltf::GltfSkin,
    mesh::{Indices, MeshVertexAttribute, VertexAttributeValues as V},
    prelude::*,
    render::render_resource::VertexFormat,
};
use std::collections::HashMap;

mod equine;
mod figure;
mod overlap;
mod refine;
mod rider;
mod surface;

pub(super) const FORM: MeshVertexAttribute =
    MeshVertexAttribute::new("Vertex_Form", 0x5641_5403, VertexFormat::Uint32x4);

struct Rig<'a> {
    positions: &'a [[f32; 3]],
    normals: &'a [[f32; 3]],
    uv: &'a [[f32; 2]],
    joints: &'a [[u16; 4]],
    weights: &'a [[f32; 4]],
    names: &'a [Option<&'a str>],
    indices: &'a [u32],
}

impl Rig<'_> {
    fn joint(&self, i: usize) -> (usize, f32) {
        let w = self.weights[i];
        let k = (1..4).fold(0, |best, j| if w[j] > w[best] { j } else { best });
        (self.joints[i][k] as usize, w[k])
    }

    fn bone(&self, i: usize) -> &str {
        self.names
            .get(self.joint(i).0)
            .copied()
            .flatten()
            .unwrap_or_default()
    }

    fn frames(&self, offset: u32) -> Vec<Option<Basis>> {
        let mut groups = vec![Vec::new(); self.names.len()];
        for i in 0..self.positions.len() {
            let (j, w) = self.joint(i);
            if let Some(group) = groups.get_mut(j) {
                group.push((i, w));
            }
        }
        groups
            .into_iter()
            .map(|group| {
                [0.98, 0.8, 0.54, 0.40].into_iter().find_map(|cut| {
                    let points: Vec<_> = group
                        .iter()
                        .filter(|(_, w)| *w >= cut)
                        .map(|&(i, _)| (offset + i as u32, Vec3::from(self.positions[i])))
                        .collect();
                    Basis::fit(&points)
                })
            })
            .collect()
    }
}

#[derive(Clone, Copy)]
struct Basis {
    ids: [u32; 3],
    inverse: Mat3,
}

impl Basis {
    fn fit(points: &[(u32, Vec3)]) -> Option<Self> {
        if points.len() < 3 {
            return None;
        }
        let far = |f: &dyn Fn(Vec3) -> f32| {
            points
                .iter()
                .copied()
                .max_by(|a, b| f(a.1).total_cmp(&f(b.1)))
        };
        let centre = points.iter().map(|p| p.1).sum::<Vec3>() / points.len() as f32;
        let (i, a) = far(&|p| p.distance_squared(centre))?;
        let (j, b) = far(&|p| p.distance_squared(a))?;
        let x = (b - a).try_normalize()?;
        let (k, c) = far(&|p| x.cross(p - a).length_squared())?;
        let z = x.cross(c - a);
        if z.length_squared() < 0.008_f32.powi(2) {
            return None;
        }
        let z = z.normalize();
        Some(Self {
            ids: [i, j, k],
            inverse: Mat3::from_cols(x, z.cross(x), z).transpose(),
        })
    }

    // Three 16-bit track IDs, one optional second endpoint, two pairs
    // of signed normalized offsets in eighth-tile units. See pose.wesl.
    fn encode(self, displacement: Vec3, second: u32) -> [u32; 4] {
        let [a, b, c] = self.ids;
        let [x, y, z] = (self.inverse * displacement)
            .to_array()
            .map(|d| ((d * 8.).clamp(-1., 1.) * 32767.).round() as i16 as u16 as u32);
        [a | b << 16, c | second << 16, x | y << 16, z]
    }
}

pub(super) fn fit(gltf: &Gltf, skin: &GltfSkin, source: &Mesh, offset: u32, mesh: &mut Mesh) {
    let (
        Some(V::Float32x3(positions)),
        Some(V::Float32x3(normals)),
        Some(V::Float32x2(uv)),
        Some(V::Uint16x4(joints)),
        Some(V::Float32x4(weights)),
        Some(tris),
    ) = (
        source.attribute(Mesh::ATTRIBUTE_POSITION),
        source.attribute(Mesh::ATTRIBUTE_NORMAL),
        source.attribute(Mesh::ATTRIBUTE_UV_0),
        source.attribute(Mesh::ATTRIBUTE_JOINT_INDEX),
        source.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT),
        source.indices(),
    )
    else {
        return;
    };
    let count = positions.len();
    if count + offset as usize > u16::MAX as usize
        || [normals.len(), uv.len(), joints.len(), weights.len()]
            .iter()
            .any(|&n| n != count)
    {
        return;
    }
    let mut names = vec![None; skin.joints.len()];
    for (name, node) in &gltf.named_nodes {
        if let Some(j) = skin.joints.iter().position(|n| n == node) {
            names[j] = Some(name.as_ref());
        }
    }
    if !names.contains(&Some("Head")) || names.contains(&Some("CamelHead")) {
        return;
    }
    let indices: Vec<_> = tris.iter().map(|i| i as u32).collect();
    let rig = Rig {
        positions,
        normals,
        uv,
        joints,
        weights,
        names: &names,
        indices: &indices,
    };
    apply(rig, offset, mesh);
}

fn apply(rig: Rig<'_>, offset: u32, mesh: &mut Mesh) {
    let positions = rig.positions;
    let names = rig.names;
    let Some((panels, seams)) = surface::panels(&rig) else {
        return;
    };
    let mut out: Vec<_> = positions.iter().copied().map(Vec3::from).collect();
    let mut crowns = Vec::new();
    if names.contains(&Some("HorseHead")) {
        let Some(skin) = equine::skin(&rig, &panels) else {
            return;
        };
        let muscles = match mesh.attribute_mut(stride::MASK) {
            Some(V::Uint8x4(masks)) => masks.as_mut_slice(),
            _ => &mut [],
        };
        equine::shape(&rig, &mut out, &skin, muscles);
        rider::shape(&rig, &mut out, &skin);
    } else {
        figure::shape(&rig, &mut out, &panels, &mut crowns);
    }
    let frames = rig.frames(offset);
    for (i, p) in out.iter_mut().enumerate() {
        if !p.is_finite() || frames[rig.joint(i).0].is_none() {
            *p = positions[i].into();
        }
    }
    surface::keep_facing(&rig, &seams, &mut out);
    let mut stream = vec![[0; 4]; mesh.count_vertices()];
    let Some(V::Float32x3(dest)) = mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION) else {
        return;
    };
    // UV splits and hardened normals must not pull an edge apart. Give
    // coincident copies the exact same rotation frame as well as offset.
    for (i, &first) in seams.iter().enumerate() {
        if first != i {
            stream[i] = stream[first];
            dest[i] = dest[first];
            continue;
        }
        let shift = out[i] - Vec3::from(positions[i]);
        if shift.length_squared() > 1e-12
            && shift.is_finite()
            && let Some(Some(frame)) = frames.get(rig.joint(i).0)
        {
            dest[i] = out[i].to_array();
            stream[i] = frame.encode(shift, 0);
        }
    }
    if stream.iter().any(|v| v[0] != 0) {
        refine::round(&rig, &frames, offset, mesh, &mut stream);
        if let Some(Indices::U32(faces)) = mesh.indices_mut() {
            faces.extend(crowns);
        }
        overlap::bake(mesh, &mut stream);
        mesh.insert_attribute(FORM, V::Uint32x4(stream));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn basis_preserves_signed_offsets_and_both_track_numbers() {
        let samples = [(99, Vec3::Y), (43210, Vec3::X), (507, Vec3::Z)];
        let frame = Basis::fit(&samples).expect("nondegenerate");
        let delta = Vec3::new(-0.017, 0.011, 0.033);
        let [a, b, xy, z] = frame.encode(delta, 62345);
        assert_eq!(frame.ids, [a & 65535, a >> 16, b & 65535]);
        assert_eq!(b >> 16, 62345);
        let local = Vec3::from([xy, xy >> 16, z].map(|v| v as i16 as f32 / (8. * 32767.)));
        assert!(delta.distance(frame.inverse.transpose() * local) < 0.000005);
        assert!(Basis::fit(&[(0, Vec3::Y), (1, Vec3::ZERO), (2, -Vec3::Y)]).is_none());
    }
}
