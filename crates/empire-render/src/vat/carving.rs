//! Small rigid fittings on the near mesh. Three well-separated, fully
//! weighted samples on one bone define a local frame in every baked pose.
//! Never insert a texel or renumber the source: the same frame drives
//! light, shadow, outline, gait, transitions and the last pose of a fall.
use bevy::{
    gltf::GltfSkin,
    mesh::{Indices, VertexAttributeValues as Values},
    prelude::*,
};
use std::collections::BTreeMap;

mod hands;
mod horse;
mod people;
mod portrait;
mod satchel;
mod shapes;

#[derive(Clone, Copy)]
struct Frame {
    ids: [u32; 3],
    origin: Vec3,
    inverse: Mat3,
    mask: [u8; 4],
}

#[derive(Default)]
struct Bone {
    points: Vec<Vec3>,
    ids: Vec<usize>,
    frame: Option<Frame>,
}

impl Bone {
    fn fit(&self, masks: &[[u8; 4]], offset: u32) -> Option<Frame> {
        let farthest = |metric: &dyn Fn(Vec3) -> f32| {
            self.points
                .iter()
                .copied()
                .enumerate()
                .max_by(|(_, a), (_, b)| metric(*a).total_cmp(&metric(*b)))
        };
        let centre = self.points.iter().copied().sum::<Vec3>() / self.points.len().max(1) as f32;
        let (a, origin) = farthest(&|p| p.distance_squared(centre))?;
        let (b, tip) = farthest(&|p| p.distance_squared(origin))?;
        let x = (tip - origin).try_normalize()?;
        let (c, side) = farthest(&|p| x.cross(p - origin).length_squared())?;
        let up = x.cross(side - origin);
        // The frame must be much larger than VAT quantisation noise.
        if up.length_squared() < 0.012_f32.powi(2) {
            return None;
        }
        let z = up.normalize();
        Some(Frame {
            ids: [a, b, c].map(|i| self.ids[i] as u32 + offset),
            origin,
            inverse: Mat3::from_cols(x, z.cross(x), z).transpose(),
            mask: masks[self.ids[a]],
        })
    }
}

struct Carver {
    bones: BTreeMap<String, Bone>,
    vertices: Vec<Fitting>,
    indices: Vec<u32>,
}

struct Fitting {
    position: Vec3,
    normal: Vec3,
    relative: [f32; 4],
    anchors: [u32; 3],
    mask: [u8; 4],
}

impl Carver {
    fn points(&self, bone: &str) -> &[Vec3] {
        self.bones.get(bone).map_or(&[], |b| b.points.as_slice())
    }

    fn frame(&self, bone: &str) -> Option<Frame> {
        self.bones.get(bone)?.frame
    }

    fn point(&mut self, frame: Frame, position: Vec3, normal: Vec3, rgb: [u8; 3]) {
        let local = frame.inverse * (position - frame.origin);
        // Negative R cannot be an authored team mask. Encode tint as
        // an exactly representable integer; decode before interpolation.
        let pigment = u32::from_be_bytes([0, rgb[0], rgb[1], rgb[2]]);
        self.vertices.push(Fitting {
            position,
            normal: frame.inverse * normal,
            relative: [-1. - pigment as f32, local.x, local.y, local.z],
            anchors: frame.ids,
            mask: frame.mask,
        });
    }

    fn append(self, mesh: &mut Mesh, start: usize) {
        if self.vertices.is_empty() {
            return;
        }
        // Validate the entire layout before appending any stream. VAT
        // meshes are derived-only; the underlying glTF is never edited.
        let Some(indices) = mesh.indices() else {
            return;
        };
        let indices = Indices::U32(
            indices
                .iter()
                .map(|i| i as u32)
                .chain(self.indices.into_iter().map(|i| i + start as u32))
                .collect(),
        );
        let v = &self.vertices;
        macro_rules! add {
            ($attr:expr, $kind:ident, $map:expr) => {
                if let Some(Values::$kind(dest)) = mesh.attribute_mut($attr) {
                    dest.extend(v.iter().map($map));
                }
            };
        }
        add!(Mesh::ATTRIBUTE_POSITION, Float32x3, |p| p
            .position
            .to_array());
        add!(Mesh::ATTRIBUTE_NORMAL, Float32x3, |p| p.normal.to_array());
        add!(Mesh::ATTRIBUTE_UV_0, Float32x2, |p| [
            p.anchors[1] as f32,
            p.anchors[2] as f32
        ]);
        add!(Mesh::ATTRIBUTE_UV_1, Float32x2, |_| [0.5; 2]);
        add!(Mesh::ATTRIBUTE_TANGENT, Float32x4, |_| [1., 0., 0., 1.]);
        add!(Mesh::ATTRIBUTE_COLOR, Float32x4, |p| p.relative);
        add!(super::ATTRIBUTE_VAT_ID, Uint32, |p| p.anchors[0]);
        add!(super::stride::MASK, Uint8x4, |p| p.mask);
        mesh.insert_indices(indices);
    }
}

