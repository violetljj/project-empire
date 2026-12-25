//! Actor-local FK and two-link IK. Feet track a world contact through
//! deceleration and yaw; the heel and toe roll around that support.
use super::{Bind, Fit, Palette, Response, State, smooth};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

#[derive(Clone, Copy)]
struct Bone {
    q: Quat,
    t: Vec3,
}
impl Bone {
    fn at(rest: Vec3, to: Vec3, q: Quat) -> Self {
        Self {
            q,
            t: to - q * rest,
        }
    }
    fn child(self, p: Vec3, q: Quat) -> Self {
        Self::at(p, self.q * p + self.t, (self.q * q).normalize())
    }
    fn row(self, blend: f32) -> [f32; 8] {
        [
            self.q.x, self.q.y, self.q.z, self.q.w, self.t.x, self.t.y, self.t.z, blend,
        ]
    }
}

// Keep the bend plane lateral to the foot even at near-full extension.
fn knee(hip: Vec3, target: Vec3, a: f32, b: f32, side: f32) -> (Vec3, Vec3) {
    let delta = target - hip;
    let axis = delta.normalize_or(-Vec3::Y);
    let span = delta.length().clamp((a - b).abs() + 0.001, a + b - 0.001);
    let along = (a * a - b * b + span * span) / (2. * span);
    let pole = Vec3::new(0.105 * side, 0., 1.);
    let normal = (pole - axis * pole.dot(axis)).normalize_or(Vec3::X);
    let middle = hip + axis * along + normal * (a * a - along * along).max(0.).sqrt();
    (middle, hip + axis * span)
}

fn lock(anchor: &mut Option<Vec3>, root: &Transform, point: Vec3, support: f32) -> Vec3 {
    if support <= 0. {
        *anchor = None;
        return point;
    }
    let world = root.transform_point(point);
    let contact = anchor.get_or_insert(world);
    let drift = (*contact - world).with_y(0.);
    // A sudden reversal must release the boot, never wrench a knee.
    let correction = drift.clamp_length_max(0.065);
    *contact = world + correction;
    point + root.rotation.inverse() * correction * support / root.scale
}

struct Cycle {
    fit: Fit,
    phase: f32,
    motion: Response,
    stride: f32,
    transfer: f32,
    load: f32,
}

