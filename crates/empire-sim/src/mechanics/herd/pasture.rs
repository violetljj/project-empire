use std::collections::BTreeSet;

use empire_contracts::{generated::SimEvent, map::MapEntityPlacement};

use crate::{
    engine::{Entity, World},
    math::MILLI_TILE,
};

use super::{Mechanics, distance, staffed};

fn birth_site(world: &World, site: &Entity) -> Option<(i32, i32)> {
    const RADIUS: i32 = 4;
    const SIDE: usize = (2 * RADIUS + 1) as usize;
    let origin = (site.x.div_euclid(MILLI_TILE), site.y.div_euclid(MILLI_TILE));
    // Build this for each birth attempt, so a later clutch sees animals born
    // earlier in the same tick, including births at neighbouring pastures.
    let mut occupied = [[false; SIDE]; SIDE];
    for entity in world.entities.iter().filter(|entity| entity.hp > 0) {
        let dx = entity.x.div_euclid(MILLI_TILE) - origin.0;
        if !(-RADIUS..=RADIUS).contains(&dx) {
            continue;
        }
        let dy = entity.y.div_euclid(MILLI_TILE) - origin.1;
        if (-RADIUS..=RADIUS).contains(&dy) {
            occupied[(dy + RADIUS) as usize][(dx + RADIUS) as usize] = true;
        }
    }
    for ring in 1..=RADIUS {
        for dy in -ring..=ring {
            for dx in -ring..=ring {
                if dx.abs().max(dy.abs()) != ring
                    || occupied[(dy + RADIUS) as usize][(dx + RADIUS) as usize]
                {
                    continue;
                }
                let (x, y) = (origin.0 + dx, origin.1 + dy);
                if world.nav.can_place_building(x, y, 1, 1, None) {
                    return Some((x, y));
                }
            }
        }
    }
    None
}

pub(super) fn pastures(world: &mut World, state: &mut Mechanics) {
    let mut active = BTreeSet::new();
    let mut clutches = Vec::new();
    for site in world
        .entities
        .iter()
        .filter(|site| site.is_complete && site.hp > 0)
    {
        let Some(herd) = state
            .seats
            .get(&site.owner_id)
            .and_then(|seat| seat.mechanics.herd.as_ref())
        else {
            continue;
        };
        for (index, recipe) in herd
            .pastures
            .iter()
            .enumerate()
            .filter(|(_, r)| r.pasture_def_id == site.def_id)
        {
            let key = (site.id, index);
            active.insert(key);
            let pasture = state.pastures.entry(key).or_default();
            pasture.animals.retain(|id| {
                world
                    .entities
                    .get(*id)
                    .is_some_and(|animal| animal.owner_id == site.owner_id && animal.hp > 0)
            });
            if pasture.animals.len() >= recipe.capacity as usize || !staffed(world, site.id) {
                continue;
            }
            pasture.work_ticks = (pasture.work_ticks + 1).min(recipe.birth_interval_ticks);
            if pasture.work_ticks >= recipe.birth_interval_ticks {
                clutches.push((key, site.owner_id, recipe.livestock_def_id.clone()));
            }
        }
    }
    state
        .pastures
        .retain(|key, _| active.contains(key) || state.packed.contains_key(&key.0));
    for (key, owner, def_id) in clutches {
        let Some((x, y)) = world
            .entities
            .get(key.0)
            .and_then(|site| birth_site(world, site))
        else {
            continue;
        };
        let placement = MapEntityPlacement {
            def_id,
            owner_id: owner,
            tile_x: x,
            tile_y: y,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        };
        if let Ok(id) = world.spawn_entity_at_tile(&placement, true) {
            let pasture = state.pastures.get_mut(&key).expect("listed pasture");
            pasture.work_ticks = 0;
            pasture.animals.insert(id);
            world.events.push(SimEvent::HerdBorn {
                tick: world.tick,
                player_id: owner,
                pasture_id: key.0 as i32,
                livestock_id: id as i32,
            });
        }
    }
}

pub(super) fn seed_animals(world: &World, state: &mut Mechanics) {
    for animal in world.entities.iter().filter(|animal| animal.hp > 0) {
        let Some(herd) = state
            .seats
            .get(&animal.owner_id)
            .and_then(|seat| seat.mechanics.herd.as_ref())
        else {
            continue;
        };
        let closest = state
            .pastures
            .iter()
            .filter_map(|(&(site, index), pasture)| {
                let pasture_site = world.entities.get(site)?;
                let rule = herd.pastures.get(index)?;
                (pasture_site.owner_id == animal.owner_id
                    && rule.livestock_def_id == animal.def_id
                    && pasture.animals.len() < rule.capacity as usize
                    && distance(pasture_site, animal)
                        <= i64::from(rule.capture_radius_milli).pow(2))
                .then_some((distance(pasture_site, animal), site, index))
            })
            .min();
        if let Some((_, site, index)) = closest {
            state
                .pastures
                .get_mut(&(site, index))
                .expect("registered pasture")
                .animals
                .insert(animal.id);
        }
    }
}
