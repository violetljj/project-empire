mod wall_placement;

use std::collections::BTreeSet;

pub use wall_placement::sync_wall_orientations;
use wall_placement::{replacement_sites, size_and_price};

use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityDefFootprintShape, EntityKind, SimCommand,
    SimEvent, Vec2i,
};

use crate::{
    engine::{Entity, OrderKind, QueuedOrder, World},
    math::MILLI_TILE,
    nav::frontage,
};

use super::{
    TileRect, can_deliver_resource, can_gather_resource,
    gathering::{has_tag, is_farm},
    resources::{contains, spend},
    walls::refund_wall,
    workers::Workers,
    world_helpers::{
        age_rank, basic_path, civ, construction_power_milli, footprint, index_buildings, placement,
        point, profile, reach, row_contains, tile_center,
    },
};

pub(super) fn reject(world: &mut World, player_id: i32, reason: &str) {
    world.events.push(SimEvent::CommandRejected {
        tick: world.tick,
        player_id,
        reason: reason.to_owned(),
    });
}

pub(super) fn owner_actors(world: &World, owner: i32, ids: &[u32]) -> Vec<u32> {
    ids.iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .filter(|&id| {
            world.entities.get(id).is_some_and(|entity| {
                entity.owner_id == owner
                    && entity.action != Action::Dead
                    && entity.garrisoned_in_id.is_none()
            })
        })
        .collect()
}

pub(super) fn cancel_orders(entity: &mut Entity) {
    entity.guard_target_id = None;
    entity.garrison_order = None;
    entity.transport_landing = None;
    entity.attack_move_target = None;
    entity.motion_hash = None;
}

fn building_available(world: &World, owner: i32, def_id: &str) -> bool {
    let civilization = civ(world, &world.players[&owner]);
    !row_contains(civilization, "disabledEntityIds", def_id)
        && (!world
            .registry
            .table("civilizations")
            .into_iter()
            .flatten()
            .any(|other| {
                other["uniqueBuildingId"].as_str() == Some(def_id)
                    || row_contains(other, "extraUniqueBuildingIds", def_id)
            })
            || civilization["uniqueBuildingId"].as_str() == Some(def_id)
            || row_contains(civilization, "extraUniqueBuildingIds", def_id))
}

fn occupied_protection(center: &Vec2i, half: (i32, i32), point: &Vec2i) -> bool {
    let dx = (i64::from(center.x) - i64::from(point.x))
        .abs()
        .saturating_sub(i64::from(half.0))
        .max(0);
    let dy = (i64::from(center.y) - i64::from(point.y))
        .abs()
        .saturating_sub(i64::from(half.1))
        .max(0);
    let radius = i64::from(16 * MILLI_TILE);
    dx < radius && dy < radius && dx.pow(2) + dy.pow(2) < radius.pow(2)
}

pub(crate) fn blocked_by_treaty(
    world: &World,
    owner: i32,
    rect: TileRect,
    def: &EntityDef,
) -> bool {
    if world.treaty_remaining_ticks <= 0 {
        return false;
    }
    let center = Vec2i {
        x: rect.x * MILLI_TILE + rect.width * MILLI_TILE / 2,
        y: rect.y * MILLI_TILE + rect.height * MILLI_TILE / 2,
    };
    let half = if def.footprint.variable_span.is_some() {
        (
            (rect.width - 1) * MILLI_TILE / 2,
            (rect.height - 1) * MILLI_TILE / 2,
        )
    } else {
        (0, 0)
    };
    world
        .players
        .values()
        .filter(|other| !other.defeated && !world.mutually_allied(owner, other.player_id))
        .any(|other| {
            let mut found = false;
            for site in world.entities.iter().filter(|site| {
                site.owner_id == other.player_id
                    && site.action != Action::Dead
                    && has_tag(world.get_def_for_entity(site), "town_center")
            }) {
                found = true;
                if occupied_protection(&center, half, &point(site)) {
                    return true;
                }
            }
            !found
                && world
                    .map
                    .player_starts
                    .get(other.player_id as usize)
                    .is_some_and(|start| {
                        occupied_protection(&center, half, &tile_center(start.tile_x, start.tile_y))
                    })
        })
}

pub(super) fn reject_treaty(
    world: &mut World,
    owner: i32,
    rect: TileRect,
    def: &EntityDef,
) -> bool {
    let blocked = blocked_by_treaty(world, owner, rect, def);
    if blocked {
        reject(world, owner, "treaty_zone");
    }
    blocked
}

pub(super) fn builders(world: &World, owner: i32, ids: &[u32], site: &EntityDef) -> Vec<u32> {
    owner_actors(world, owner, ids)
        .into_iter()
        .filter(|&id| {
            let entity = world.entities.get(id).expect("candidate exists");
            entity.is_complete
                && construction_power_milli(world, owner, world.get_def_for_entity(entity), site)
                    > 0
        })
        .collect()
}

