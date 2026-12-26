mod construction;
mod delivery;
mod harvest;

use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState as Action, ResourceType, Vec2i, VillagerRole};

use crate::{
    engine::{Entity, World},
    math::MILLI_TILE,
};

use super::{
    GatherAssignments,
    building_auras::AuraFrame,
    can_gather_resource,
    gathering::{distance_sq, gather_role, repair_work},
    world_helpers::{point, reach, work_facing},
};

#[derive(Default)]
struct Crew {
    lead_id: u32,
    lead_power: i32,
    total_power: i32,
}

#[derive(Default)]
pub(super) struct Workers {
    assignments: GatherAssignments,
    candidates: Vec<u32>,
    crews: BTreeMap<u32, Crew>,
    crew_order: Vec<u32>,
    builders_by_site: BTreeMap<u32, Vec<u32>>,
}

fn valid_node(node: &Entity) -> bool {
    node.is_complete
        && node.action != Action::Dead
        && node.resource_remaining.unwrap_or_default() > 0
}

fn active_worker(worker: &Entity) -> bool {
    worker.garrisoned_in_id.is_none()
        && matches!(worker.action, Action::Gathering | Action::Returning)
}

impl Workers {
    pub(super) fn refresh(&mut self, world: &World) {
        self.candidates.clear();
        for entity in world.entities.roster(crate::engine::Roster::Owned) {
            if entity.action == Action::Dead || entity.owner_id < 0 {
                continue;
            }
            if entity.action == Action::Building
                || world.get_def_for_entity(entity).gatherer.is_some()
            {
                self.candidates.push(entity.id);
                self.assignments.track(entity.id, entity.gather_target_id);
            }
        }
        self.assignments.retain_workers(&self.candidates);
    }

    fn assigned_elsewhere(&self, world: &World, worker: u32, node: u32) -> i32 {
        self.assignments.count_at(node, Some(worker), |id| {
            world.entities.get(id).is_some_and(active_worker)
        }) as i32
    }

    fn set_target(&mut self, world: &mut World, worker: u32, target: Option<u32>) {
        let role = target
            .and_then(|id| world.entities.get(id))
            .map(|node| gather_role(world.get_def_for_entity(node)));
        let Some(entity) = world.entities.get_mut(worker) else {
            return;
        };
        entity.action = if target.is_some() {
            Action::Gathering
        } else {
            Action::Idle
        };
        entity.gather_target_id = target;
        entity.target_entity_id = None;
        entity.drop_off_target_id = None;
        entity.replace_waypoints(Vec::new());
        if role.is_some() {
            entity.villager_role = role;
        } else if entity.carry_amount == 0 {
            entity.villager_role = Some(VillagerRole::Idle);
        }
        self.assignments.track(worker, target);
    }

    fn nearest_resource(
        &self,
        world: &World,
        worker: &Entity,
        origin: &Vec2i,
        resource: ResourceType,
        radius: i32,
        farms_only: bool,
    ) -> Option<u32> {
        let worker_def = world.get_def_for_entity(worker);
        let radius_sq = u128::from(radius.unsigned_abs()).pow(2);
        world
            .entities
            .iter()
            .filter_map(|node| {
                if !valid_node(node) {
                    return None;
                }
                let squared = distance_sq(origin, &point(node));
                if squared > radius_sq {
                    return None;
                }
                let def = world.get_def_for_entity(node);
                let res = def.resource_node.as_ref()?;
                (res.resource_type == resource
                    && can_gather_resource(worker_def, def)
                    && (!res.is_farm || node.owner_id == worker.owner_id)
                    && (!farms_only || res.is_farm)
                    && self.assigned_elsewhere(world, worker.id, node.id) < res.max_gatherers)
                    .then_some((squared, node.id))
            })
            .min()
            .map(|(_, id)| id)
    }

    pub(super) fn select_target(
        &self,
        world: &World,
        entity: &Entity,
        requested: Option<u32>,
    ) -> Option<u32> {
        requested.and_then(|id| {
            let node = world.entities.get(id).filter(|node| valid_node(node))?;
            let def = world.get_def_for_entity(node);
            let res = def.resource_node.as_ref()?;
            if !can_gather_resource(world.get_def_for_entity(entity), def)
                || (res.is_farm && node.owner_id != entity.owner_id)
            {
                return None;
            }
            if self.assigned_elsewhere(world, entity.id, id) < res.max_gatherers {
                Some(id)
            } else if res.is_farm {
                self.nearest_resource(
                    world,
                    entity,
                    &point(node),
                    res.resource_type,
                    8 * MILLI_TILE,
                    true,
                )
            } else {
                None
            }
        })
    }

