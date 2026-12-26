use empire_contracts::generated::{
    EntityActionState as Action, ResidentState, SimCommandDraftRole as Role, Vec2i,
};

use super::{Residents, alive, sheltering};
use crate::{
    economy::{
        city::cancel_orders,
        gathering::{distance_sq, has_tag},
        trade::assign_repair,
        world_helpers::point,
    },
    engine::{Entity, World},
};

impl Residents {
    pub(crate) fn militia_def_id(&self) -> &str {
        &self.rules.militia_def_id
    }

    pub(super) fn draft(
        &mut self,
        world: &mut World,
        owner: i32,
        center: &Vec2i,
        radius: i32,
        role: Role,
    ) -> bool {
        if radius <= 0 || self.next_draft == i32::MAX {
            return false;
        }
        let group = self.next_draft;
        let range = u128::from(radius.unsigned_abs()).pow(2);
        let mut formed = false;
        for (&id, person) in &mut self.people {
            if person.owner != owner || person.draft.is_some() {
                continue;
            }
            let Some(actor) = world
                .entities
                .get(id)
                .filter(|e| alive(e) && !sheltering(e))
            else {
                continue;
            };
            if distance_sq(center, &point(actor)) > range {
                continue;
            }
            if role == Role::Militia
                && (!crate::economy::unit_available(
                    world,
                    &world.players[&owner],
                    &self.rules.militia_def_id,
                ) || !world.change_resident_definition(id, &self.rules.militia_def_id))
            {
                continue;
            }
            person.delivery.interrupt(world, id);
            clear(world.entities.get_mut(id).expect("living resident"));
            person.draft = Some((group, role));
            person.state = ResidentState::Drafted;
            person.blocked = false;
            formed = true;
        }
        if formed {
            self.next_draft += 1;
            if role == Role::Repair {
                self.send_repair_crews(world)
            }
        }
        formed
    }

    pub(super) fn disband(&mut self, world: &mut World, owner: i32, group: i32) -> bool {
        let mut released = false;
        for (&id, person) in &mut self.people {
            let Some((current, role)) = person.draft else {
                continue;
            };
            if current != group || person.owner != owner {
                continue;
            }
            let Some(actor) = world.entities.get(id) else {
                continue;
            };
            if role != Role::Militia || actor.def_id == self.rules.militia_def_id {
                if role == Role::Militia
                    && !world.change_resident_definition(id, &self.rules.resident_def_id)
                {
                    continue;
                }
                clear(world.entities.get_mut(id).expect("draft member exists"));
            }
            // Older saves can contain drafted people already refitted to another unit.
            // Clear the draft without changing that unit's identity or orders.
            person.draft = None;
            person.state = ResidentState::Idle;
            released = true;
        }
        released
    }

    pub(super) fn send_repair_crews(&self, world: &mut World) {
        for (&id, person) in &self.people {
            if person.draft.is_none_or(|(_, role)| role != Role::Repair) {
                continue;
            }
            let Some(worker) = world
                .entities
                .get(id)
                .filter(|worker| worker.action == Action::Idle)
            else {
                continue;
            };
            let at = point(worker);
            let wall = world
                .entities
                .owned()
                .filter(|e| {
                    alive(e)
                        && e.is_complete
                        && e.owner_id == person.owner
                        && e.hp < e.max_hp
                        && has_tag(world.get_def_for_entity(e), &self.rules.repair_tag)
                })
                .map(|e| (distance_sq(&at, &point(e)), e.id))
                .min();
            if let Some((_, target)) = wall {
                assign_repair(world, person.owner, &[id], target);
            }
        }
    }
}

fn clear(actor: &mut Entity) {
    cancel_orders(actor);
    actor.cancel_march();
    actor.replace_waypoints(Vec::new());
    actor.command_queue.clear();
    actor.explicit_attack_target_id = None;
    actor.attack_ground_target = None;
    actor.target_entity_id = None;
    actor.gather_target_id = None;
    actor.drop_off_target_id = None;
    actor.action = Action::Idle;
}
