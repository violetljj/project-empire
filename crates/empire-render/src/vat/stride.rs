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
#[derive(Clone, Copy)]
pub(crate) struct Style {
    pub travel: f32,
    pub inertia: f32,
    pub direct: bool,
    // Forward tilt, counter-rotation, left and right arm excursions.
    carry: Vec4,
    // Zero for an unencumbered forearm. A shield lifts from the upright guard.
    guard: f32,
    lift: f32,
    contact: f32,
}

impl Style {
    const LIGHT: Self = Self {
        travel: 0.84,
        direct: false,
        inertia: 0.85,
        carry: Vec4::new(0.17, 0.21, 0.36, 0.34),
        guard: 0.,
        lift: 0.084,
        contact: 0.14,
    };
    const SHIELD: Self = Self {
        travel: 0.83,
        direct: false,
        inertia: 1.,
        carry: Vec4::new(0.24, 0.24, 0.12, 0.38),
        guard: 0.56,
        lift: 0.074,
        contact: 0.15,
    };
    const PIKE: Self = Self {
        travel: 0.88,
        direct: false,
        inertia: 0.94,
        carry: Vec4::new(0.115, 0.12, 0.41, 0.075),
        guard: 0.,
        lift: 0.065,
        contact: 0.145,
    };
    const BOW: Self = Self {
        travel: 0.80,
        direct: false,
        inertia: 0.78,
        carry: Vec4::new(0.155, 0.16, 0.15, 0.34),
        guard: 0.,
        lift: 0.08,
        contact: 0.15,
    };
    const WORK: Self = Self {
        travel: 0.73,
        direct: false,
        inertia: 0.74,
        carry: Vec4::new(0.12, 0.195, 0.46, 0.25),
        guard: 0.,
        lift: 0.046,
        contact: 0.185,
    };

    // form-guard/motion.py: a full cycle is 16 keys at 30 Hz.
    pub(super) fn guard(kit: u32, duration: f32) -> Self {
        let (style, speed, inertia) = match kit {
            1 => (Self::PIKE, 2., 1.13),
            6 => (Self::SHIELD, 1.58, 1.32),
            7 => (Self::PIKE, 1.44, 1.10),
            8 => (Self::SHIELD, 1.92, 0.95),
            9 => (Self::BOW, 1.84, 1.10),
            10 => (Self::PIKE, 2.90, 1.15),
            11 | 15 => (Self::BOW, 1.92, 1.12),
            12 => (Self::SHIELD, 2.24, 1.24),
            13 => (Self::PIKE, 2.10, 1.10),
            14 => (Self::LIGHT, 2.06, 1.04),
            3 => (Self::SHIELD, 1.84, 1.22),
            4 => (Self::LIGHT, 1.84, 0.84),
            _ => (Self::BOW, 1.92, 0.91),
        };
        Self { direct: true, travel: duration * speed, inertia, ..style }
    }

    pub(crate) fn launch(self, phase: f32) -> f32 {
        let side = (phase * 2.).floor();
        side * 0.5 + 0.148 + 0.060 * (phase * 2.).fract()
    }

    pub(super) fn for_action(mut self, action: u32) -> Self {
        if matches!(action, 11 | 12) {
            // Keep both elbows on the stock. Zero independent swing signals
            // one shared carrying frame to the stride and turn shaders.
            self.carry = Vec4::new(0.105, 0.156, 0., 0.);
            self.guard = 0.;
            self.inertia = 0.96;
        }
        self
    }

    // Identify the actual load on the rig, including cultural variants and
    // aliases. A boss on the forearm and a shaft in the fist are quite distinct.
    fn for_rig(gltf: &Gltf, [forearm, weapon, hand]: [f32; 3]) -> Self {
        if gltf
            .named_nodes
            .keys()
            .any(|n| n.starts_with("v2_villager_"))
        {
            Self::WORK
        } else if weapon > 0.55 {
            Self::PIKE
        } else if gltf.named_nodes.contains_key("UpperString") {
            Self::BOW
        } else if forearm.max(hand) > 0.155 {
            // Strapped to the forearm or carried by a central hand grip.
            Self::SHIELD
        } else {
            Self::LIGHT
        }
    }
}

