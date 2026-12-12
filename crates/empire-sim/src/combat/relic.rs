use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::{
    generated::{EntityActionState as Action, EntityDef, EntityKind, Vec2i},
    map::MapEntityPlacement,
};

use crate::engine::{World, can_interact, interaction_path};
use crate::math::{milli_to_tile, tile_to_milli_center};
use crate::nav::{SpatialHashGrid, clear_sweep};
use crate::rules::edict_gold_income;

use super::{
    monk::{HEAL_RANGE, active, finish, profile, step_conversion, step_healing},
    point, sq_distance, tagged,
};

pub(super) fn is_relic(def: &EntityDef) -> bool {
    tagged(def, "relic")
}

pub(super) fn monastery(def: &EntityDef) -> bool {
    def.kind == EntityKind::Building && tagged(def, "religious")
}

pub fn step_relics(world: &mut World) {
    let income_pulse = (world.tick + 1).is_multiple_of(40);
    let heal_pulse = (world.tick + 1).is_multiple_of(10);
    let healer_ids: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::Healers)
        .map(|e| e.id)
        .collect();
    let mut monks = Vec::new();
    for id in healer_ids {
        let monk = world
            .entities
            .get_mut(id)
            .expect("healer roster retains its IDs");
        monk.convert_cooldown_ticks = (monk.convert_cooldown_ticks - 1).max(0);
        if !active(monk) {
            if monk.convert_target_id.is_some() {
                monk.convert_target_id = None;
                monk.convert_progress_ticks = 0;
            }
        } else if monk.owner_id != -1 {
            monks.push(id);
        }
    }
    if monks.is_empty() && !income_pulse {
        return;
    }
    let homes: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
        .filter(|e| e.owner_id != -1 && active(e) && monastery(world.get_def_for_entity(e)))
        .map(|e| e.id)
        .collect();
    let mut injured = SpatialHashGrid::new(HEAL_RANGE);
    if heal_pulse && !monks.is_empty() {
        for unit in world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter(|unit| {
                unit.hp < unit.max_hp
                    && unit.owner_id != -1
                    && active(unit)
                    && world.get_def_for_entity(unit).kind == EntityKind::Unit
            })
        {
            injured.insert_or_update(unit.id as i32, unit.x, unit.y);
        }
    }
    let mut converted = BTreeSet::new();
    for id in monks {
        if converted.contains(&id) {
            continue;
        }
        let monk = world.entities.get_mut(id).expect("monk exists");
        if monk.convert_target_id.is_some() && monk.action != Action::Attacking {
            monk.convert_target_id = None;
            monk.convert_progress_ticks = 0;
            continue;
        }
        if monk.action == Action::Gathering && !pickup(world, id) {
            continue;
        }
        let monk = world.entities.get(id).expect("monk exists");
        if monk.carrying_relic_id.is_some()
            && (monk.action == Action::Returning
                || monk.action == Action::Idle && (world.tick + id).is_multiple_of(10))
        {
            deliver(world, id, &homes);
        }
        let monk = world.entities.get(id).expect("monk exists");
        if monk.convert_target_id.is_some() {
            step_conversion(world, id, &mut converted);
        } else if monk.action == Action::Idle && (monk.target_entity_id.is_some() || heal_pulse) {
            step_healing(world, id, &injured, heal_pulse);
        }
    }
    if income_pulse {
        let mut income = BTreeMap::new();
        for id in homes {
            let home = world.entities.get(id).expect("monastery exists");
            if home.relic_count != 0 {
                *income.entry(home.owner_id).or_insert(0_i32) += home.relic_count;
            }
        }
        for (id, amount) in income {
            let taxed = edict_gold_income(world, id, amount);
            if let Some(owner) = world.players.get_mut(&id) {
                owner.resources.gold += taxed;
            }
        }
    }
}

fn pickup(world: &mut World, id: u32) -> bool {
    let monk = world.entities.get(id).expect("monk exists");
    let target = monk
        .gather_target_id
        .and_then(|id| world.entities.get(id))
        .filter(|target| {
            target.owner_id == -1 && active(target) && is_relic(world.get_def_for_entity(target))
        });
    let Some(target) = target else {
        finish(world.entities.get_mut(id).expect("monk exists"));
        return false;
    };
    if !can_interact(world, monk, target) {
        if monk.waypoints.is_empty() {
            let route = interaction_path(world, monk, target);
            world
                .entities
                .get_mut(id)
                .expect("monk exists")
                .replace_waypoints(route);
        }
        return false;
    }
    let target_id = target.id;
    world
        .entities
        .get_mut(target_id)
        .expect("relic exists")
        .garrisoned_in_id = Some(id);
    let monk = world.entities.get_mut(id).expect("monk exists");
    finish(monk);
    monk.carrying_relic_id = Some(target_id);
    monk.action = Action::Returning;
    true
}

fn deposit(world: &mut World, monk: u32, relic: u32, home: u32) {
    world
        .entities
        .get_mut(relic)
        .expect("carried relic exists")
        .garrisoned_in_id = Some(home);
    world
        .entities
        .get_mut(home)
        .expect("monastery exists")
        .relic_count += 1;
    let monk = world.entities.get_mut(monk).expect("monk exists");
    monk.carrying_relic_id = None;
    finish(monk);
}

