use std::collections::BTreeSet;

use empire_contracts::generated::{EntityActionState, EntityKind, SimEvent};

use crate::{engine::World, math::dist_sq_big_int, nav::SpatialHashGrid};

use super::{
    abilities::{add_prestige, edict_gold_income},
    diplomacy::hostile,
};

pub(super) fn step(world: &mut World, sites: &[u32]) {
    if sites.is_empty() {
        return;
    }
    let mut units = SpatialHashGrid::new(4_000);
    let healer_present = world.entities.iter().any(|unit| {
        world
            .get_def_for_entity(unit)
            .tags
            .iter()
            .any(|tag| tag == "monk" || tag == "healer")
    });
    if healer_present {
        for unit in world
            .entities
            .iter()
            .filter(|unit| world.get_def_for_entity(unit).kind == EntityKind::Unit)
        {
            if unit.is_complete
                && unit.action != EntityActionState::Dead
                && unit.hp > 0
                && unit.garrisoned_in_id.is_none()
            {
                units.insert_or_update(unit.id as i32, unit.x, unit.y);
            }
        }
    }
    let mut nearby = Vec::new();
    let mut claimants = BTreeSet::new();
    let mut guards = BTreeSet::new();
    for &id in sites {
        let site = world
            .entities
            .get(id)
            .expect("site collected during this tick");
        let (x, y) = (site.x, site.y);
        let mut owner = site
            .sacred_owner_id
            .filter(|pid| world.players.get(pid).is_some_and(|p| !p.defeated));
        let mut progress = site.sacred_capture_progress;
        let mut capturing = site.sacred_capturing_player_id;
        units.query_radius_into(x, y, 3_000, &mut nearby);
        claimants.clear();
        guards.clear();
        for unit_id in &nearby {
            let unit = world
                .entities
                .get(*unit_id as u32)
                .expect("indexed unit exists");
            if world.players.get(&unit.owner_id).is_none_or(|p| p.defeated)
                || dist_sq_big_int(unit.x, unit.y, x, y) > 9_000_000
            {
                continue;
            }
            let tags = &world.get_def_for_entity(unit).tags;
            if tags.iter().any(|tag| tag == "monk") {
                claimants.insert(unit.owner_id);
            }
            if tags.iter().any(|tag| tag == "military") {
                guards.insert(unit.owner_id);
            }
        }
        if claimants.is_empty()
            || owner.is_some_and(|p| {
                claimants
                    .iter()
                    .all(|&other| world.mutually_allied(p, other))
            })
        {
            capturing = None;
            progress = if owner.is_some() { 100 } else { 0 };
        } else if claimants
            .iter()
            .all(|&a| claimants.range(a..).all(|&b| world.mutually_allied(a, b)))
            && guards.iter().all(|g| {
                claimants
                    .iter()
                    .all(|c| !hostile(&world.players[g], &world.players[c]))
            })
        {
            let claimant = capturing
                .filter(|id| claimants.contains(id))
                .or_else(|| claimants.first().copied())
                .expect("claimants are present");
            if !capturing.is_some_and(|previous| world.mutually_allied(previous, claimant)) {
                progress = 0;
            }
            capturing = Some(claimant);
            progress += 1;
            if progress == 100 {
                owner = Some(claimant);
                capturing = None;
                add_prestige(
                    world
                        .players
                        .get_mut(&claimant)
                        .expect("claimant owns a seat"),
                    10,
                );
                world.events.push(SimEvent::SacredSiteCaptured {
                    tick: world.tick,
                    entity_id: id,
                    owner_id: claimant,
                    x,
                    y,
                });
            }
        }
        let site = world
            .entities
            .get_mut(id)
            .expect("site collected during this tick");
        site.sacred_owner_id = owner;
        site.sacred_capturing_player_id = capturing;
        site.sacred_capture_progress = progress;
        if let Some(owner) = owner
            && (world.tick + 1).is_multiple_of(40)
        {
            let income = edict_gold_income(world, owner, 2);
            world
                .players
                .get_mut(&owner)
                .expect("site owner owns a seat")
                .resources
                .gold += income;
        }
    }
}
