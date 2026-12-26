use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EconomicPolicyDef, EntityActionState, EntityKind, ImperialDoctrineDef, SimCommand,
};
use serde::Deserialize;

use crate::engine::{Entity, World};
use crate::nav::SpatialHashGrid;

use super::{damage::percent, sq_distance, tactics::age_index, tagged};

fn finished(entity: &Entity) -> bool {
    entity.is_complete && entity.hp > 0 && entity.action != EntityActionState::Dead
}

pub(super) fn command(world: &mut World, command: &SimCommand) -> bool {
    match command {
        SimCommand::SetEconomicPolicy {
            player_id,
            policy_id,
            ..
        } => {
            let Some(value) = world.table_row("economicPolicies", policy_id) else {
                return true;
            };
            let Ok(policy) = EconomicPolicyDef::deserialize(value) else {
                return true;
            };
            let Some(player) = world.players.get_mut(player_id) else {
                return true;
            };
            if player.economic_policy_id.as_ref() == Some(policy_id)
                || player.policy_cooldown_ticks != 0
            {
                return true;
            }
            let prior = player.economic_policy_id.replace(policy.id);
            player.policy_cooldown_ticks = policy.cooldown_ticks;
            if world.rebuild_resolved_defs(*player_id).is_err() {
                let player = world
                    .players
                    .get_mut(player_id)
                    .expect("seat exists after definition update");
                player.economic_policy_id = prior;
                player.policy_cooldown_ticks = 0;
            }
            true
        }
        SimCommand::AdoptDoctrine {
            player_id,
            doctrine_id,
            ..
        } => {
            let Some(value) = world.table_row("doctrines", doctrine_id) else {
                return true;
            };
            let Ok(doctrine) = ImperialDoctrineDef::deserialize(value) else {
                return true;
            };
            let Some(player) = world.players.get_mut(player_id) else {
                return true;
            };
            if player.doctrine_id.is_some()
                || age_index(player.age) < age_index(doctrine.min_age)
                || player.prestige < doctrine.prestige_cost
            {
                return true;
            }
            player.doctrine_id = Some(doctrine.id);
            player.prestige -= doctrine.prestige_cost;
            if world.rebuild_resolved_defs(*player_id).is_err() {
                let player = world
                    .players
                    .get_mut(player_id)
                    .expect("seat exists after definition update");
                player.doctrine_id = None;
                player.prestige += doctrine.prestige_cost;
            }
            true
        }
        _ => false,
    }
}

