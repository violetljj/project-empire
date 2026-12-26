//! Local levies keep their home district even when a different army orders them abroad.
use crate::{
    content::ContentRegistry,
    economy::{contains, spend, unit_available},
    engine::{Entity, World},
    math::StateHasher,
    regiments,
};
use empire_contracts::generated::{
    CivMechanics, DesktopHudDistrict, DistrictMechanic, ResourceBundle, SimEvent,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Serialize, Deserialize)]
struct Levy {
    owner: i32,
    home: u32,
    standard: u32,
}

#[derive(Clone, Default, Serialize, Deserialize)]
pub(super) struct State {
    members: BTreeMap<u32, Levy>,
    totals: BTreeMap<i32, i32>,
}

fn rule(world: &World, owner: i32) -> Option<&DistrictMechanic> {
    super::rules(world, owner)?.mechanics.district.as_ref()
}

pub(super) fn validate(m: &CivMechanics, reg: &ContentRegistry) -> Result<(), &'static str> {
    if let Some(r) = &m.district
        && (r.unit_count <= 0
            || r.radius_tiles <= 0
            || !(1..=10_000).contains(&r.cost_bps)
            || !(1..10_000).contains(&r.outside_attack_bps)
            || r.building_def_ids.is_empty()
            || r.building_def_ids
                .iter()
                .any(|id| reg.raw_entity(id).is_none_or(|e| e["kind"] != "building"))
            || reg
                .raw_entity(&r.unit_def_id)
                .is_none_or(|e| e["kind"] != "unit" || !e["cost"].is_object()))
    {
        return Err("invalid district, local unit, area or cost");
    }
    Ok(())
}

fn cost(price: &ResourceBundle, r: &DistrictMechanic) -> ResourceBundle {
    let part = |n: i32| {
        ((i128::from(n) * i128::from(r.unit_count) * i128::from(r.cost_bps) + 9999) / 10000)
            .min(i128::from(i32::MAX)) as i32
    };
    ResourceBundle {
        food: part(price.food),
        wood: part(price.wood),
        gold: part(price.gold),
        stone: part(price.stone),
    }
}

fn members(world: &World, home: u32, owner: i32) -> Vec<u32> {
    world
        .mechanics
        .as_ref()
        .into_iter()
        .flat_map(|s| &s.districts.members)
        .filter_map(|(&id, levy)| {
            (levy.owner == owner
                && levy.home == home
                && world
                    .entities
                    .get(id)
                    .is_some_and(|e| e.hp > 0 && e.owner_id == owner))
            .then_some(id)
        })
        .collect()
}

pub(super) fn company(world: &World, id: u32) -> Option<(u32, Vec<u32>, i32)> {
    let levy = world.mechanics.as_ref()?.districts.members.get(&id)?;
    if world.entities.get(id)?.owner_id != levy.owner {
        return None;
    }
    Some((
        levy.standard,
        members(world, levy.home, levy.owner),
        rule(world, levy.owner)?.unit_count,
    ))
}

fn usable(site: &Entity, owner: i32, r: &DistrictMechanic) -> bool {
    site.is_complete
        && site.owner_id == owner
        && site.hp > 0
        && r.building_def_ids.contains(&site.def_id)
}

pub(super) fn hud(world: &World, owner: i32) -> Option<Vec<DesktopHudDistrict>> {
    let r = rule(world, owner)?;
    let price = cost(world.definition(owner, &r.unit_def_id)?.cost.as_ref()?, r);
    Some(
        world
            .entities
            .owned()
            .filter(|e| usable(e, owner, r))
            .map(|e| DesktopHudDistrict {
                entity_id: e.id,
                unit_def_id: r.unit_def_id.clone(),
                entity_ids: members(world, e.id, owner),
                radius_tiles: r.radius_tiles,
                cost: price.clone(),
            })
            .collect(),
    )
}

pub(super) fn count(world: &World, owner: i32) -> Option<i32> {
    rule(world, owner)?;
    Some(
        world
            .mechanics
            .as_ref()?
            .districts
            .totals
            .get(&owner)
            .copied()
            .unwrap_or(0),
    )
}

