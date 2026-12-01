use std::collections::BTreeMap;

use empire_contracts::generated::{
    EntityActionState as Action, ResourceType, WildlifeBehaviorDefTemperament,
};

use crate::{engine::World, math::MILLI_TILE};

use super::{
    super::{
        SeasonClock,
        building_auras::{AuraEffect, AuraFrame},
        can_gather_resource,
        gathering::{GatherModifiers, gather_role, gather_work, has_tag},
        resources::resource_name,
        world_helpers::{edict_effect, facing, point, reach},
    },
    Workers,
    delivery::credit_deposit,
};

impl Workers {
    pub(super) fn gather(
        &mut self,
        world: &mut World,
        auras: &AuraFrame,
        bonuses: &BTreeMap<u32, i32>,
        id: u32,
    ) {
        let worker = world.entities.get(id).expect("worker exists");
        let def = world.get_def_for_entity(worker);
        let Some(gatherer) = def.gatherer.as_ref() else {
            return;
        };
        let target = worker
            .gather_target_id
            .and_then(|target| world.entities.get(target));
        let Some(node) = target.filter(|node| {
            node.action != Action::Dead && node.resource_remaining.unwrap_or_default() > 0
        }) else {
            if let Some(cargo) = worker.carry_type.filter(|_| worker.carry_amount > 0) {
                self.start_delivery(world, id, cargo);
            } else {
                let kind = if let Some(node) = target {
                    world
                        .get_def_for_entity(node)
                        .resource_node
                        .as_ref()
                        .map(|res| res.resource_type)
                } else {
                    worker.carry_type
                };
                let next = kind
                    .filter(|_| worker.command_queue.is_empty())
                    .and_then(|kind| {
                        self.nearest_resource(
                            world,
                            worker,
                            &point(worker),
                            kind,
                            12 * MILLI_TILE,
                            false,
                        )
                    });
                self.set_target(world, id, next);
            }
            return;
        };
        let node_def = world.get_def_for_entity(node);
        let Some(resource) = node_def
            .resource_node
            .as_ref()
            .filter(|_| can_gather_resource(def, node_def))
        else {
            self.set_target(world, id, None);
            return;
        };
        let kind = resource.resource_type;
        let role = gather_role(node_def);
        let full =
            worker.carry_type == Some(kind) && worker.carry_amount >= gatherer.carry_capacity;
        let ready = worker.waypoints.is_empty() && reach(world, worker, node);
        let node_id = node.id;
        let capacity = gatherer.carry_capacity;
        world
            .entities
            .get_mut(id)
            .expect("worker exists")
            .villager_role = Some(role);
        if full {
            self.start_delivery(world, id, kind);
        } else if ready {
            self.extract(world, auras, bonuses, (id, node_id), kind, capacity);
        }
    }