pub(super) fn assign_builders(world: &mut World, ids: &[u32], site: u32) {
    if ids.is_empty() {
        return;
    }
    let admitted;
    let ids = if let Some(mut city) = world.residents.take() {
        admitted = city.admit_manual_builders(world, ids, site);
        world.residents = Some(city);
        admitted.as_slice()
    } else {
        ids
    };
    for &id in ids {
        let builder = world.entities.get(id).expect("checked builder exists");
        let Some(target) = world.entities.get(site) else {
            break;
        };
        let def = world.get_def_for_entity(builder);
        let target_def = world.get_def_for_entity(target);
        let p = profile(world, builder);
        let size = footprint(target, target_def);
        let route = if (def.gatherer.is_none()
            || crate::engine::plots::open(&target_def.footprint, size))
            && target_def.footprint.shape == EntityDefFootprintShape::Grid
            && target_def.footprint.blocks_movement
        {
            if reach(world, builder, target) {
                Vec::new()
            } else {
                frontage::direct(
                    &world.nav,
                    &point(builder),
                    &point(target),
                    size,
                    &target_def.footprint,
                    p,
                )
            }
        } else {
            basic_path(world, &point(builder), &point(target), p)
        };
        start_building(world, id, site, route);
    }
}

pub(super) fn start_building(world: &mut World, id: u32, site: u32, route: Vec<Vec2i>) {
    let builder = world.entities.get_mut(id).expect("checked builder exists");
    cancel_orders(builder);
    builder.action = Action::Building;
    builder.target_entity_id = Some(site);
    builder.gather_target_id = None;
    builder.replace_waypoints(route);
}

pub(super) fn assign_gather_command(
    world: &mut World,
    workers: &mut Workers,
    owner: i32,
    ids: &[u32],
    target_id: u32,
) -> bool {
    let Some(target) = world
        .entities
        .get(target_id)
        .filter(|entity| entity.action != Action::Dead && entity.garrisoned_in_id.is_none())
    else {
        return true;
    };
    let def = world.get_def_for_entity(target);
    if target.owner_id == owner && def.kind == EntityKind::Building {
        if !target.is_complete {
            let builders = builders(world, owner, ids, def);
            assign_builders(world, &builders, target_id);
            return true;
        } else if def
            .drop_off_resources
            .as_ref()
            .is_some_and(|items| !items.is_empty())
        {
            for &id in ids {
                let Some(worker) = world.entities.get(id).filter(|worker| {
                    worker.action != Action::Dead
                        && worker.owner_id == owner
                        && worker.garrisoned_in_id.is_none()
                        && worker.carry_amount > 0
                }) else {
                    continue;
                };
                let target = world.entities.get(target_id).expect("drop-off exists");
                let actor = world.get_def_for_entity(worker);
                let drop = world.get_def_for_entity(target);
                if actor.gatherer.is_none()
                    || !worker
                        .carry_type
                        .is_some_and(|kind| can_deliver_resource(actor, drop, kind))
                {
                    continue;
                }
                let route = basic_path(
                    world,
                    &point(worker),
                    &point(target),
                    profile(world, worker),
                );
                let worker = world.entities.get_mut(id).expect("worker exists");
                cancel_orders(worker);
                worker.action = Action::Returning;
                worker.drop_off_target_id = Some(target_id);
                worker.replace_waypoints(route);
            }
            return true;
        }
    }
    if def.resource_node.is_none() {
        // Wildlife and monk orders share the wire command. Let their system handle this target.
        return false;
    }
    if target.resource_remaining.unwrap_or_default() <= 0 {
        return true;
    }
    let workers_ids: Vec<_> = owner_actors(world, owner, ids)
        .into_iter()
        .filter(|&id| {
            let worker = world.entities.get(id).expect("worker exists");
            can_gather_resource(world.get_def_for_entity(worker), def)
                && crate::mechanics::capture::can_work(
                    world,
                    owner,
                    &worker.def_id,
                    def.resource_node
                        .as_ref()
                        .expect("resource target")
                        .resource_type,
                )
        })
        .collect();
    workers.refresh(world);
    for id in workers_ids {
        cancel_orders(world.entities.get_mut(id).expect("worker exists"));
        workers.assign(world, id, Some(target_id));
    }
    true
}

fn ready_builders(
    world: &mut World,
    ids: Vec<u32>,
    queued: bool,
    site: u32,
    kind: OrderKind,
) -> Vec<u32> {
    if !queued {
        return ids;
    }
    let live_target = |world: &World, id: Option<u32>| {
        id.and_then(|id| world.entities.get(id))
            .is_some_and(|target| {
                target.action != Action::Dead
                    && !super::is_inside_garrison(
                        target.garrisoned_in_id,
                        target.mounted_on_wall_id,
                    )
            })
    };
    let mut ready = Vec::new();
    for id in ids {
        let worker = world.entities.get(id).expect("builder exists");
        if worker.command_queue.is_empty()
            && worker.action == Action::Idle
            && worker.waypoints.is_empty()
            && worker.garrison_order.is_none()
            && worker.transport_landing.is_none()
            && !live_target(world, worker.target_entity_id)
            && !live_target(world, worker.gather_target_id)
        {
            ready.push(id);
        } else if worker.command_queue.len() < 16 {
            world
                .entities
                .get_mut(id)
                .expect("builder exists")
                .command_queue
                .push(QueuedOrder::Target {
                    kind,
                    target_id: site,
                });
        }
    }
    ready
}

