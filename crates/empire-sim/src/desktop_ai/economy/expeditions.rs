//! Provision the ships, soldiers and tribute for configured river campaigns.
use empire_contracts::generated::{
    AdvancingAge, AgeId, DesktopHudCaptiveStatus, EntityDef, EntityKind, ResourceType, SimCommand,
    SimCommandMarketTradeAction, SimCommandRedeemCaptiveMode,
};

use super::{
    CityView,
    placement::{Sites, tile},
    view::tagged,
};
use crate::engine::{PlayerView, VisibleEntityView};

pub(super) mod housing;
pub(in crate::desktop_ai) use housing::muster_quote;

#[cfg(test)]
mod redeem_tests;
#[cfg(test)]
mod training_tests;

pub(in crate::desktop_ai) fn tagged_any(def: &EntityDef, tags: &[String]) -> bool {
    tags.iter().any(|tag| def.tags.contains(tag))
}

fn next_age(age: AgeId) -> Option<AdvancingAge> {
    match age {
        AgeId::Dark => Some(AdvancingAge::Feudal),
        AgeId::Feudal => Some(AdvancingAge::Castle),
        AgeId::Castle => Some(AdvancingAge::Imperial),
        AgeId::Imperial => None,
    }
}

pub(super) fn offering(city: &CityView, view: &PlayerView) -> Option<SimCommand> {
    let rule = city.rules.as_ref()?.staged_building.as_ref()?;
    let hud = city.mechanics.as_ref()?;
    let temples = hud.temples.as_ref()?;
    if temples.iter().any(|temple| temple.target_age.is_some()) {
        return None;
    }
    let (temple, stage) = temples
        .iter()
        .filter_map(|temple| {
            let stage = rule.stages.get(temple.level as usize)?;
            let building = view
                .own_entities
                .iter()
                .find(|e| e.id == temple.entity_id)?;
            let held = hud
                .captives
                .iter()
                .flatten()
                .filter(|p| {
                    p.building_id == Some(temple.entity_id)
                        && p.status == DesktopHudCaptiveStatus::Held
                })
                .count();
            (building.production_queue.is_empty()
                && held >= stage.captives as usize
                && crate::economy::contains(&view.resources, &stage.resources))
            .then_some((temple, stage))
        })
        .max_by_key(|(temple, _)| temple.level)?;
    let age = stage.target_age;
    Some(SimCommand::AdvanceAge {
        player_id: view.player_id,
        queued: None,
        building_id: temple.entity_id,
        target_age: match age {
            AdvancingAge::Feudal => AgeId::Feudal,
            AdvancingAge::Castle => AgeId::Castle,
            AdvancingAge::Imperial => AgeId::Imperial,
        },
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    })
}

/// Keep the captives required for the remaining temple tiers. Extra prisoners may supply the tribute
/// or mine stone; an unaffordable offering is never mistaken for a finished tier.
pub(super) fn redeem(sites: &Sites) -> Option<SimCommand> {
    let rules = sites.city.rules.as_ref()?;
    let capture = rules.capture.as_ref()?;
    let hud = sites.city.mechanics.as_ref()?;
    let temple = hud.temples.iter().flatten().max_by_key(|t| t.level)?;
    let held: Vec<_> = hud
        .captives
        .iter()
        .flatten()
        .filter(|p| {
            p.status == DesktopHudCaptiveStatus::Held && p.building_id == Some(temple.entity_id)
        })
        .collect();
    let reserve: usize = rules
        .staged_building
        .as_ref()?
        .stages
        .iter()
        .skip(temple.level as usize + usize::from(temple.target_age.is_some()))
        .map(|stage| stage.captives as usize)
        .sum();
    if held.len() <= reserve {
        return None;
    }
    let view = sites.view;
    let has_laborer = view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && e.def_id == capture.laborer_def_id);
    // Redemption creates one worker immediately and can only assign a visible quarry.
    // The resource exchange consumes no beds, even in an overcrowded settlement.
    let mode = if !has_laborer
        && view
            .resolved_defs
            .get(&capture.laborer_def_id)
            .is_some_and(|d| d.population_cost <= (view.population_cap - view.population).max(0))
        && view.discovered_resources.iter().any(|e| {
            e.resource_remaining.is_some_and(|n| n > 0)
                && view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000))
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .and_then(|d| d.resource_node.as_ref())
                    .is_some_and(|r| r.resource_type == ResourceType::Stone)
        }) {
        SimCommandRedeemCaptiveMode::Labor
    } else {
        SimCommandRedeemCaptiveMode::Resources
    };
    Some(SimCommand::RedeemCaptive {
        player_id: sites.view.player_id,
        queued: None,
        entity_id: held[0].entity_id,
        mode,
    })
}

