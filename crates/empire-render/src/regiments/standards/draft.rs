//! Inertia belongs to the cloth, not the whole pole. Read only continuous
//! movement of the same visible carrier. The shaft can still duck under a
//! gate or lean for a charge without the fabric turning it into a rudder.
use super::Order;
use bevy::prelude::*;

#[derive(Default)]
pub(super) struct Draft {
    last: Option<(u32, Vec2, f32)>,
    air: Vec2,
}

impl Draft {
    pub(super) fn follow(
        &mut self,
        bearer: u32,
        foot: Vec2,
        t: f32,
        reduced: bool,
        order: &mut Order,
    ) {
        if reduced {
            *self = Self::default();
            return;
        }
        let Some((prior, prev, then)) = self.last.replace((bearer, foot, t)) else {
            return;
        };
        let dt = t - then;
        let travel = foot - prev;
        if bearer != prior || !(0.0..=0.24).contains(&dt) || travel.length() > 0.08 + 6.5 * dt {
            self.air = Vec2::ZERO;
            return;
        }
        if dt > 0. {
            // A light length of trailing cloth takes the turn a fraction
            // after the carrier. A stop dies away without overshoot.
            let speed = (travel / dt).clamp_length_max(4.6);
            self.air = self.air.lerp(speed, 1. - (-8.8 * dt).exp());
        }
        let along = Vec2::new(0.868, -0.496);
        let cross = along.perp().dot(self.air);
        let pressure = 0.20 * self.air.length() - 0.335 * along.dot(self.air);
        // Twist around the local staff, never about world vertical.
        let yaw = 0.51 * (cross * 0.56).tanh();
        order.pose.rotation *= Quat::from_rotation_y(yaw);
        order.tension = (31. + 31. * pressure.clamp(-1., 1.)).round() as u32;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::regiments::standards::{Kind, order};

    #[test]
    fn a_march_fills_the_fly_but_cannot_change_staff_lean_or_jump_between_carriers() {
        let mut draft = Draft::default();
        let tilt = Quat::from_rotation_x(-0.28);
        let show = |d: &mut Draft, who, foot, t, reduced| {
            let mut o = order(Kind::LightCavalry, 1, 1, Vec3::ZERO, tilt, 0.61);
            d.follow(who, foot, t, reduced, &mut o);
            assert!((o.pose.rotation * Vec3::Y).distance(tilt * Vec3::Y) < 1e-5);
            o
        };
        let rest = show(&mut draft, 1, Vec2::ZERO, 0., false);
        let foot = Vec2::new(-0.092, 0.117);
        let pull = show(&mut draft, 1, foot, 0.05, false);
        assert!(pull.tension > rest.tension);
        let angle = pull.pose.rotation.angle_between(tilt);
        assert!(angle > 0.04 && angle < 0.52);
        assert_eq!(show(&mut draft, 1, foot, 0.05, false).pose, pull.pose);
        let stop = show(&mut draft, 1, foot, 0.21, false);
        assert!(stop.pose.rotation.angle_between(tilt) < angle);
        let peer = show(&mut draft, 2, foot * 3., 0.26, false);
        assert_eq!(peer.pose, rest.pose);
        assert_eq!(peer.tension, rest.tension);
        assert_eq!(show(&mut draft, 2, Vec2::ONE, 0.27, false).pose, rest.pose);
        assert_eq!(
            show(&mut draft, 2, Vec2::ONE + foot, 0.32, true).pose,
            rest.pose
        );
    }
}
