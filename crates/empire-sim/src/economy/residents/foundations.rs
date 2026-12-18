use std::collections::BTreeMap;

#[cfg(test)]
mod tests;

use empire_contracts::generated::{EntityActionState as Action, EntityKind, SIM_TPS};

use super::{Residents, alive, assignment::rank, sheltering};
use crate::{
    economy::{
        city::start_building,
        gathering::distance_sq,
        world_helpers::{basic_path, construction_power_milli, footprint, point, profile, reach},
    },
    engine::{Entity, Roster, World},
    math::{MILLI_TILE, StateHasher},
    nav::frontage,
};

const STALL_TICKS: u32 = 8 * SIM_TPS;

/// Only needed while the entire crew is en route and every slot is spoken for.
#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct CrewWatch {
    since: u32,
    work: i32,
    positions: Vec<(u32, i32, i32)>,
}

impl CrewWatch {
    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        h.write_int(self.since as i32);
        h.write_int(self.work);
        h.write_int(self.positions.len() as i32);
        for &(id, x, y) in &self.positions {
            h.write_int(id as i32);
            h.write_int(x);
            h.write_int(y);
        }
    }

    fn stalled(&mut self, tick: u32, work: i32, crew: &[&Entity]) -> bool {
        // Compare to the start of the window, not the last sample: slow but
        // steady walking and builders taking a detour must both count.
        if self.work != work
            || self.positions.len() != crew.len()
            || self.positions.iter().zip(crew).any(|(&(id, x, y), e)| {
                id != e.id || (e.x - x).abs().max((e.y - y).abs()) >= MILLI_TILE / 2
            })
        {
            self.since = tick;
            self.work = work;
            self.positions.clear();
            self.positions.extend(crew.iter().map(|e| (e.id, e.x, e.y)));
            return false;
        }
        if tick.saturating_sub(self.since) < STALL_TICKS {
            return false;
        }
        self.since = tick;
        true
    }
}

pub(super) fn building(actor: &Entity, site: u32) -> bool {
    actor.action == Action::Building && actor.target_entity_id == Some(site) && !sheltering(actor)
}

fn release(world: &mut World, id: u32) {
    let actor = world.entities.get_mut(id).expect("assigned builder");
    actor.action = Action::Idle;
    actor.target_entity_id = None;
    actor.replace_waypoints(Vec::new());
}

impl Residents {
    pub(in crate::economy) fn admit_manual_builders(
        &mut self,
        world: &mut World,
        ids: &[u32],
        site: u32,
    ) -> Vec<u32> {
        let limit = self.rules.max_builders_per_foundation;
        let mut manual = 0;
        let mut automatic = Vec::new();
        for actor in world.entities.iter().filter(|actor| building(actor, site)) {
            if self.people.get(&actor.id).and_then(|p| p.auto_foundation) == Some(site) {
                automatic.push(actor.id);
            } else {
                manual += 1;
            }
        }
        let mut admitted = Vec::new();
        for &id in ids {
            if world
                .entities
                .get(id)
                .is_some_and(|actor| building(actor, site))
                && !automatic.contains(&id)
            {
                admitted.push(id);
            } else if manual < limit {
                manual += 1;
                admitted.push(id);
                automatic.retain(|&worker| worker != id);
                if let Some(person) = self.people.get_mut(&id) {
                    person.auto_foundation = None;
                }
            }
        }
        automatic.sort_unstable();
        let overflow = (manual + automatic.len()).saturating_sub(limit);
        for id in automatic.into_iter().rev().take(overflow) {
            self.people
                .get_mut(&id)
                .expect("automatic builder")
                .auto_foundation = None;
            release(world, id);
        }
        admitted
    }

    pub(super) fn crew_foundations(&mut self, world: &mut World) {
        let mut staffing = BTreeMap::<u32, Vec<u32>>::new();
        let mut open = Vec::new();
        for actor in world
            .entities
            .roster(Roster::Owned)
            .filter(|actor| alive(actor))
        {
            if let Some(site) = actor.target_entity_id.filter(|&site| building(actor, site)) {
                staffing.entry(site).or_default().push(actor.id);
            }
            if !actor.is_complete
                && actor.owner_id >= 0
                && world.get_def_for_entity(actor).kind == EntityKind::Building
            {
                open.push(actor.id);
            }
        }
        open.sort_unstable();
        self.crew_watches
            .retain(|site, _| open.binary_search(site).is_ok());
        for site in open {
            let ids = staffing.get(&site).map_or(&[][..], Vec::as_slice);
            let vacancies = self
                .rules
                .max_builders_per_foundation
                .saturating_sub(ids.len());
            if vacancies != 0 {
                self.crew_watches.remove(&site);
                self.crew_foundation(world, site, vacancies, None);
            } else if let Some(id) = self.stalled_builder(world, site, ids) {
                self.crew_foundation(world, site, 1, Some(id));
            }
        }
    }