pub(super) fn stone(sites: &Sites) -> Option<SimCommand> {
    let stage = sites
        .city
        .rules
        .as_ref()?
        .staged_building
        .as_ref()?
        .stages
        .iter()
        .find(|stage| Some(stage.target_age) == next_age(sites.view.age))?;
    let view = sites.view;
    if view.resources.stone >= stage.resources.stone
        || view.resources.gold < stage.resources.gold + 160
    {
        return None;
    }
    view.own_entities
        .iter()
        .any(|e| {
            e.hp > 0
                && e.is_complete
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(crate::economy::is_trade_origin)
        })
        .then_some(SimCommand::MarketTrade {
            player_id: view.player_id,
            queued: None,
            action: SimCommandMarketTradeAction::Buy,
            resource: ResourceType::Stone,
            amount: 100,
        })
}

fn trainers<'a>(sites: &'a Sites, unit: &EntityDef) -> impl Iterator<Item = &'a EntityDef> {
    sites
        .city
        .available
        .iter()
        .filter_map(move |id| sites.view.resolved_defs.get(id))
        .filter(move |d| {
            d.age as u8 <= sites.view.age as u8
                && d.production
                    .as_ref()
                    .is_some_and(|p| p.trainable_ids.contains(&unit.id))
        })
}

fn cost(def: &EntityDef) -> i32 {
    def.cost
        .as_ref()
        .map_or(i32::MAX, |c| c.food + c.wood + c.gold + c.stone)
}

fn soldiers<'a>(view: &'a PlayerView, tags: &'a [String]) -> impl Iterator<Item = &'a EntityDef> {
    view.resolved_defs.values().filter(move |d| {
        d.kind == EntityKind::Unit
            && d.combat.is_some()
            && d.gatherer.is_none()
            && d.age as u8 <= view.age as u8
            && tagged_any(d, tags)
    })
}

pub(super) fn inventory(view: &PlayerView, id: &str) -> usize {
    view.own_entities
        .iter()
        .filter(|e| e.hp > 0)
        .map(|e| {
            usize::from(e.def_id == id) + e.production_queue.iter().filter(|q| q.id == id).count()
        })
        .sum()
}

fn has(view: &PlayerView, id: &str) -> bool {
    view.own_entities.iter().any(|e| e.hp > 0 && e.def_id == id)
}