pub(super) fn step(world: &mut World) {
    let elapsed = world.tick + 1;
    let payday = elapsed.is_multiple_of(60);
    let repair_pulse = elapsed.is_multiple_of(40);
    let ids: Vec<_> = world.players.keys().copied().collect();
    if elapsed.is_multiple_of(20) {
        for &id in &ids {
            world.recompute_prosperity(id);
        }
    }
    let mut repairs = BTreeMap::new();
    for id in ids {
        let player = world.players.get_mut(&id).expect("seat exists");
        player.policy_cooldown_ticks = (player.policy_cooldown_ticks - 1).max(0);
        if player.defeated {
            continue;
        }
        let player = &world.players[&id];
        if payday {
            let base = world
                .registry
                .table("prosperityTiers")
                .and_then(|tiers| {
                    tiers.iter().find(|tier| {
                        tier["tier"].as_i64() == Some(i64::from(player.prosperity_tier))
                    })
                })
                .and_then(|tier| tier["taxGoldPer60Ticks"].as_i64())
                .unwrap_or(0) as i32;
            let bonus = player
                .economic_policy_id
                .as_deref()
                .and_then(|id| world.table_row("economicPolicies", id))
                .and_then(|policy| policy["prosperityTaxBonusPct"].as_i64())
                .unwrap_or(0) as i32;
            world
                .players
                .get_mut(&id)
                .expect("seat exists")
                .resources
                .gold += percent(base, 100 + bonus).max(0);
        }
        let player = &world.players[&id];
        if repair_pulse
            && let Some(heal) = player
                .doctrine_id
                .as_deref()
                .and_then(|id| world.table_row("doctrines", id))
                .and_then(|doc| doc["fortRepairPer40Ticks"].as_i64())
                .filter(|&heal| heal != 0)
        {
            repairs.insert(id, heal as i32);
        }
    }
    if !repairs.is_empty() {
        let buildings: Vec<_> = world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter_map(|building| {
                let hp = repairs.get(&building.owner_id)?;
                let def = world.get_def_for_entity(building);
                (finished(building)
                    && building.hp < building.max_hp
                    && def.kind == EntityKind::Building
                    && tagged(def, "defense"))
                .then_some((building.id, (building.hp + hp).min(building.max_hp)))
            })
            .collect();
        for (id, hp) in buildings {
            world.entities.get_mut(id).expect("building exists").hp = hp;
        }
    }
    let stations: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::Waystations)
        .filter(|entity| {
            entity.owner_id == -1
                && finished(entity)
                && world.get_def_for_entity(entity).is_trade_waystation == Some(true)
        })
        .map(|e| e.id)
        .collect();
    if stations.is_empty() {
        return;
    }
    let mut guards = SpatialHashGrid::new(4000);
    for e in world
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
    {
        if e.garrisoned_in_id.is_some()
            || !finished(e)
            || !world.players.get(&e.owner_id).is_some_and(|p| !p.defeated)
        {
            continue;
        }
        let def = world.get_def_for_entity(e);
        if def.kind == EntityKind::Unit && (tagged(def, "military") || tagged(def, "monk")) {
            guards.insert_or_update(e.id as i32, e.x, e.y);
        }
    }
    for id in stations {
        let station = world.entities.get(id).expect("station exists");
        let prior_owner = station.waystation_owner_id;
        let owner = prior_owner.filter(|id| !world.players.get(id).is_some_and(|p| p.defeated));
        let mut new_owner = owner;
        let mut claimant = station.waystation_capturing_player_id;
        let mut progress = station.waystation_capture_progress;
        let claimants: BTreeSet<_> = guards
            .query_radius(station.x, station.y, 4500)
            .into_iter()
            .filter_map(|id| {
                let e = world.entities.get(id as u32)?;
                (sq_distance(e.x, e.y, station.x, station.y) <= 4500_i64.pow(2))
                    .then_some(e.owner_id)
            })
            .collect();
        if claimants.is_empty() {
            progress = if owner.is_some() {
                100
            } else {
                (progress - 2).max(0)
            };
            if owner.is_some() || progress == 0 {
                claimant = None;
            }
        } else if claimants.iter().enumerate().all(|(i, &a)| {
            claimants
                .iter()
                .skip(i + 1)
                .all(|&b| world.mutually_allied(a, b))
        }) {
            if owner.is_some_and(|owner| claimants.iter().all(|&a| world.mutually_allied(a, owner)))
            {
                progress = 100;
                claimant = None;
            } else {
                let next = claimant
                    .filter(|a| claimants.contains(a))
                    .or_else(|| claimants.first().copied())
                    .expect("claimants exist");
                if claimant.is_none_or(|prev| !world.mutually_allied(prev, next)) {
                    progress = 0;
                }
                progress = (progress + 2).min(100);
                if progress == 100 {
                    new_owner = Some(next);
                    claimant = None;
                } else {
                    claimant = Some(next);
                }
            }
        }
        let station = world.entities.get_mut(id).expect("station exists");
        station.waystation_owner_id = new_owner;
        station.waystation_capturing_player_id = claimant;
        station.waystation_capture_progress = progress;
        if prior_owner != new_owner {
            world.waystation_vision_changed = true;
        }
        if payday && let Some(holder) = new_owner.and_then(|id| world.players.get_mut(&id)) {
            holder.resources.gold += 5;
        }
    }
}
