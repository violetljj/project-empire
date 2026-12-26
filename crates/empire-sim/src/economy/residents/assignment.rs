use empire_contracts::generated::{
    EntityActionState as Action, ResidentState, Vec2i, WorkPriority,
};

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

#[derive(Clone, Default)]
pub(super) struct Attendance {
    assigned: i32,
    blocked: i32,
    sheltered: i32,
    away: i32,
}

impl Attendance {
    pub(super) fn record(&mut self, person: &super::Resident) {
        self.assigned += 1;
        self.blocked += i32::from(person.blocked);
        self.sheltered += i32::from(person.state == ResidentState::Sheltered);
        self.away += i32::from(person.state == ResidentState::Drafted || person.working_elsewhere);
    }
}

struct Candidate {
    id: u32,
    owner: i32,
    held_rank: u8,
    position: Vec2i,
}

impl Residents {
    pub(super) fn assign(&mut self, world: &mut World) {
        // Preserve existing posts, including a drafted resident's or evacuee's place.
        for job in self.jobs.values_mut() {
            job.assigned = 0;
        }
        for (&id, person) in &mut self.people {
            let Some(site) = person.job else { continue };
            if let Some(job) = self.jobs.get_mut(&site)
                && job.owner == person.owner
                && job.assigned < job.slots
            {
                job.assigned += 1;
            } else {
                person.delivery.reassign(world, id);
                person.job = None;
            }
        }
        let Some(highest_open) = self
            .jobs
            .values()
            .filter(|job| job.assigned < job.slots)
            .map(|job| rank(job.priority))
            .max()
        else {
            return;
        };
        // Only a selected worker changes orders or post. Once chosen they
        // cannot move again: the remaining priorities are equal or lower.
        let mut available = Vec::new();
        for (&id, person) in &self.people {
            if person.draft.is_some() || person.auto_foundation.is_some() {
                continue;
            }
            let held_rank = person.job.map_or(0, |site| rank(self.jobs[&site].priority));
            if held_rank >= highest_open {
                continue;
            }
            let actor = world.entities.get(id).expect("resident exists");
            if sheltering(actor)
                || matches!(actor.action, Action::Building | Action::Repairing)
                || super::ordered_elsewhere(actor)
                || (person.job.is_none() && !person.stroll.available(actor))
            {
                continue;
            }
            available.push(Candidate {
                id,
                owner: person.owner,
                held_rank,
                position: point(actor),
            });
        }
        // Higher priority can draw workers from a lower priority site. Equal priorities
        // keep incumbents, then select the closest available person/site pair by IDs.
        for priority in [WorkPriority::High, WorkPriority::Normal, WorkPriority::Low] {
            while !available.is_empty() {
                let mut best = None;
                for (&site, job) in self
                    .jobs
                    .iter()
                    .filter(|(_, job)| job.priority == priority && job.assigned < job.slots)
                {
                    let position = point(world.entities.get(site).expect("workplace exists"));
                    for (index, worker) in available.iter().enumerate() {
                        if worker.owner != job.owner || worker.held_rank >= rank(priority) {
                            continue;
                        }
                        let key = (
                            distance_sq(&worker.position, &position),
                            site,
                            worker.id,
                            index,
                        );
                        if best.is_none_or(|previous| key < previous) {
                            best = Some(key)
                        }
                    }
                }
                let Some((_, site, id, index)) = best else {
                    break;
                };
                available.swap_remove(index);
                let person = self.people.get_mut(&id).expect("assigned resident");
                person.stroll.interrupt(world, id);
                if let Some(previous) = person.job.replace(site) {
                    self.jobs
                        .get_mut(&previous)
                        .expect("previous post counted")
                        .assigned -= 1;
                    person.delivery.reassign(world, id);
                }
                self.jobs.get_mut(&site).expect("selected post").assigned += 1;
            }
        }
    }

    pub(super) fn refresh_outputs(&mut self) {
        for person in self.people.values() {
            if let Some(post) = person.job.and_then(|id| self.jobs.get_mut(&id)) {
                post.attendance.record(person);
            }
        }
        self.publish_outputs();
    }

    pub(super) fn publish_outputs(&mut self) {
        for job in self.jobs.values_mut() {
            let Attendance {
                assigned,
                blocked,
                sheltered,
                away,
            } = std::mem::take(&mut job.attendance);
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