impl Default for Style {
    fn default() -> Self {
        Self::LIGHT
    }
}

pub(crate) const SHORT: f32 = 0.49;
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
    braking: [Step; SAMPLES],
    carry: Vec4,
    guard: f32,
    pub(super) draw_hand: u32,
    elbows: Vec2,
    pub(super) pads: [UVec4; 2],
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

fn placement(t: f32, style: Style, braced: bool) -> (Vec2, Vec2) {
    // Mid-stance at zero. During contact translate back at exactly ground
    // speed. Match that derivative on both ends of the airborne Bezier arc.
    let (contact, travel, height) = if braced {
        (0.22, SHORT, 0.038)
    } else {
        (style.contact, style.travel, style.lift)
    };
    let swing = ((t - contact) / (1. - 2. * contact)).clamp(0., 1.);
    let pass = swing * swing * (3. - 2. * swing);
    let reach = travel * (pass - t);
    let arc = (PI * swing).sin().max(0.);
    let lift = height * arc * arc * (1.0 + 0.51 * (TAU * swing).sin());
    // Roll off the toe, fold the trailing shin, present the heel. Keep
    // the contact patch under the shoe as it rotates about the ankle.
    // Ease into and out of rotation. A single sine has nonzero angular
    // speed at touchdown and makes the sole slap flat on the next sample.
    let angle = arc * arc * (0.57 + 1.03 * (TAU * swing).sin()) * (height / 0.08).sqrt();
    let rot = Vec2::from_angle(angle);
    let sole = if rot.y > 0. { 0.071 } else { -0.020 };
    let ankle = Vec2::new(ANKLE.x * rot.x + sole * rot.y + lift, ANKLE.y + reach);
    (ankle, rot)
}

fn step(t: f32, style: Style, braced: bool) -> Step {
    let (ankle, rot) = placement(t, style, braced);
    let (other, _) = placement((t + 0.5).fract(), style, braced);
    let phase = t * TAU;
    // Compress just before mid-stance, release more slowly off the toe.
    // Solve the knee again below rather than translating planted boots.
    let load = (2. * phase + 0.34).cos();
    let impact = load + 0.21 * (2. * load * load - 1.);
    let drop = if braced {
        // At walking pace vault over the planted foot. Running reverses
        // this: absorb the landing then spring up towards flight.
        -0.020 + 0.008 * load
    } else {
        -0.034 - 0.017 * style.inertia * impact
    };
    let upper = KNEE.distance(HIP);
    let lower = ANKLE.distance(KNEE);
    // Long reaches can straighten a leg before the heel rolls. Both hips
    // must yield to the same limit; leave a little flexion at full reach.
    let swing = -if braced { 0.014 } else { 0.023 } * phase.sin();
    let limit = |foot: Vec2, yaw: f32| {
        let dz = HIP.y + yaw - foot.y;
        let span = upper + lower - 0.002;
        foot.x + (span * span - dz * dz).max(0.).sqrt() - HIP.x
    };
    let drop = drop.min(limit(ankle, swing)).min(limit(other, -swing));
    let hip = HIP + Vec2::new(drop, swing);
    let axis = ankle - hip;
    let along = (axis.length_squared() + upper * upper - lower * lower) / (2. * axis.length());
    let bend = (upper * upper - along * along).max(0.).sqrt();
    let knee = hip + axis.normalize().rotate(Vec2::new(along, -bend));
    // Let the supporting hip coast through the weight transfer. Shoulder
    // and wrist follow in sequence, dwelling briefly at reversal. Keep the
    // same extrema and half-cycle symmetry for the off-side limbs.
    let sway = if braced { 0.022 } else { 0.011 + 0.005 * style.inertia };
    let shoulder = (phase - 0.22).sin();
    let wrist = (phase - 0.49 - 0.13 * style.inertia).sin();
    Step {
        thigh: transform(HIP, hip, align(KNEE - HIP, knee - hip)),
        shin: transform(KNEE, knee, align(ANKLE - KNEE, ankle - knee)),
        shoe: transform(ANKLE, ankle, rot),
        weight: Vec4::new(
            drop,
            sway * (phase + 0.16).cos(),
            shoulder * (1.12 - 0.12 * shoulder * shoulder),
            wrist * (1.20 - 0.20 * wrist * wrist),
        ),
    }
}

