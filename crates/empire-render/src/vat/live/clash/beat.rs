//! One impulse per bind. Keep the side of entry through the slide;
//! a sustained contact must not alternate signs at 30 Hz.
use super::*;
use crate::vat::live::{exchange::transform, room::posed};

#[derive(Default)]
pub(super) struct Motion {
    angle: Vec3,
    target: Vec3,
    latch: f32,
    pulse: f32,
    pressure: f32,
    joint: Vec3,
}

impl Motion {
    pub fn respond(
        &mut self,
        f: Frame,
        shield: bool,
        out: &mut Palette,
        hit: Option<Vec3>,
        dt: f32,
    ) {
        if let Some(arm) = f.phase.and_then(|t| f.score.arm(t)) {
            self.joint = arm[0];
        }
        if let Some(goal) = hit {
            if self.latch <= 0. {
                self.pulse = 1.;
                self.target = goal;
            } else if self.target.dot(goal) > 0. {
                self.target = self.target.lerp(goal, 1. - (-dt * 10.).exp());
            }
            self.latch = 0.083;
        } else {
            self.latch = (self.latch - dt).max(0.);
        }
        if self.latch <= 0. && self.angle.length_squared() < 1e-7 && self.pressure < 0.001 {
            *self = default();
            return;
        }
        let (goal, rate, load) = if self.latch > 0. {
            (
                self.target * (0.77 + 0.43 * self.pulse),
                41.,
                0.46 + 0.54 * self.pulse,
            )
        } else {
            (Vec3::ZERO, 14., 0.)
        };
        self.angle += ((goal - self.angle) * (1. - (-dt * rate).exp())).clamp_length_max(dt * 7.);
        self.pressure += (load - self.pressure) * (1. - (-dt * 20.).exp());
        self.pulse *= (-dt * 14.).exp();
        let hinge = if f.mounted {
            posed(&out[15], self.joint)
        } else {
            Vec3::Y * 0.585
        };
        carry(f.mounted, shield, hinge, self.angle, self.pressure, out);
    }
}

// The sword, forearm and glove move as one; the bridle receives only
// the rider's smaller displacement. Foot thrusts keep both hands locked.
fn carry(horse: bool, shield: bool, elbow: Vec3, angle: Vec3, load: f32, out: &mut Palette) {
    let seat = if horse {
        Vec3::from_slice(&out[1][4..]) + Vec3::Y * 0.866
    } else {
        Vec3::Y * 0.47
    };
    let body = Quat::from_rotation_x(-0.069 * load) * Quat::from_scaled_axis(angle * 0.32);
    let shift = seat - body * seat - Vec3::Z * (if horse { 0. } else { 0.027 * load });
    for i in [2, 3] {
        transform(&mut out[i], body, shift);
    }
    let q = Quat::from_scaled_axis(angle) * Quat::from_rotation_x(-0.04 * load);
    let pull = body * elbow + shift - q * elbow;
    transform(&mut out[15], q, pull);
    if horse {
        for i in [9, 14] {
            transform(&mut out[i], body, shift);
        }
        let slack = Quat::IDENTITY.lerp(body, 0.5);
        transform(&mut out[13], slack, seat - slack * seat);
    } else {
        // Hands of a polearm use the same transform. The shield arm
        // follows only the torso, then has its separate elbow response.
        for i in [7, 13] {
            transform(&mut out[i], body, shift);
        }
        transform(&mut out[14], q, pull);
        for i in [8, 9] {
            if shield {
                transform(&mut out[i], body, shift);
            } else {
                transform(&mut out[i], q, pull);
            }
        }
    }
}

impl Entry {
    pub fn deflect(&self, point: Vec3, normal: Vec3) -> Vec3 {
        let lever = self.f.local(point) - self.pivot;
        let n = self.f.root.rotation.inverse() * normal;
        let torque = lever.cross(n);
        let axis = torque.try_normalize().unwrap_or(-Vec3::X);
        // A glancing cut yields less than a direct blow near the hilt.
        let travel = (0.089 / lever.length().max(0.24)).clamp(0.084, 0.226);
        axis * travel
    }

    // Select the nearest *open* rim. A straight thrust into the boss
    // has little torque about its own axis: use a high or outside beat.
    pub fn glance(&self, other: &Entry, face: buckler::Face, p: Vec3, edge: Blade) -> Vec3 {
        let reach = (self.f.local(other.f.world(p)) - self.pivot)
            .length()
            .max(0.35);
        let amount = (0.125 / reach).clamp(0.11, 0.24);
        let normal = other.f.root.rotation * face.normal;
        let direct = self.deflect(other.f.world(p), normal);
        let mut best = direct;
        let mut least = f32::INFINITY;
        let (a, b) = edge.local(self.f);
        for direction in [
            direct,
            -Vec3::X * amount,
            -Vec3::Y * amount,
            Vec3::Y * amount,
            vec3(-0.72, -0.84, 0.) * amount,
            vec3(-0.72, 0.84, 0.) * amount,
            Vec3::X * amount,
        ] {
            let q = Quat::from_scaled_axis(direction);
            let at = |v| self.pivot + q * (v - self.pivot);
            let (u, v) = (
                other.f.local(self.f.world(at(a))),
                other.f.local(self.f.world(at(b))),
            );
            let cost = face.obstruction(u, v)
                + 0.019 * u8::from(face.barrier(u, v).is_some()) as f32
                + direction.length_squared() * 0.035
                + (at(b) - b)
                    .dot(self.f.root.rotation.inverse() * normal)
                    .min(0.)
                    .abs()
                    * 0.23;
            if cost < least {
                least = cost;
                best = direction;
            }
        }
        best
    }
}
