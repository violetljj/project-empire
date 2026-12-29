//! Make room with the *body* of an ox cart, not just its root. Road
//! directions are from the current public presentation, not trade endpoints.
//! Snapshot before advancing either yoke so that order never picks a winner.
use super::steering::Steering;
use crate::battlefield::{deck_lane, ground_height, water_surface};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_host::runner::WorldView;

#[derive(Default)]
pub(in crate::traffic) struct Road(Vec<Wagon>);

#[derive(Clone, Copy)]
pub(super) struct Wagon {
    id: u32,
    at: Vec2,
    road: Vec2,
    yoke: Vec2,
    scale: f32,
}

impl Wagon {
    pub(super) fn observe(id: u32, root: &Transform, axle: &Steering) -> Self {
        let road = (root.rotation * Vec3::Z).xz().normalize_or(Vec2::Y);
        Self {
            id,
            at: root.translation.xz(),
            road,
            yoke: axle.forward().unwrap_or(road),
            scale: root.scale.x,
        }
    }

    fn avoid(self, other: Self) -> Vec2 {
        let delta = self.at - other.at;
        let width = ((self.scale + other.scale) * 0.5).clamp(0.64, 1.2);
        if self.id == other.id || delta.length_squared() >= (4.8 * width).powi(2) {
            return Vec2::ZERO;
        }
        let range = delta.length() / width;
        // Pick the nearer side of the shared road. Two exactly collinear
        // drivers each take their own right; mirrored calls agree even then.
        let axis = (self.road - other.road).normalize_or_zero();
        let side = Vec2::new(axis.y, -axis.x);
        let space = delta.dot(side) / width;
        let normal = if space < -0.03 { -side } else { side };
        let facing = ((-self.road.dot(other.road) - 0.36) / 0.26).clamp(0., 1.);
        let passing = facing * ((4.8 - range) / 1.05).clamp(0., 1.);
        // The wheels pass first on a straight road. At a turnaround the
        // animal's head describes an arc well outside the wheel track.
        let sweep = (other.yoke - self.yoke).dot(normal).max(0.);
        let step = (0.5 * (1.125 - space.abs()) + 0.307 * sweep).clamp(0., 0.55);
        // A crossing driver must wait clear of the axle, but two parked
        // carts facing the same way should never drift apart.
        let away = delta.normalize_or_zero();
        let cross = other.yoke.dot(away).max(0.) + (-self.yoke).dot(away).max(0.);
        let across = ((2.15 - range) / 0.46).clamp(0., 1.)
            * ((cross - 0.38) / 0.50).clamp(0., 1.)
            * (1. - passing);
        width * (normal * (passing * step) + away * (0.198 * across))
    }
}

impl Road {
    pub(super) fn gather(&mut self, view: Option<&WorldView>, carts: impl Iterator<Item = Wagon>) {
        self.0.clear();
        let Some(view) = view else { return };
        self.0
            .extend(carts.filter(|c| view.entities.binary_search_by_key(&c.id, |e| e.id).is_ok()));
        self.0
            .sort_unstable_by(|a, b| a.at.x.total_cmp(&b.at.x).then(a.id.cmp(&b.id)));
    }
    pub(super) fn yield_to(
        &self,
        here: Wagon,
        field: Option<&BattlefieldMap>,
        view: Option<&WorldView>,
    ) -> Vec2 {
        if self.0.len() < 2 {
            return Vec2::ZERO;
        }
        let Some(map) = field.map(|f| &f.document) else {
            return Vec2::ZERO;
        };
        let Some(seat) = view.and_then(|v| v.player_view.as_deref()) else {
            return Vec2::ZERO;
        };
        let from = self.0.partition_point(|c| c.at.x < here.at.x - 5.8);
        let to = self.0.partition_point(|c| c.at.x <= here.at.x + 5.8);
        let step = self.0[from..to]
            .iter()
            .map(|&c| here.avoid(c))
            .sum::<Vec2>()
            .clamp_length_max(0.55 * here.scale);
        if step.length_squared() < 1e-8 {
            return Vec2::ZERO;
        }
        let at = here.at;
        let dest = deck_lane(map, at, at + step, 0.52 * here.scale);
        let tile = dest.floor().as_ivec2();
        if !seat.is_visible(tile.x, tile.y)
            || water_surface(map, dest.x, dest.y).is_some()
            || (ground_height(map, dest.x, dest.y) - ground_height(map, at.x, at.y)).abs() > 0.085
        {
            return Vec2::ZERO;
        }
        dest - at
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn driver(id: u32, at: Vec2, road: Vec2) -> Wagon {
        Wagon {
            id,
            at,
            road,
            yoke: road,
            scale: 1.,
        }
    }

    #[test]
    fn two_yokes_allow_room_for_both_wheels_without_a_preferred_query_order() {
        let first = driver(1, Vec2::ZERO, Vec2::X);
        for gap in [-0.79, -0.37, 0., 0.41, 0.91] {
            let second = driver(2, Vec2::new(2., gap), Vec2::NEG_X);
            let a = first.avoid(second);
            let b = second.avoid(first);
            assert!((a + b).length() < 0.00001);
            assert!((gap + b.y - a.y).abs() > 1.08);
            assert!(a.x.abs() < 0.0001);
        }
        assert_eq!(first.avoid(first), Vec2::ZERO);
        assert_eq!(first.avoid(driver(2, Vec2::Y, Vec2::X)), Vec2::ZERO);
        assert_eq!(
            first.avoid(driver(2, Vec2::X * 6., Vec2::NEG_X)),
            Vec2::ZERO
        );
    }

    #[test]
    fn the_head_swing_requires_more_space_at_an_exchange_than_on_a_straight() {
        let a = driver(1, Vec2::new(15., 19.42), Vec2::X);
        let b = driver(2, Vec2::new(16.96, 19.05), Vec2::NEG_X);
        let turning = Wagon {
            yoke: Vec2::new(0.74, -0.673),
            ..a
        };
        assert!(turning.avoid(b).y > a.avoid(b).y + 0.10);
    }
}
