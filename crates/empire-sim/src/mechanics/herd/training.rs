use empire_contracts::generated::{EntityDef, LivestockCost};

use crate::{engine::World, math::StateHasher};

use super::super::{Mechanics, rules};

fn reservable<'a>(
    world: &'a World,
    state: &'a Mechanics,
    owner: i32,
    livestock_def_id: &'a str,
    keep: Option<(u32, usize)>,
) -> impl Iterator<Item = u32> + 'a {
    world
        .entities
        .owned()
        .filter(move |e| e.owner_id == owner && e.hp > 0 && e.def_id == livestock_def_id)
        .map(|e| e.id)
        .filter(move |&id| {
            !state
                .livestock_orders
                .iter()
                .any(|(key, animals)| Some(*key) != keep && animals.contains(&id))
                && !state
                    .slaughter
                    .values()
                    .any(|job| job.animals.contains_key(&id))
        })
}

pub(crate) fn can_reserve(world: &World, owner: i32, kind: &str, count: usize) -> bool {
    world.mechanics.as_ref().is_some_and(|state| {
        reservable(world, state, owner, kind, None)
            .take(count)
            .count()
            == count
    })
}

pub(crate) fn reservable_count(world: &World, owner: i32, livestock_def_id: &str) -> usize {
    world.mechanics.as_ref().map_or(0, |state| {
        reservable(world, state, owner, livestock_def_id, None).count()
    })
}

pub(crate) fn livestock_cost<'a>(
    world: &'a World,
    owner: i32,
    def: &'a EntityDef,
) -> Option<&'a LivestockCost> {
    world.mechanics.as_ref()?;
    rules(world, owner)
        .and_then(|rules| rules.livestock_costs.get(&def.id))
        .or(def.livestock_cost.as_ref())
}

pub(crate) fn reinforcement_animals(
    world: &World,
    owner: i32,
    def_id: &str,
    limit: usize,
) -> Vec<u32> {
    world.mechanics.as_ref().map_or_else(Vec::new, |state| {
        reservable(world, state, owner, def_id, None)
            .take(limit)
            .collect()
    })
}

fn requirement<'a>(world: &'a World, owner: i32, def: &'a EntityDef) -> Option<(&'a str, usize)> {
    let cost = livestock_cost(world, owner, def)?;
    let size = world
        .regiments
        .as_ref()
        .and(def.regiment.as_ref())
        .map_or(1, |regiment| regiment.size);
    Some((
        &cost.livestock_def_id,
        cost.count.saturating_mul(size) as usize,
    ))
}

pub(crate) fn reserve(
    world: &mut World,
    owner: i32,
    building: u32,
    index: usize,
    def: &EntityDef,
) -> bool {
    let Some((livestock, required)) = requirement(world, owner, def) else {
        return true;
    };
    let state = world.mechanics.as_ref().expect("mechanics enabled");
    let animals: Vec<_> = reservable(world, state, owner, livestock, Some((building, index)))
        .take(required)
        .collect();
    if animals.len() != required {
        return false;
    }
    world
        .mechanics
        .as_mut()
        .expect("mechanics enabled")
        .livestock_orders
        .insert((building, index), animals);
    true
}

pub(crate) fn ready(world: &mut World, owner: i32, building: u32, def_id: &str) -> bool {
    let Some(state) = &world.mechanics else {
        return true;
    };
    let Some(reserved) = state.livestock_orders.get(&(building, 0)) else {
        return true;
    };
    let Some(def) = world.definition(owner, def_id) else {
        return false;
    };
    // A raid releases the stolen IDs for their new owner but keeps the order
    // waiting, including when the last reserved horse was taken.
    let Some((_, required)) = requirement(world, owner, def) else {
        return true;
    };
    if reserved.len() == required
        && reserved.iter().all(|&id| {
            world
                .entities
                .get(id)
                .is_some_and(|e| e.owner_id == owner && e.hp > 0)
        })
    {
        return true;
    }
    let def = def.clone();
    reserve(world, owner, building, 0, &def)
}

pub(crate) fn remove_order(world: &mut World, building: u32, index: usize, consume: bool) {
    let Some(state) = &mut world.mechanics else {
        return;
    };
    let sold = state.livestock_orders.remove(&(building, index));
    for next in index + 1..15 {
        if let Some(held) = state.livestock_orders.remove(&(building, next)) {
            state.livestock_orders.insert((building, next - 1), held);
        }
    }
    if consume {
        for id in sold.into_iter().flatten() {
            world.deplete_resource(id);
        }
    }
}

pub(crate) fn clear_orders(world: &mut World, building: u32) {
    if let Some(state) = &mut world.mechanics {
        state
            .livestock_orders
            .retain(|(site, _), _| *site != building);
    }
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    hash.write_int(state.livestock_orders.len() as i32);
    for (&(site, index), animals) in &state.livestock_orders {
        for value in [site as i32, index as i32, animals.len() as i32] {
            hash.write_int(value);
        }
        for &animal in animals {
            hash.write_int(animal as i32);
        }
    }
}