fn muster(world: &mut World, owner: i32, home: u32) -> Result<(), &'static str> {
    let r = rule(world, owner).ok_or("invalid_district")?;
    if world
        .entities
        .get(home)
        .is_none_or(|e| !usable(e, owner, r))
    {
        return Err("invalid_district");
    }
    if !members(world, home, owner).is_empty() {
        return Err("district_already_levied");
    }
    let seat = &world.players[&owner];
    let def = world
        .definition(owner, &r.unit_def_id)
        .ok_or("invalid_district_unit")?;
    if def.age as u8 > seat.age as u8 || !unit_available(world, seat, &r.unit_def_id) {
        return Err("district_unit_locked");
    }
    if i64::from(seat.population) + i64::from(def.population_cost) * i64::from(r.unit_count)
        > i64::from(seat.population_cap)
    {
        return Err("population_limit");
    }
    let price = cost(def.cost.as_ref().ok_or("invalid_district_unit")?, r);
    if !contains(&seat.resources, &price) {
        return Err("insufficient_resources");
    }
    let slots = regiments::spawn_tiles(
        world,
        home,
        owner,
        def,
        r.unit_count as usize,
        world
            .regiments
            .as_ref()
            .ok_or("invalid_district_unit")?
            .rules
            .spawn_search_radius_tiles,
        &[],
    );
    if slots.len() != r.unit_count as usize {
        return Err("no_spawn_space");
    }
    let id = r.unit_def_id.clone();
    spend(
        &mut world.players.get_mut(&owner).expect("levy owner").resources,
        &price,
    );
    let soldiers = regiments::spawn_recruits(world, owner, &id, &slots);
    let standard = soldiers[0];
    let state = &mut world.mechanics.as_mut().expect("levy rules").districts;
    state.members.extend(soldiers.into_iter().map(|id| {
        (
            id,
            Levy {
                owner,
                home,
                standard,
            },
        )
    }));
    let n = state.totals.entry(owner).or_default();
    *n = n.saturating_add(1);
    world.recompute_populations();
    Ok(())
}

pub(super) fn levy(world: &mut World, owner: i32, home: u32) {
    if let Err(reason) = muster(world, owner, home) {
        world.events.push(SimEvent::CommandRejected {
            tick: world.tick,
            player_id: owner,
            reason: reason.into(),
        });
    }
}

pub(super) fn step(world: &mut World) {
    if let Some(s) = &mut world.mechanics
        && !s.districts.members.is_empty()
    {
        // District detachments do not require a regular tactical regiment blueprint.
        // Preserve their historic standard as well when a decorated levy falls.
        if s.seats
            .values()
            .any(|seat| seat.mechanics.subvert.is_some())
        {
            for (&id, levy) in &s.districts.members {
                if world.entities.get(id).is_some_and(|e| {
                    e.owner_id == levy.owner && (e.kill_count >= 4 || e.veteran_rank >= 2)
                }) {
                    s.subversion.honor(levy.standard);
                }
            }
        }
        s.districts.members.retain(|id, levy| {
            world
                .entities
                .get(*id)
                .is_some_and(|e| e.hp > 0 && e.owner_id == levy.owner)
        });
    }
}

pub(crate) fn scale_damage(world: &World, source: Option<u32>, damage: i32) -> i32 {
    let Some((soldier, levy)) = source.and_then(|id| {
        Some((
            world.entities.get(id)?,
            world.mechanics.as_ref()?.districts.members.get(&id)?,
        ))
    }) else {
        return damage;
    };
    let Some(r) = rule(world, levy.owner) else {
        return damage;
    };
    if soldier.owner_id != levy.owner
        || world.entities.get(levy.home).is_some_and(|e| {
            usable(e, levy.owner, r)
                && (i128::from(e.x) - i128::from(soldier.x)).pow(2)
                    + (i128::from(e.y) - i128::from(soldier.y)).pow(2)
                    <= (i128::from(r.radius_tiles) * 1000).pow(2)
        })
    {
        return damage;
    }
    ((i64::from(damage) * i64::from(r.outside_attack_bps) / 10000) as i32)
        .max(i32::from(damage > 0))
}

impl State {
    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        let state = self;
        if state.totals.is_empty() && state.members.is_empty() {
            return;
        }
        h.write_string("district-levies-v1");
        h.write_int(state.totals.len() as i32);
        for (&p, &n) in &state.totals {
            h.write_int(p);
            h.write_int(n);
        }
        h.write_int(state.members.len() as i32);
        for (&id, l) in &state.members {
            h.write_int(id as i32);
            h.write_int(l.owner);
            h.write_int(l.home as i32);
            h.write_int(l.standard as i32);
        }
    }
}
