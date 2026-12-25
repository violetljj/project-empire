//! Mounted bakes have their own hoof tracks. Reuse the four gait bytes for
//! the rider, gaze, blanket and tail; no inferred bones on wildlife or carts.
use bevy::{
    gltf::{Gltf, GltfSkin},
    mesh::VertexAttributeValues,
    prelude::*,
};

/// Relative phases fitted to all four hoof centres across 96 samples
/// of the walk and canter. Pacing camels have a different footfall order.
/// Only the direct mounted shader applies it; the master clock stays linear.
pub(super) fn canter_lag(asset: &str) -> f32 {
    if asset.starts_with("v2_camel_rider_") || asset.starts_with("v2_imperial_camel_") {
        9. / 96.
    } else {
        24. / 96.
    }
}

/// Ground travel per second of the authored take, before the figure scale.
/// The light cavalry rigs extend the weapon without shortening the canter.
#[derive(Clone, Copy)]
pub(crate) struct Cadence {
    pub(crate) stride: f32,
    pub(crate) charge: f32,
}

impl Cadence {
    pub(super) fn from_nodes(has: impl Fn(&str) -> bool) -> Option<Self> {
        let (stride, charge) = if has("Knight") || has("Cavalier") {
            (2.79, 2.60)
        } else if has("Paladin") {
            (2.64, 2.60)
        } else if has("Scout") {
            (2.90, 2.90)
        } else if has("Hussar") {
            (3.24, 3.24)
        } else {
            return None;
        };
        Some(Self { stride, charge })
    }
}

#[derive(Default, Clone, Copy)]
enum Part {
    #[default]
    Fixed,
    Seat,
    Back,
    Rider,
    Gaze,
    Cloth,
    Tail,
    Tip,
}

impl Part {
    fn named(name: &str) -> Self {
        match name.split('.').next().unwrap_or_default() {
            "Pelvis" => Self::Seat,
            "Spine" => Self::Back,
            "Chest" | "Clavicle" | "Arm" | "Fore" | "Hand" | "Palm" | "Fingers" | "Thumb"
            | "CarbineProp" | "LowerLimb" | "LowerString" | "NockedArrow" | "UpperLimb"
            | "UpperString" => Self::Rider,
            "Neck" | "Head" => Self::Gaze,
            "Withers" => Self::Cloth,
            "Tail" => Self::Tail,
            "TailTip" => Self::Tip,
            _ => Self::Fixed,
        }
    }

    fn influence(self, p: Vec3, saddle: Vec3) -> Vec4 {
        let ramp = |v: f32| {
            let t = v.clamp(0., 1.);
            t * t * (3. - 2. * t)
        };
        match self {
            Self::Fixed | Self::Seat => Vec4::ZERO,
            Self::Back => Vec4::X * ramp((p.y - saddle.y + 0.025) / 0.145),
            Self::Rider => Vec4::X,
            Self::Gaze => Vec4::X + Vec4::Y,
            Self::Cloth => {
                // The saddle girth is fixed. Only the wide outer skirt
                // below the saddle can flare, not the belly or neck.
                let width = if saddle.y > 0.8 { 0.16 } else { 0.112 };
                let edge = ramp((p.x.abs() - width) / 0.045);
                let fall = ramp((saddle.y - p.y - 0.05) / (saddle.y * 0.27));
                Vec4::Z * edge * fall
            }
            Self::Tail => Vec4::W * ramp((saddle.y - p.y - 0.06) / (saddle.y * 0.56)),
            Self::Tip => Vec4::W,
        }
    }
}

pub(super) struct Saddle {
    pub masks: Vec<[u8; 4]>,
    pub anchor: Vec4,
}

impl Saddle {
    pub(super) fn read(gltf: &Gltf, skin: &GltfSkin, mesh: &Mesh, offset: u32) -> Option<Self> {
        let VertexAttributeValues::Float32x3(points) = mesh.attribute(Mesh::ATTRIBUTE_POSITION)?
        else {
            return None;
        };
        let VertexAttributeValues::Uint16x4(indices) =
            mesh.attribute(Mesh::ATTRIBUTE_JOINT_INDEX)?
        else {
            return None;
        };
        let VertexAttributeValues::Float32x4(weights) =
            mesh.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT)?
        else {
            return None;
        };
        if indices.len() != points.len() || weights.len() != points.len() {
            return None;
        }
        let mut bones = vec![Part::Fixed; skin.joints.len()];
        for (name, node) in &gltf.named_nodes {
            if let Some(i) = skin.joints.iter().position(|j| j == node) {
                bones[i] = Part::named(name);
            }
        }
        let centre = if gltf.named_nodes.contains_key("CamelHead") {
            Vec3::new(0., 1.01, -0.505)
        } else {
            Vec3::new(0., 0.57, -0.05)
        };
        let mut nearest = f32::INFINITY;
        let mut anchor = None;
        let mut masks = Vec::with_capacity(points.len());
        for ((&point, joints), weights) in points.iter().zip(indices).zip(weights) {
            let p = Vec3::from_array(point);
            let mut mask = Vec4::ZERO;
            for (&joint, &weight) in joints.iter().zip(weights) {
                if weight <= 0. {
                    continue;
                }
                let bone = *bones.get(joint as usize)?;
                if matches!(bone, Part::Seat) && weight > 0.5 {
                    let d = p.distance_squared(centre);
                    if d < nearest {
                        nearest = d;
                        anchor = Some(p.extend((offset + masks.len() as u32) as f32));
                    }
                }
                mask += bone.influence(p, centre) * weight;
            }
            masks.push((mask * 255.).round().to_array().map(|v| v as u8));
        }
        Some(Self {
            masks,
            anchor: anchor?,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_charge_uses_the_hooves_of_its_own_take() {
        for (rig, travel, attack) in [
            ("Scout", 2.90, 2.90),
            ("Hussar", 3.24, 3.24),
            ("Knight", 2.79, 2.60),
            ("Cavalier", 2.79, 2.60),
            ("Paladin", 2.64, 2.60),
        ] {
            let pace = Cadence::from_nodes(|s| s == rig).expect("mounted rig");
            assert_eq!((pace.stride, pace.charge), (travel, attack), "{rig}");
        }
        assert!(Cadence::from_nodes(|s| s == "Archer").is_none());
    }

    #[test]
    fn separate_the_load_from_mount_and_stirrups() {
        let seat = Vec3::new(0., 0.57, -0.05);
        let p = Vec3::new(0.18, 0.32, 0.);
        for bone in [
            "Front.L.lower",
            "ForeLHoof",
            "HorseHead",
            "NeckMid",
            "CamelHead",
            "Foot.L",
            "Pelvis",
        ] {
            assert_eq!(Part::named(bone).influence(p, seat), Vec4::ZERO);
        }
        for bone in [
            "Fore.L",
            "Hand.R",
            "Palm.L",
            "CarbineProp",
            "UpperString",
            "NockedArrow",
        ] {
            assert_eq!(Part::named(bone).influence(p, seat), Vec4::X);
        }
        assert_eq!(Part::named("Withers").influence(p, seat), Vec4::Z);
        assert_eq!(Part::named("Withers").influence(seat, seat), Vec4::ZERO);
        assert_eq!(Part::named("Head").influence(p, seat), Vec4::X + Vec4::Y);
    }
}
