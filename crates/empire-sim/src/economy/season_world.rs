use std::collections::BTreeSet;

use empire_contracts::{
    generated::{EntityActionState, EntityKind, ResourceType, SeasonId, Vec2i},
    map::TerrainType,
};

use crate::{
    engine::{Entity, World},
    math::{MILLI_TILE, milli_to_tile},
    nav::{AIR, LAND, TravelProfile, WATER, clear_sweep, exit_point, standing_point},
};

use super::{
    gathering::{distance_sq, has_tag},
    world_helpers::{civ, emit_season_change, point, profile, relocate, stop_route, tile_center},
};

const ADJACENT: [(i32, i32); 4] = [(0, -1), (-1, 0), (1, 0), (0, 1)];

fn touches_ice(world: &World, entity: &Entity, radius: i32) -> bool {
    let left = 0.max(milli_to_tile(entity.x - radius));
    let right = (world.nav.width - 1).min(milli_to_tile(entity.x + radius));
    let top = 0.max(milli_to_tile(entity.y - radius));
    let bottom = (world.nav.height - 1).min(milli_to_tile(entity.y + radius));
    for y in top..=bottom {
        for x in left..=right {
            if world.nav.is_winter_ice(world.nav.index(x, y)) {
                let dx = 0
                    .max(x * MILLI_TILE - entity.x)
                    .max(entity.x - (x + 1) * MILLI_TILE);
                let dy = 0
                    .max(y * MILLI_TILE - entity.y)
                    .max(entity.y - (y + 1) * MILLI_TILE);
                if dx.pow(2) + dy.pow(2) < radius.pow(2) {
                    return true;
                }
            }
        }
    }
    false
}

