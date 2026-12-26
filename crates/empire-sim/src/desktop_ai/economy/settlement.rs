use empire_contracts::generated::{
    AgeId, CityNeed, EntityDef, ResourceType, SimCommand, WorkPriority, WorkplaceStopReason,
};

use crate::engine::VisibleEntityView;

use super::{
    expeditions::housing,
    placement::{Sites, tile},
    view::tagged,
};

pub(super) mod grazing;
mod industry;

fn count(sites: &Sites, id: &str) -> i32 {
    sites
        .view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.def_id == id)
        .count() as i32
}

pub(super) fn tagged_building<'a>(sites: &'a Sites, tag: &str) -> Option<&'a EntityDef> {
    sites
        .city
        .available
        .iter()
        .filter_map(|id| sites.view.resolved_defs.get(id))
        .filter(|def| tagged(def, tag) && def.age as u8 <= sites.view.age as u8)
        .min_by_key(|def| {
            (
                def.cost
                    .as_ref()
                    .map_or(i32::MAX, |cost| cost.wood + cost.stone),
                &def.id,
            )
        })
}

fn workplace<'a>(sites: &'a Sites, resource: ResourceType) -> Option<(&'a str, &'a EntityDef)> {
    sites
        .city
        .workplaces
        .iter()
        .filter(|(id, kind)| **kind == resource && sites.city.available.contains(*id))
        .find_map(|(id, _)| Some((id.as_str(), sites.view.resolved_defs.get(id)?)))
}

fn shortage(sites: &Sites, need: CityNeed) -> bool {
    sites
        .city
        .city
        .need_gaps
        .iter()
        .any(|gap| gap.need == need && gap.houses > 0)
}

fn has_foundation(sites: &Sites) -> bool {
    let own = &sites.view.own_entities;
    own.iter().any(|site| {
        site.hp > 0
            && !site.is_complete
            && own
                .iter()
                .any(|worker| worker.target_entity_id == Some(site.id))
    })
}

