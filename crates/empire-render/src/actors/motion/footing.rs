//! A small footprint in the figure's own axes. Opposite soles can be on
//! different faces of a crest. Sample the walkable surface, not the water
//! underneath a bridge, and don't give a flat formation extra GPU rows.
use crate::battlefield::{deck_height, ground_height};
use bevy::prelude::*;
use empire_contracts::map::MapDocument;

#[derive(Default)]
pub(in crate::actors) struct Footing {
    probe: Option<(Vec3, Vec2)>,
    pub(super) grade: Vec4,
    pub(super) changed: bool,
}

fn slopes(at: Vec3, right: Vec2, reach: Vec2, height: impl Fn(Vec2) -> f32) -> Vec4 {
    let forward = right.perp();
    let sample = |axis: Vec2, d: f32| {
        let delta = axis * d;
        Vec2::new(
            (height(at.xz() + delta) - at.y) / d,
            (at.y - height(at.xz() - delta)) / d,
        )
        .clamp(Vec2::splat(-0.52), Vec2::splat(0.52))
    };
    let x = sample(right, reach.x);
    let z = sample(forward, reach.y);
    Vec4::new(x.x, x.y, z.x, z.y)
}

impl Footing {
    pub(in crate::actors) fn fit(
        &mut self,
        map: &MapDocument,
        pose: &Transform,
        mounted: bool,
        invalidate: bool,
    ) {
        let at = pose.translation;
        let right = (pose.rotation * Vec3::X).xz();
        self.changed = false;
        // Walking samples at most once per few centimetres. Stationary
        // units don't touch the map at all, including on a paused slope.
        if !invalidate
            && self.probe.is_some_and(|(p, r)| {
                p.distance_squared(at) < 0.045 * 0.045 && r.dot(right) > 0.998
            })
        {
            return;
        }
        self.probe = Some((at, right));
        let reach = if mounted {
            Vec2::new(0.18, 0.43)
        } else {
            Vec2::new(0.12, 0.21)
        };
        let next = slopes(at, right, reach, |p| {
            deck_height(map, p.x, p.y).unwrap_or_else(|| ground_height(map, p.x, p.y))
        });
        let next = if next.abs().max_element() < 0.002 {
            Vec4::ZERO
        } else {
            next
        };
        self.changed = self.grade != next;
        self.grade = next;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_sides_of_a_ridge_and_a_turn_in_place() {
        let reach = Vec2::new(0.12, 0.43);
        let hill = |p: Vec2| -0.31 * p.x.abs() + 0.14 * p.y;
        for (axis, expected) in [
            (Vec2::X, Vec4::new(-0.31, 0.31, 0.14, 0.14)),
            (Vec2::Y, Vec4::new(0.14, 0.14, -0.31, 0.31)),
        ] {
            assert!(slopes(Vec3::ZERO, axis, reach, hill).abs_diff_eq(expected, 1e-5));
        }
    }

    #[test]
    fn flat_decks_stay_level_and_cliff_edges_do_not_extend_a_limb() {
        let reach = Vec2::splat(0.12);
        assert_eq!(slopes(Vec3::Y, Vec2::X, reach, |_| 1.), Vec4::ZERO);
        let cliff = slopes(Vec3::ZERO, Vec2::X, reach, |p| 20. * p.x);
        assert_eq!(cliff, Vec4::new(0.52, 0.52, 0., 0.));
    }
}
