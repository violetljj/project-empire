use super::jobs::position;
use super::motions::Motions;
use super::state::Motion;
use crate::engine::World;

/// Work crews and pursuit links are assembled once, then read by target.
/// Keep the old ordered-map member order without allocating a Vec per key.
#[derive(Default)]
pub(super) struct TargetRoster(Vec<(u32, u32)>);

impl TargetRoster {
    pub fn clear(&mut self) {
        self.0.clear();
    }

    pub fn add(&mut self, target: u32, actor: u32) {
        self.0.push((target, actor));
    }

    pub fn finish(&mut self) {
        self.0.sort_unstable();
    }

    pub fn members(&self, target: u32) -> &[(u32, u32)] {
        let start = self.0.partition_point(|&(key, _)| key < target);
        let tail = &self.0[start..];
        &tail[..tail.partition_point(|&(key, _)| key == target)]
    }
}

#[derive(Default)]
pub(super) struct RouteFollowers {
    candidates: Vec<u32>,
    followers: TargetRoster,
}

impl RouteFollowers {
    pub fn restore(motion: &Motions) -> Self {
        let mut links = Self::default();
        for (id, state) in motion.iter() {
            links.record(id, state);
        }
        links
    }

    /// A pursuit's final waypoint follows the target's actual position.
    /// Keep actor order, including for the first tick after a load.
    pub fn refresh_targets(&mut self, world: &mut World, motion: &mut Motions) {
        for id in self.candidates.drain(..) {
            let Some(state) = motion.get_mut(&id) else {
                continue;
            };
            let target = state.lookup_target(|| world.entities.get(id));
            let Some(point) = target.and_then(|id| world.entities.get(id)).map(position) else {
                continue;
            };
            if let Some(e) = world.entities.get_mut(id) {
                state.update_linked_point(e, &point);
            }
        }
    }

    // Preparing the job is the only place a new target can be bound.
    // Recovery may retain or discard it; check live revisions again below.
    pub fn record(&mut self, actor: u32, state: &Motion) {
        if state.has_link() {
            self.candidates.push(actor);
        }
    }

    pub fn sample(&mut self, world: &World, motion: &Motions) {
        self.followers.clear();
        for &id in &self.candidates {
            if let Some(state) = motion.get(&id)
                && let Some(target) = state.lookup_target(|| world.entities.get(id))
            {
                self.followers.add(target, id);
            }
        }
        self.followers.finish();
    }

    pub fn refresh_one(&self, world: &mut World, motions: &mut Motions, moved: u32) {
        let followers = self.followers.members(moved);
        if followers.is_empty() {
            return;
        }
        let Some(point) = world.entities.get(moved).map(position) else {
            return;
        };
        for &(_, id) in followers {
            if let Some(e) = world.entities.get_mut(id)
                && let Some(state) = motions.get_mut(&id)
                && state.target(e) == Some(moved)
            {
                state.update_linked_point(e, &point);
            }
        }
    }
}

#[test]
fn flat_target_roster_matches_the_ordered_actor_map_between_frames() {
    use std::collections::BTreeMap;
    let mut groups = TargetRoster::default();
    for count in [0, 125, 4, 90, 0] {
        groups.clear();
        let mut old = BTreeMap::<u32, Vec<u32>>::new();
        for id in 0..count {
            let target = (id * 7) % 19;
            groups.add(target, id);
            old.entry(target).or_default().push(id);
        }
        groups.finish();
        for target in (0..21).chain([u32::MAX]) {
            let actual: Vec<_> = groups.members(target).iter().map(|&(_, id)| id).collect();
            assert_eq!(actual, old.remove(&target).unwrap_or_default());
        }
    }
}
