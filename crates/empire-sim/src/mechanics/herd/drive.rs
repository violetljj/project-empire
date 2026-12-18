//! A raid changes control of an animal, not the physical capacity of its pen.
use empire_contracts::generated::{EntityActionState, EntityKind, SimEvent};

use super::{Mechanics, distance, pasture};
use crate::{
    engine::{Entity, Roster, World},
    rules::{has_truce, hostile},
};

// Include the current holder's soldiers. Looking only for enemies would swap
// the same animal back and forth on every scan while two armies stand still.
fn claimant(world: &World, animal: &Entity, military: &[u32], radius_sq: i64) -> Option<i32> {
    let mut best = radius_sq + 1;
    let mut closest = None;
    for &id in military {
        let soldier = world.entities.get(id).expect("herd threat retains its ID");
        let range = distance(soldier, animal);
        if range < best {
            best = range;
            closest = Some(soldier.owner_id);
        } else if range == best && closest != Some(soldier.owner_id) {
            // No uncontested claimant. Entity IDs must not settle an exact tie.
            closest = None;
        }
    }
    let owner = closest.filter(|&owner| owner != animal.owner_id)?;
    let attacker = world.players.get(&owner)?;
    let defender = world.players.get(&animal.owner_id)?;
    (!attacker.defeated
        && hostile(attacker, defender)
        && !has_truce(attacker, animal.owner_id, world.tick)
        && !has_truce(defender, owner, world.tick))
    .then_some(owner)
}

pub(super) fn contests(world: &mut World, state: &mut Mechanics, military: &mut Vec<u32>) {
    if world.treaty_remaining_ticks > 0
        || state
            .pastures
            .values()
            .all(|pasture| pasture.animals.is_empty())
    {
        return;
    }
    military.clear();
    military.extend(
        world
            .entities
            .roster(Roster::UnitsAndBuildings)
            .filter_map(|entity| {
                let def = world.get_def_for_entity(entity);
                (entity.is_complete
                    && entity.hp > 0
                    && entity.garrisoned_in_id.is_none()
                    && entity.owner_id >= 0
                    && def.kind == EntityKind::Unit
                    && def.tags.iter().any(|tag| tag == "military"))
                .then_some(entity.id)
            }),
    );
    if military.is_empty() {
        return;
    }
    for (&(site_id, index), pen) in &state.pastures {
        let Some(site) = world
            .entities
            .get(site_id)
            .filter(|e| e.is_complete && e.hp > 0)
        else {
            continue;
        };
        let Some(recipe) = state
            .seats
            .get(&site.owner_id)
            .and_then(|seat| seat.mechanics.herd.as_ref())
            .and_then(|herd| herd.pastures.get(index))
            .filter(|recipe| recipe.pasture_def_id == site.def_id)
        else {
            continue;
        };
        let radius_sq = i64::from(recipe.capture_radius_milli).pow(2);
        for &id in &pen.animals {
            // A move across the boundary takes effect even on the scan tick,
            // before the regular pasture pass has pruned the departed animal.
            let site = world.entities.get(site_id).expect("active pasture");
            let Some(animal) = world
                .entities
                .get(id)
                .filter(|e| e.garrisoned_in_id.is_none() && pasture::occupies(e, site, recipe))
            else {
                continue;
            };
            let Some(owner) = claimant(world, animal, military, radius_sq) else {
                continue;
            };
            let former_owner_id = animal.owner_id;
            let animal = world.change_entity_owner(id, owner);
            // Old escorts cannot keep steering an animal after losing it.
            animal.cancel_march();
            animal.replace_waypoints(Vec::new());
            animal.command_queue.clear();
            animal.previous_velocity = None;
            animal.momentum = None;
            animal.action = EntityActionState::Idle;
            for reserved in state.livestock_orders.values_mut() {
                reserved.retain(|&held| held != id);
            }
            world.events.push(SimEvent::HerdDrivenOff {
                tick: world.tick,
                player_id: owner,
                pasture_id: site_id as i32,
                livestock_id: id as i32,
                former_owner_id,
            });
        }
    }
}
