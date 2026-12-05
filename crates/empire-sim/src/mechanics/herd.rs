mod training;

pub(crate) use training::{clear_orders, ready, remove_order, reservable_count, reserve};

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::{
    generated::{DesktopHudPasture, HerdMechanicPastures, ResourceType, SimEvent, WorkplaceOutput},
    map::MapEntityPlacement,
};

use crate::{
    engine::{Entity, World},
    math::{MILLI_TILE, StateHasher},
    rules::credit_harvest,
};

use super::{Mechanics, estate::distance, rules};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Pasture {
    work_ticks: i32,
    animals: BTreeSet<u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Slaughter {
    owner: i32,
    work_ticks: i32,
    animals: BTreeMap<u32, (i32, i32, i32)>,
}

fn recipes(world: &World, owner: i32) -> &[HerdMechanicPastures] {
    rules(world, owner)
        .and_then(|rules| rules.mechanics.herd.as_ref())
        .map_or(&[], |herd| &herd.pastures)
}

/// Lists the nearest five currently eligible animals per completed friendly slaughter site.
pub(crate) fn slaughter_choices(world: &World, owner: i32) -> BTreeMap<u32, Vec<i32>> {
    let recipes = recipes(world, owner);
    let Some(state) = world.mechanics.as_ref().filter(|_| !recipes.is_empty()) else {
        return BTreeMap::new();
    };
    let excluded: BTreeSet<_> = state
        .slaughter
        .values()
        .flat_map(|job| job.animals.keys().copied())
        .chain(state.livestock_orders.values().flatten().copied())
        .collect();
    let tracked: BTreeSet<_> = state
        .pastures
        .values()
        .flat_map(|pasture| pasture.animals.iter().copied())
        .collect();
    let livestock: Vec<_> = tracked
        .into_iter()
        .filter(|id| !excluded.contains(id))
        .filter_map(|id| world.entities.get(id))
        .filter(|animal| animal.owner_id == owner && animal.hp > 0)
        .collect();
    world
        .entities
        .iter()
        .filter(|site| {
            site.owner_id == owner
                && site.is_complete
                && site.hp > 0
                && recipes
                    .iter()
                    .any(|recipe| recipe.slaughter_site_def_ids.contains(&site.def_id))
        })
        .map(|site| {
            let mut nearby = Vec::new();
            if !state.slaughter.contains_key(&site.id) {
                for animal in &livestock {
                    let Some(recipe) = recipes.iter().find(|recipe| {
                        recipe.food_per_animal > 0
                            && recipe.livestock_def_id == animal.def_id
                            && recipe.slaughter_site_def_ids.contains(&site.def_id)
                    }) else {
                        continue;
                    };
                    let distance = distance(animal, site);
                    if distance <= i64::from(recipe.capture_radius_milli).pow(2)
                        && let Ok(id) = i32::try_from(animal.id)
                    {
                        nearby.push((distance, id));
                    }
                }
            }
            nearby.sort_unstable();
            (
                site.id,
                nearby.into_iter().take(5).map(|(_, id)| id).collect(),
            )
        })
        .collect()
}

pub(crate) fn workplace_only(world: &World, owner: i32, def_id: &str) -> bool {
    recipes(world, owner).iter().any(|r| {
        r.pasture_def_id == def_id || r.slaughter_site_def_ids.iter().any(|id| id == def_id)
    })
}

fn staffed(world: &World, id: u32) -> bool {
    world.residents.as_ref().is_some_and(|city| {
        matches!(
            city.entity_view(id).output,
            Some(WorkplaceOutput::Normal | WorkplaceOutput::Slowed)
        )
    })
}

pub(super) fn hud(world: &World, owner: i32, state: &Mechanics) -> Vec<DesktopHudPasture> {
    world
        .entities
        .iter()
        .filter(|site| site.owner_id == owner && site.is_complete && site.hp > 0)
        .filter_map(|site| {
            let mut capacity = 0;
            let mut count = 0;
            for (index, recipe) in recipes(world, owner)
                .iter()
                .enumerate()
                .filter(|(_, r)| r.pasture_def_id == site.def_id)
            {
                capacity += recipe.capacity;
                count += state
                    .pastures
                    .get(&(site.id, index))
                    .map_or(0, |pasture| pasture.animals.len() as i32);
            }
            (capacity > 0).then_some(DesktopHudPasture {
                pasture_id: site.id,
                livestock_count: count,
                capacity,
            })
        })
        .collect()
}

pub(super) fn order(world: &mut World, owner: i32, site: u32, ids: &[i32]) {
    let Some(state) = &world.mechanics else {
        return;
    };
    let Some(building) = world
        .entities
        .get(site)
        .filter(|building| building.hp > 0 && building.is_complete && building.owner_id == owner)
    else {
        return;
    };
    if state.slaughter.contains_key(&site) || ids.is_empty() {
        return;
    }
    let mut animals = BTreeMap::new();
    for &id in ids {
        let Ok(id) = u32::try_from(id) else { return };
        let Some(animal) = world
            .entities
            .get(id)
            .filter(|animal| animal.owner_id == owner && animal.hp > 0)
        else {
            return;
        };
        let Some(recipe) = recipes(world, owner).iter().find(|r| {
            r.food_per_animal > 0
                && r.livestock_def_id == animal.def_id
                && r.slaughter_site_def_ids.contains(&building.def_id)
        }) else {
            return;
        };
        if distance(animal, building) > i64::from(recipe.capture_radius_milli).pow(2)
            || !state
                .pastures
                .values()
                .any(|pasture| pasture.animals.contains(&id))
            || state
                .slaughter
                .values()
                .any(|job| job.animals.contains_key(&id))
            || state
                .livestock_orders
                .values()
                .any(|reserved| reserved.contains(&id))
        {
            return;
        }
        animals.insert(
            id,
            (
                recipe.slaughter_ticks,
                recipe.food_per_animal,
                recipe.capture_radius_milli,
            ),
        );
    }
    world
        .mechanics
        .as_mut()
        .expect("herd rules exist")
        .slaughter
        .insert(
            site,
            Slaughter {
                owner,
                work_ticks: 0,
                animals,
            },
        );
}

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

fn pastures(world: &mut World, state: &mut Mechanics) {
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

fn seed_animals(world: &World, state: &mut Mechanics) {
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

fn slaughter(world: &mut World, state: &mut Mechanics) {
    state.slaughter.retain(|&id, job| {
        let Some(site) = world
            .entities
            .get(id)
            .filter(|site| site.owner_id == job.owner && site.is_complete && site.hp > 0)
        else {
            return false;
        };
        job.animals.retain(|&animal, &mut (_, _, radius)| {
            world.entities.get(animal).is_some_and(|animal| {
                animal.hp > 0
                    && animal.owner_id == job.owner
                    && distance(animal, site) <= i64::from(radius).pow(2)
            })
        });
        if job.animals.is_empty() {
            return false;
        }
        if !staffed(world, id) {
            return true;
        }
        job.work_ticks += 1;
        let mut done = Vec::new();
        let mut food = 0_i32;
        job.animals.retain(|&animal, &mut (ticks, yield_food, _)| {
            if job.work_ticks < ticks {
                return true;
            }
            food = food.saturating_add(yield_food);
            done.push(animal);
            false
        });
        if !done.is_empty() {
            for &animal in &done {
                world.deplete_resource(animal);
            }
            credit_harvest(world, job.owner, ResourceType::Food, food);
            world.events.push(SimEvent::HerdSlaughtered {
                tick: world.tick,
                player_id: job.owner,
                building_id: id,
                livestock_ids: done.iter().map(|&id| id as i32).collect(),
                food,
            });
        }
        !job.animals.is_empty()
    });
}

fn driven_off(world: &mut World, state: &mut Mechanics, military: &mut Vec<u32>) {
    if state
        .pastures
        .values()
        .all(|pasture| pasture.animals.is_empty())
    {
        return;
    }
    military.clear();
    military.extend(world.entities.iter().filter_map(|entity| {
        world
            .get_def_for_entity(entity)
            .tags
            .iter()
            .any(|tag| tag == "military")
            .then_some(entity.id)
    }));
    for (&(site_id, index), pasture) in &mut state.pastures {
        let Some(site) = world
            .entities
            .get(site_id)
            .filter(|entity| entity.is_complete && entity.hp > 0)
        else {
            continue;
        };
        let former = site.owner_id;
        let Some(recipe) = state
            .seats
            .get(&former)
            .and_then(|seat| seat.mechanics.herd.as_ref())
            .and_then(|herd| herd.pastures.get(index))
        else {
            continue;
        };
        let radius_sq = i64::from(recipe.capture_radius_milli).pow(2);
        for &id in &pasture.animals {
            let Some(animal) = world
                .entities
                .get(id)
                .filter(|animal| animal.owner_id == former && animal.hp > 0)
            else {
                continue;
            };
            let next = military
                .iter()
                .filter_map(|&id| {
                    let e = world.entities.get(id).expect("herd threat retains its ID");
                    if e.hp > 0 && e.garrisoned_in_id.is_none() && e.owner_id >= 0 {
                        let range = distance(e, animal);
                        (range <= radius_sq).then_some((range, e.id, e.owner_id))
                    } else {
                        None
                    }
                })
                .min_by_key(|&(range, id, _)| (range, id))
                .map(|(_, _, owner)| owner);
            if let Some(owner) =
                next.filter(|&owner| owner != former && !world.mutually_allied(owner, former))
            {
                world.change_entity_owner(id, owner);
                world.events.push(SimEvent::HerdDrivenOff {
                    tick: world.tick,
                    player_id: owner,
                    pasture_id: site_id as i32,
                    livestock_id: id as i32,
                    former_owner_id: former,
                });
            }
        }
    }
}

pub(super) fn step(world: &mut World, military: &mut Vec<u32>) {
    let state = world.mechanics.as_ref().expect("mechanics enabled");
    if !state
        .seats
        .values()
        .any(|seat| seat.mechanics.herd.is_some())
    {
        return;
    }
    let mut state = world.mechanics.take().expect("mechanics enabled");
    state
        .livestock_orders
        .retain(|&(building, _), _| world.entities.get(building).is_some_and(|site| site.hp > 0));
    if world.tick.is_multiple_of(10) {
        driven_off(world, &mut state, military);
    }
    slaughter(world, &mut state);
    pastures(world, &mut state);
    if world.tick == 0 {
        seed_animals(world, &mut state);
    }
    world.mechanics = Some(state);
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    hash.write_int(state.pastures.len() as i32);
    for (&(site, index), pasture) in &state.pastures {
        for value in [
            site as i32,
            index as i32,
            pasture.work_ticks,
            pasture.animals.len() as i32,
        ] {
            hash.write_int(value);
        }
        for &animal in &pasture.animals {
            hash.write_int(animal as i32);
        }
    }
    hash.write_int(state.slaughter.len() as i32);
    for (&site, job) in &state.slaughter {
        for value in [
            site as i32,
            job.owner,
            job.work_ticks,
            job.animals.len() as i32,
        ] {
            hash.write_int(value);
        }
        for (&id, &(ticks, food, radius)) in &job.animals {
            for value in [id as i32, ticks, food, radius] {
                hash.write_int(value);
            }
        }
    }
    training::write_hash(state, hash);
}