/// On a surveyed coast provision the first hull before spending the launch timber
/// on a farm. A low food stock takes precedence; landlocked openings are unchanged.
pub(super) fn first_voyage(
    sites: &Sites,
    center: &VisibleEntityView,
) -> Option<Option<SimCommand>> {
    let view = sites.view;
    let landing = sites.city.rules.as_ref()?.landing_buff.as_ref()?;
    let hull = soldiers(view, &landing.transport_tags)
        .filter(|d| d.garrison.is_some() && !sites.city.unavailable_recruits.contains(&d.id))
        .min_by_key(|d| cost(d))?;
    if !view.military_delegated || view.resources.food < 150 || inventory(view, &hull.id) != 0 {
        return None;
    }
    let dock = trainers(sites, hull).min_by_key(|d| cost(d))?;
    if !has(view, &dock.id) {
        return sites.build(dock, tile(center), 3, 22).map(Some);
    }
    let price = hull.cost.as_ref()?;
    if view.resources.gold < price.gold
        || view.resources.stone < price.stone
        || view.population + housing::batch_beds(hull) > view.population_cap
    {
        return None;
    }
    let timber = view.own_entities.iter().find(|e| {
        e.hp > 0
            && e.is_complete
            && sites.city.workplaces.get(&e.def_id) == Some(&ResourceType::Wood)
    })?;
    let workers = sites.city.places.get(&timber.id)?.workers.as_ref()?;
    let priority = empire_contracts::generated::WorkPriority::High;
    Some(
        (view.resources.wood < price.wood && workers.priority != priority).then_some(
            SimCommand::SetWorkPriority {
                player_id: view.player_id,
                queued: None,
                building_id: timber.id,
                priority,
            },
        ),
    )
}

fn enlistment_cost(def: &EntityDef) -> i32 {
    cost(def).saturating_mul(def.regiment.as_ref().map_or(1, |r| r.size))
}

pub(super) fn can_enlist(sites: &Sites, def: &EntityDef) -> bool {
    let regiment = crate::regiments::regiment_cost(def);
    sites.view.population + housing::batch_beds(def) <= sites.view.population_cap
        && regiment
            .as_ref()
            .or(def.cost.as_ref())
            .is_some_and(|price| crate::economy::contains(&sites.view.resources, price))
}

/// If a legal site is visible, reserve its price instead of spending the last timber on
/// more farms each time the settlement checks. Never reserve for a dock on a land map.
pub(super) fn project(sites: &Sites, center: &VisibleEntityView) -> Option<Option<SimCommand>> {
    let rules = sites.city.rules.as_ref()?;
    let view = sites.view;
    let origin = tile(center);
    let project = |def: &EntityDef, radius| {
        if has(view, &def.id)
            || !sites.city.available.contains(&def.id)
            || def.age as u8 > view.age as u8
        {
            return None;
        }
        let plot = sites.find(def, origin, 3, radius, true)?;
        Some(sites.affords(def).then(|| sites.order(def, plot)))
    };
    if let Some(stage) = &rules.staged_building {
        let altar = view.resolved_defs.get(&stage.building_def_id)?;
        if let Some(order) = project(altar, 12) {
            return Some(order);
        }
        if view.age != AgeId::Dark
            && let Some(market) = super::settlement::tagged_building(sites, "market")
            && let Some(order) = project(market, 12)
        {
            return Some(order);
        }
    }
    if let Some(landing) = &rules.landing_buff {
        let hull = soldiers(view, &landing.transport_tags)
            .filter(|def| {
                def.garrison.is_some() && !sites.city.unavailable_recruits.contains(&def.id)
            })
            .min_by_key(|d| cost(d))?;
        let dock = trainers(sites, hull).min_by_key(|d| cost(d))?;
        if let Some(order) = project(dock, 22) {
            return Some(order);
        }
        if has(view, &dock.id)
            && inventory(view, &hull.id) == 0
            && view.resources.wood < hull.cost.as_ref()?.wood
            && view.population + housing::batch_beds(hull) <= view.population_cap
        {
            return Some(None);
        }
        // A producer for a small boarding party (and eventually its hero) is more
        // useful than a cheaper camp that requires buying an entire spear regiment.
        let hero = rules.fame.as_ref().map(|f| &f.hero_def_id);
        let producer = soldiers(view, &landing.unit_tags)
            .filter(|d| Some(&d.id) != hero && !sites.city.unavailable_recruits.contains(&d.id))
            .flat_map(|unit| trainers(sites, unit).map(move |producer| (unit, producer)))
            .min_by_key(|(unit, producer)| {
                let hero_roster = hero.is_some_and(|id| {
                    producer
                        .production
                        .as_ref()
                        .is_some_and(|p| p.trainable_ids.contains(id))
                });
                (
                    cost(producer).saturating_add(enlistment_cost(unit)),
                    !hero_roster,
                    &producer.id,
                )
            })?
            .1;
        if let Some(order) = project(producer, 12) {
            return Some(order);
        }
    }
    None
}