impl Cycle {
    fn leg(
        &self,
        bind: &Bind,
        root: &Transform,
        contact: &mut Option<Vec3>,
        side: f32,
    ) -> [Bone; 3] {
        let worker = self.fit.worker();
        let mirror = Vec3::new(side, 1., 1.);
        let ph = (self.phase + if (side < 0.) != worker { 0.5 } else { 0. }).fract();
        let stance = if worker { 0.375 } else { 0.354 };
        let u = (ph / stance).min(1.);
        let flight = ((ph - stance) / (1. - stance)).max(0.);
        let swing = (flight * PI).sin().powi(2);
        let roll = 0.48 * smooth(0.55, 1., u) - 0.10 * smooth(0.22, 0., u)
            + 0.34 * (flight * TAU).sin()
            - 0.58 * smooth(0.09, 0.81, flight);
        let ankle = mirror * bind.foot_l;
        let toe = if worker { 0.084 } else { bind.ball_l.z + 0.031 };
        let pivot = Vec3::new(ankle.x, 0., if roll > 0. { toe } else { ankle.z - 0.036 });
        let z = if ph <= stance {
            stance * (0.5 - u)
        } else {
            stance * (smooth(0., 1., flight) - 0.5)
                - (1. - stance) * flight * (1. - flight) * (1. - 2. * flight)
        };
        let turn = self.motion.pivot;
        let outside = (turn * side).max(0.);
        let travel = Vec3::new(
            side * (0.009 * swing + 0.016 * outside),
            (0.066 - 0.016 * self.load + 0.025 * (flight * PI).cos()) * swing + 0.043 * outside,
            self.stride * z,
        );
        let m = self.motion;
        let offset = Vec3::new(m.offset.x, 0., m.offset.y);
        let sole = Quat::from_rotation_y(-side * 0.07 + turn * 0.18) * Quat::from_rotation_x(roll);
        let lock_weight = smooth(0., 0.06, ph) * smooth(stance, stance - 0.045, ph);
        // Anchor one point on the sole throughout support. A switch from
        // heel pivot to toe pivot must not manufacture a full-foot slide.
        let center = ankle.with_y(0.);
        let support = lock(contact, root, center + travel + offset, lock_weight);
        let roll_offset = pivot - center + Quat::from_rotation_x(roll) * (ankle - pivot);
        let target = support + Quat::from_rotation_y(-side * 0.07 + turn * 0.18) * roll_offset;
        let thigh = bind.thigh_l * mirror;
        let calf = bind.calf_l * mirror;
        let drop = if worker { 0.034 } else { 0.052 };
        let bob = (TAU * 2. * (ph - 0.16)).cos();
        let hip = thigh
            + offset
            + Vec3::new(
                self.transfer,
                -drop + 0.012 * bob - m.sink - 0.007 * self.load,
                0.017 * side * ((self.phase - 0.18) * TAU).sin(),
            );
        let (k, foot) = knee(
            hip,
            target,
            thigh.distance(calf),
            calf.distance(ankle),
            side,
        );
        let femur = Quat::from_rotation_arc((calf - thigh).normalize(), (k - hip).normalize());
        let shin = Quat::from_rotation_arc((ankle - calf).normalize(), (foot - k).normalize());
        // At reach limit put any remaining error into the gaiter, not the sole.
        [
            Bone::at(thigh, hip, femur),
            Bone::at(calf, k, shin),
            Bone::at(ankle, target.lerp(foot, 0.12), sole),
        ]
    }
}

