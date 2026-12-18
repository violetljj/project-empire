use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{
    DesktopHudMechanics, EntityActionState, EntityDef, EntityKind, LivestockCost, ResidentState,
    ResourceType, Vec2i,
};

use crate::{
    economy::residents::{CityEntityView, CityPlayerView},
    engine::{PlayerView, World},
    mechanics,
};

#[cfg(test)]
mod recruit_tests;

#[derive(Clone, Debug)]
pub(crate) struct CityView {
    pub city: CityPlayerView,
    pub places: BTreeMap<u32, CityEntityView>,
    pub workplaces: BTreeMap<String, ResourceType>,
    pub(super) timber_quote: i32,
    pub available: BTreeSet<String>,
    pub blocked: BTreeSet<String>,
    pub(super) unavailable_recruits: BTreeSet<String>,
    pub(super) studies: Vec<super::study::Study>,
    pub(super) standard_age: Option<(
        empire_contracts::generated::AgeId,
        empire_contracts::generated::ResourceBundle,
    )>,
    pub mechanics: Option<DesktopHudMechanics>,
    pub rules: Option<Arc<empire_contracts::generated::CivMechanics>>,
    pub livestock_costs: BTreeMap<String, LivestockCost>,
    pub reservable_livestock: BTreeMap<String, usize>,
    pub(super) open_slaughter_sites: BTreeSet<u32>,
    pub(super) idle_workers: Vec<u32>,
    pub(super) stopped_workers: Vec<(u32, Vec2i)>,
}

pub(crate) fn observe(world: &World, view: &PlayerView) -> Option<CityView> {
    let residents = world.residents.as_ref()?;
    let owner = view.player_id;
    let (blocked, _) = mechanics::unavailable_content(world, owner);
    let civs = world.registry.table("civilizations").unwrap_or_default();
    let exclusive = |row: &serde_json::Value, id: &str| {
        row["uniqueBuildingId"] == id
            || row["extraUniqueBuildingIds"]
                .as_array()
                .into_iter()
                .flatten()
                .any(|extra| extra == id)
    };
    let civ = world.table_row("civilizations", &view.civ_id)?;
    let disabled: BTreeSet<_> = civ["disabledEntityIds"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|id| id.as_str())
        .collect();
    let available = view
        .resolved_defs
        .values()
        .filter(|def| {
            def.kind == EntityKind::Building
                && def.cost.is_some()
                && !def.is_trade_waystation.unwrap_or(false)
                && !tagged(def, "age_landmark")
                && !disabled.contains(def.id.as_str())
                && !blocked.contains(&def.id)
                && (exclusive(civ, &def.id) || !civs.iter().any(|other| exclusive(other, &def.id)))
        })
        .map(|def| def.id.clone())
        .collect();
    let mut idle_workers = Vec::new();
    let mut stopped_workers = Vec::new();
    let places = view
        .own_entities
        .iter()
        .filter_map(|e| {
            let info = residents.entity_view(e.id);
            if e.hp > 0 && e.garrisoned_in_id.is_none() && !e.queued_waypoints {
                if info.resident_state == Some(ResidentState::Idle) {
                    idle_workers.push(e.id);
                } else if matches!(
                    info.resident_state,
                    Some(ResidentState::Working | ResidentState::Hauling)
                ) && matches!(
                    e.action,
                    EntityActionState::Moving | EntityActionState::Building
                ) && let Some(actor) = world.entities.get(e.id)
                    && actor
                        .previous_velocity
                        .as_ref()
                        .is_some_and(|v| v.x == 0 && v.y == 0)
                    && let Some(waypoint) = actor.waypoints.first()
                {
                    stopped_workers.push((e.id, waypoint.clone()));
                }
            }
            (info.workers.is_some() || info.house_tier.is_some()).then_some((e.id, info))
        })
        .collect();
    let rules = mechanics::civilization_rules(world, owner);
    // Shared producer menus include other civilizations' unique recruits.
    // Ask the training gate once per unit before any planner ranks their costs.
    let player = &world.players[&owner];
    let unavailable_recruits: BTreeSet<_> = view
        .resolved_defs
        .values()
        .filter(|d| {
            d.kind == EntityKind::Unit && !crate::economy::unit_available(world, player, &d.id)
        })
        .map(|d| d.id.clone())
        .collect();
    let livestock_costs = rules
        .as_ref()
        .map_or_else(BTreeMap::new, |rules| rules.livestock_costs.clone());
    let reservable_livestock = livestock_costs
        .values()
        .map(|cost| cost.livestock_def_id.as_str())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .map(|id| {
            (
                id.to_owned(),
                mechanics::herd::reservable_count(world, owner, id),
            )
        })
        .collect();
    // The player's existing command card returns no choices for a busy
    // butcher. Only consult it on beats that can place a slaughter order.
    let open_slaughter_sites = if rules.as_ref().is_some_and(|r| r.mechanics.herd.is_some())
        && super::civilization::slaughter_due(view.tick)
    {
        world
            .slaughter_choices(owner)
            .into_iter()
            .filter_map(|(id, choices)| (!choices.is_empty()).then_some(id))
            .collect()
    } else {
        BTreeSet::new()
    };
    Some(CityView {
        city: residents.player_view(owner),
        timber_quote: crate::economy::effective_market_prices(
            &world.market_prices,
            view.doctrine_id
                .as_deref()
                .and_then(|id| world.table_row("doctrines", id))
                .is_some_and(|row| row["marketNoPricePenalty"].as_bool() == Some(true)),
        )
        .wood,
        places,
        workplaces: residents
            .workplace_kinds()
            .map(|(id, kind)| (id.to_owned(), kind))
            .collect(),
        available,
        blocked: blocked
            .into_iter()
            .chain(disabled.into_iter().map(str::to_owned))
            .chain(unavailable_recruits.iter().cloned())
            .collect(),
        unavailable_recruits,
        studies: rules
            .as_ref()
            .filter(|r| r.mechanics.patent.is_some())
            .map_or_else(Vec::new, |r| {
                super::study::offers(world, view, &r.mechanics)
            }),
        standard_age: rules
            .as_ref()
            .filter(|r| r.mechanics.fortification.is_some() && r.mechanics.age_progress.is_none())
            .and_then(|_| super::study::standard_age(world, view)),
        mechanics: mechanics::hud(world, owner),
        rules: rules
            .as_ref()
            .map(|rules| Arc::new(rules.mechanics.clone())),
        livestock_costs,
        reservable_livestock,
        open_slaughter_sites,
        idle_workers,
        stopped_workers,
    })
}

pub(super) fn tagged(def: &EntityDef, name: &str) -> bool {
    def.tags.iter().any(|tag| tag == name)
}
