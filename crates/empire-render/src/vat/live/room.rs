//! Mounted attacks: route the *whole* weapon through a local gap. No pose
//! from the simulation, no extra GPU pass, no decision about who was hit.
use super::{Palette, exchange::transform, smooth};
use crate::vat::score::Score;
use bevy::prelude::*;

pub(super) fn posed(row: &[f32; 8], p: Vec3) -> Vec3 {
    Quat::from_xyzw(row[0], row[1], row[2], row[3]) * p + Vec3::from_slice(&row[4..])
}

// In the first pass, transport the last rendered neck to the current root.
// Reading already-solved neighbours here would make the result order-dependent.
#[derive(Clone, Copy, Default)]
pub(super) struct Saddle {
    pub poll: Vec3,
    pub muzzle: Vec3,
    pub chest: Vec3,
}

impl Saddle {
    pub fn local(pacing: bool, pose: Option<&Palette>) -> Self {
        let at = |j: usize, p| pose.map_or(p, |row| posed(&row[j], p));
        let z = if pacing { 0.79 } else { 0.563 };
        Self {
            poll: at(8, Vec3::new(0., 1.004, z)),
            muzzle: at(
                8,
                Vec3::new(0., if pacing { 0.911 } else { 0.84 }, z + 0.115),
            ),
            chest: at(2, Vec3::new(0., 1.024, 0.016)),
        }
    }

    pub fn map(self, f: impl Fn(Vec3) -> Vec3) -> Self {
        Self {
            poll: f(self.poll),
            muzzle: f(self.muzzle),
            chest: f(self.chest),
        }
    }
}

#[derive(Clone, Copy)]
enum Part {
    Mount,
    Rider,
    Flank,
}

#[derive(Clone, Copy)]
struct Ball {
    centre: Vec3,
    radius: f32,
    part: Part,
}

#[derive(Default)]
pub(super) struct Space(Vec<Ball>);

impl Space {
    pub fn clear(&mut self) {
        self.0.clear();
    }

    fn add(&mut self, part: Part, centre: Vec3, radius: f32) {
        // Radius includes the wood/blade. The wider guard band is only
        // used to plan a turn, not to count intersections in the trace.
        self.0.push(Ball {
            centre,
            radius,
            part,
        });
    }

    pub fn neighbour(&mut self, s: Saddle, same: bool) {
        self.add(Part::Mount, s.poll, 0.123);
        self.add(Part::Mount, s.muzzle, 0.103);
        self.add(Part::Mount, s.poll.lerp(s.muzzle, 0.5), 0.109);
        // A point may land on the front of an opposing cuirass. Avoid its
        // interior, rather than treating all visible armour as untouchable.
        let lateral = same || s.chest.x.abs() > 0.33 || s.chest.z < 0.;
        let part = if lateral { Part::Flank } else { Part::Rider };
        self.add(part, s.chest, if lateral { 0.196 } else { 0.142 });
        self.add(part, s.chest + Vec3::Y * 0.177, 0.111);
        self.add(part, s.chest - Vec3::Y * 0.178, 0.168);
    }

    pub fn own(&mut self, s: Saddle) {
        self.add(Part::Mount, s.poll, 0.129);
        self.add(Part::Mount, s.poll.lerp(s.muzzle, 0.5), 0.12);
        self.add(Part::Mount, s.muzzle, 0.107);
        self.add(Part::Mount, s.poll - Vec3::new(0., 0.09, 0.132), 0.132);
        // Don't clear a face with the point only to bury the butt in the rider.
        self.add(Part::Rider, s.chest, 0.151);
        self.add(Part::Rider, s.chest + Vec3::Y * 0.17, 0.119);
    }
}

// Both halves pivot together around the issued elbow. In particular, the
// blade, guard, gauntlet and forearm are one rigid island (palette 15).
#[derive(Clone, Copy)]
struct Arm {
    joint: Vec3,
    grip: Vec3,
    point: Vec3,
    butt: Vec3,
    inv: Vec2,
}

impl Arm {
    fn from([joint, grip, butt, point]: [Vec3; 4]) -> Self {
        let inv = |p: Vec3| p.distance_squared(grip).max(1e-6).recip();
        Self {
            joint,
            grip,
            butt,
            point,
            inv: Vec2::new(inv(point), inv(butt)),
        }
    }

    fn turn(self, q: Quat) -> Self {
        let at = |p: Vec3| self.joint + q * (p - self.joint);
        Self {
            grip: at(self.grip),
            point: at(self.point),
            butt: at(self.butt),
            ..self
        }
    }

    fn gap2(self, p: Vec3) -> f32 {
        let r = p - self.grip;
        let dist = |d: Vec3, inv: f32| {
            let u = (r.dot(d) * inv).clamp(0., 1.);
            (r - d * u).length_squared()
        };
        dist(self.point - self.grip, self.inv.x).min(dist(self.butt - self.grip, self.inv.y))
    }

