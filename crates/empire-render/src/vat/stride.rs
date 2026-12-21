//! A shared running stride for the v2 biped. Solve once, not per vertex or
//! per actor. The other leg reads the same cycle half a turn later.
use std::f32::consts::{PI, TAU};

use bevy::{
    gltf::{Gltf, GltfSkin},
    mesh::{MeshVertexAttribute, VertexAttributeValues},
    prelude::*,
    render::render_resource::{ShaderType, VertexFormat},
};

// One left-right cycle in model space. At the field scale, an infantryman
// travelling two tiles/s makes just under four footfalls per second.
pub(crate) const TRAVEL: f32 = 0.84;
pub(super) const MASK: MeshVertexAttribute =
    MeshVertexAttribute::new("Vertex_Gait", 0x5641_5402, VertexFormat::Uint8x4);

const SAMPLES: usize = 32;
#[derive(Clone, Copy, Debug, Default, ShaderType, Reflect)]
pub struct Step {
    thigh: Vec4,
    shin: Vec4,
    shoe: Vec4,
    // Pelvis drop and sway; delayed shoulder and wrist drives.
    weight: Vec4,
}

#[derive(Clone, Debug, ShaderType, Reflect)]
pub struct Stride {
    steps: [Step; SAMPLES],
}

// Sagittal plane coordinates (height, forward) of the common Human base rig.
const HIP: Vec2 = Vec2::new(0.340, -0.015);
const KNEE: Vec2 = Vec2::new(0.190, -0.016);
const ANKLE: Vec2 = Vec2::new(0.044, -0.025);

fn transform(origin: Vec2, moved: Vec2, rot: Vec2) -> Vec4 {
    let offset = moved - rot.rotate(origin);
    Vec4::new(rot.x, rot.y, offset.x, offset.y)
}

fn align(a: Vec2, b: Vec2) -> Vec2 {
    Vec2::new(a.dot(b), a.perp_dot(b)).normalize()
}

fn step(t: f32) -> Step {
    // Mid-stance at zero. During contact translate back at exactly ground
    // speed. Match that derivative on both ends of the airborne Bezier arc.
    let swing = ((t - 0.14) / 0.72).clamp(0., 1.);
    let pass = swing * swing * (3. - 2. * swing);
    let reach = TRAVEL * (pass - t);
    let arc = (PI * swing).sin().max(0.);
    let lift = 0.083 * arc * arc * (1.0 + 0.51 * (TAU * swing).sin());
    // Roll off the toe, fold the trailing shin, present the heel. Keep
    // the contact patch under the shoe as it rotates about the ankle.
    let angle = arc * (0.59 + 0.88 * (TAU * swing).sin());
    let rot = Vec2::from_angle(angle);
    let sole = if rot.y > 0. { 0.071 } else { -0.020 };
    let ankle = Vec2::new(ANKLE.x * rot.x + sole * rot.y + lift, ANKLE.y + reach);
    let phase = t * TAU;
    let drop = -0.039 - 0.016 * (2.0 * phase - 0.25).cos();
    let hip = HIP + Vec2::new(drop, -0.018 * phase.sin());
    let axis = ankle - hip;
    let upper = KNEE.distance(HIP);
    let lower = ANKLE.distance(KNEE);
    let along = (axis.length_squared() + upper * upper - lower * lower) / (2. * axis.length());
    let bend = (upper * upper - along * along).max(0.).sqrt();
    let knee = hip + axis.normalize().rotate(Vec2::new(along, -bend));
    Step {
        thigh: transform(HIP, hip, align(KNEE - HIP, knee - hip)),
        shin: transform(KNEE, knee, align(ANKLE - KNEE, ankle - knee)),
        shoe: transform(ANKLE, ankle, rot),
        weight: Vec4::new(
            drop,
            0.011 * phase.cos(),
            (phase - 0.26).sin(),
            (phase - 0.56).sin(),
        ),
    }
}

impl Stride {
    pub(super) fn new() -> Self {
        Self {
            steps: std::array::from_fn(|i| step(i as f32 / SAMPLES as f32)),
        }
    }
}

