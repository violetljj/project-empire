use std::collections::BTreeSet;

use empire_contracts::generated::{
    CivMechanics, DesktopHudMercenary, EntityActionState, EntityKind, MercenaryMechanic,
    MercenaryOffer, SimEvent, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::{
    content::ContentRegistry,
    engine::{Entity, World},
    math::{MILLI_TILE, StateHasher},
    regiments,
};

use super::Mechanics;

#[cfg(test)]
mod tests;

/// Inventory is shared by the player's markets. Only purchases need saving:
/// the public rotation is derived from the seed, player and clock, never world RNG.
#[derive(Clone, Default, Serialize, Deserialize)]
pub(super) struct Sales {
    round: i32,
    sold: BTreeSet<String>,
}

pub(super) fn validate(mechanics: &CivMechanics) -> Result<(), &'static str> {
    if let Some(influence) = &mechanics.influence
        && influence
            .terrain_anchors
            .iter()
            .flatten()
            .any(|a| a.radius_tiles <= 0)
    {
        return Err("invalid terrain influence radius");
    }
    if let Some(progress) = &mechanics.age_progress {
        for stage in &progress.transitions {
            if let Some(cost) = stage.gold_cost
                && (cost <= 0
                    || mechanics.plunder.as_ref().is_some_and(|p| {
                        p.age_costs
                            .iter()
                            .any(|quote| quote.target_age == stage.target_age)
                    }))
            {
                return Err("invalid or conflicting age purchase price");
            }
        }
    }
    let Some(rule) = &mechanics.mercenary else {
        return Ok(());
    };
    let mut ids = BTreeSet::new();
    if rule.refresh_ticks <= 0
        || rule.offer_count <= 0
        || rule.offer_count as usize > rule.pool.len()
        || rule.pool.iter().any(|o| {
            o.id.is_empty()
                || !ids.insert(&o.id)
                || o.gold_cost <= 0
                || o.units.is_empty()
                || o.units.iter().any(|unit| unit.count <= 0)
        })
    {
        return Err("invalid mercenary rotation, price or company");
    }
    Ok(())
}

pub(super) fn validate_references(
    registry: &ContentRegistry,
    rule: &MercenaryMechanic,
) -> Result<(), String> {
    let kind = |id: &str| registry.raw_entity(id).and_then(|row| row["kind"].as_str());
    if kind(&rule.market_def_id) != Some("building") {
        return Err(format!(
            "mercenary market {} must be a building",
            rule.market_def_id
        ));
    }
    for offer in &rule.pool {
        for group in &offer.units {
            if kind(&group.unit_def_id) != Some("unit") {
                return Err(format!(
                    "mercenary offer {} expects unit {}",
                    offer.id, group.unit_def_id
                ));
            }
        }
    }
    Ok(())
}

fn market(e: &Entity, owner: i32, rule: &MercenaryMechanic) -> bool {
    e.owner_id == owner
        && e.def_id == rule.market_def_id
        && e.is_complete
        && e.hp > 0
        && e.action != EntityActionState::Dead
}

fn inventory(world: &World, owner: i32, rule: &MercenaryMechanic) -> DesktopHudMercenary {
    let interval = rule.refresh_ticks as u32;
    let round = (world.tick / interval) as i32;
    let start = (world.config.seed as u64)
        .wrapping_add(owner as u64)
        .wrapping_add(u64::from(world.tick / interval));
    let start = (start % rule.pool.len() as u64) as usize;
    let sales = world
        .mechanics
        .as_ref()
        .and_then(|state| state.mercenary_sales.get(&owner))
        .filter(|sales| sales.round == round);
    let offers = rule
        .pool
        .iter()
        .cycle()
        .skip(start)
        .take(rule.offer_count as usize)
        .filter(|offer| sales.is_none_or(|sales| !sales.sold.contains(&offer.id)))
        .cloned()
        .collect();
    DesktopHudMercenary {
        round,
        ticks_until_refresh: (interval - world.tick % interval) as i32,
        offers,
    }
}

