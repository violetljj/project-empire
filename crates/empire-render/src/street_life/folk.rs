//! Small street figures, baked in the renderer's Y-up, +Z-forward frame.
//! Hands follow the implement; the elbow and knee poles solve back to the torso.
//! All measurements below are in tiles, before the site scale is applied.
use super::Role;
use crate::architecture::Kit;
use bevy::prelude::{Quat, Vec3};
use std::f32::consts::TAU;

mod handcart;
pub(crate) use handcart::{KEYS, PUSH, barrow};
mod wardrobe;
mod work;
use wardrobe::Cloth;

pub(super) fn finish(mesh: &mut bevy::prelude::Mesh) {
    crate::architecture::relief::polish(mesh, true);
}

type Dye = [f32; 3];
const BOOT: Dye = [0.072, 0.031, 0.019];
const HIDE: Dye = [0.204, 0.075, 0.026];
const IVORY: Dye = [0.81, 0.68, 0.47];
const BRASS: Dye = [0.73, 0.383, 0.084];
const WOOD: Dye = [0.31, 0.147, 0.048];
const INK: Dye = [0.025, 0.016, 0.014];

fn shade(c: Dye, value: f32) -> Dye {
    c.map(|v| v * value)
}

#[derive(Clone, Copy)]
struct Frame {
    root: Vec3,
    q: Quat,
}

impl Frame {
    fn at(self, x: f32, y: f32, z: f32) -> Vec3 {
        self.root + self.q * Vec3::new(x, y, z)
    }

    fn section<const N: usize>(self, h: f32, w: f32, d: f32) -> [Vec3; N] {
        std::array::from_fn(|i| {
            let (s, c) = (TAU * (i as f32 + 0.5) / N as f32).sin_cos();
            self.at(c * w, h, s * d)
        })
    }
}

// Most ends are inside the next garment; only exposed hems, rims and
// crowns get caps. Neighbouring sections share exactly the same seam.
fn join<const N: usize>(k: &mut Kit, low: [Vec3; N], high: [Vec3; N], c: Dye) {
    for i in 0..N {
        let j = (i + 1) % N;
        quad(k, [low[i], high[i], high[j], low[j]], c);
    }
}

fn quad(k: &mut Kit, v: [Vec3; 4], c: Dye) {
    k.face(&v.map(|p| p.to_array()), c);
}

fn cap<const N: usize>(k: &mut Kit, mut edge: [Vec3; N], c: Dye) {
    edge.reverse();
    k.face(&edge.map(|v| v.to_array()), c);
}

fn rod(k: &mut Kit, a: Vec3, b: Vec3, width: f32, c: Dye) {
    k.beam(a.to_array(), b.to_array(), width, width, c);
}

fn joint(a: Vec3, b: Vec3, pole: Vec3, half: f32) -> Vec3 {
    let bone = b - a;
    let axis = bone.normalize_or_zero();
    let bend = (pole - axis * pole.dot(axis)).normalize_or_zero();
    a.midpoint(b) + bend * (half * half - 0.25 * bone.length_squared()).max(0.).sqrt()
}

// Cross-section at a bend, not two intersecting boxes. Use the elbow's
// angle bisector so even a folded sleeve keeps one continuous silhouette.
fn limb(p: Vec3, direction: Vec3, r: f32) -> [Vec3; 6] {
    let axis = direction.normalize_or_zero();
    let x = if axis.x.abs() < 0.95 {
        Vec3::X
    } else {
        Vec3::Z
    };
    let z = x.cross(axis).normalize_or_zero() * r;
    let side = axis.cross(z);
    let a = side * 0.866;
    let b = z * 0.5;
    [p + a + b, p + z, p - a + b, p - a - b, p - z, p + a - b]
}

struct Pose {
    body: Frame,
    head: Quat,
    hands: [Vec3; 2],
    feet: [Vec3; 2],
}

fn legs(k: &mut Kit, pose: &Pose, suit: &Cloth) {
    for (sign, foot) in [-1., 1.].into_iter().zip(pose.feet) {
        let hip = pose.body.at(sign * 0.045, 0., 0.);
        let knee = joint(hip, foot, Vec3::new(sign * 0.21, 0., 1.), 0.165);
        let thigh = limb(hip, hip - knee, 0.047);
        let fold = limb(knee, hip - foot, 0.036);
        let wrap = limb(foot.lerp(knee, 0.62), knee - foot, 0.033);
        let ankle = limb(foot, knee - foot, 0.025);
        let welt = limb(foot.lerp(knee, 0.54), knee - foot, 0.035);
        join(k, fold, thigh, suit.legs);
        join(k, wrap, fold, suit.legs);
        join(k, ankle, welt, BOOT);
        join(k, welt, wrap, HIDE);
        let boot = Frame {
            root: foot + Vec3::Z * 0.018,
            q: Quat::from_rotation_y(sign * 0.114),
        };
        let sole = boot.section::<8>(-0.038, 0.032, 0.063);
        let upper = boot.section(-0.02, 0.032, 0.064);
        join(k, sole, upper, INK);
        let instep = upper.map(|point| point.lerp(foot + Vec3::Y * 0.047, 0.47) - Vec3::Z * 0.009);
        join(k, upper, instep, shade(BOOT, 1.42));
        cap(k, instep, BOOT);
    }
}

