//! The bearer lowers his pole and trails the cloth down the lane while
//! crossing a public arcade. The socket, the rider and the sim never move.
//! Build the handful of approaches in the existing, fog-filtered actor pass.
use bevy::prelude::*;
use std::collections::HashMap;

#[derive(Default)]
pub(super) struct Streets(HashMap<IVec2, (Vec2, bool)>);

impl Streets {
    pub(super) fn clear(&mut self) {
        self.0.clear();
    }

    pub(super) fn mark(&mut self, root: &Transform) {
        let here = root.translation.xz();
        let horizontal = (root.rotation * Vec3::Z).x.abs() > 0.5;
        let half = if horizontal {
            Vec2::new(4., 1.)
        } else {
            Vec2::new(1., 4.)
        };
        let a = (here - half).floor().as_ivec2();
        let b = (here + half).ceil().as_ivec2();
        for x in a.x..b.x {
            for z in a.y..b.y {
                let key = IVec2::new(x, z);
                // Two opposing approaches can meet in a short block.
                let mid = key.as_vec2() + 0.5;
                let slot = self.0.entry(key).or_insert((here, horizontal));
                if here.distance_squared(mid) < slot.0.distance_squared(mid) {
                    *slot = (here, horizontal);
                }
            }
        }
    }

    pub(super) fn lower(
        &self,
        at: Vec2,
        forward: Vec2,
        free: Quat,
        carry: &mut Option<Vec2>,
    ) -> Quat {
        let Some(&(mid, horizontal)) = self.0.get(&at.floor().as_ivec2()) else {
            *carry = None;
            return free;
        };
        let axis = if horizontal { Vec2::X } else { Vec2::Y };
        let along = (at - mid).dot(axis).abs();
        let t = ((3.95 - along) / 1.21).clamp(0., 1.);
        if t <= 0. {
            *carry = None;
            return free;
        }
        // A turn under the arch does not whip a full staff through the shop.
        let trail = match *carry {
            Some(saved) if saved.dot(axis).abs() > 0.5 => saved,
            _ if forward.dot(axis) >= 0. => -axis,
            _ => axis,
        };
        *carry = Some(trail);
        let lower = Quat::from_rotation_y((-trail.y).atan2(trail.x)) * Quat::from_rotation_z(-0.47);
        free.slerp(lower, t * t * (3. - 2. * t))
    }
}

#[test]
fn the_lance_clears_the_lintel_and_the_silk_runs_along_the_stalls() {
    for (yaw, direction) in [(0., Vec2::Y), (std::f32::consts::FRAC_PI_2, Vec2::X)] {
        let mut streets = Streets::default();
        let centre = Vec2::new(18., 19.);
        streets.mark(
            &Transform::from_xyz(centre.x, 0., centre.y).with_rotation(Quat::from_rotation_y(yaw)),
        );
        for side in [1., -1.] {
            let mut last = None;
            let free = Quat::IDENTITY;
            let at = centre + 0.5 * direction.perp();
            let low = streets.lower(at, direction * side, free, &mut last);
            assert!(0.66 + (low * Vec3::Y).y * 1.571 <= 2.15);
            assert!((low * Vec3::X).xz().dot(direction * side) < -0.8);
            assert!(low.abs_diff_eq(streets.lower(at, direction * -side, free, &mut last), 0.001));
            assert_eq!(
                streets.lower(at + 5. * direction, direction, free, &mut last),
                free
            );
        }
    }
}