    fn cost(self, balls: &[Ball]) -> f32 {
        let mut value = 0.;
        for b in balls {
            let d = self.gap2(b.centre);
            let limit = b.radius + 0.032;
            if d < limit * limit {
                let depth = limit - d.sqrt();
                value += depth * depth;
            }
        }
        value
    }

    fn overlaps(self, balls: &[Ball]) -> Vec3 {
        let mut worst = Vec3::ZERO;
        for b in balls {
            let key = b.part as usize;
            worst[key] = worst[key].max(b.radius - self.gap2(b.centre).sqrt());
        }
        worst * 1000.
    }
}

fn rotation(v: Vec2) -> Quat {
    Quat::from_rotation_y(v.x) * Quat::from_rotation_x(-v.y)
}

#[derive(Default)]
pub(super) struct Posture {
    bend: Vec2,
    hinge: Vec3,
}

impl Posture {
    fn carry(&self, out: &mut Palette) {
        if self.bend.length_squared() <= 1e-7 {
            return;
        }
        // Let the shoulder follow part of the redirection. The chest turns
        // at the seat, the rigid weapon island turns at the moving elbow.
        // Keep the bit still; the glove carries its knot and half the slack.
        let seat = Vec3::from_slice(&out[1][4..]) + Vec3::Y * 0.866;
        let elbow = posed(&out[15], self.hinge);
        let v = self.bend;
        let ribs = Quat::from_euler(EulerRot::YXZ, 0.26 * v.x, -0.32 * v.y, -0.13 * v.x);
        let shift = seat - ribs * seat;
        for i in [2, 3, 9, 14] {
            transform(&mut out[i], ribs, shift);
        }
        let slack = Quat::IDENTITY.lerp(ribs, 0.5);
        transform(&mut out[13], slack, seat - slack * seat);
        let q = rotation(v);
        transform(&mut out[15], q, ribs * elbow + shift - q * elbow);
    }

    fn aim(&self, now: Arm, next: Arm, balls: &[Ball], phase: f32) -> Vec2 {
        let current = now.cost(balls);
        let future = next.cost(balls);
        if current + future < 0.00001 {
            return Vec2::ZERO;
        }
        let mut best = Vec2::ZERO;
        let mut price = current + 0.53 * future + self.bend.length_squared() * 0.019;
        // Keep a direct thrust at full extension. More room for a high
        // recovery or a compact, outside return before and after the bind.
        let strike = smooth(0.37, 0.53, phase) - smooth(0.61, 0.74, phase);
        let span = 1. - 0.23 * strike;
        for v in [
            self.bend,
            vec2(-0.10, 0.),
            vec2(0.10, 0.),
            vec2(-0.21, 0.),
            vec2(0.21, 0.),
            vec2(0., 0.16),
            vec2(-0.19, 0.18),
            vec2(0.19, 0.18),
            vec2(0., 0.34),
            vec2(-0.32, 0.10),
            vec2(0.32, 0.10),
            vec2(-0.14, -0.105),
            vec2(0.14, -0.105),
            vec2(0., -0.13),
        ] {
            let v = v * span;
            let q = rotation(v);
            let penalty = 0.015 * v.length_squared() + 0.019 * self.bend.distance_squared(v);
            let cost = now.turn(q).cost(balls) + penalty;
            if cost >= price {
                continue;
            }
            let total = cost + 0.53 * next.turn(q).cost(balls);
            if total < price {
                price = total;
                best = v;
            }
        }
        best
    }