impl Stride {
    pub(super) fn new(style: Style, elbows: Vec2) -> Self {
        Self {
            steps: std::array::from_fn(|i| step(i as f32 / SAMPLES as f32, style, false)),
            braking: std::array::from_fn(|i| step(i as f32 / SAMPLES as f32, style, true)),
            carry: style.carry,
            guard: style.guard,
            draw_hand: 0,
            elbows,
            pads: [UVec4::ZERO; 2],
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
    Forearm(f32),
    Head,
}

// A normalised leg can't weight thigh AND shin at 100%. Reuse that
// impossible pair for a hinged sleeve without growing either mesh layout.
fn gait_mask(leg: Vec3, forearm: f32, upper: u8) -> [u8; 4] {
    let bend = (forearm * 255.).round() as u8;
    if bend != 0 && leg == Vec3::ZERO {
        return [255, 255, bend, upper];
    }
    let [a, b, c] = (leg * 255.).round().to_array().map(|x| x as u8);
    [a, b, c, upper]
}

pub(super) struct Rig {
    pub masks: Vec<[u8; 4]>,
    pub elbows: Vec2,
    pub anchor: Vec4,
    pub style: Style,
    /// Vertical reach of the rigid right-hand group in bind pose.
    pub grip: f32,
    /// Extra forward set at the upper end of a polearm in the bind pose.
    pub tip_set: f32,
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
        let mut gear = [usize::MAX; 3];
        for (name, node) in names {
            let Some(index) = skin.joints.iter().position(|n| n == node) else {
                continue;
            };
            let (bone, side) = name.split_once('.').unwrap_or((name, "L"));
            if name.as_ref() == "Fore.L" {
                gear[0] = index;
            }
            if name.as_ref() == "Hand.R" {
                gear[1] = index;
            }
            if name.as_ref() == "Hand.L" {
                gear[2] = index;
            }
            groups[index] = match bone {
                "Thigh" => Group::Thigh,
                "Shin" => Group::Shin,
                "Foot" | "Toes" => Group::Foot,
                "Head" | "Neck" => Group::Head,
                "Arm" => Group::Arm(if side == "L" { 1. } else { -1. }),
                // The weapon socket (Hand) and anatomical grip (Palm) must
                // receive the same carry, including while changing clips.
                "Fore" | "Hand" | "Palm" | "Fingers" | "Thumb" => {
                    Group::Forearm(if side == "L" { 1. } else { -1. })
                }
                "WorkTool" | "Javelin" | "DisplayStock" | "DisplayBolt" | "Prod" | "Cord" => {
                    Group::Forearm(-1.)
                }
                "LowerLimb" | "UpperLimb" | "LowerString" | "UpperString" | "NockedArrow" => {
                    Group::Forearm(1.)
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
        let mut elbows = Vec2::splat(-1.);
        let mut error = Vec2::splat(f32::INFINITY);
        let mut span = [Vec2::splat(f32::INFINITY); 3];
        let mut tip = 0.0_f32;
        for ((joints, weights), &point) in indices.iter().zip(weights).zip(points) {
            let mut leg = Vec3::ZERO;
            let mut arm = 0.;
            let mut forearm = 0.;
            let mut head = 0.;
            let mut torso = 0.;
            for (&j, &weight) in joints.iter().zip(weights) {
                if weight > 0.5
                    && let Some(slot) = gear.iter().position(|&id| id == j as usize)
                {
                    span[slot] = span[slot].min(Vec2::new(point[1], -point[1]));
                    // Upper shaft, not the halberd's sideways axe blade
                    // or the counterweight behind the hand.
                    if slot == 1 && point[1] > 0.80 {
                        tip = tip.max(point[2]);
                    }
                }
                match *groups.get(j as usize)? {
                    Group::Thigh => leg.x += weight,
                    Group::Shin => leg.y += weight,
                    Group::Foot => leg.z += weight,
                    Group::Arm(sign) => arm += sign * weight,
                    Group::Forearm(sign) => {
                        arm += sign * weight;
                        forearm += weight;
                    }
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
            // Follow the fitted sleeve at the elbow in the actual carry
            // frame, rather than assuming the shield and pike rigs agree.
            if arm.abs() > 0.7 {
                let side = usize::from(arm > 0.);
                let pivot = Vec3::new(0.139 * arm.signum(), 0.442, -0.016);
                let d = p.distance_squared(pivot);
                if d < error[side] && d < 0.076 * 0.076 {
                    error[side] = d;
                    elbows[side] = (masks.len() as u32 + offset) as f32;
                }
            }
            let upper = if head > 0.5 {
                255
            } else {
                (127. + arm * 127.).round() as u8
            };
            masks.push(gait_mask(leg, forearm, upper));
        }
        let gear = span.map(|s| (-s.element_sum()).max(0.));
        Some(Self {
            masks,
            elbows,
            anchor: anchor?,
            style: Style::for_rig(gltf, gear),
            grip: gear[1],
            tip_set: if gear[1] > 0.55 {
                (tip - 0.07).clamp(0., 0.075)
            } else {
                0.
            },
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn walking_rises_over_support_while_running_absorbs_a_landing() {
        for style in [Style::LIGHT, Style::PIKE, Style::WORK, Style::SHIELD, Style::BOW] {
            let rise = |braced| {
                step(0., style, braced).weight.x - step(0.25, style, braced).weight.x
            };
            assert!(rise(true) > 0.009);
            assert!(rise(false) < -0.009);
        }
    }

    #[test]
    fn sleeve_marker_never_replaces_an_influence_on_a_planted_leg() {
        assert_eq!(gait_mask(Vec3::ZERO, 0.5, 254), [255, 255, 128, 254]);
        assert_eq!(gait_mask(Vec3::ZERO, 1., 0), [255, 255, 255, 0]);
        assert_eq!(gait_mask(Vec3::ZERO, 0., 255), [0, 0, 0, 255]);
        assert_eq!(gait_mask(Vec3::Y, 0., 127), [0, 255, 0, 127]);
        for i in 0..=255 {
            let w = i as f32 / 255.;
            let mask = gait_mask(Vec3::new(w, 1. - w, 0.), 0., 127);
            assert_ne!(&mask[..2], &[255, 255]);
        }
    }

    fn pose(t: Vec4, p: Vec2) -> Vec2 {
        t.xy().rotate(p) + t.zw()
    }

    #[test]
    fn shared_knees_and_ankles_close_and_soles_plant_without_skating() {
        for style in [
            Style::LIGHT,
            Style::PIKE,
            Style::WORK,
            Style::SHIELD,
            Style::BOW,
        ] {
            check_contacts(style, false);
            check_contacts(style, true);
        }
    }

    fn check_contacts(style: Style, braced: bool) {
        for k in -128..128 {
            let t = k as f32 / 256.;
            let key = step(t.rem_euclid(1.), style, braced);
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
            if t.abs() <= if braced { 0.22 } else { style.contact } {
                assert!(sole.x.abs() < 1e-5 && heel.x.abs() < 1e-5);
                let travel = if braced { SHORT } else { style.travel };
                assert!((ankle.y + travel * t - ANKLE.y).abs() < 1e-5);
            }
        }
    }
}