    fn stalled_builder(&mut self, world: &World, site: u32, ids: &[u32]) -> Option<u32> {
        let target = world.entities.get(site).expect("live foundation");
        let crew: Vec<_> = ids
            .iter()
            .filter_map(|&id| world.entities.get(id))
            .collect();
        let replaceable = crew
            .iter()
            .filter(|actor| {
                self.people.get(&actor.id).is_some_and(|p| {
                    p.auto_foundation == Some(site)
                        && p.draft.is_none()
                        && p.owner == target.owner_id
                }) && actor.command_queue.is_empty()
                    && actor.march_goal.is_none()
            })
            .max_by_key(|actor| (distance_sq(&point(actor), &point(target)), actor.id));
        if replaceable.is_none() || crew.iter().any(|actor| reach(world, actor, target)) {
            self.crew_watches.remove(&site);
            return None;
        }
        if self.crew_watches.entry(site).or_default().stalled(
            world.tick,
            target.construction_work_done,
            &crew,
        ) {
            return replaceable.map(|actor| actor.id);
        }
        None
    }

    fn crew_foundation(
        &mut self,
        world: &mut World,
        site: u32,
        mut vacancies: usize,
        relief: Option<u32>,
    ) {
        let target = world.entities.get(site).expect("live foundation");
        let owner = target.owner_id;
        let to = point(target);
        let mut candidates = Vec::new();
        for (&id, person) in &self.people {
            if person.owner != owner || person.draft.is_some() || person.auto_foundation.is_some() {
                continue;
            }
            let actor = world.entities.get(id).expect("living resident");
            let priority = if let Some(job) = person.job {
                if sheltering(actor)
                    || !actor.command_queue.is_empty()
                    || !person.delivery.available_for_construction(actor)
                {
                    continue;
                }
                self.jobs.get(&job).map_or(0, |job| rank(job.priority))
            } else if person.stroll.available(actor) {
                0
            } else {
                continue;
            };
            if construction_power_milli(
                world,
                owner,
                world.get_def_for_entity(actor),
                world.get_def_for_entity(target),
            ) > 0
            {
                // On relief, prefer an already reachable side, then someone
                // not standing in the same queue. Normal hiring is unchanged.
                let access = if let Some(old) = relief
                    && !reach(world, actor, target)
                {
                    let stuck = world.entities.get(old).expect("active builder");
                    1 + u8::from(
                        distance_sq(&point(actor), &point(stuck)) < (MILLI_TILE as u128).pow(2),
                    )
                } else {
                    0
                };
                candidates.push((access, priority, distance_sq(&point(actor), &to), id));
            }
        }
        candidates.sort_unstable();
        for (_, _, _, id) in candidates {
            let target = world.entities.get(site).expect("live foundation");
            let actor = world.entities.get(id).expect("available resident");
            let def = world.get_def_for_entity(target);
            let travel = profile(world, actor);
            let route = if reach(world, actor, target) {
                Vec::new()
            } else {
                let from = point(actor);
                let route = if def.footprint.blocks_movement {
                    frontage::direct(
                        &world.nav,
                        &from,
                        &to,
                        footprint(target, def),
                        &def.footprint,
                        travel,
                    )
                } else {
                    basic_path(world, &from, &to, travel)
                };
                if route.is_empty() {
                    continue;
                }
                route
            };
            // Don't evict anyone until an eligible successor has a real
            // path. The outgoing builder is not a candidate in this scan.
            if let Some(old) = relief {
                self.people
                    .get_mut(&old)
                    .expect("automatic builder")
                    .auto_foundation = None;
                release(world, old);
                self.crew_watches.remove(&site);
            }
            let person = self.people.get_mut(&id).expect("available resident");
            person.delivery.interrupt(world, id);
            person.stroll.interrupt(world, id);
            person.auto_foundation = Some(site);
            start_building(world, id, site, route);
            vacancies -= 1;
            if vacancies == 0 {
                break;
            }
        }
    }
}