    pub fn play(
        &mut self,
        score: Score,
        phase: Option<f32>,
        dt: f32,
        space: &mut Space,
        out: &mut Palette,
    ) {
        let Some((t, arm)) = phase.and_then(|t| score.arm(t).map(|p| (t, p))) else {
            // A clip can fade into travel mid-stroke. Let the guard unwind.
            self.bend *= (-dt * 31.).exp();
            self.carry(out);
            return;
        };
        self.hinge = arm[0];
        let Some(future) = score.arm(score.preview(t)) else {
            return;
        };
        let at = |p| posed(&out[15], p);
        let now = Arm::from(arm.map(at));
        let next = Arm::from(future.map(at));
        // Early reject before sampling candidates, including on empty ground.
        space.0.retain(|b| {
            let r = b.radius + 0.45;
            now.gap2(b.centre).min(next.gap2(b.centre)) < r * r
        });
        let envelope = smooth(0.025, 0.18, t) - smooth(0.79, 0.965, t);
        let goal = self.aim(now, next, &space.0, t) * envelope;
        let follow = 1. - (-dt * if goal.length_squared() > 0. { 30. } else { 20. }).exp();
        self.bend += ((goal - self.bend) * follow).clamp_length_max(dt * 4.5);
        self.carry(out);
        if bevy::log::tracing::enabled!(target:"empire_client::render::room",bevy::log::Level::TRACE)
        {
            let before = now.overlaps(&space.0);
            let actual = Arm::from(arm.map(|p| posed(&out[15], p)));
            let after = actual.overlaps(&space.0);
            trace!(target:"empire_client::render::room",
                "pass {} {} {} {} {} {} {} {} {} {} {}", score.id,t,
                before.x,before.y,before.z,after.x,after.y,after.z,
                self.bend.x,self.bend.y,actual.point.distance(now.point));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::exchange::Floor;
    use super::*;
    use crate::vat::score::guide;

    fn lance() -> Arm {
        Arm::from([
            vec3(-0.19, 1., 0.14),
            vec3(-0.25, 1., 0.32),
            vec3(-0.25, 1., -0.29),
            vec3(-0.25, 1., 1.31),
        ])
    }

    #[test]
    fn a_clear_point_is_not_a_clear_shaft_or_butt() {
        let a = lance();
        let pose = Posture::default();
        assert_eq!(pose.aim(a, a, &[], 0.56), Vec2::ZERO);
        for z in [-0.28, 0.71] {
            let mut space = Space::default();
            space.add(Part::Mount, vec3(-0.23, 1., z), 0.108);
            let turn = pose.aim(a, a, &space.0, 0.48);
            let next = a.turn(rotation(turn));
            assert!(next.cost(&space.0) < a.cost(&space.0) * 0.3);
            assert!((next.grip.distance(next.point) - a.grip.distance(a.point)).abs() < 1e-6);
            assert!((next.joint.distance(next.grip) - a.joint.distance(a.grip)).abs() < 1e-6);
        }
    }

    #[test]
    fn allies_and_enemy_mounts_use_facing_but_do_not_change_the_guard_target() {
        let mut floor = Floor::default();
        let s = Saddle::local(false, None);
        let peer = vec3(-0.91, 0., 0.61);
        let facing = Quat::from_rotation_y(std::f32::consts::FRAC_PI_2);
        floor.add(Vec3::ZERO, 0, Some(s));
        floor.add(peer, 0, Some(s.map(|p| peer + facing * p)));
        floor.add(vec3(0., 0., 1.), 8, None);
        let mut space = Space::default();
        let root = Transform::IDENTITY;
        assert_eq!(
            floor.opening(&root, 0, Some(&mut space)),
            floor.opening(&root, 0, None)
        );
        assert_eq!(space.0.len(), 6);
        assert!(lance().cost(&space.0) > 0.);
    }

    #[test]
    fn weapons_retain_their_issued_keys_and_converge_at_game_frame_rates() {
        let table: std::collections::HashMap<String, Vec<[i16; 9]>> =
            serde_json::from_str(include_str!("../score/mounted-arms.json")).expect("tracks");
        assert!(!table.is_empty());
        for (asset, arms) in table {
            let mut score = Score::default();
            score.marks = guide(&asset);
            assert_eq!(score.marks.expect("mounted").0.len(), arms.len());
            for i in 0..=40 {
                let t = i as f32 / 40.;
                let [elbow, fist, _, point] = score.arm(t).expect("tracked");
                assert!((0.04..0.28).contains(&elbow.distance(fist)), "{asset} {t}");
                assert_eq!(point, score.point(t));
            }
        }
        let mut score = Score::default();
        score.marks = guide("v2_knight_byzantine_med");
        let start = score.arm(0.56).expect("mounted");
        let obstacle = start[1].lerp(start[3], 0.5);
        let mut space = Space::default();
        space.add(Part::Mount, obstacle, 0.117);
        for fps in [30, 60, 144] {
            let mut p = Posture::default();
            let dt = 1. / fps as f32;
            let mut original = Palette::default();
            for row in &mut original[..16] {
                row[3] = 1.;
                row[7] = 1.;
            }
            for i in 0..fps {
                let mut out = original;
                let before = p.bend;
                p.play(
                    score,
                    (i < fps / 2).then_some(0.56),
                    dt,
                    &mut space,
                    &mut out,
                );
                for row in [1, 7, 8, 16, 17] {
                    assert_eq!(original[row], out[row]);
                }
                assert_eq!(out[2], out[9]);
                assert!(posed(&out[15], start[0]).distance(posed(&out[2], start[0])) < 1e-5);
                assert!(posed(&out[2], Vec3::Y * 0.866).distance(Vec3::Y * 0.866) < 1e-5);
                if i < fps / 2 {
                    assert!(before.distance(p.bend) <= 4.5 * dt + 1e-5);
                }
                if i == fps / 2 - 1 {
                    assert!(Arm::from(start.map(|v| posed(&out[15], v))).gap2(obstacle) > 0.01);
                }
            }
            assert!(p.bend.length() < 0.001);
        }
    }
}