// Copy four compact influences, not a skeleton, into the instanced mesh.
// The bow limbs, strings and arrow travel with the hand, not with nearby
// body vertices. A geometric height mask would bend a spear at the belt.
#[derive(Clone, Copy, Default)]
enum Group {
    #[default]
    Body,
    Thigh,
    Shin,
    Foot,
    Arm(f32),
    Head,
}

pub(super) struct Rig {
    pub masks: Vec<[u8; 4]>,
    pub anchor: Vec4,
}

impl Rig {
    pub(super) fn read(gltf: &Gltf, skin: &GltfSkin, mesh: &Mesh, offset: u32) -> Option<Self> {
        let names = &gltf.named_nodes;
        if ["Thigh.L", "Shin.L", "Foot.L", "Thigh.R", "Shin.R", "Foot.R"]
            .iter()
            .any(|&name| {
                !names
                    .get(name)
                    .is_some_and(|node| skin.joints.contains(node))
            })
        {
            return None;
        }
        let mut groups = vec![Group::Body; skin.joints.len()];
        for (name, node) in names {
            let Some(index) = skin.joints.iter().position(|n| n == node) else {
                continue;
            };
            let (bone, side) = name.split_once('.').unwrap_or((name, "L"));
            groups[index] = match bone {
                "Thigh" => Group::Thigh,
                "Shin" => Group::Shin,
                "Foot" | "Toes" => Group::Foot,
                "Head" | "Neck" => Group::Head,
                "Arm" | "Fore" | "Hand" | "Fingers" | "Thumb" => {
                    Group::Arm(if side == "L" { 1. } else { -1. })
                }
                "WorkTool" => Group::Arm(-1.),
                "LowerLimb" | "UpperLimb" | "LowerString" | "UpperString" | "NockedArrow" => {
                    Group::Arm(1.)
                }
                _ => Group::Body,
            };
        }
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
        let mut masks = Vec::with_capacity(indices.len());
        let mut anchor = None;
        let mut closest = f32::INFINITY;
        for ((joints, weights), &point) in indices.iter().zip(weights).zip(points) {
            let mut leg = Vec3::ZERO;
            let mut arm = 0.;
            let mut head = 0.;
            let mut torso = 0.;
            for (&j, &weight) in joints.iter().zip(weights) {
                match *groups.get(j as usize)? {
                    Group::Thigh => leg.x += weight,
                    Group::Shin => leg.y += weight,
                    Group::Foot => leg.z += weight,
                    Group::Arm(sign) => arm += sign * weight,
                    Group::Head => head += weight,
                    Group::Body => torso += weight,
                }
            }
            // The issued walking clips crouch by different amounts. Register
            // the carry pose on the nearest trunk vertex at the belt.
            let p = Vec3::from_array(point);
            let distance = p.distance_squared(Vec3::new(0., 0.36, -0.015));
            if torso > 0.95 && distance < closest {
                closest = distance;
                anchor = Some(p.extend((masks.len() as u32 + offset) as f32));
            }
            let [a, b, c] = (leg * 255.).round().to_array().map(|x| x as u8);
            let upper = if head > 0.5 {
                255
            } else {
                (127. + arm * 127.).round() as u8
            };
            masks.push([a, b, c, upper]);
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

    fn pose(t: Vec4, p: Vec2) -> Vec2 {
        t.xy().rotate(p) + t.zw()
    }

    #[test]
    fn shared_knees_and_ankles_close_and_soles_plant_without_skating() {
        for k in -128..128 {
            let t = k as f32 / 256.;
            let key = step(t.rem_euclid(1.));
            let knee = pose(key.thigh, KNEE);
            let ankle = pose(key.shoe, ANKLE);
            assert!(knee.distance(pose(key.shin, KNEE)) < 1e-5);
            assert!(
                ankle.distance(pose(key.shin, ANKLE)) < 1e-5,
                "ankle gap at {t}"
            );
            let sole = pose(key.shoe, Vec2::new(0., ANKLE.y + 0.071));
            let heel = pose(key.shoe, Vec2::new(0., ANKLE.y - 0.020));
            assert!(sole.x.min(heel.x) >= -1e-5);
            if t.abs() <= 0.14 {
                assert!(sole.x.abs() < 1e-5 && heel.x.abs() < 1e-5);
                assert!((ankle.y + TRAVEL * t - ANKLE.y).abs() < 1e-5);
            }
        }
    }
}