impl State {
    #[allow(clippy::too_many_arguments)] // One actor sample, including camera weight and discontinuity.
    pub(super) fn solve(
        &mut self,
        fit: Fit,
        root: &Transform,
        tag: u32,
        m: Response,
        now: f32,
        dt: f32,
        reset: bool,
        detail: f32,
    ) -> Palette {
        let moving = tag >= 0xc000_0000;
        if reset {
            self.feet = [None; 2];
            self.blend = if moving { 1. } else { 0. };
        }
        if moving {
            self.phase = ((tag >> 14) & 1023) as f32 / 1024.;
        }
        let velocity = if dt > 0. && !reset {
            let angle = (self.last_turn.inverse() * root.rotation)
                .to_scaled_axis()
                .y;
            (angle / dt).clamp(-13., 13.)
        } else {
            0.
        };
        self.last = root.translation;
        self.last_turn = root.rotation;
        let sign = if moving { 1. } else { -1. };
        self.blend = (self.blend + sign * dt / if moving { 0.115 } else { 0.19 }).clamp(0., 1.);
        let walk = smooth(0., 1., self.blend);
        if fit.fitted() {
            return follow(fit, velocity / 13., now, root.translation, walk, detail);
        }
        let bind = fit.bind();
        let worker = fit.worker();
        let load = m.load;
        let wave = TAU * (self.phase - if worker { 0.69 } else { 0.177 });
        let drift = (now * 1.54 + root.translation.x * 0.31 + root.translation.z * 0.23).sin();
        let yaw = velocity / 13.;
        let transfer = 0.014 * wave.cos() * walk;
        let carry = 1. - 0.64 * load;
        let gear = if fit == Fit::Spear { 0.76 } else { 1. };
        let breathe = drift * (1. - walk);
        let offset = if worker {
            Vec3::ZERO
        } else {
            Vec3::new(0.48 * transfer, 0.009 * walk * (wave * 2.).cos(), 0.)
        };
        // Residual upper-body skeleton over the authored pose. Preserve
        // the worker's fitted pack frame, including the drop on pickup.
        let pelvis = Bone::at(
            bind.pelvis,
            bind.pelvis + offset,
            Quat::from_rotation_y(
                (0.058 * wave.sin() * walk - 0.09 * yaw) * if worker { 0. } else { 1. },
            ),
        );
        let spine = pelvis.child(
            bind.spine_02,
            Quat::from_rotation_z(if worker {
                0.
            } else {
                0.024 * wave.cos() * walk + 0.032 * yaw + 0.018 * breathe
            }),
        );
        let chest = spine.child(
            bind.upperarm_l.with_x(0.),
            Quat::from_rotation_y(if worker {
                0.
            } else {
                -0.122 * wave.sin() * walk + 0.021 * breathe - 0.049 * yaw
            }),
        );
        let head = chest.child(
            bind.neck_01,
            Quat::from_euler(
                EulerRot::YXZ,
                0.064 * wave.sin() * walk + 0.11 * breathe + 0.22 * m.focus,
                -0.032 * walk * (wave * 2. - 0.45).sin() - 0.027 * breathe - 0.065 * load,
                -0.018 * wave.cos() * walk,
            ),
        );
        let cycle = Cycle {
            fit,
            phase: self.phase,
            motion: m,
            stride: match fit {
                Fit::Spear => 2. * 16. / 30.,
                Fit::Bow => 1.92 * 16. / 30.,
                _ => 1.70 * 20. / 30.,
            } * if worker { 1. } else { 1. - 0.40 * m.brace },
            transfer,
            load,
        };
        let mut out = [[0.; 8]; super::ROWS];
        let weight = detail * walk;
        out[0] = pelvis.row(weight);
        out[1] = spine.row(detail);
        out[2] = chest.row(detail);
        out[3] = head.row(detail);
        for (i, side) in [1., -1.].into_iter().enumerate() {
            let k = 4 + 6 * i;
            if walk > 0. {
                for (j, b) in cycle
                    .leg(&bind, root, &mut self.feet[i], side)
                    .iter()
                    .enumerate()
                {
                    out[k + j] = b.row(weight);
                }
            } else {
                self.feet[i] = None;
                for j in 0..3 {
                    out[k + j] = pelvis.row(0.);
                }
            }
            let mirror = Vec3::new(side, 1., 1.);
            let grip =
                matches!(fit, Fit::Spear) && side < 0. || matches!(fit, Fit::Bow) && side > 0.;
            let swing = if grip { 0.038 } else { 0.12 } * walk * carry * gear;
            let pump = side * (wave - 0.27).sin() * swing;
            let upper = chest.child(
                bind.upperarm_l * mirror,
                Quat::from_euler(
                    EulerRot::YXZ,
                    -0.14 * yaw,
                    pump + 0.05 * yaw - 0.125 * load,
                    side * 0.085 * load,
                ),
            );
            let fore = upper.child(
                bind.lowerarm_l * mirror,
                Quat::from_rotation_x(
                    -0.50 * load - 0.56 * swing * (wave - 0.64).cos() * side - 0.067 * yaw,
                ),
            );
            let hand = fore.child(
                bind.hand_l * mirror,
                Quat::from_rotation_y(-0.055 * yaw - 0.035 * side * walk * (wave - 0.81).cos()),
            );
            // A thrust or a draw closes a chain across the chest.
            // Don't add two independent wrist arcs to a baked two-hand grip.
            let free = if worker { 1. } else { walk };
            let carry = |b: Bone| {
                if free == 0. {
                    return chest.row(detail);
                }
                if free == 1. {
                    return b.row(detail);
                }
                Bone {
                    q: chest.q.slerp(b.q, free),
                    t: chest.t.lerp(b.t, free),
                }
                .row(detail)
            };
            out[k + 3] = carry(upper);
            out[k + 4] = carry(fore);
            out[k + 5] = carry(hand);
        }
        out
    }
}

