mod exits;
#[cfg(test)]
mod tests;

use empire_contracts::generated::{
    AgeId, EntityDef, MercenaryOffer, ResourceType, SimCommand, SimCommandMarketTradeAction,
};

use super::placement::{Sites, tile};
use crate::engine::VisibleEntityView;

fn well<'a>(sites: &'a Sites) -> Option<(&'a EntityDef, i32)> {
    let influence = sites.city.rules.as_ref()?.influence.as_ref()?;
    influence.terrain_anchors.as_ref()?;
    influence.anchors.iter().find_map(|anchor| {
        let id = &anchor.building_def_id;
        let def = sites.view.resolved_defs.get(id)?;
        (influence.exempt_building_def_ids.contains(id) && sites.city.available.contains(id))
            .then_some((def, anchor.radius_tiles))
    })
}

/// A dry starting location still needs water before the first house can be founded.
pub(super) fn establish_anchor(sites: &Sites, center: &VisibleEntityView) -> Option<SimCommand> {
    let (well, _) = well(sites)?;
    if sites
        .view
        .own_entities
        .iter()
        .any(|e| e.def_id == well.id && e.hp > 0)
    {
        return None;
    }
    sites.build(well, tile(center), 2, 5)
}

pub(super) fn expand(sites: &Sites, center: &VisibleEntityView) -> Option<SimCommand> {
    let rule = sites.city.rules.as_ref()?.mercenary.as_ref()?;
    let market = sites.view.resolved_defs.get(&rule.market_def_id)?;
    if !sites
        .view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && e.def_id == market.id)
    {
        return sites.build(market, tile(center), 3, 9);
    }
    let (well, radius) = well(sites)?;
    let mut wells = sites
        .view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.def_id == well.id);
    let first = wells.next()?;
    if !first.is_complete || wells.next().is_some() {
        return None;
    }
    // Put a second source on the edge of the first catchment, not beside the first well.
    sites.build(well, tile(first), radius.max(4) - 1, radius + 4)
}

pub(super) fn finance(sites: &Sites) -> Option<SimCommand> {
    let rules = sites.city.rules.as_ref()?;
    let market = &rules.mercenary.as_ref()?.market_def_id;
    let view = sites.view;
    if !view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && e.is_complete && &e.def_id == market)
    {
        return None;
    }
    let next_age_cost = sites
        .city
        .mechanics
        .as_ref()?
        .age_progress
        .as_ref()
        .and_then(|progress| {
            rules
                .age_progress
                .as_ref()?
                .transitions
                .iter()
                .find(|t| t.target_age == progress.target_age)?
                .gold_cost
        });
    let construction_wood = sites.view.resolved_defs.get(market)?.cost.as_ref()?.wood;
    if view.resources.wood < construction_wood
        && view.resources.gold >= next_age_cost.unwrap_or(0) + 300
    {
        return Some(SimCommand::MarketTrade {
            player_id: view.player_id,
            queued: None,
            action: SimCommandMarketTradeAction::Buy,
            resource: ResourceType::Wood,
            amount: 100,
        });
    }
    if view.resources.gold >= next_age_cost? {
        return None;
    }
    // Turn idle stock into an age purchase while retaining food/housing/construction reserves.
    let (surplus, resource) = [
        (view.resources.food - 300, ResourceType::Food),
        (view.resources.wood - 300, ResourceType::Wood),
        (view.resources.stone - 100, ResourceType::Stone),
    ]
    .into_iter()
    .max_by_key(|(surplus, _)| *surplus)?;
    (surplus >= 100).then_some(SimCommand::MarketTrade {
        player_id: view.player_id,
        queued: None,
        action: SimCommandMarketTradeAction::Sell,
        resource,
        amount: 100,
    })
}

pub(super) fn hire(sites: &Sites) -> Option<SimCommand> {
    let rule = sites.city.rules.as_ref()?.mercenary.as_ref()?;
    let quotes = sites.city.mechanics.as_ref()?.mercenary.as_ref()?;
    let view = sites.view;
    if !need_troops(sites) {
        return None;
    }
    let available = view.population_cap - view.population;
    let offer = quotes
        .offers
        .iter()
        .filter(|offer| {
            offer.gold_cost <= view.resources.gold
                && company_population(sites, offer).is_some_and(|cost| cost <= available)
        })
        .min_by_key(|offer| (offer.gold_cost, &offer.id))?;
    // A rotation is shared by all markets. Only inspect streets once an
    // actual company has a buyer, beds and the gold to pay for it.
    let building_id = exits::choose(sites, &rule.market_def_id, offer)?;
    Some(SimCommand::HireMercenaries {
        player_id: view.player_id,
        queued: None,
        building_id,
        offer_id: offer.id.clone(),
        round: quotes.round,
    })
}

fn need_troops(sites: &Sites) -> bool {
    let view = sites.view;
    let target = if view.age != AgeId::Imperial && view.visible_attackers.is_empty() {
        3
    } else {
        24
    };
    view.own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
                && view.resolved_defs.get(&e.def_id).is_some_and(|def| {
                    def.locomotion.is_some() && def.tags.iter().any(|tag| tag == "military")
                })
        })
        .take(target)
        .count()
        < target
}

fn company_population(sites: &Sites, offer: &MercenaryOffer) -> Option<i32> {
    offer
        .units
        .iter()
        .map(|unit| {
            sites
                .view
                .resolved_defs
                .get(&unit.unit_def_id)
                .map(|def| def.population_cost * unit.count)
        })
        .sum()
}

/// If cash but not beds can cover a company, house it instead of retrying a full market.
pub(super) fn army_needs_housing(sites: &Sites) -> bool {
    let Some(quotes) = sites
        .city
        .mechanics
        .as_ref()
        .and_then(|hud| hud.mercenary.as_ref())
    else {
        return false;
    };
    let free = sites.view.population_cap - sites.view.population;
    need_troops(sites)
        && quotes
            .offers
            .iter()
            .filter(|o| o.gold_cost <= sites.view.resources.gold)
            .filter_map(|o| company_population(sites, o))
            .min()
            .is_some_and(|cost| cost > free)
}
