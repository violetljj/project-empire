use std::collections::BTreeSet;

use empire_contracts::generated::{EntityActionState as Action, EntityDefFootprintShape, Vec2i};

use crate::{
    engine::World,
    math::milli_to_tile,
    nav::{clear_sweep, exit_point, standing_point},
};

use super::{
    gathering::distance_sq,
    world_helpers::{footprint, point, profile, relocate, tile_center},
};

pub fn release_selected_garrison(
    world: &mut World,
    host_id: u32,
    selected: Option<&BTreeSet<u32>>,
) {
    release_through(world, host_id, selected, |_, _, _| true);
}

pub(super) fn release_through(
    world: &mut World,
    host_id: u32,
    selected: Option<&BTreeSet<u32>>,
    safe: impl Fn(&World, &crate::engine::Entity, &Vec2i) -> bool,
) {
    let Some(host) = world
        .entities
        .get(host_id)
        .filter(|host| !host.garrisoned_ids.is_empty())
    else {
        return;
    };
    let def = world.get_def_for_entity(host);
    let mobile = def.footprint.shape == EntityDefFootprintShape::Circle;
    let left = host.tile_x.unwrap_or(milli_to_tile(host.x));
    let top = host.tile_y.unwrap_or(milli_to_tile(host.y));
    let (width, height) = footprint(host, def);
    let host_point = point(host);
    let host_dead = host.action == Action::Dead;
    let (right, bottom) = (left + width, top + height);
    let occupants = host.garrisoned_ids.clone();
    let mut nearby: Vec<_> = world
        .entities
        .iter()
        .filter(|e| {
            e.garrisoned_in_id.is_none()
                && e.action != Action::Dead
                && world.get_def_for_entity(e).locomotion.is_some()
        })
        .map(|e| {
            (
                point(e),
                world
                    .get_def_for_entity(e)
                    .footprint
                    .radius_milli
                    .unwrap_or(300),
            )
        })
        .collect();
    let mut retained = Vec::new();
    for &id in &occupants {
        if selected.is_some_and(|selected| !selected.contains(&id)) {
            retained.push(id);
            continue;
        }
        let Some(unit) = world
            .entities
            .get(id)
            .filter(|unit| unit.action != Action::Dead && unit.garrisoned_in_id == Some(host_id))
        else {
            continue;
        };
        let profile = profile(world, unit);
        let hatch = if mobile {
            standing_point(&world.nav, &host_point, profile)
        } else {
            None
        };
        let unoccupied = |p: &Vec2i| {
            nearby.iter().all(|(point, radius)| {
                distance_sq(point, p) >= u128::from((profile.radius + radius).unsigned_abs()).pow(2)
            })
        };
        let free_exit = |point: &Vec2i| {
            let p = standing_point(&world.nav, point, profile)?;
            (!mobile
                || hatch
                    .as_ref()
                    .is_some_and(|hatch| clear_sweep(&world.nav, hatch, &p, profile)))
            .then_some(p)
            .filter(unoccupied)
            .filter(|p| safe(world, unit, p))
        };
        let mut exit = if mobile {
            None
        } else {
            free_exit(&point(unit))
        };
        if host_dead && unit.mounted_on_wall_id.is_some() && occupants.len() > 1 {
            let r = profile.radius;
            for (dx, dy) in [(-r, 0), (r, 0), (0, -r), (0, r)] {
                let point = Vec2i {
                    x: host_point.x + dx,
                    y: host_point.y + dy,
                };
                if free_exit(&point) == Some(point.clone()) {
                    exit = Some(point);
                    break;
                }
            }
        }
        for ring in 1..=if mobile { 2 } else { 1 } {
            if exit.is_some() {
                break;
            }
            exit = (top - ring..bottom + ring)
                .flat_map(|y| (left - ring..right + ring).map(move |x| (x, y)))
                .filter(|&(x, y)| {
                    x == left - ring
                        || x == right + ring - 1
                        || y == top - ring
                        || y == bottom + ring - 1
                })
                .find_map(|(x, y)| free_exit(&tile_center(x, y)));
        }
        if exit.is_none() && host_dead {
            let mounted = unit.mounted_on_wall_id.is_some();
            exit = exit_point(&world.nav, &host_point, profile, |p| {
                !mounted || unoccupied(p)
            });
        }
        let Some(exit) = exit else {
            retained.push(id);
            continue;
        };
        let unit = world.entities.get_mut(id).expect("passenger exists");
        unit.garrisoned_in_id = None;
        unit.mounted_on_wall_id = None;
        relocate(world, id, &exit);
        nearby.push((exit, profile.radius));
    }
    world
        .entities
        .get_mut(host_id)
        .expect("host exists")
        .garrisoned_ids = retained;
}
