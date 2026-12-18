use crate::{engine::World, math::MILLI_TILE};
use empire_contracts::generated::{EntityActionState as Action, VillagerRole};

use super::{
    super::{
        building_auras::{AuraEffect, AuraFrame},
        gathering::{construction_work, distance_sq, is_farm},
        world_helpers::{construction_power_milli, edict_effect, point, reach, work_facing},
    },
    Crew, Workers,
    delivery::{accepts, deposit},
};

impl Workers {
    pub(super) fn join_construction(&mut self, world: &mut World, id: u32) {
        let entity = world.entities.get(id).expect("candidate exists");
        let owner = &world.players[&entity.owner_id];
        let def = world.get_def_for_entity(entity);
        if let Some(site) = entity.target_entity_id {
            self.builders_by_site.entry(site).or_default().push(id);
        }
        let site = entity
            .target_entity_id
            .and_then(|id| world.entities.get(id));
        let Some(site) = site.filter(|site| {
            site.action != Action::Dead && site.owner_id == entity.owner_id && !site.is_complete
        }) else {
            let next = site
                .filter(|site| {
                    world.residents.is_none()
                        && def.gatherer.is_some()
                        && entity.command_queue.is_empty()
                        && site.owner_id == entity.owner_id
                })
                .map(|site| site.id);
            self.assign(world, id, next);
            return;
        };
        let site_def = world.get_def_for_entity(site);
        let power = construction_power_milli(world, owner.player_id, def, site_def);
        if power == 0 {
            self.set_target(world, id, None);
            return;
        }
        let site_id = site.id;
        let bearing = (entity.waypoints.is_empty() && reach(world, entity, site))
            .then(|| work_facing(entity, site, site_def));
        let gathers = def.gatherer.is_some();
        let entity = world.entities.get_mut(id).expect("candidate exists");
        if gathers {
            entity.villager_role = Some(VillagerRole::Builder);
        }
        let Some(bearing) = bearing else { return };
        entity.facing_milli_deg = bearing;
        if let Some(crew) = self.crews.get_mut(&site_id) {
            crew.total_power += power;
            if id < crew.lead_id {
                crew.lead_id = id;
                crew.lead_power = power;
            }
        } else {
            self.crew_order.push(site_id);
            self.crews.insert(
                site_id,
                Crew {
                    lead_id: id,
                    lead_power: power,
                    total_power: power,
                },
            );
        }
    }

    pub(super) fn finish_construction(
        &mut self,
        world: &mut World,
        auras: &AuraFrame,
        site_id: u32,
    ) {
        let crew = &self.crews[&site_id];
        let site = world
            .entities
            .get(site_id)
            .expect("building crew has a live site");
        let owner = &world.players[&site.owner_id];
        let bonus =
            edict_effect(world, owner, "buildSpeedPct") + auras.bonus(site, AuraEffect::BuildSpeed);
        let (work, credit) = construction_work(
            site.gather_accum_milli,
            crew.total_power,
            crew.lead_power,
            bonus,
        );
        let site = world
            .entities
            .get_mut(site_id)
            .expect("building crew has a live site");
        site.construction_work_done = site
            .construction_work_total
            .min(site.construction_work_done + work);
        site.hp = ((i64::from(site.max_hp) * i64::from(site.construction_work_done))
            / i64::from(site.construction_work_total))
        .max(1) as i32;
        if site.construction_work_done < site.construction_work_total {
            site.gather_accum_milli = credit;
            return;
        }
        site.gather_accum_milli = 0;
        let owner_id = site.owner_id;
        world.building_completed(site_id);
        let ids = self.builders_by_site.remove(&site_id).unwrap_or_default();
        for id in ids {
            let Some(builder) = world.entities.get(id).filter(|builder| {
                builder.action == Action::Building
                    && builder.target_entity_id == Some(site_id)
                    && builder.owner_id == owner_id
                    && builder.garrisoned_in_id.is_none()
            }) else {
                continue;
            };
            let site = world.entities.get(site_id).expect("completed site exists");
            let site_def = world.get_def_for_entity(site);
            let actor_def = world.get_def_for_entity(builder);
            let cargo = builder.carry_type.filter(|&kind| {
                world
                    .residents
                    .as_ref()
                    .is_none_or(|city| !city.manages(builder))
                    && builder.carry_amount > 0
                    && accepts(world, builder, site_def, kind)
            });
            let at_site = reach(world, builder, site);
            let queued = !builder.command_queue.is_empty();
            let auto_assign = world.residents.is_none() && actor_def.gatherer.is_some() && !queued;
            let next = if !auto_assign {
                None
            } else if is_farm(site_def) {
                Some(site_id)
            } else {
                site_def
                    .drop_off_resources
                    .iter()
                    .flatten()
                    .filter_map(|&kind| {
                        self.nearest_resource(
                            world,
                            builder,
                            &point(site),
                            kind,
                            9 * MILLI_TILE,
                            false,
                        )
                    })
                    .filter_map(|id| {
                        world
                            .entities
                            .get(id)
                            .map(|node| (distance_sq(&point(node), &point(site)), id))
                    })
                    .min()
                    .map(|(_, id)| id)
            };
            if let Some(kind) = cargo.filter(|_| at_site) {
                deposit(world, auras, id, kind);
            }
            self.assign(world, id, next);
            if cargo.is_some() && !at_site && !queued {
                let entity = world.entities.get_mut(id).expect("builder exists");
                entity.action = Action::Returning;
                entity.drop_off_target_id = Some(site_id);
            }
        }
    }
}
