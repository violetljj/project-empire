//! Mounted takes already contain four independent footfalls. Retain the
//! authored saddle / rein / hoof poses; change their clock, not the skeleton.
use super::{Actor, EntityView, VatUnitKind};
use bevy::prelude::*;

#[derive(Default)]
pub(in crate::actors) struct Ride {
    rate: f32,
    pace: f32,
    cruise: f32,
    lean: Vec3,
    pub(super) collected: bool,
    pub(super) charge: Option<(i32, u32)>,
    pub(super) catch: f32,
}

impl Actor {
    pub(crate) fn saddle(&self) -> Vec3 {
        self.ride.lean
    }

    pub(crate) fn gallop(&self) -> f32 {
        self.ride.cruise
    }
}

impl Ride {
    pub(super) fn intercept(
        &mut self,
        e: &EntityView,
        now: u32,
        stops: &[(i32, Vec2)],
    ) -> Option<f32> {
        // First sight of a halted rank (or a restored save) is not a hit.
        let (id, last) = self.charge.take()?;
        if Some(id) != e.regiment_id || now.checked_sub(last)? > 4 {
            return None;
        }
        let here = Vec2::new(e.x as f32, e.y as f32) * 0.001;
        let travel = stops
            .iter()
            .find(|(riders, _)| *riders == id)
            .map_or(0., |(_, at)| here.distance(*at).min(4.) * 0.041);
        Some(travel + super::hash01(e.id, 6) * 0.026)
    }

    pub(super) fn approach(&self, delta: Vec3, from: Quat, goal: Quat, dt: f32) -> Vec3 {
        // While changing reins, let the forehand turn before opening the
        // stride. Bound the separation from the simulation, and pay back
        // the hold over several hoof beats rather than one long frame.
        let alignment = from.dot(goal);
        let release = ((alignment * alignment - 0.54) / 0.415).clamp(0., 1.);
        let cap = if self.collected { 1.48 } else { 4.4 };
        let step = (delta * (release * dt / (0.032 + dt))).clamp_length_max(dt * cap);
        // Reserve the first tenth of a stride for changing reins. Leave
        // enough room below the half-tile teleport gate for the next tick.
        let hold = (0.50 - 4.4 * dt).clamp(0.235, 0.365);
        delta - (delta - step).clamp_length_max(hold)
    }

    // Use filtered travel and separate entry / exit thresholds. Raw frame
    // displacement alone chatters between the two takes on a turn.
    pub(super) fn running(&self, already_running: bool) -> bool {
        self.cruise > if already_running { 0.58 } else { 0.74 }
    }

    pub(super) fn turn(&mut self, from: Quat, goal: Quat, distance: f32, dt: f32) -> Quat {
        if dt <= 0. {
            return from;
        }
        let local = (from.inverse() * goal) * Vec3::Z;
        let mut angle = local.x.atan2(local.z);
        // Keep the same rein through a tight U turn, including the frame
        // where the path alternates either side of 180 degrees.
        if angle.abs() > 3. && self.rate.abs() > 1. {
            angle = angle.abs().copysign(self.rate);
        }
        let speed = (distance / (dt * 3.2)).min(1.4);
        let smooth = |k: f32| 1. - (-dt * k).exp();
        self.pace = self.pace.lerp(speed, smooth(32.));
        self.cruise = self.cruise.lerp(speed, smooth(7.));
        // Open the turn promptly *before* translation. A fixed slow yaw
        // exhausts the separation allowance and launches the rider sideways.
        // The outside forefoot needs a wider, slower arc once at speed.
        // At blade distance replace the diagonal before bringing the
        // hindquarters through. Keep the open-field launch for pursuit.
        let limit = if self.collected {
            4.65 + 1.25 * self.pace.min(1.)
        } else {
            15.5 - 7.5 * self.cruise.min(1.)
        };
        let desired = (angle * 18.).clamp(-limit, limit);
        self.rate = self.rate.lerp(desired, smooth(39.)).clamp(-limit, limit);
        let step = self.rate * dt;
        let rotation = if angle.abs() < 0.0005 || (step.abs() >= angle.abs() && step * angle >= 0.)
        {
            self.rate = 0.;
            goal
        } else {
            (from * Quat::from_rotation_y(step)).normalize()
        };

        let bank = (self.rate / limit).clamp(-1., 1.) * self.pace.min(1.);
        let push = (self.pace - self.cruise).clamp(-0.65, 0.65);
        // Bend about the ground plane. The rider, horse and bridle share
        // one basis, so the saddle never separates on a hard stop.
        let target = Vec3::new(
            bank * 0.105,
            bank.abs() * 0.014 + (-push).max(0.) * 0.032,
            push * 0.093,
        );
        self.lean = self.lean.lerp(target, smooth(26.));
        if self.lean.length_squared() < 0.000001 {
            self.lean = Vec3::ZERO;
        }
        rotation
    }
}

