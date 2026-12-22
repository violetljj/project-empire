//! An outer workshop can give an empty house its first household even when
//! there are no vacant population slots. This changes an address, never an
//! actor's position, orders, job, belongings or any household clock.
use super::{
    Residents,
    market::{frontage, streets},
};
use crate::{
    economy::{
        gathering::distance_sq,
        residents::sheltering,
        world_helpers::{building_rect, point},
    },
    engine::{Entity, World},
    mechanics::packable,
};
use empire_contracts::generated::ResidentState;
use std::collections::BTreeMap;

impl Residents {
    pub(in crate::economy::residents) fn settle_workers(&mut self, world: &World) {
        let mut counts = BTreeMap::<_, i32>::new();
        for id in self.people.values().filter_map(|p| p.home) {
            *counts.entry(id).or_default() += 1;
        }
        let count = |id: u32| counts.get(&id).copied().unwrap_or_default();
        let peaceful = |site: &Entity| {
            site.last_combat_tick.is_none_or(|last| {
                world.tick.saturating_sub(last as u32) >= self.rules.shelter_calm_ticks
            })
        };
        let radius = u128::from(self.rules.market_radius_milli.unsigned_abs());
        let vacancies: Vec<_> = self
            .homes
            .iter()
            .filter_map(|(&id, home)| {
                let site = world.entities.get(id)?;
                (count(id) < self.rules.tiers[home.tier].capacity.min(2)
                    && home.needs.is_empty()
                    && !world.players[&home.owner].defeated
                    && peaceful(site)
                    && !packable::packing(world, id))
                .then_some(site)
            })
            .collect();
        if vacancies.is_empty() {
            return;
        }

        // One newcomer per seat and census window. Prefer a vacant house,
        // then the longest useful reduction in the trip to a steady job.
        let mut choices = BTreeMap::new();
        for (&id, worker) in &self.people {
            let (Some(old), Some(job)) = (worker.home, worker.job) else {
                continue;
            };
            if count(old) < 3
                || worker.state != ResidentState::Working
                || worker.draft.is_some()
                || worker.auto_foundation.is_some()
                || worker.blocked
                || worker.working_elsewhere
                || self
                    .jobs
                    .get(&job)
                    .is_none_or(|site| site.owner != worker.owner)
            {
                continue;
            }
            let (Some(person), Some(shop), Some(origin)) = (
                world.entities.get(id),
                world.entities.get(job),
                world.entities.get(old),
            ) else {
                continue;
            };
            if !peaceful(person)
                || !peaceful(shop)
                || sheltering(person)
                || packable::packing(world, job)
            {
                continue;
            }
            let from = distance_sq(&point(origin), &point(shop)).isqrt();
            if from <= radius {
                continue;
            }
            let Some(workplace) = building_rect(shop, world.get_def_for_entity(shop)) else {
                continue;
            };
            let mut lanes = None;
            for home in vacancies
                .iter()
                .filter(|site| site.owner_id == worker.owner)
            {
                let to = distance_sq(&point(home), &point(shop)).isqrt();
                if to > radius
                    || to + radius / 2 > from
                    || distance_sq(&point(home), &point(person)) > radius * radius
                {
                    continue;
                }
                let Some(lot) = building_rect(home, world.get_def_for_entity(home)) else {
                    continue;
                };
                let (steps, to_job) = lanes.get_or_insert_with(|| {
                    let steps = streets(world, person, &self.rules);
                    let to_job = frontage(world, &steps, workplace);
                    (steps, to_job)
                });
                let Some(to_job) = *to_job else { break };
                let Some(walk) = frontage(world, steps, lot) else {
                    continue;
                };
                if (walk + to_job) * crate::math::MILLI_TILE > self.rules.market_radius_milli {
                    continue;
                }
                let key = (
                    count(home.id),
                    std::cmp::Reverse(from - to),
                    walk,
                    home.id,
                    id,
                );
                let best = choices.entry(worker.owner).or_insert(key);
                *best = key.min(*best);
            }
        }
        for (_, _, _, home, id) in choices.into_values() {
            let worker = self.people.get_mut(&id).expect("active worker");
            if let (Some(origin), Some(job)) = (worker.home, worker.job) {
                worker.last_move = Some(super::super::HomeMove {
                    tick: world.tick,
                    origin,
                    home,
                    job,
                });
            }
            worker.home = Some(home);
        }
    }
}
