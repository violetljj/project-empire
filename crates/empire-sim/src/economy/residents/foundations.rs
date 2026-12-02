use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState as Action, EntityKind};

use super::{Residents, alive, assignment::rank, sheltering};
use crate::{
    economy::{
        city::start_building,
        gathering::distance_sq,
        world_helpers::{basic_path, construction_power_milli, footprint, point, profile, reach},
    },
    engine::{Entity, World},
    nav::building_attack_path,
};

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
        let mut staffing = BTreeMap::<u32, usize>::new();
        let mut open = Vec::new();
        for actor in world.entities.iter().filter(|actor| alive(actor)) {
            if let Some(site) = actor.target_entity_id.filter(|&site| building(actor, site)) {
                *staffing.entry(site).or_default() += 1;
            }
            if !actor.is_complete
                && actor.owner_id >= 0
                && world.get_def_for_entity(actor).kind == EntityKind::Building
            {
                open.push(actor.id);
            }
        }
        open.sort_unstable();
        for site in open {
            let vacancies = self
                .rules
                .max_builders_per_foundation
                .saturating_sub(staffing.get(&site).copied().unwrap_or_default());
            if vacancies != 0 {
                self.crew_foundation(world, site, vacancies);
            }
        }
    }

    fn crew_foundation(&mut self, world: &mut World, site: u32, mut vacancies: usize) {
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
                candidates.push((priority, distance_sq(&point(actor), &to), id));
            }
        }
        candidates.sort_unstable();
        for (_, _, id) in candidates {
            let target = world.entities.get(site).expect("live foundation");
            let actor = world.entities.get(id).expect("available resident");
            let def = world.get_def_for_entity(target);
            let travel = profile(world, actor);
            let route = if reach(world, actor, target) {
                Vec::new()
            } else {
                let from = point(actor);
                let route = if def.footprint.blocks_movement {
                    building_attack_path(&world.nav, &from, &to, footprint(target, def), travel)
                } else {
                    basic_path(world, &from, &to, travel)
                };
                if route.is_empty() {
                    continue;
                }
                route
            };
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
