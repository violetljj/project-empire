mod orders;
mod rally;

use crate::economy::{
    ProductionPayment, advance_production,
    gathering::{distance_sq, has_tag},
    world_helpers::{
        age_id, building_rect, edict_effect, footprint, placement, point, tile_center,
    },
};
use crate::{
    engine::{Entity, World},
    math::milli_to_tile,
    nav::{TravelProfile, clear_sweep},
    rules::{apply_age_branch, on_civ_unit_spawn},
};
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, ProductionQueueItemView,
    ProductionQueueItemViewKind as Kind, Vec2i,
};
use std::collections::BTreeMap;

pub(crate) use orders::unit_available;
pub(super) use orders::{cancel, queue_age, research, train};
use rally::{default_rally, rally_command};

fn launch_tile(world: &World, building: &Entity, ship: &EntityDef) -> Option<Vec2i> {
    let rect = building_rect(building, world.get_def_for_entity(building))?;
    let profile = TravelProfile {
        mask: ship.footprint.passability_mask,
        radius: ship.footprint.radius_milli.unwrap_or(300),
        team: world
            .players
            .get(&building.owner_id)
            .map(|owner| owner.team),
        excluded_tiles: None,
    };
    let mut best = None;
    let mut best_sq = u128::MAX;
    for y in rect.y - 1..=rect.y + rect.height {
        for x in rect.x - 1..=rect.x + rect.width {
            if x >= rect.x && x < rect.x + rect.width && y >= rect.y && y < rect.y + rect.height {
                continue;
            }
            let point_to = tile_center(x, y);
            let sq = distance_sq(&point_to, &point(building));
            if sq >= best_sq || !clear_sweep(&world.nav, &point_to, &point_to, profile) {
                continue;
            }
            let blocked = world
                .entities
                .iter()
                .filter(|e| e.action != Action::Dead && e.garrisoned_in_id.is_none())
                .any(|other| {
                    let def = world.get_def_for_entity(other);
                    def.locomotion.is_some()
                        && distance_sq(&point_to, &point(other))
                            < (profile.radius + def.footprint.radius_milli.unwrap_or(300)) as u128
                                * (profile.radius + def.footprint.radius_milli.unwrap_or(300))
                                    as u128
                });
            if !blocked {
                best = Some(Vec2i { x, y });
                best_sq = sq;
            }
        }
    }
    best
}

fn pop_order(building: &mut Entity) -> (ProductionQueueItemView, Option<ProductionPayment>) {
    let item = building.production_queue.remove(0);
    let payment = (!building.production_payments.is_empty())
        .then(|| building.production_payments.remove(0))
        .flatten();
    (item, payment)
}

fn bonus_ticks(world: &World, building: &Entity, bonuses: &BTreeMap<u32, i32>) -> i32 {
    let owner = &world.players[&building.owner_id];
    let host = world.get_def_for_entity(building);
    let mut pct = if has_tag(host, "military") {
        bonuses.get(&building.id).copied().unwrap_or_default()
            + edict_effect(world, owner, "trainSpeedPct")
            + world
                .residents
                .as_ref()
                .map_or(0, |city| city.muster_pct(world, building))
    } else {
        0
    };
    let head = &building.production_queue[0];
    let villager = world
        .definition(owner.player_id, &head.id)
        .is_some_and(|def| has_tag(def, "villager"));
    if has_tag(host, "town_center") && villager {
        let tier = world
            .registry
            .table("prosperityTiers")
            .into_iter()
            .flatten()
            .find(|row| row["tier"].as_i64() == Some(i64::from(owner.prosperity_tier)));
        pct += tier
            .and_then(|row| row["villagerTrainPct"].as_i64())
            .unwrap_or_default() as i32;
    }
    let phase = (world.tick % 100) as i32;
    ((phase + 1) * pct).div_euclid(100) - (phase * pct).div_euclid(100)
}