    pub(super) fn assign(&mut self, world: &mut World, worker: u32, requested: Option<u32>) {
        let Some(entity) = world.entities.get(worker) else {
            return;
        };
        let target = self.select_target(world, entity, requested);
        if let Some(target) = target.filter(|&id| Some(id) != entity.gather_target_id) {
            let old_type = if let Some(previous) = entity
                .gather_target_id
                .and_then(|id| world.entities.get(id))
            {
                world
                    .get_def_for_entity(previous)
                    .resource_node
                    .as_ref()
                    .map(|def| def.resource_type)
            } else if entity.carry_amount == 0 {
                entity.carry_type
            } else {
                None
            };
            let new_type = world
                .entities
                .get(target)
                .and_then(|node| world.get_def_for_entity(node).resource_node.as_ref())
                .map(|def| def.resource_type);
            if old_type != new_type {
                world
                    .entities
                    .get_mut(worker)
                    .expect("assigned worker exists")
                    .gather_accum_milli = 0;
            }
        }
        self.set_target(world, worker, target);
    }

    pub(super) fn step(
        &mut self,
        world: &mut World,
        auras: &AuraFrame,
        bonuses: &BTreeMap<u32, i32>,
    ) {
        self.refresh(world);
        self.crews.clear();
        self.crew_order.clear();
        self.builders_by_site.clear();
        for index in 0..self.candidates.len() {
            let id = self.candidates[index];
            let Some(worker) = world.entities.get(id) else {
                continue;
            };
            if worker.action == Action::Dead
                || worker.garrisoned_in_id.is_some()
                || !world.players.contains_key(&worker.owner_id)
            {
                continue;
            }
            match worker.action {
                Action::Building => self.join_construction(world, id),
                Action::Idle
                    if worker.carry_amount == 0
                        && worker.villager_role != Some(VillagerRole::Idle) =>
                {
                    world
                        .entities
                        .get_mut(id)
                        .expect("worker exists")
                        .villager_role = Some(VillagerRole::Idle);
                }
                Action::Repairing => self.repair(world, id),
                Action::Gathering => self.gather(world, auras, bonuses, id),
                Action::Returning => self.deliver(world, auras, id),
                _ => {}
            }
        }
        for index in 0..self.crew_order.len() {
            let id = self.crew_order[index];
            self.finish_construction(world, auras, id);
        }
    }

    fn repair(&mut self, world: &mut World, id: u32) {
        let worker = world.entities.get(id).expect("worker exists");
        let owner_id = worker.owner_id;
        let target = worker
            .target_entity_id
            .and_then(|id| world.entities.get(id));
        if let (Some(target), Some(power)) = (
            target,
            world.builder_power_milli(owner_id, world.get_def_for_entity(worker)),
        ) && target.action != Action::Dead
            && target.is_complete
            && target.garrisoned_in_id.is_none()
            && target.hp < target.max_hp
            && world.mutually_allied(owner_id, target.owner_id)
        {
            let target_def = world.get_def_for_entity(target);
            let stock = &world.players[&owner_id].resources;
            let timber = target_def
                .cost
                .as_ref()
                .filter(|c| c.wood > 0)
                .map(|_| stock.wood);
            let masonry = target_def
                .cost
                .as_ref()
                .filter(|c| c.stone > 0)
                .map(|_| stock.stone);
            if timber.is_none_or(|v| v > 0) && masonry.is_none_or(|v| v > 0) {
                let bearing =
                    reach(world, worker, target).then(|| work_facing(worker, target, target_def));
                let (damage, wood, stone) =
                    repair_work(target.max_hp - target.hp, power, timber, masonry);
                let target_id = target.id;
                let worker = world.entities.get_mut(id).expect("worker exists");
                worker.villager_role = Some(VillagerRole::Builder);
                let Some(bearing) = bearing else { return };
                worker.waypoints.clear();
                worker.facing_milli_deg = bearing;
                let target = world
                    .entities
                    .get_mut(target_id)
                    .expect("repair target exists");
                target.hp = target.max_hp - damage;
                let stock = &mut world
                    .players
                    .get_mut(&owner_id)
                    .expect("owner exists")
                    .resources;
                stock.wood -= wood;
                stock.stone -= stone;
                if damage > 0
                    && timber.is_none_or(|_| stock.wood > 0)
                    && masonry.is_none_or(|_| stock.stone > 0)
                {
                    return;
                }
            }
        }
        self.set_target(world, id, None);
    }
}