// The field takes already include a full leg chain and foot roll.
// Articulate only the response to a turn and the small balance corrections.
// Never solve the hoof or boot a second time under an independently moving hip.
fn follow(fit: Fit, yaw: f32, now: f32, at: Vec3, walk: f32, detail: f32) -> Palette {
    let mounted = fit == Fit::Knight;
    let weight = if fit == Fit::Warden { 0.65 } else { 1. };
    let shift = (now * 1.95 + at.x * 0.32 + at.z * 0.19).sin() * (1. - walk);
    let steady = Bone::at(Vec3::ZERO, Vec3::ZERO, Quat::IDENTITY);
    // Bend the rider from the seat. Keep the authored torso, grip and
    // weapon on a single correction frame, including the stock hand.
    let spine = Vec3::new(0., if mounted { 0.866 } else { 0.535 }, 0.);
    let chest = steady.child(
        spine,
        Quat::from_euler(
            EulerRot::YXZ,
            weight * (0.024 * shift - 0.105 * yaw),
            -0.014 * shift,
            yaw * if mounted { -0.10 } else { -0.046 },
        ),
    );
    let head = chest.child(
        spine + Vec3::Y * 0.20,
        Quat::from_rotation_y(0.234 * yaw + 0.09 * shift),
    );
    let mut out = [steady.row(detail); super::ROWS];
    out[2] = chest.row(detail);
    out[3] = head.row(detail);
    for i in [7, 8, 9, 13, 14, 15] {
        out[i] = out[2];
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn all_fits_stay_finite_and_preserve_the_support_through_toe_off() {
        for fit in [Fit::Indigo, Fit::Orchard, Fit::Bow, Fit::Spear] {
            let mut state = State::default();
            let mut last = None;
            let stride = match fit {
                Fit::Spear => 2. * 16. / 30.,
                Fit::Bow => 1.92 * 16. / 30.,
                _ => 1.70 * 20. / 30.,
            };
            let side = if fit.worker() { -1. } else { 1. };
            for i in 0..=1024 {
                let t = i as f32 / 1024.;
                let root = Transform::from_xyz(0., 0., t * stride);
                let tag = 0xc000_0001 | ((i & 1023) << 14);
                let rows = state.solve(
                    fit,
                    &root,
                    tag,
                    Response::default(),
                    0.,
                    1. / 60.,
                    i == 0,
                    1.,
                );
                assert!(rows.iter().flatten().all(|x| x.is_finite()));
                if (0.09..0.31).contains(&t) {
                    let row = rows[if fit.worker() { 12 } else { 6 }];
                    let q = Quat::from_xyzw(row[0], row[1], row[2], row[3]);
                    let p = fit.bind().foot_l * Vec3::new(side, 0., 1.);
                    let center = q * p + Vec3::new(row[4], row[5], row[6]) + root.translation;
                    if let Some(prev) = last {
                        assert!(center.distance(prev) < 0.004);
                    }
                    last = Some(center);
                }
            }
        }
    }
    #[test]
    fn contact_survives_translation_and_turn_and_releases_on_swing() {
        let root = Transform::IDENTITY;
        let mut c = None;
        let p = Vec3::new(0.055, 0., 0.071);
        let fixed = lock(&mut c, &root, p, 1.);
        let root = Transform::from_xyz(0.01, 0., 0.02).with_rotation(Quat::from_rotation_y(0.31));
        assert!(
            root.transform_point(lock(&mut c, &root, p, 1.))
                .distance(fixed)
                < 1e-6
        );
        assert_eq!(lock(&mut c, &root, p, 0.), p);
        assert!(c.is_none());
    }
    #[test]
    fn leg_lengths_are_preserved_even_at_unreachable_targets() {
        for point in [Vec3::ZERO, Vec3::Y, Vec3::NEG_Y, Vec3::Z * 0.31] {
            let (knee, end) = knee(Vec3::ZERO, point, 0.21, 0.23, 1.);
            assert!((knee.length() - 0.21).abs() < 1e-5);
            assert!((end.distance(knee) - 0.23).abs() < 1e-5);
        }
    }
}