pub(super) fn fit(gltf: &Gltf, skin: &GltfSkin, source: &Mesh, offset: u32, mesh: &mut Mesh) {
    let (
        Some(Values::Float32x3(points)),
        Some(Values::Uint16x4(joints)),
        Some(Values::Float32x4(weights)),
        Some(Values::Uint8x4(masks)),
    ) = (
        source.attribute(Mesh::ATTRIBUTE_POSITION),
        source.attribute(Mesh::ATTRIBUTE_JOINT_INDEX),
        source.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT),
        mesh.attribute(super::stride::MASK),
    )
    else {
        return;
    };
    let count = points.len();
    if count + offset as usize >= 1 << 24
        || count != masks.len()
        || !matches!(
            mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
            Some(Values::Float32x3(_))
        )
        || !matches!(
            mesh.attribute(Mesh::ATTRIBUTE_UV_0),
            Some(Values::Float32x2(_))
        )
        || !matches!(
            mesh.attribute(Mesh::ATTRIBUTE_COLOR),
            Some(Values::Float32x4(_))
        )
        || !matches!(
            mesh.attribute(Mesh::ATTRIBUTE_UV_1),
            None | Some(Values::Float32x2(_))
        )
        || !matches!(
            mesh.attribute(Mesh::ATTRIBUTE_TANGENT),
            None | Some(Values::Float32x4(_))
        )
    {
        return;
    }
    let mut slots = vec![None; skin.joints.len()];
    for (name, node) in &gltf.named_nodes {
        if let Some(i) = skin.joints.iter().position(|n| n == node) {
            slots[i] = Some(name.as_ref());
        }
    }
    let mut bones = BTreeMap::<String, Bone>::new();
    for (i, ((p, js), ws)) in points.iter().zip(joints).zip(weights).enumerate() {
        let Some(j) = ws.iter().position(|w| *w >= 0.98) else {
            continue;
        };
        let Some(Some(name)) = slots.get(js[j] as usize) else {
            continue;
        };
        let name: &str = name;
        if !matches!(
            name,
            "Head"
                | "HorseHead"
                | "HorseNeck"
                | "Chest"
                | "Palm.L"
                | "Palm.R"
                | "Fore.L"
                | "Fore.R"
        ) {
            continue;
        }
        let bone = match bones.get_mut(name) {
            Some(bone) => bone,
            None => bones.entry(name.to_owned()).or_default(),
        };
        bone.points.push(Vec3::from(*p));
        bone.ids.push(i);
    }
    if !bones.contains_key("HorseHead") && !gltf.named_nodes.contains_key("CamelHead") {
        bones.insert(
            satchel::BAND.to_owned(),
            satchel::gather(points, joints, weights, &slots),
        );
    }
    for bone in bones.values_mut() {
        bone.frame = bone.fit(masks, offset);
    }
    let mut c = Carver {
        bones,
        vertices: Vec::new(),
        indices: Vec::new(),
    };
    people::carve(&mut c, points, joints, weights, &slots);
    if c.frame("HorseHead").is_some() {
        horse::carve(&mut c);
    }
    c.append(mesh, count);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn fitting_follows_the_same_triangle_through_a_turn_and_rejects_lines() {
        let mut bone = Bone {
            points: vec![Vec3::ZERO, Vec3::X, Vec3::X * 2.],
            ids: vec![0, 1, 2],
            frame: None,
        };
        let masks = [[0, 0, 0, 255]; 4];
        assert!(bone.fit(&masks, 0).is_none());
        bone.points.push(Vec3::Y);
        bone.ids.push(3);
        let frame = bone.fit(&masks, 9).expect("wide triangle");
        let local = Vec3::new(0.01, 0.32, -0.4);
        let turn = Quat::from_rotation_x(2.68);
        let move_point = |p: Vec3| turn * p + Vec3::new(9., 3., 7.);
        let [a, b, c] = frame.ids.map(|i| move_point(bone.points[i as usize - 9]));
        let x = (b - a).normalize();
        let z = x.cross(c - a).normalize();
        let result = a + Mat3::from_cols(x, z.cross(x), z) * frame.inverse * (local - frame.origin);
        assert!(result.distance(move_point(local)) < 1e-5);
    }
}