fn free(
    world: &World,
    occupants: &[(u32, TravelProfile<'static>)],
    id: u32,
    p: &Vec2i,
    radius: i32,
) -> bool {
    occupants.iter().all(|&(other, profile)| {
        other == id
            || world.entities.get(other).is_none_or(|entity| {
                distance_sq(p, &point(entity))
                    >= u128::from((profile.radius + radius).unsigned_abs()).pow(2)
            })
    })
}

fn nearest_water(
    world: &World,
    ship: &Entity,
    p: TravelProfile<'_>,
    occupants: &[(u32, TravelProfile<'static>)],
) -> Option<Vec2i> {
    let nav = &world.nav;
    let (sx, sy) = (milli_to_tile(ship.x), milli_to_tile(ship.y));
    if !nav.in_bounds(sx, sy) {
        return None;
    }
    let seed = nav.index(sx, sy);
    let mut frontier = vec![seed];
    let mut seen = BTreeSet::from([seed]);
    let mut best = None;
    let mut best_key = (9_000_000u128, usize::MAX);
    let mut cursor = 0;
    while let Some(&tile) = frontier.get(cursor) {
        cursor += 1;
        let x = tile as i32 % nav.width;
        let y = tile as i32 / nav.width;
        if !nav.is_winter_ice(tile)
            && world.map.terrain[tile] == TerrainType::DeepWater
            && let Some(point) = standing_point(nav, &tile_center(x, y), p)
        {
            let key = (
                distance_sq(&point, &super::world_helpers::point(ship)),
                tile,
            );
            if key < best_key && free(world, occupants, ship.id, &point, p.radius) {
                best = Some(point);
                best_key = key;
            }
        }
        for (dx, dy) in ADJACENT {
            let (nx, ny) = (x + dx, y + dy);
            if !nav.in_bounds(nx, ny) || (nx - sx).abs() > 3 || (ny - sy).abs() > 3 {
                continue;
            }
            let next = nav.index(nx, ny);
            let mask = if nav.is_winter_ice(next) {
                LAND
            } else {
                p.mask
            };
            if seen.insert(next) && nav.is_walkable(nx, ny, mask, p.team, None) {
                frontier.push(next);
            }
        }
    }
    best
}

fn freeze(world: &mut World) {
    world.nav.set_winter_freeze(true);
    let occupants: Vec<_> = world
        .entities
        .iter()
        .filter(|entity| {
            entity.action != EntityActionState::Dead
                && entity.garrisoned_in_id.is_none()
                && world.get_def_for_entity(entity).locomotion.is_some()
        })
        .map(|entity| (entity.id, profile(world, entity)))
        .filter(|(_, profile)| profile.mask & AIR == 0)
        .collect();
    let ships: Vec<_> = occupants
        .iter()
        .copied()
        .filter(|&(id, p)| {
            let entity = world.entities.get(id).expect("occupant exists");
            p.mask & WATER != 0 && p.mask & LAND == 0 && touches_ice(world, entity, p.radius)
        })
        .collect();
    for (id, profile) in ships {
        let entity = world.entities.get(id).expect("ship exists");
        let water = nearest_water(world, entity, profile, &occupants);
        let ship = world.entities.get_mut(id).expect("ship exists");
        stop_route(ship);
        if let Some(water) = water {
            relocate(world, id, &water);
        } else {
            ship.frozen_locked = true;
        }
    }
}

fn crowded_shore(
    world: &World,
    from: &Vec2i,
    profile: TravelProfile<'_>,
    free: impl Fn(&Vec2i) -> bool,
) -> Option<Vec2i> {
    let mut best = None;
    let mut best_sq = u128::MAX;
    for y in (MILLI_TILE / 4..world.nav.height * MILLI_TILE).step_by(MILLI_TILE as usize / 2) {
        for x in (MILLI_TILE / 4..world.nav.width * MILLI_TILE).step_by(MILLI_TILE as usize / 2) {
            let candidate = Vec2i { x, y };
            let squared = distance_sq(from, &candidate);
            if squared < best_sq
                && clear_sweep(&world.nav, &candidate, &candidate, profile)
                && free(&candidate)
            {
                best = Some(candidate);
                best_sq = squared;
            }
        }
    }
    best
}

fn thaw(world: &mut World) {
    for entity in world.entities.iter_mut() {
        entity.frozen_locked = false;
    }
    let occupants: Vec<_> = world
        .entities
        .iter()
        .filter_map(|entity| {
            if entity.action == EntityActionState::Dead || entity.garrisoned_in_id.is_some() {
                return None;
            }
            let def = world.get_def_for_entity(entity);
            let animal = has_tag(def, "herdable")
                || has_tag(def, "huntable")
                || def.wildlife_behavior.is_some();
            let relic = has_tag(def, "relic");
            if def.locomotion.is_none() && !animal && !relic {
                return None;
            }
            let mut profile = profile(world, entity);
            if def.locomotion.is_none() && !relic {
                profile.mask = LAND;
            }
            if animal {
                profile.radius = profile.radius.max(380);
            }
            (profile.mask & AIR == 0).then_some((entity.id, profile))
        })
        .collect();
    let guests: Vec<_> = occupants
        .iter()
        .filter_map(|&(id, profile)| {
            let entity = world.entities.get(id).expect("occupant exists");
            if profile.mask & LAND == 0 || !touches_ice(world, entity, profile.radius) {
                return None;
            }
            let cell = world
                .nav
                .index(milli_to_tile(entity.x), milli_to_tile(entity.y));
            Some((id, profile, world.nav.is_winter_ice(cell)))
        })
        .collect();
    world.nav.set_winter_freeze(false);
    for (id, profile, on_ice) in guests {
        let entity = world.entities.get(id).expect("occupant exists");
        let from = point(entity);
        if !on_ice && clear_sweep(&world.nav, &from, &from, profile) {
            continue;
        }
        let accept = |p: &Vec2i| free(world, &occupants, id, p, profile.radius);
        let land = TravelProfile {
            mask: LAND,
            ..profile
        };
        let shore = exit_point(&world.nav, &from, land, accept)
            .or_else(|| {
                if profile.mask != LAND {
                    exit_point(&world.nav, &from, profile, accept)
                } else {
                    None
                }
            })
            .or_else(|| crowded_shore(world, &from, profile, accept));
        if let Some(shore) = shore {
            relocate(world, id, &shore);
            stop_route(world.entities.get_mut(id).expect("occupant exists"));
        }
    }
}

pub(super) fn step_seasons(world: &mut World) {
    let Some(mut clock) = world.season else {
        return;
    };
    let transition = clock.advance(world.tick);
    world.season = Some(clock);
    if transition.freeze_changed {
        if clock.frozen() {
            freeze(world)
        } else {
            thaw(world)
        }
    }
    if transition.season_changed {
        emit_season_change(world, clock);
    }
    if transition.regrow_berries {
        let berries: Vec<_> = world
            .entities
            .iter()
            .filter_map(|entity| {
                let amount = entity.resource_remaining.filter(|&amount| amount > 0)?;
                let def = world.get_def_for_entity(entity);
                let node = def.resource_node.as_ref()?;
                (node.resource_type == ResourceType::Food
                    && has_tag(def, "berries")
                    && amount < node.initial_amount
                    && entity.action != EntityActionState::Dead)
                    .then_some((entity.id, (amount + 5).min(node.initial_amount)))
            })
            .collect();
        for (id, amount) in berries {
            world
                .entities
                .get_mut(id)
                .expect("berries exist")
                .resource_remaining = Some(amount);
        }
    }
}

pub fn seasonal_movement_pct(world: &World, entity: &Entity, influence: i32) -> i32 {
    let Some(season) = world.season else { return 0 };
    let def = world.get_def_for_entity(entity);
    if season.season() == SeasonId::Summer {
        return if has_tag(def, "cavalry") { 5 } else { 0 };
    }
    if season.season() != SeasonId::Winter
        || def.kind != EntityKind::Unit
        || influence > 0
        || world
            .players
            .get(&entity.owner_id)
            .is_some_and(|owner| civ(world, owner)["archStyle"].as_str() == Some("nordic_viking"))
    {
        return 0;
    }
    // A neutral mover may also shelter at a neutral building. Keep both
    // owners, skipping only kinds that cannot provide winter cover.
    for building in world
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
    {
        if building.owner_id != entity.owner_id
            || !building.is_complete
            || building.action == EntityActionState::Dead
            || distance_sq(&point(entity), &point(building)) > 100_000_000
        {
            continue;
        }
        let def = world.get_def_for_entity(building);
        if def.kind == EntityKind::Building
            && !has_tag(def, "stakes")
            && (!has_tag(def, "wall")
                || def
                    .garrison
                    .as_ref()
                    .is_some_and(|garrison| garrison.capacity != 0))
        {
            return 0;
        }
    }
    -8
}
