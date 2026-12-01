use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, ResourceType, VillagerRole,
};

use crate::{
    engine::{Entity, World},
    math::{MILLI_TILE, dist_milli},
    nav::building_attack_path,
    rules::credit_harvest,
};

use super::{
    super::{
        building_auras::{AuraEffect, AuraFrame},
        can_deliver_resource,
        gathering::{carry_role, has_tag, is_farm},
        world_helpers::{facing, footprint, point, profile, reach},
    },
    Workers,
};

impl Workers {
    pub(super) fn start_delivery(&mut self, world: &mut World, id: u32, resource: ResourceType) {
        let worker = world.entities.get(id).expect("worker exists");
        if let Some(drop) = nearest_drop(world, worker, resource) {
            let worker = world.entities.get_mut(id).expect("worker exists");
            worker.action = Action::Returning;
            worker.drop_off_target_id = Some(drop);
            worker.replace_waypoints(Vec::new());
        } else {
            self.set_target(world, id, None);
        }
    }

    pub(super) fn deliver(&mut self, world: &mut World, auras: &AuraFrame, id: u32) {
        let worker = world.entities.get(id).expect("worker exists");
        if world.get_def_for_entity(worker).gatherer.is_none() {
            return;
        }
        let Some(resource) = worker.carry_type.filter(|_| worker.carry_amount > 0) else {
            self.assign(world, id, worker.gather_target_id);
            return;
        };
        let chosen = worker
            .drop_off_target_id
            .and_then(|id| world.entities.get(id))
            .filter(|drop| valid_drop(world, worker, drop, resource))
            .map(|drop| drop.id);
        let drop = chosen.or_else(|| nearest_drop(world, worker, resource));
        let worker = world.entities.get_mut(id).expect("worker exists");
        if worker
            .villager_role
            .is_none_or(|role| role == VillagerRole::Idle)
        {
            worker.villager_role = Some(carry_role(resource));
        }
        if chosen.is_none() {
            worker.drop_off_target_id = drop;
            worker.replace_waypoints(Vec::new());
        }
        let Some(drop) = drop.and_then(|id| world.entities.get(id)) else {
            self.set_target(world, id, None);
            return;
        };
        let worker = world.entities.get(id).expect("worker exists");
        if !worker.waypoints.is_empty() || !reach(world, worker, drop) {
            return;
        }
        let bearing = facing(worker, drop);
        let origin = point(drop);
        world
            .entities
            .get_mut(id)
            .expect("worker exists")
            .facing_milli_deg = bearing;
        deposit(world, auras, id, resource);
        let worker = world.entities.get(id).expect("worker exists");
        let next = worker
            .gather_target_id
            .and_then(|id| world.entities.get(id))
            .filter(|node| {
                node.action != Action::Dead && node.resource_remaining.unwrap_or_default() > 0
            })
            .map(|node| node.id)
            .or_else(|| {
                if worker.command_queue.is_empty() {
                    self.nearest_resource(world, worker, &origin, resource, 12 * MILLI_TILE, false)
                } else {
                    None
                }
            });
        self.set_target(world, id, next);
    }
}

pub(super) fn accepts(
    world: &World,
    worker: &Entity,
    drop: &EntityDef,
    kind: ResourceType,
) -> bool {
    let def = world.get_def_for_entity(worker);
    can_deliver_resource(def, drop, kind)
        && (kind != ResourceType::Food
            || !has_tag(drop, "dock")
            || has_tag(def, "fishing_boat")
            || world
                .carried_farm_ids
                .get(&worker.id)
                .and_then(|id| world.entities.get(*id))
                .is_some_and(|origin| has_tag(world.get_def_for_entity(origin), "fish")))
}

fn valid_drop(world: &World, worker: &Entity, drop: &Entity, resource: ResourceType) -> bool {
    drop.owner_id == worker.owner_id
        && drop.is_complete
        && drop.action != Action::Dead
        && accepts(world, worker, world.get_def_for_entity(drop), resource)
}

fn nearest_drop(world: &World, worker: &Entity, resource: ResourceType) -> Option<u32> {
    let mut choices: Vec<_> = world
        .entities
        .iter()
        .filter(|drop| valid_drop(world, worker, drop, resource))
        .collect();
    choices.sort_unstable_by_key(|drop| (dist_milli(worker.x, worker.y, drop.x, drop.y), drop.id));
    let travel = profile(world, worker);
    choices.into_iter().find_map(|drop| {
        (reach(world, worker, drop)
            || !building_attack_path(
                &world.nav,
                &point(worker),
                &point(drop),
                footprint(drop, world.get_def_for_entity(drop)),
                travel,
            )
            .is_empty())
        .then_some(drop.id)
    })
}

pub(super) fn deposit(world: &mut World, auras: &AuraFrame, id: u32, kind: ResourceType) {
    let worker = world.entities.get(id).expect("worker exists");
    let owner = worker.owner_id;
    let amount = worker.carry_amount;
    if let Some(farm) = world
        .carried_farm_ids
        .remove(&id)
        .and_then(|id| world.entities.get(id))
        && kind == ResourceType::Food
        && farm.owner_id == owner
        && is_farm(world.get_def_for_entity(farm))
    {
        credit_harvest(
            world,
            owner,
            ResourceType::Gold,
            auras.bonus(farm, AuraEffect::FarmGold),
        );
    }
    credit_deposit(world, owner, kind, amount);
    world
        .entities
        .get_mut(id)
        .expect("worker exists")
        .carry_amount = 0;
}

pub(super) fn credit_deposit(world: &mut World, owner: i32, kind: ResourceType, amount: i32) {
    credit_harvest(world, owner, kind, amount);
    if let Some(player) = world.players.get_mut(&owner) {
        player.score += amount;
    }
    if let Some(analytics) = &mut world.analytics {
        analytics.record_deposit(owner, kind, amount);
    }
}