pub(super) fn train(sites: &Sites) -> Option<SimCommand> {
    let rules = sites.city.rules.as_ref()?;
    let view = sites.view;
    let mut wanted = Vec::new();
    if let Some(landing) = &rules.landing_buff {
        if let Some(ship) = soldiers(view, &landing.transport_tags)
            .filter(|d| d.garrison.is_some())
            .min_by_key(|d| cost(d))
        {
            wanted.push((ship, 1));
        }
        if let Some(fame) = &rules.fame
            && sites.city.mechanics.as_ref()?.fame.as_ref()?.balance >= fame.hero_fame_cost
            && let Some(hero) = view.resolved_defs.get(&fame.hero_def_id)
        {
            wanted.push((hero, 1));
        }
        let mut marines: Vec<_> = soldiers(view, &landing.unit_tags)
            .filter(|d| {
                !sites.city.unavailable_recruits.contains(&d.id)
                    && rules.fame.as_ref().is_none_or(|f| d.id != f.hero_def_id)
                    && trainers(sites, d).any(|producer| has(view, &producer.id))
            })
            .collect();
        // A mature settlement can support both a landing party and an overland
        // column. Upgrade the front line rather than fighting veterans with the
        // cheapest opening unit forever.
        let reserves = view.resources.food >= 600
            && view.resources.gold >= 240
            && matches!(view.age, AgeId::Castle | AgeId::Imperial);
        let limit = if reserves { 14 } else { 7 };
        marines.sort_by_key(|d| {
            let tier = if reserves { d.age as u8 } else { 0 };
            (std::cmp::Reverse(tier), enlistment_cost(d), &d.id)
        });
        let deployed = marines
            .iter()
            .map(|d| inventory(view, &d.id))
            .sum::<usize>();
        if deployed < limit {
            wanted.extend(
                marines
                    .into_iter()
                    .filter(|d| can_enlist(sites, d))
                    .map(|d| (d, limit)),
            );
        }
    }
    if let Some(rule) = &rules.capture {
        let mut captors: Vec<_> = rule
            .captor_def_ids
            .iter()
            .filter_map(|id| view.resolved_defs.get(id))
            .collect();
        // Field stronger captors as they become available. The home guard and an escorting
        // captor do not prevent recruiting the next raiding party.
        captors.sort_by_key(|d| std::cmp::Reverse(d.age as u8));
        wanted.extend(captors.into_iter().map(|d| (d, 7)));
    }
    // A staged upgrade locks only its own producer, without using its
    // training queue. Keep looking for a free barracks or another temple.
    let upgrading = sites
        .city
        .mechanics
        .as_ref()
        .and_then(|hud| hud.temples.as_ref())
        .and_then(|temples| temples.iter().find(|t| t.target_age.is_some()))
        .map(|t| t.entity_id);
    for (unit, limit) in wanted {
        if unit.age as u8 > view.age as u8
            || inventory(view, &unit.id) >= limit
            || sites.city.unavailable_recruits.contains(&unit.id)
            || !can_enlist(sites, unit)
        {
            continue;
        }
        if let Some(building) = view.own_entities.iter().find(|e| {
            e.hp > 0
                && e.is_complete
                && e.production_queue.is_empty()
                && Some(e.id) != upgrading
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .and_then(|d| d.production.as_ref())
                    .is_some_and(|p| p.trainable_ids.contains(&unit.id))
        }) {
            return Some(SimCommand::Train {
                player_id: view.player_id,
                queued: None,
                building_id: building.id,
                unit_def_id: unit.id.clone(),
                count: 1,
            });
        }
    }
    None
}
