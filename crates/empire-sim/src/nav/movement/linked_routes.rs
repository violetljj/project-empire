use std::collections::BTreeMap;

use super::jobs::position;
use super::state::Motion;
use crate::engine::World;

/// The direct TS pursuit stores an entity reference as the final waypoint.
/// Reproduce its position changes while preserving the waypoint's identity.
pub(super) fn refresh_targets(world: &mut World, motion: &mut BTreeMap<u32, Motion>) {
    for (&id, state) in motion {
        let target = world.entities.get(id).and_then(|e| state.target(e));
        let Some(point) = target.and_then(|id| world.entities.get(id)).map(position) else {
            continue;
        };
        if let Some(e) = world.entities.get_mut(id) {
            state.update_linked_point(e, &point);
        }
    }
}

pub(super) struct RouteFollowers(BTreeMap<u32, Vec<u32>>);

impl RouteFollowers {
    pub fn new(world: &World, motion: &BTreeMap<u32, Motion>) -> Self {
        let mut followers = BTreeMap::<u32, Vec<u32>>::new();
        for (&id, state) in motion {
            if let Some(target) = world.entities.get(id).and_then(|e| state.target(e)) {
                followers.entry(target).or_default().push(id);
            }
        }
        Self(followers)
    }

    pub fn refresh_one(&self, world: &mut World, motions: &mut BTreeMap<u32, Motion>, moved: u32) {
        let Some(followers) = self.0.get(&moved) else {
            return;
        };
        let Some(point) = world.entities.get(moved).map(position) else {
            return;
        };
        for &id in followers {
            if let Some(e) = world.entities.get_mut(id)
                && let Some(state) = motions.get_mut(&id)
                && state.target(e) == Some(moved)
            {
                state.update_linked_point(e, &point);
            }
        }
    }
}
