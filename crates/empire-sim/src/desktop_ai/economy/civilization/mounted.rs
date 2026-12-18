//! A pasture, a producer, beds and a full batch of uncommitted mounts are
//! one purchase. Use the same quote when planning construction and rations.
use empire_contracts::generated::{
    EntityDef, ResourceBundle, ResourceType, SIM_TPS, SimCommand, WorkplaceOutput,
};

use super::{Sites, VisibleEntityView, tile};
use crate::{
    desktop_ai::economy::settlement::{grazing, tagged_building},
    economy::contains,
    regiments::regiment_cost,
};

struct Quote<'a> {
    unit: &'a EntityDef,
    producer: &'a EntityDef,
    site: Option<&'a VisibleEntityView>,
    price: ResourceBundle,
    beds: i32,
}

impl Quote<'_> {
    fn ready(&self, sites: &Sites) -> bool {
        self.site
            .is_some_and(|site| site.is_complete && site.production_queue.is_empty())
            && self.beds <= sites.view.population_cap - sites.view.population
            && contains(&sites.view.resources, &self.price)
    }
}

pub(super) fn reserve_animals(sites: &Sites, kind: &str) -> usize {
    sites
        .city
        .livestock_costs
        .iter()
        .filter_map(|(id, livestock)| {
            let def = sites.view.resolved_defs.get(id)?;
            let size = def.regiment.as_ref()?.size;
            (livestock.livestock_def_id == kind
                && def.age as u8 <= sites.view.age as u8
                && !sites.city.blocked.contains(id))
            .then_some((livestock.count * size) as usize)
        })
        .max()
        .unwrap_or_default()
}

fn plan<'a>(sites: &'a Sites) -> Option<Quote<'a>> {
    let view = sites.view;
    let city = sites.city;
    if !view.military_delegated || city.livestock_costs.is_empty() {
        return None;
    }
    let mut best = None;
    for producer in city
        .available
        .iter()
        .filter_map(|id| view.resolved_defs.get(id))
        .filter(|def| def.age as u8 <= view.age as u8)
    {
        let Some(production) = &producer.production else {
            continue;
        };
        for id in &production.trainable_ids {
            let Some(livestock) = city.livestock_costs.get(id) else {
                continue;
            };
            let Some(unit) = view.resolved_defs.get(id) else {
                continue;
            };
            let (Some(regiment), Some(price)) = (&unit.regiment, regiment_cost(unit)) else {
                continue;
            };
            let required = (livestock.count * regiment.size) as usize;
            if unit.age as u8 > view.age as u8
                || city.blocked.contains(id)
                || city.unavailable_recruits.contains(id)
                || city
                    .reservable_livestock
                    .get(&livestock.livestock_def_id)
                    .copied()
                    .unwrap_or_default()
                    < required
                || view
                    .own_entities
                    .iter()
                    .filter(|e| e.hp > 0 && e.def_id == *id)
                    .count()
                    >= regiment.size as usize
                || view
                    .own_entities
                    .iter()
                    .any(|actor| actor.production_queue.iter().any(|q| q.id == *id))
            {
                continue;
            }
            let site = view
                .own_entities
                .iter()
                .filter(|e| e.hp > 0 && e.def_id == producer.id)
                .min_by_key(|e| (!e.is_complete, !e.production_queue.is_empty(), e.id));
            let Some(build) = &producer.cost else {
                continue;
            };
            // A combined house/producer may cost less timber than a stable
            // but need stone. Never save wood towards an unaffordable site.
            if site.is_none()
                && (build.gold > view.resources.gold
                    || build.food > view.resources.food
                    || build.stone > view.resources.stone)
            {
                continue;
            }
            let quote = Quote {
                unit,
                producer,
                site,
                price,
                beds: unit.population_cost * regiment.size,
            };
            let cost = &quote.price;
            let rank = (
                !quote.ready(sites),
                site.is_none(),
                cost.gold > view.resources.gold
                    || cost.wood > view.resources.wood
                    || cost.stone > view.resources.stone,
                quote.beds > view.population_cap - view.population,
                cost.food + cost.wood + cost.gold + cost.stone,
                build.food + build.wood + build.gold + build.stone,
                &producer.id,
                id,
            );
            if best.as_ref().is_none_or(|(prior, _)| rank < *prior) {
                best = Some((rank, quote));
            }
        }
    }
    best.map(|(_, quote)| quote)
}

pub(super) fn food_target(sites: &Sites, reserve: i32) -> Option<i32> {
    let Some(quote) = plan(sites) else {
        return Some(reserve);
    };
    // The caller asks for slaughter before training. A ready regiment has
    // priority, even if the longer-term civilian stockpile is not full.
    (!quote.ready(sites)).then_some(reserve.max(quote.price.food))
}

pub(in crate::desktop_ai::economy) fn mounted_training(sites: &Sites) -> Option<SimCommand> {
    let quote = plan(sites)?;
    if !quote.ready(sites) {
        return None;
    }
    Some(SimCommand::Train {
        player_id: sites.view.player_id,
        queued: None,
        building_id: quote.site?.id,
        unit_def_id: quote.unit.id.clone(),
        count: 1,
    })
}

/// Some(None) sets aside timber only while the first producer has a real
/// site, an active lumber supply and a viable herd. Periodically release
/// that reserve even if a workplace still reports output while hauling stalls.
pub(in crate::desktop_ai::economy) fn mounted_project(
    sites: &Sites,
    center: &VisibleEntityView,
) -> Option<Option<SimCommand>> {
    let quote = plan(sites)?;
    let view = sites.view;
    let extra_beds = if quote.site.is_none() {
        quote.producer.population_provided
    } else {
        0
    };
    if quote.beds > view.population_cap - view.population + extra_beds {
        let house = tagged_building(sites, "house")?;
        if !view
            .own_entities
            .iter()
            .any(|e| e.hp > 0 && !e.is_complete && e.def_id == house.id)
        {
            return sites.build(house, tile(center), 3, 12).map(Some);
        }
        return None;
    }
    if quote.site.is_some() {
        return None;
    }
    let def = quote.producer;
    if let Some(build) = grazing::build(sites, center, def, 3..=12) {
        return Some(Some(build));
    }
    let price = def.cost.as_ref()?;
    if view.resources.wood >= price.wood || view.tick % (180 * SIM_TPS) < 30 * SIM_TPS {
        return None;
    }
    let harvesting = view.own_entities.iter().any(|site| {
        site.hp > 0
            && site.is_complete
            && sites.city.workplaces.get(&site.def_id) == Some(&ResourceType::Wood)
            && matches!(
                sites
                    .city
                    .places
                    .get(&site.id)
                    .and_then(|place| place.output),
                Some(WorkplaceOutput::Normal | WorkplaceOutput::Slowed)
            )
    });
    (harvesting && sites.find(def, tile(center), 3, 12, true).is_some()).then_some(None)
}
