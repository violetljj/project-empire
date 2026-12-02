use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState as Action, ResidentState, WorkPriority};

use super::{Residents, logistics::output_for, sheltering};
use crate::{
    economy::{gathering::distance_sq, world_helpers::point},
    engine::World,
};

pub(super) fn rank(priority: WorkPriority) -> u8 {
    match priority {
        WorkPriority::Low => 1,
        WorkPriority::Normal => 2,
        WorkPriority::High => 3,
    }
}

impl Residents {
    pub(super) fn assign(&mut self, world: &mut World) {
        // Preserve existing posts, including a drafted resident's or evacuee's place.
        let mut filled = BTreeMap::<u32, i32>::new();
        for (&id, person) in &mut self.people {
            let Some(site) = person.job else { continue };
            if self.jobs.get(&site).is_some_and(|job| {
                job.owner == person.owner && filled.get(&site).copied().unwrap_or(0) < job.slots
            }) {
                *filled.entry(site).or_default() += 1;
            } else {
                person.delivery.reassign(world, id);
                person.job = None;
            }
        }
        // Higher priority can draw workers from a lower priority site. Equal priorities
        // keep incumbents, then select the closest available person/site pair by IDs.
        for priority in [WorkPriority::High, WorkPriority::Normal, WorkPriority::Low] {
            loop {
                let mut best = None;
                for (&site, job) in self.jobs.iter().filter(|(site, job)| {
                    job.priority == priority && filled.get(site).copied().unwrap_or(0) < job.slots
                }) {
                    let position = point(world.entities.get(site).expect("workplace exists"));
                    for (&id, person) in &self.people {
                        if person.owner != job.owner
                            || person.draft.is_some()
                            || person.auto_foundation.is_some()
                            || person.job.is_some_and(|current| {
                                rank(self.jobs[&current].priority) >= rank(priority)
                            })
                        {
                            continue;
                        }
                        let actor = world.entities.get(id).expect("resident exists");
                        if sheltering(actor)
                            || matches!(actor.action, Action::Building | Action::Repairing)
                            || !actor.command_queue.is_empty()
                            || (person.job.is_none() && !person.stroll.available(actor))
                        {
                            continue;
                        }
                        let key = (distance_sq(&point(actor), &position), site, id);
                        if best.is_none_or(|previous| key < previous) {
                            best = Some(key)
                        }
                    }
                }
                let Some((_, site, id)) = best else { break };
                let person = self.people.get_mut(&id).expect("assigned resident");
                person.stroll.interrupt(world, id);
                if let Some(previous) = person.job.replace(site) {
                    *filled.get_mut(&previous).expect("previous post counted") -= 1;
                    person.delivery.reassign(world, id);
                }
                *filled.entry(site).or_default() += 1;
            }
        }
    }

    pub(super) fn refresh_outputs(&mut self) {
        let mut totals = BTreeMap::<u32, (i32, i32, i32, i32)>::new();
        for person in self.people.values() {
            let Some(site) = person.job else { continue };
            let (assigned, blocked, sheltered, away) = totals.entry(site).or_default();
            *assigned += 1;
            *blocked += i32::from(person.blocked);
            *sheltered += i32::from(person.state == ResidentState::Sheltered);
            *away += i32::from(person.state == ResidentState::Drafted || person.working_elsewhere);
        }
        for (&site, job) in &mut self.jobs {
            let (assigned, blocked, sheltered, away) =
                totals.get(&site).copied().unwrap_or_default();
            job.assigned = assigned;
            (job.output, job.stop_reason) = output_for(assigned, blocked, sheltered, away);
            if job.output == empire_contracts::generated::WorkplaceOutput::Normal
                && assigned < job.slots
            {
                job.output = empire_contracts::generated::WorkplaceOutput::Slowed;
            }
        }
    }
}