fn arms(k: &mut Kit, pose: &Pose, suit: &Cloth) {
    for (sign, hand) in [-1., 1.].into_iter().zip(pose.hands) {
        let shoulder = pose.body.at(0.083 * sign, 0.178, 0.);
        let elbow = joint(shoulder, hand, Vec3::new(0.85 * sign, -1., -0.52), 0.131);
        let shoulder_end = limb(shoulder, shoulder - elbow, 0.043);
        let fold = limb(elbow, shoulder - hand, 0.034);
        let hem = limb(elbow.lerp(hand, 0.23), elbow - hand, 0.033);
        let cuff = limb(elbow.lerp(hand, 0.34), elbow - hand, 0.029);
        let wrist = limb(hand, elbow - hand, 0.019);
        let shoulder_cap = limb(
            shoulder + pose.body.q * Vec3::Y * 0.027,
            shoulder - elbow,
            0.025,
        );
        join(k, shoulder_end, shoulder_cap, suit.sleeve);
        cap(k, shoulder_cap, suit.sleeve);
        let puff = limb(shoulder.lerp(elbow, 0.63), shoulder - elbow, 0.047);
        join(k, puff, shoulder_end, suit.sleeve);
        join(k, fold, puff, shade(suit.sleeve, 0.79));
        join(k, hem, fold, shade(suit.sleeve, 0.93));
        join(k, cuff, hem, suit.trim);
        join(k, wrist, cuff, suit.skin);
        let direction = (hand - elbow).normalize_or(Vec3::Z);
        let grip = limb(hand, direction, 0.029);
        let edge = limb(hand + direction * 0.025, direction, 0.019);
        join(
            k,
            limb(hand - direction * 0.019, direction, 0.021),
            grip,
            suit.skin,
        );
        join(k, grip, edge, suit.skin);
        cap(k, edge, shade(suit.skin, 0.87));
        let thumb = Vec3::new(-0.016 * sign, 0.014, 0.006);
        rod(
            k,
            hand + thumb - direction * 0.015,
            hand + thumb + direction * 0.012,
            0.014,
            suit.skin,
        );
    }
}

pub(super) fn draw(k: &mut Kit, role: Role, style: &str, variant: u32, phase: f32) {
    let suit = Cloth::cut(style, role, variant);
    let pose = work::pose(k, role, phase, variant);
    legs(k, &pose, &suit);
    wardrobe::dress(k, &pose, &suit, role);
    arms(k, &pose, &suit);
    wardrobe::head(k, &pose, &suit, role, style, variant);
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::{Mesh, VertexAttributeValues};

    #[test]
    fn planted_feet_and_tools_stay_at_their_station() {
        for (role, offset) in [
            (Role::Smith, 0.),
            (Role::Vendor, 0.),
            (Role::Sweeper, 0.),
            (Role::Carrier, 0.),
            (Role::Carrier, 1.),
            (Role::Carrier, 2.),
            (Role::Carrier, 3.),
            (Role::Vendor, 1.),
            (Role::Vendor, 4.),
            (Role::Carrier, 5.),
        ] {
            for i in 0..12 {
                let mut k = Kit::default();
                draw(&mut k, role, "east_asia", 1, offset + i as f32 / 12.);
                let mesh = k.finish();
                let Some(VertexAttributeValues::Float32x3(points)) =
                    mesh.attribute(Mesh::ATTRIBUTE_POSITION)
                else {
                    panic!("a street figure needs a position stream");
                };
                assert!(points.iter().any(|p| p[1].abs() < 0.001));
                // The apple reaches across the counter, never beyond the
                // far edge of its booth (the vendor stands at z=-0.12).
                let reach = if role == Role::Vendor && offset == 1. {
                    0.61
                } else {
                    0.47
                };
                assert!(points.iter().all(|&[x, y, z]| {
                    x.abs() <= 0.43 && (-0.01..=1.).contains(&y) && (-0.3..=reach).contains(&z)
                }));
            }
        }
    }
}