pub(super) fn hud(world: &World, owner: i32) -> Option<DesktopHudMercenary> {
    let rule = super::rules(world, owner)?.mechanics.mercenary.as_ref()?;
    world
        .entities
        .owned()
        .any(|e| market(e, owner, rule))
        .then(|| inventory(world, owner, rule))
}

fn hire_company(
    world: &mut World,
    owner: i32,
    building: u32,
    offer: &MercenaryOffer,
) -> Result<(), &'static str> {
    let seat = &world.players[&owner];
    if seat.resources.gold < offer.gold_cost {
        return Err("insufficient_resources");
    }
    let mut room = i64::from(seat.population_cap - seat.population);
    let mut sites: Vec<Vec<Vec2i>> = Vec::new();
    let mut reserved = Vec::new();
    let radius = world
        .regiments
        .as_ref()
        .expect("desktop mechanics require regiment rules")
        .rules
        .spawn_search_radius_tiles;
    for group in &offer.units {
        let def = world
            .definition(owner, &group.unit_def_id)
            .filter(|def| def.kind == EntityKind::Unit)
            .ok_or("invalid_mercenary_unit")?;
        room -= i64::from(def.population_cost) * i64::from(group.count);
        if room < 0 {
            return Err("population_limit");
        }
        let count = group.count as usize;
        let tiles = regiments::spawn_tiles(world, building, owner, def, count, radius, &reserved);
        if tiles.len() != count {
            return Err("no_spawn_space");
        }
        let radius = def.footprint.radius_milli.unwrap_or(300);
        reserved.extend(tiles.iter().map(|t| {
            (
                t.x * MILLI_TILE + MILLI_TILE / 2,
                t.y * MILLI_TILE + MILLI_TILE / 2,
                radius,
            )
        }));
        sites.push(tiles);
    }
    // An offer buys the listed number of soldiers, not regular training regiments.
    // Validate all exits first: a blocked second group never leaves a half-paid company.
    world
        .players
        .get_mut(&owner)
        .expect("market owner")
        .resources
        .gold -= offer.gold_cost;
    for (group, tiles) in offer.units.iter().zip(sites) {
        let ids = regiments::spawn_recruits(world, owner, &group.unit_def_id, &tiles);
        super::subvert::record_hires(world, &ids);
    }
    world.recompute_populations();
    Ok(())
}

fn purchase(
    world: &mut World,
    owner: i32,
    building: u32,
    id: &str,
    round: i32,
) -> Result<(), &'static str> {
    let rule = super::rules(world, owner)
        .and_then(|r| r.mechanics.mercenary.as_ref())
        .ok_or("invalid_market")?;
    if !world
        .entities
        .get(building)
        .is_some_and(|e| market(e, owner, rule))
    {
        return Err("invalid_market");
    }
    let current = inventory(world, owner, rule);
    let offer = current
        .offers
        .into_iter()
        .find(|o| round == current.round && o.id == id)
        .ok_or("mercenary_offer_unavailable")?;
    hire_company(world, owner, building, &offer)?;
    let sales = world
        .mechanics
        .as_mut()
        .expect("mercenary seat")
        .mercenary_sales
        .entry(owner)
        .or_default();
    if sales.round != round {
        sales.sold.clear();
        sales.round = round;
    }
    sales.sold.insert(offer.id.clone());
    world.events.push(SimEvent::MercenariesHired {
        tick: world.tick,
        player_id: owner,
        building_id: building,
        offer_id: offer.id,
        gold_cost: offer.gold_cost,
    });
    Ok(())
}

pub(super) fn hire(world: &mut World, owner: i32, building: u32, offer: &str, round: i32) {
    if let Err(reason) = purchase(world, owner, building, offer, round) {
        world.events.push(SimEvent::CommandRejected {
            tick: world.tick,
            player_id: owner,
            reason: reason.into(),
        });
    }
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    if !state.mercenary_sales.is_empty() {
        hash.write_string("mercenary-sales");
        hash.write_int(state.mercenary_sales.len() as i32);
        for (&owner, sales) in &state.mercenary_sales {
            hash.write_int(owner);
            hash.write_int(sales.round);
            hash.write_int(sales.sold.len() as i32);
            for id in &sales.sold {
                hash.write_string(id);
            }
        }
    }
}