fn deliver(world: &mut World, id: u32, homes: &[u32]) {
    let monk = world.entities.get(id).expect("monk exists");
    let Some(relic) = monk
        .carrying_relic_id
        .filter(|&id| world.entities.get(id).is_some())
    else {
        return;
    };
    let previous = monk.drop_off_target_id;
    if let Some(home) = previous
        .and_then(|id| world.entities.get(id))
        .filter(|home| {
            active(home)
                && home.owner_id == monk.owner_id
                && monastery(world.get_def_for_entity(home))
        })
    {
        if can_interact(world, monk, home) {
            deposit(world, id, relic, home.id);
            return;
        }
        if !monk.waypoints.is_empty()
            && (!(world.tick + id).is_multiple_of(10) || {
                let from = point(monk);
                let travel = profile(world, monk);
                std::iter::once(&from)
                    .chain(monk.waypoints.iter())
                    .zip(monk.waypoints.iter())
                    .all(|(a, b)| clear_sweep(&world.nav, a, b, travel))
            })
        {
            return;
        }
    }
    let mut order = homes
        .iter()
        .filter_map(|&id| world.entities.get(id))
        .filter(|home| home.owner_id == monk.owner_id)
        .collect::<Vec<_>>();
    order.sort_by_key(|home| {
        (
            previous != Some(home.id),
            sq_distance(monk.x, monk.y, home.x, home.y),
            home.id,
        )
    });
    let mut assigned = None;
    for home in order {
        if can_interact(world, monk, home) {
            deposit(world, id, relic, home.id);
            return;
        }
        let route = interaction_path(world, monk, home);
        if !route.is_empty() {
            assigned = Some((home.id, route));
            break;
        }
    }
    let monk = world.entities.get_mut(id).expect("monk exists");
    if let Some((home, path)) = assigned {
        monk.action = Action::Returning;
        monk.drop_off_target_id = Some(home);
        monk.replace_waypoints(path);
    } else if monk.action != Action::Idle {
        finish(monk);
    }
}

/// Restore each relic to a walkable tile when its holder is destroyed.
pub fn drop_held_relics(world: &mut World, holder_id: u32) {
    let Some(holder) = world.entities.get(holder_id) else {
        return;
    };
    let count = holder.relic_count + i32::from(holder.carrying_relic_id.is_some());
    if count == 0 {
        return;
    }
    let mut held = Vec::new();
    let mut occupied = BTreeSet::new();
    for relic in world
        .entities
        .iter()
        .filter(|e| e.owner_id == -1 && is_relic(world.get_def_for_entity(e)))
    {
        if relic.garrisoned_in_id == Some(holder_id) {
            held.push(relic.id);
        } else if relic.garrisoned_in_id.is_none() {
            occupied.insert(
                world
                    .nav
                    .index(milli_to_tile(relic.x), milli_to_tile(relic.y)),
            );
        }
    }
    let def = held
        .first()
        .and_then(|&id| world.entities.get(id))
        .map(|e| world.get_def_for_entity(e))
        .or_else(|| world.base_defs.values().find(|def| is_relic(def)));
    let Some(def) = def else { return };
    let def_id = def.id.clone();
    let mask = def.footprint.passability_mask;
    let (cx, cy) = (milli_to_tile(holder.x), milli_to_tile(holder.y));
    let max_r = world.map.width.max(world.map.height);
    let Some(shared) = world
        .nav
        .find_nearest_walkable_tile(cx, cy, mask, max_r, None)
    else {
        return;
    };
    let mut tiles = Vec::new();
    'rings: for r in 0..=max_r {
        for y in (cy - r).max(0)..=(cy + r).min(world.map.height - 1) {
            for x in (cx - r).max(0)..=(cx + r).min(world.map.width - 1) {
                if (cx - x).abs().max((cy - y).abs()) == r
                    && world.nav.is_walkable(x, y, mask, None, None)
                    && !occupied.contains(&world.nav.index(x, y))
                {
                    tiles.push(Vec2i { x, y });
                    if tiles.len() == count as usize {
                        break 'rings;
                    }
                }
            }
        }
    }
    for index in 0..count as usize {
        let tile = tiles.get(index).unwrap_or(&shared);
        if let Some(&id) = held.get(index) {
            let relic = world.entities.get_mut(id).expect("held relic exists");
            relic.garrisoned_in_id = None;
            relic.x = tile_to_milli_center(tile.x) as i32;
            relic.y = tile_to_milli_center(tile.y) as i32;
            relic.z = world
                .map
                .elevation
                .get(world.nav.index(tile.x, tile.y))
                .copied()
                .unwrap_or(1)
                * 750;
        } else {
            let placement = MapEntityPlacement {
                def_id: def_id.clone(),
                owner_id: -1,
                tile_x: tile.x,
                tile_y: tile.y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            };
            let _ = world.spawn_entity_at_tile(&placement, true);
        }
    }
    let holder = world
        .entities
        .get_mut(holder_id)
        .expect("holder retains its slot");
    holder.carrying_relic_id = None;
    holder.relic_count = 0;
}
