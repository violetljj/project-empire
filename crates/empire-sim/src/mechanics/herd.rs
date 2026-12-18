mod pasture;
mod training;

pub(crate) use training::{
    clear_orders, livestock_cost, ready, reinforcement_animals, remove_order, reservable_count,
    reserve,
};

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    DesktopHudPasture, EntityKind, HerdMechanicPastures, ResourceType, SimEvent, WorkplaceOutput,
};

use crate::{engine::World, math::StateHasher, rules::credit_harvest};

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
    let livestock: Vec<_> = world
        .entities
        .owned()
        .filter(|animal| {
            animal.owner_id == owner
                && animal.hp > 0
                && !excluded.contains(&animal.id)
                && recipes
                    .iter()
                    .any(|rule| rule.livestock_def_id == animal.def_id && rule.food_per_animal > 0)
        })
        .collect();
    world
        .entities
        .owned()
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
        .owned()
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
    if world.treaty_remaining_ticks > 0
        || state
            .pastures
            .values()
            .all(|pasture| pasture.animals.is_empty())
    {
        return;
    }
    military.clear();
    military.extend(
        world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter_map(|entity| {
                let def = world.get_def_for_entity(entity);
                (entity.is_complete
                    && def.kind == EntityKind::Unit
                    && def.tags.iter().any(|tag| tag == "military"))
                .then_some(entity.id)
            }),
    );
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
            if let Some(owner) = next.filter(|&owner| {
                owner != former
                    && world.players.get(&owner).is_some_and(|seat| {
                        let defender = &world.players[&former];
                        !seat.defeated
                            && crate::rules::hostile(seat, defender)
                            && !crate::rules::has_truce(seat, former, world.tick)
                            && !crate::rules::has_truce(defender, owner, world.tick)
                    })
            }) {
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
    pasture::pastures(world, &mut state);
    if world.tick == 0 {
        pasture::seed_animals(world, &mut state);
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