/// Sole travel, in the unscaled model, per complete stance cycle.
/// Fitted to the ground-contact vertices of the v2 saddle families;
/// some couched lances use a shorter box-canter, others keep the open run.
/// Use each take's actual duration (12/30 or 16/30 s), never a unit ID.
pub(super) fn stride(kind: &VatUnitKind, clip: u32) -> Option<f32> {
    let bake = &kind.bake;
    if bake.params.waist <= 0.5 || !bake.clip_timing(clip).1 {
        return None;
    }
    let speed = if bake.find("charge") == Some(clip) {
        kind.saddle_speed.map_or(2.60, |pace| pace.charge)
    } else if bake.find("walk") != Some(clip) && bake.find("run") != Some(clip) {
        return None;
    } else if let Some(pace) = kind.saddle_speed {
        pace.stride
    } else if bake.params.waist > 0.8 {
        3.12
    } else if bake.find("charge").is_some() {
        2.79
    } else if bake
        .find("run")
        .is_some_and(|run| bake.clip_timing(run).0 > 0.5)
    {
        3.04
    } else {
        3.39
    };
    Some((speed * bake.clip_timing(clip).0).clamp(0.8, 2.1) * kind.figure_scale)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_visible_charge_stops_only_once_from_the_contact_outwards() {
        let mut ride = Ride::default();
        let unit = EntityView {
            regiment_id: Some(9),
            x: 3000,
            y: 2100,
            ..default()
        };
        let stops = [(9, Vec2::new(3., 2.))];
        assert_eq!(ride.intercept(&unit, 42, &stops), None);
        ride.charge = Some((9, 41));
        assert!(ride.intercept(&unit, 42, &stops).unwrap() < 0.035);
        assert_eq!(ride.intercept(&unit, 42, &stops), None);
        ride.charge = Some((9, 41));
        let wing = EntityView { x: 6400, ..unit };
        assert!(ride.intercept(&wing, 42, &stops).unwrap() > 0.135);
        ride.charge = Some((9, 22));
        assert_eq!(ride.intercept(&wing, 42, &stops), None);
    }

    #[test]
    fn changing_reins_does_not_launch_the_mount_tail_first() {
        let ride = Ride::default();
        let facing = Quat::IDENTITY;
        let goal = Quat::from_rotation_y(3.12);
        let d = -Vec3::Z * 0.19;
        assert_eq!(ride.approach(d, facing, goal, 0.016), Vec3::ZERO);
        let forward = ride.approach(d, goal, goal, 0.016);
        assert!(forward.z < 0. && forward.length() < 0.071);
    }

    #[test]
    fn crossing_reins_reserves_the_first_step_for_turning() {
        for fps in [30, 60, 144, 240] {
            let dt = 1. / fps as f32;
            let mut ride = Ride::default();
            let mut from = Quat::from_rotation_y(2.58);
            let mut pos = Vec3::ZERO;
            let mut lateral = 0.;
            for i in 1..=fps {
                let delta = Vec3::Z * (3.2 * dt * i as f32) - pos;
                assert!(delta.length() < 0.5);
                let step = ride.approach(delta, from, Quat::IDENTITY, dt);
                from = ride.turn(from, Quat::IDENTITY, step.length(), dt);
                lateral += (from.inverse() * step).x.abs();
                pos += step;
            }
            assert!(lateral < 0.34, "{fps}: {lateral}");
            assert!(pos.z > 3.06);
        }
    }

    #[test]
    fn mounted_cadence_has_a_dead_band() {
        let mut ride = Ride::default();
        for _ in 0..60 {
            ride.turn(Quat::IDENTITY, Quat::IDENTITY, 2.1 / 60., 1. / 60.);
        }
        assert!(!ride.running(false));
        assert!(ride.running(true));
        for _ in 0..30 {
            ride.turn(Quat::IDENTITY, Quat::IDENTITY, 3. / 60., 1. / 60.);
        }
        assert!(ride.running(false));
        for _ in 0..20 {
            ride.turn(Quat::IDENTITY, Quat::IDENTITY, 0., 1. / 60.);
        }
        assert!(!ride.running(true));
    }

    #[test]
    fn full_stride_banks_into_the_bend_and_releases_at_the_halt() {
        let mut ride = Ride::default();
        let dt = 1. / 60.;
        let pace = dt * 3.2;
        for _ in 0..40 {
            ride.turn(Quat::IDENTITY, Quat::IDENTITY, pace, dt);
        }
        let goal = Quat::from_rotation_y(2.2);
        let mut yaw = Quat::IDENTITY;
        for _ in 0..10 {
            let next = ride.turn(yaw, goal, pace, dt);
            assert!(yaw.angle_between(next) <= dt * 8.1);
            yaw = next;
        }
        assert!(ride.lean.x > 0.08);
        let frozen = ride.lean;
        assert_eq!(ride.turn(yaw, goal, 0., 0.), yaw);
        assert_eq!(ride.lean, frozen);
        for _ in 0..90 {
            yaw = ride.turn(yaw, goal, 0., dt);
        }
        assert_eq!(yaw, goal);
        assert_eq!(ride.lean, Vec3::ZERO);
    }
}