pub(super) fn build(world: &mut World, workers: &mut Workers, command: &SimCommand) {
    let SimCommand::Build {
        player_id,
        queued,
        builder_ids,
        building_def_id,
        tile_x,
        tile_y,
        footprint_tiles_x,
        footprint_tiles_y,
    } = command
    else {
        return;
    };
    let (owner, x, y) = (*player_id, *tile_x, *tile_y);
    let queued = queued.unwrap_or(false);
    let Some(def) = world
        .definition(owner, building_def_id)
        .filter(|def| {
            def.kind == EntityKind::Building
                && !def.is_trade_waystation.unwrap_or(false)
                && !has_tag(def, "age_landmark")
        })
        .cloned()
    else {
        return;
    };
    let (x, y) = crate::mechanics::ward::rule(world, owner).map_or((x, y), |rule| {
        crate::mechanics::ward::snap_tile(rule, &def, x, y)
    });
    if !building_available(world, owner, building_def_id)
        || !crate::mechanics::influence::available(world, owner, building_def_id)
        || def.cost.is_none()
    {
        return;
    }
    let Some(((width, height), price)) =
        size_and_price(&def, *footprint_tiles_x, *footprint_tiles_y)
    else {
        reject(world, owner, "invalid_placement");
        return;
    };
    if age_rank(world.players[&owner].age) < age_rank(def.age) {
        return;
    }
    let rect = TileRect {
        x,
        y,
        width,
        height,
    };
    if !crate::mechanics::influence::can_build(world, owner, building_def_id, rect) {
        reject(world, owner, "outside_influence");
        return;
    }
    let planned = world.residents.is_some() && builder_ids.is_empty();
    let builders = builders(world, owner, builder_ids, &def);
    if (!planned && builders.is_empty()) || reject_treaty(world, owner, rect, &def) {
        return;
    }
    let occupants = index_buildings(world).within(rect);
    let replacements = if occupants.is_empty()
        && world
            .nav
            .can_place_building(x, y, width, height, def.footprint.placement_rule)
    {
        Vec::new()
    } else if let Some(replacements) = replacement_sites(world, owner, &def, rect, &occupants) {
        replacements
    } else {
        reject(world, owner, "invalid_placement");
        return;
    };
    let mut cost = price.clone();
    for &id in &replacements {
        let entity = world.entities.get(id).expect("replacement exists");
        let def = world.get_def_for_entity(entity);
        if let Some(paid) = entity
            .paid_build_cost
            .as_ref()
            .or(def.cost.as_ref())
            .filter(|_| entity.max_hp > 0)
        {
            let (remaining, total) = if entity.is_complete {
                (entity.hp, entity.max_hp)
            } else {
                (
                    (entity.construction_work_total - entity.construction_work_done).max(0),
                    entity.construction_work_total.max(1),
                )
            };
            refund_wall(&mut cost, paid, remaining, total);
        }
    }
    if !contains(&world.players[&owner].resources, &cost) {
        reject(world, owner, "insufficient_resources");
        return;
    }
    let mut spawn = placement(building_def_id.clone(), owner, x, y);
    spawn.footprint_tiles_x = *footprint_tiles_x;
    spawn.footprint_tiles_y = *footprint_tiles_y;
    for id in replacements {
        world.replace_wall(id);
    }
    let Ok(site) = world.spawn_entity_at_tile(&spawn, world.flags.instant_build) else {
        reject(world, owner, "invalid_placement");
        return;
    };
    spend(
        &mut world
            .players
            .get_mut(&owner)
            .expect("owner exists")
            .resources,
        &cost,
    );
    if let Some(analytics) = &mut world.analytics {
        analytics.treasury_mut(owner).build(&cost);
    }
    world
        .entities
        .get_mut(site)
        .expect("site exists")
        .paid_build_cost = Some(price);
    if !queued {
        for &id in &builders {
            world
                .entities
                .get_mut(id)
                .expect("builder exists")
                .command_queue
                .clear();
        }
    }
    if world.flags.instant_build {
        world.building_completed(site);
        if is_farm(&def) {
            let now = ready_builders(world, builders, queued, site, OrderKind::Gather);
            assign_gather_command(world, workers, owner, &now, site);
        }
        return;
    }
    let now = ready_builders(world, builders, queued, site, OrderKind::Build);
    assign_builders(world, &now, site);
}