pub(super) fn build(sites: &Sites, center: &VisibleEntityView) -> Option<SimCommand> {
    if has_foundation(sites) {
        return None;
    }
    let origin = tile(center);
    let home = tagged_building(sites, "house")?;
    let count_homes = count(sites, &home.id);
    let residents = &sites.city.city.resident_counts;
    let population = residents.idle
        + residents.working
        + residents.hauling
        + residents.sheltered
        + residents.drafted;
    if let Some(order) = super::water_market::establish_anchor(sites, center) {
        return Some(order);
    }
    if count_homes == 0 {
        return sites.build(home, origin, 3, 7);
    }
    if let Some((wood_id, wood)) = workplace(sites, ResourceType::Wood)
        && count(sites, wood_id) == 0
        && let Some(order) = sites.build(wood, origin, 3, 7)
    {
        return Some(order);
    }

    // A timber reserve for a future ship must not prevent housing the
    // lumber crew or deploying a company the player has already paid for.
    let demand = housing::demand(sites);
    if demand == Some(housing::Need::Current)
        && let Some(order) = sites.quarter(center, home, 3, 14)
    {
        return Some(order);
    }
    if let Some(order) = super::expeditions::first_voyage(sites, center) {
        return order;
    }

    let estate = sites
        .city
        .rules
        .as_ref()
        .and_then(|rules| rules.estate.as_ref());
    let herd = sites
        .city
        .rules
        .as_ref()
        .and_then(|rules| rules.herd.as_ref());
    if let Some(herd) = herd {
        let first = herd.pastures.first()?;
        let pasture = sites.view.resolved_defs.get(&first.pasture_def_id)?;
        if count(sites, &pasture.id) == 0 {
            return grazing::build(sites, center, pasture, 3..=6);
        }
        let slaughter = first
            .slaughter_site_def_ids
            .iter()
            .find_map(|id| sites.view.resolved_defs.get(id))?;
        let first_shop = count(sites, &slaughter.id) == 0;
        // The opening kitchen is essential. Later, only revisit coverage on
        // ration beats, and let other projects proceed if no useful site fits.
        if first_shop && !sites.affords(slaughter) {
            return None;
        }
        if (first_shop
            || super::civilization::slaughter_due(sites.view.tick)
                && sites.view.resources.food < super::civilization::food_reserve(sites.view.age))
            && let Some(order) = grazing::build(sites, center, slaughter, 2..=4)
        {
            return Some(order);
        }
    } else if let Some((farm_id, farm)) = workplace(sites, ResourceType::Food) {
        if count(sites, farm_id) == 0 {
            return sites.build(farm, origin, 3, 6);
        }
        if let Some(estate) = estate {
            let manor = sites.view.resolved_defs.get(&estate.manor_def_id)?;
            let farm_site = sites
                .view
                .own_entities
                .iter()
                .find(|e| e.hp > 0 && e.def_id == farm_id)?;
            if count(sites, &manor.id) == 0
                && let Some(order) = sites
                    .outer_estate(center, farm_site, manor, estate.radius_tiles)
                    .or_else(|| sites.build(manor, tile(farm_site), 2, 5))
            {
                return Some(order);
            }
            if let Some(tithe) = &estate.tithe
                && let Some(collector) = sites.view.resolved_defs.get(&tithe.collector_def_id)
                && count(sites, &collector.id) == 0
                && collector.age as u8 <= sites.view.age as u8
                && let Some(manor_site) = sites
                    .view
                    .own_entities
                    .iter()
                    .find(|e| e.hp > 0 && e.def_id == manor.id)
                && let Some(order) = sites.build_within(collector, manor_site, estate.radius_tiles)
            {
                return Some(order);
            }
        }
    }

    // The merchant funds one market before optional city projects,
    // never before subsistence or current housing. Do not apply to a
    // decorative post or a roster without trainable trade vehicles.
    if sites.commercial
        && sites.view.age != AgeId::Dark
        && let Some(market) = tagged_building(sites, "market")
        && count(sites, &market.id) == 0
        && crate::economy::is_trade_origin(market)
        && market.production.as_ref().is_some_and(|p| {
            p.trainable_ids.iter().any(|id| {
                sites
                    .view
                    .resolved_defs
                    .get(id)
                    .is_some_and(|unit| tagged(unit, "trade"))
            })
        })
        && let Some(order) = sites.quarter(center, market, 3, 8)
    {
        return Some(order);
    }
    // Stay ahead of the *next* housing request. Waiting for every
    // reinforcement to be bedded leaves only a remote, empty square.
    if sites.view.resources.food >= super::civilization::food_reserve(sites.view.age)
        && let Some(order) = sites.charter(center, count_homes)
    {
        return Some(order);
    }
    if let Some(order) =
        super::arsenal::project(sites, center).or_else(|| super::garrison::project(sites, center))
    {
        return Some(order);
    }
    if let Some(order) = super::expeditions::project(sites, center) {
        return order;
    }
    if (demand == Some(housing::Need::Reinforcement)
        || sites.view.military_delegated
            && super::water_market::army_needs_housing(sites)
            && housing::can_expand(sites))
        && let Some(order) = sites.quarter(center, home, 3, 14)
    {
        return Some(order);
    }
    // The dark-age watch can complete a workshop ward before markets
    // unlock. Once eligible, the civic market has first claim on timber.
    if sites.view.age == AgeId::Dark
        && let Some(order) = super::vanguard::project(sites, center)
    {
        return Some(order);
    }
    if super::ward::civil_project(sites).is_some() {
        return super::ward::complete_combination(sites, center);
    }

    if let Some(order) = super::civilization::mounted_project(sites, center) {
        return order;
    }
    if sites.view.age == AgeId::Feudal
        && let Some(order) = super::vanguard::project(sites, center)
    {
        return Some(order);
    }
    if let Some((gold_id, gold)) = workplace(sites, ResourceType::Gold)
        && needs_mine(sites, gold_id)
        && let Some(order) = sites.build(gold, origin, 3, 8)
    {
        return Some(order);
    }

    if let Some(order) = super::ward::serve_uncovered_homes(sites)
        .or_else(|| super::ward::complete_combination(sites, center))
        .or_else(|| super::water_market::expand(sites, center))
        .or_else(|| super::network::extend(sites, center))
    {
        return Some(order);
    }

    if sites.view.age != AgeId::Dark
        && shortage(sites, CityNeed::Market)
        && let Some(market) = tagged_building(sites, "market")
        && count(sites, &market.id) < 2
        && let Some(order) = sites.quarter(center, market, 3, 8)
    {
        return Some(order);
    }
    if herd.is_some()
        && sites.view.age != AgeId::Dark
        && let Some(stable) = tagged_building(sites, "stable")
        && count(sites, &stable.id) == 0
        && let Some(order) = grazing::build(sites, center, stable, 3..=12)
    {
        return Some(order);
    }
    let beds: i32 = sites
        .city
        .places
        .values()
        .filter_map(|place| place.capacity)
        .sum();
    if count_homes < 3
        && (count_homes < 2 || residents.idle <= 2 && population + 2 >= beds)
        && housing::can_expand(sites)
        && let Some(order) = sites.quarter(center, home, 3, 8)
    {
        return Some(order);
    }
    if residents.idle < 3 {
        return None;
    }
    if sites.view.resources.food < 1_000 || shortage(sites, CityNeed::Food) {
        let typed = herd
            .and_then(|herd| herd.pastures.first())
            .map(|pasture| pasture.pasture_def_id.as_str())
            .or_else(|| workplace(sites, ResourceType::Food).map(|(id, _)| id));
        if let Some(id) = typed
            && {
                let existing = count(sites, id);
                existing < 7
                    && (herd.is_none() || super::civilization::needs_pasture(sites, id, existing))
            }
            && let Some(def) = sites.view.resolved_defs.get(id)
        {
            let manor = estate.and_then(|rule| {
                let hub = sites
                    .view
                    .own_entities
                    .iter()
                    .find(|e| e.hp > 0 && e.def_id == rule.manor_def_id)?;
                Some((hub, rule.radius_tiles))
            });
            let project = if herd.is_some() {
                grazing::build(sites, center, def, 3..=8)
            } else if let Some((hub, radius)) = manor {
                let at = tile(hub);
                if hub.is_complete
                    && sites.affords(def)
                    && (def.age as u8) <= sites.view.age as u8
                    && sites.city.available.contains(&def.id)
                    && let Some(p) = sites.find_matching(def, at, 3..=radius, true, |p| {
                        p.within(hub, radius) && !p.within(center, 9)
                    })
                {
                    Some(sites.order(def, p))
                } else {
                    sites.build(def, at, 3, 8)
                }
            } else {
                sites.build(def, origin, 3, 8)
            };
            if let Some(order) = project {
                return Some(order);
            }
        }
    }
    for resource in [ResourceType::Wood, ResourceType::Gold] {
        if let Some((id, def)) = workplace(sites, resource)
            && industry::can_add_shift(sites, id)
            && let Some(order) = sites.quarter(center, def, 4, 9)
        {
            return Some(order);
        }
    }
    None
}