pub(super) fn step_production(
    world: &mut World,
    bonuses: &BTreeMap<u32, i32>,
    refresh_defaults: bool,
) {
    let hosts: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::Owned)
        .filter(|site| {
            (!site.production_queue.is_empty()
                || refresh_defaults
                    && site.rally_point.is_none()
                    && world.actor_profile(site).kind == EntityKind::Building)
                && site.is_complete
                && site.action != Action::Dead
                && world.players.contains_key(&site.owner_id)
                && !crate::mechanics::packable::packing(world, site.id)
        })
        .map(|site| site.id)
        .collect();
    let mut producing = Vec::new();
    for id in hosts {
        let host = world.entities.get(id).expect("production host exists");
        // TS refreshes missing defaults on building or resolved-definition changes.
        // A thaw alone opens berths without assigning a new rally point.
        if refresh_defaults && host.rally_point.is_none() {
            let rally = default_rally(world, host, world.get_def_for_entity(host));
            if let Some(rally) = rally {
                world
                    .entities
                    .get_mut(id)
                    .expect("production host exists")
                    .rally_point = Some(rally);
            }
        }
        let host = world.entities.get(id).expect("production host exists");
        let Some(item) = host.production_queue.first().cloned() else {
            continue;
        };
        let owner = host.owner_id;
        if item.kind == Kind::Unit && !unit_available(world, &world.players[&owner], &item.id) {
            pop_order(world.entities.get_mut(id).expect("production host exists"));
            crate::mechanics::herd::remove_order(world, id, 0, false);
            continue;
        }
        let mut extra = crate::mechanics::ward::extra_production_ticks(world, host);
        if !world.flags.instant_build && item.kind == Kind::Unit {
            extra += bonus_ticks(world, host, bonuses);
        }
        let next = &mut world
            .entities
            .get_mut(id)
            .expect("production host exists")
            .production_queue[0];
        if world.flags.instant_build {
            next.progress_ticks = next.total_ticks - 1;
        } else {
            next.progress_ticks = next.total_ticks.min(next.progress_ticks + extra);
        }
        producing.push(id);
    }
    for id in producing {
        let host = world.entities.get(id).expect("production host exists");
        let owner = host.owner_id;
        let head = &host.production_queue[0];
        if head.kind == Kind::Unit {
            let unit_id = head.id.clone();
            if !crate::mechanics::herd::ready(world, owner, id, &unit_id) {
                continue;
            }
        }
        let host = world.entities.get(id).expect("production host exists");
        let owner = host.owner_id;
        let player = &world.players[&owner];
        let item = &host.production_queue[0];
        let unit_pop = if item.kind == Kind::Unit {
            world
                .definition(owner, &item.id)
                .map_or(0, |def| crate::regiments::training_population(world, def))
        } else {
            0
        };
        let building = world.entities.get_mut(id).expect("production host exists");
        let next = &mut building.production_queue[0];
        if !advance_production(next, player.population, player.population_cap, unit_pop) {
            continue;
        }
        let (item, payment) = pop_order(building);
        match item.kind {
            Kind::Unit => {
                if !spawn_unit(world, id, owner, &item.id) {
                    let building = world.entities.get_mut(id).expect("production host exists");
                    building.production_queue.insert(0, item);
                    building.production_payments.insert(0, payment);
                } else {
                    crate::mechanics::herd::remove_order(world, id, 0, true);
                    if let Some((payer, paid)) = payment {
                        crate::mechanics::network::training_refund(world, payer, id, &paid);
                    }
                }
            }
            Kind::Tech => {
                crate::mechanics::herd::remove_order(world, id, 0, false);
                let player = world.players.get_mut(&owner).expect("owning player exists");
                let newly_researched = player.researched_tech_ids.insert(item.id.clone());
                player.score += 150;
                if newly_researched {
                    crate::mechanics::patent::complete(world, owner, &item.id);
                }
                let _ = world.rebuild_resolved_defs(owner);
                world.recompute_populations();
            }
            Kind::Age => {
                crate::mechanics::herd::remove_order(world, id, 0, false);
                if let Some(age) = age_id(&item.id)
                    && !crate::mechanics::complete_age(world, owner, age, item.branch_id.as_deref())
                {
                    apply_age_branch(world, owner, age, item.branch_id.as_deref(), None);
                }
            }
        }
    }
}

fn spawn_unit(world: &mut World, building_id: u32, owner: i32, unit_id: &str) -> bool {
    let lead = world.entities.next_id();
    if let Some(ready) = crate::regiments::spawn_trained(world, building_id, owner, unit_id) {
        if ready && let Some(order) = rally_command(world, building_id, lead) {
            world.internal_commands.push(order);
        }
        return ready;
    }
    let building = world
        .entities
        .get(building_id)
        .expect("production host exists");
    let Some(def) = world.definition(owner, unit_id) else {
        return true;
    };
    let ship = world
        .base_defs
        .get(unit_id)
        .is_some_and(|def| has_tag(def, "ship"));
    let (width, height) = footprint(building, world.get_def_for_entity(building));
    let x = building.tile_x.unwrap_or(milli_to_tile(building.x)) + width / 2;
    let y = building.tile_y.unwrap_or(milli_to_tile(building.y)) + height;
    let tile = if ship {
        let Some(berth) = launch_tile(world, building, def) else {
            return false;
        };
        berth
    } else if let Some(regiments) = &world.regiments {
        // Desktop singletons need the same physical exit as companies. The
        // legacy ruleset retains its exact reference spawning order.
        let tiles = crate::regiments::spawn_tiles(
            world,
            building_id,
            owner,
            def,
            1,
            regiments.rules.spawn_search_radius_tiles,
            &[],
        );
        let Some(tile) = tiles.into_iter().next() else {
            return false;
        };
        tile
    } else {
        let team = world.players.get(&owner).map(|owner| owner.team);
        world
            .nav
            .find_nearest_walkable_tile(x, y, def.footprint.passability_mask, 5, team)
            .unwrap_or(Vec2i { x, y })
    };
    let Ok(id) =
        world.spawn_entity_at_tile(&placement(unit_id.to_owned(), owner, tile.x, tile.y), true)
    else {
        return true;
    };
    on_civ_unit_spawn(world, owner, id);
    world.recompute_populations();
    if let Some(order) = rally_command(world, building_id, id) {
        world.internal_commands.push(order);
    }
    true
}