    fn extract(
        &mut self,
        world: &mut World,
        auras: &AuraFrame,
        bonuses: &BTreeMap<u32, i32>,
        ids: (u32, u32),
        kind: ResourceType,
        capacity: i32,
    ) {
        let (id, target_id) = ids;
        let worker = world.entities.get(id).expect("worker exists");
        let node = world.entities.get(target_id).expect("resource exists");
        let owner = &world.players[&worker.owner_id];
        let node_def = world.get_def_for_entity(node);
        let worker_def = world.get_def_for_entity(worker);
        let gatherer = worker_def.gatherer.as_ref().expect("worker gathers");
        let bearing = facing(worker, node);
        let owner_id = worker.owner_id;
        let resource = node_def
            .resource_node
            .as_ref()
            .expect("target is a resource");
        let resource_felled = has_tag(node_def, "tree")
            || has_tag(node_def, "herdable")
            || has_tag(node_def, "huntable");
        let needs_hunt = !node.resource_felled
            && node_def.wildlife_behavior.as_ref().is_some_and(|wildlife| {
                wildlife.temperament == WildlifeBehaviorDefTemperament::Retaliatory
            });
        let base = gatherer
            .gather_per_tick_milli
            .get(resource_name(kind))
            .copied()
            .unwrap_or(20);
        let estate = self.estates.benefit(world, worker, node);
        let modifiers = GatherModifiers {
            edict_pct: edict_effect(world, owner, "gatherRatePct"),
            farm_pct: bonuses.get(&node.id).copied().unwrap_or_default()
                + world.season.as_ref().map_or(0, SeasonClock::farm_bonus_pct),
            mining_pct: auras.bonus(worker, AuraEffect::Mining),
            weary: owner.war_weariness > 60,
            estate_bonus_bps: estate.map_or(0, |benefit| benefit.gather_bonus_bps),
        };
        let work = gather_work(base, node_def, kind, modifiers, world.tick);
        let fishing = has_tag(worker_def, "fishing_boat");
        let fish = has_tag(node_def, "fish");
        let shore = has_tag(node_def, "shore_fish");
        let initial = resource.initial_amount;
        let farm = resource.is_farm;
        let reseed_cost = node_def.cost.as_ref().map_or(0, |cost| cost.wood);
        let farm_owner = node.owner_id;
        let remaining = node.resource_remaining.unwrap_or_default();
        let cargo_was_fish = world
            .carried_farm_ids
            .get(&id)
            .and_then(|origin| world.entities.get(*origin))
            .is_some_and(|origin| has_tag(world.get_def_for_entity(origin), "fish"));

        let worker = world.entities.get_mut(id).expect("worker exists");
        worker.facing_milli_deg = bearing;
        if needs_hunt {
            worker.action = Action::Attacking;
            worker.target_entity_id = Some(target_id);
            return;
        }
        worker.gather_accum_milli = worker.gather_accum_milli.saturating_add(work);
        let mut taken = 0;
        if worker.gather_accum_milli >= MILLI_TILE {
            let whole = worker.gather_accum_milli / MILLI_TILE;
            worker.gather_accum_milli -= whole * MILLI_TILE;
            if worker.carry_type != Some(kind) {
                world.carried_farm_ids.remove(&id);
                worker.carry_amount = 0;
                worker.carry_type = Some(kind);
            }
            taken = whole
                .min(remaining)
                .min((capacity - worker.carry_amount).max(0));
            if taken > 0 && kind == ResourceType::Food && !fishing {
                if farm || (worker.carry_amount == 0 && shore) {
                    world.carried_farm_ids.insert(id, target_id);
                } else if !fish && cargo_was_fish {
                    world.carried_farm_ids.remove(&id);
                }
            }
            worker.carry_amount += taken;
        }
        let mut full = worker.carry_type == Some(kind) && worker.carry_amount >= capacity;
        if taken > 0
            && let Some(benefit) = estate
            && let Some(payment) = self.estates.tithe(world, benefit, kind, taken)
        {
            let worker = world.entities.get_mut(id).expect("worker exists");
            worker.carry_amount -= payment.amount;
            full = worker.carry_amount >= capacity;
            credit_deposit(world, owner_id, payment.resource, payment.amount);
        }
        if resource_felled || taken > 0 {
            let node = world.entities.get_mut(target_id).expect("resource exists");
            node.resource_felled |= resource_felled;
            node.resource_remaining = Some(remaining - taken);
        }
        if remaining == taken {
            if let Some(owner) = world.players.get_mut(&farm_owner).filter(|owner| {
                farm && owner.auto_reseed_farms && owner.resources.wood >= reseed_cost
            }) {
                owner.resources.wood -= reseed_cost;
                world
                    .entities
                    .get_mut(target_id)
                    .expect("farm exists")
                    .resource_remaining = Some(initial);
            } else {
                world.deplete_resource(target_id);
            }
            self.release_depleted(world, target_id);
        } else if full {
            self.start_delivery(world, id, kind);
        }
    }

    fn release_depleted(&mut self, world: &mut World, target: u32) {
        let workers: Vec<_> = self.assignments.workers_at(target).collect();
        for id in workers {
            let Some(worker) = world
                .entities
                .get(id)
                .filter(|worker| worker.gather_target_id == Some(target))
            else {
                continue;
            };
            if let Some(cargo) = worker
                .carry_type
                .filter(|_| worker.action == Action::Gathering && worker.carry_amount > 0)
            {
                self.start_delivery(world, id, cargo);
            }
            let worker = world.entities.get_mut(id).expect("worker exists");
            if worker.command_queue.is_empty() {
                continue;
            }
            match worker.action {
                Action::Returning => {
                    worker.gather_target_id = None;
                    self.assignments.track(id, None);
                }
                Action::Gathering | Action::Moving => self.set_target(world, id, None),
                _ => {}
            }
        }
    }
}