pub(super) fn staff_gold(sites: &Sites) -> Option<SimCommand> {
    let residents = &sites.city.city.resident_counts;
    if residents.working + residents.hauling < 6 {
        return None;
    }
    let filled_food = sites.view.own_entities.iter().any(|site| {
        sites.city.workplaces.get(&site.def_id) == Some(&ResourceType::Food)
            && sites
                .city
                .places
                .get(&site.id)
                .and_then(|place| place.workers.as_ref())
                .is_some_and(|workers| workers.assigned > 0)
    });
    if !filled_food {
        return None;
    }
    let primary = sites.view.own_entities.iter().find(|site| {
        site.hp > 0
            && site.is_complete
            && sites.city.workplaces.get(&site.def_id) == Some(&ResourceType::Gold)
    })?;
    let workers = sites.city.places.get(&primary.id)?.workers.as_ref()?;
    (workers.assigned < workers.slots && workers.priority != WorkPriority::High).then_some(
        SimCommand::SetWorkPriority {
            player_id: sites.view.player_id,
            queued: None,
            building_id: primary.id,
            priority: WorkPriority::High,
        },
    )
}

fn needs_mine(sites: &Sites, def_id: &str) -> bool {
    let mut mines = sites
        .view
        .own_entities
        .iter()
        .filter(|site| site.hp > 0 && site.def_id == def_id);
    let Some(mine) = mines.next() else {
        return true;
    };
    mine.is_complete
        && sites.city.city.resident_counts.idle >= 2
        && mines.next().is_none()
        && sites
            .city
            .places
            .get(&mine.id)
            .is_some_and(|place| place.stop_reason == Some(WorkplaceStopReason::Blocked))
}

pub(super) fn work_slots(sites: &Sites) -> Option<SimCommand> {
    if sites.city.city.resident_counts.idle < 2 {
        return None;
    }
    let (&building_id, place) = sites.city.places.iter().find(|(_, place)| {
        place
            .workers
            .as_ref()
            .zip(place.max_worker_slots)
            .is_some_and(|(workers, max)| workers.slots < max && workers.assigned == workers.slots)
    })?;
    Some(SimCommand::SetWorkerSlots {
        player_id: sites.view.player_id,
        queued: None,
        building_id,
        slots: place.max_worker_slots?,
    })
}
