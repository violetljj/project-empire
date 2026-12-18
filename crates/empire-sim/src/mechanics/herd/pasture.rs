use std::collections::BTreeSet;

use empire_contracts::{generated::SimEvent, map::MapEntityPlacement};

use crate::{
    engine::{Entity, World},
    math::MILLI_TILE,
};

use super::{Mechanics, distance, staffed};

fn birth_site(world: &World, site: &Entity) -> Option<(i32, i32)> {
    const RADIUS: i32 = 4;
    const PAD: i32 = RADIUS + 1;
    const SIDE: usize = (2 * PAD + 1) as usize;
    let origin = (site.x.div_euclid(MILLI_TILE), site.y.div_euclid(MILLI_TILE));
    let index = |x: i32, y: i32| {
        let (u, v) = (x - origin.0 + PAD, y - origin.1 + PAD);
        ((0..SIDE as i32).contains(&u) && (0..SIDE as i32).contains(&v))
            .then_some((v as usize, u as usize))
    };
    // Re-evaluate per birth, so later clutches see earlier ones. The extra
    // ring scores the surroundings, it never widens the original birth radius.
    let mut open = [[true; SIDE]; SIDE];
    let mut traffic = [[false; SIDE]; SIDE];
    for entity in world.entities.iter().filter(|entity| entity.hp > 0) {
        if let Some((v, u)) = index(
            entity.x.div_euclid(MILLI_TILE),
            entity.y.div_euclid(MILLI_TILE),
        ) {
            open[v][u] = false;
        }
        if entity.owner_id == site.owner_id
            && let Some(next) = entity.waypoints.first()
            && let Some((v, u)) =
                index(next.x.div_euclid(MILLI_TILE), next.y.div_euclid(MILLI_TILE))
        {
            traffic[v][u] = true;
        }
    }
    for (v, row) in open.iter_mut().enumerate() {
        for (u, free) in row.iter_mut().enumerate() {
            *free = *free
                && world.nav.can_place_building(
                    origin.0 + u as i32 - PAD,
                    origin.1 + v as i32 - PAD,
                    1,
                    1,
                    None,
                );
        }
    }
    let mut best = None;
    for dy in -RADIUS..=RADIUS {
        for dx in -RADIUS..=RADIUS {
            let ring = dx.abs().max(dy.abs());
            let (u, v) = ((dx + PAD) as usize, (dy + PAD) as usize);
            if ring == 0 || !open[v][u] {
                continue;
            }
            // A new animal is stationary: prefer a clearing to the only
            // door of a workshop or the next turn of a delivery route.
            let blocked = [
                open[v - 1][u],
                open[v][u + 1],
                open[v + 1][u],
                open[v][u - 1],
            ]
            .into_iter()
            .filter(|free| !free)
            .count();
            let key = (traffic[v][u], blocked, ring, dy, dx);
            if best.is_none_or(|old| key < old) {
                best = Some(key);
            }
        }
    }
    best.map(|(_, _, _, dy, dx)| (origin.0 + dx, origin.1 + dy))
}

pub(super) fn pastures(world: &mut World, state: &mut Mechanics) {
    let mut active = BTreeSet::new();
    let mut clutches = Vec::new();
    for site in world
        .entities
        .owned()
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
