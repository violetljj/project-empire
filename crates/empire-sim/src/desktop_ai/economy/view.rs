use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{
    DesktopHudMechanics, EntityDef, EntityKind, LivestockCost, ResourceType,
};

use crate::{
    economy::residents::{CityEntityView, CityPlayerView},
    engine::{PlayerView, World},
    mechanics,
};

#[derive(Clone, Debug)]
pub(crate) struct CityView {
    pub city: CityPlayerView,
    pub places: BTreeMap<u32, CityEntityView>,
    pub workplaces: BTreeMap<String, ResourceType>,
    pub available: BTreeSet<String>,
    pub mechanics: Option<DesktopHudMechanics>,
    pub rules: Option<Arc<empire_contracts::generated::CivMechanics>>,
    pub livestock_costs: BTreeMap<String, LivestockCost>,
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
    let places = view
        .own_entities
        .iter()
        .filter_map(|e| {
            let info = residents.entity_view(e.id);
            (info.workers.is_some() || info.house_tier.is_some()).then_some((e.id, info))
        })
        .collect();
    let rules = mechanics::civilization_rules(world, owner);
    Some(CityView {
        city: residents.player_view(owner),
        places,
        workplaces: residents
            .workplace_kinds()
            .map(|(id, kind)| (id.to_owned(), kind))
            .collect(),
        available,
        mechanics: mechanics::hud(world, owner),
        rules: rules
            .as_ref()
            .map(|rules| Arc::new(rules.mechanics.clone())),
        livestock_costs: rules.map_or_else(BTreeMap::new, |rules| rules.livestock_costs.clone()),
    })
}

pub(super) fn tagged(def: &EntityDef, name: &str) -> bool {
    def.tags.iter().any(|tag| tag == name)
}
