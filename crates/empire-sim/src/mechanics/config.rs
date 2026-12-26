use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{CivMechanics, LivestockCost, ReplayPlayer};
use serde::Deserialize;
use serde_json::Value;

use crate::{content::ContentRegistry, engine::EngineError};

use super::Mechanics;

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SeatRules {
    pub mechanics: CivMechanics,
    #[serde(default)]
    pub disabled_entities: BTreeSet<String>,
    #[serde(default)]
    pub exclusive_entities: BTreeSet<String>,
    #[serde(default)]
    pub livestock_costs: BTreeMap<String, LivestockCost>,
}

/// Per input registry, not per process. Never share match state or player bindings.
#[derive(Debug)]
pub(crate) struct DesktopPack {
    registry: Arc<ContentRegistry>,
    civilizations: BTreeMap<String, Arc<SeatRules>>,
    exclusive: BTreeMap<String, String>,
}
pub(crate) type DesktopCache = std::sync::OnceLock<Result<Option<Arc<DesktopPack>>, String>>;

fn prepare(registry: &ContentRegistry) -> Result<Option<Arc<DesktopPack>>, EngineError> {
    let bundled;
    let pack = match registry.desktop_source.as_deref() {
        Some(trial) => trial,
        None => {
            bundled = ContentRegistry::bundled_desktop_pack()?;
            &bundled
        }
    };
    let locate = |triggers: &[Value]| {
        triggers
            .iter()
            .flat_map(|trigger| trigger["actions"].as_array().into_iter().flatten())
            .find(|action| action["type"] == "civilization_mechanics")
            .map(|action| action["params"].clone())
    };
    let Some(params) = locate(registry.table("triggers").unwrap_or_default())
        .or_else(|| locate(pack["triggers"].as_array().map_or(&[], Vec::as_slice)))
    else {
        return Ok(None);
    };
    let civilizations: BTreeMap<_, _> =
        BTreeMap::<String, SeatRules>::deserialize(&params["civilizations"])?
            .into_iter()
            .map(|(id, rules)| (id, Arc::new(rules)))
            .collect();
    for (id, rules) in &civilizations {
        super::ward::validate(&rules.mechanics)
            .map_err(|why| EngineError(format!("{id}: {why}")))?;
        super::mercenary::validate(&rules.mechanics)
            .map_err(|why| EngineError(format!("{id}: {why}")))?;
        super::fame::validate(&rules.mechanics)
            .map_err(|why| EngineError(format!("{id}: {why}")))?;
        super::temple::validate(&rules.mechanics)
            .map_err(|why| EngineError(format!("{id}: {why}")))?;
        super::subvert::validate(&rules.mechanics)
            .and_then(|()| super::fortification::validate(&rules.mechanics))
            .and_then(|()| super::network::validate_service(&rules.mechanics))
            .map_err(|why| EngineError(format!("{id}: {why}")))?;
        super::chain::validate(&rules.mechanics)
            .map_err(|why| EngineError(format!("{id}: {why}")))?;
        let mut ages = BTreeSet::new();
        if let Some(progress) = &rules.mechanics.age_progress {
            for stage in &progress.transitions {
                let mut sources = BTreeSet::new();
                let maximum = stage
                    .sources
                    .iter()
                    .map(|source| i64::from(source.max_points))
                    .sum::<i64>();
                if !ages.insert(stage.target_age as u8)
                    || stage.threshold <= 0
                    || maximum < i64::from(stage.threshold)
                    || maximum > i64::from(i32::MAX)
                    || stage
                        .sources
                        .iter()
                        .any(|source| source.max_points <= 0 || !sources.insert(source.kind as u8))
                {
                    return Err(EngineError(format!("{id} has invalid age progress")));
                }
            }
        }
    }
    let registry = Arc::new(registry.with_desktop_overlays(pack)?);
    let exclusive = civilizations
        .iter()
        .flat_map(|(civ, rules)| {
            rules
                .exclusive_entities
                .iter()
                .map(|id| (id.clone(), civ.clone()))
        })
        .collect();
    Ok(Some(Arc::new(DesktopPack {
        registry,
        civilizations,
        exclusive,
    })))
}

impl ContentRegistry {
    pub(crate) fn desktop_pack(&self) -> Result<Option<&Arc<DesktopPack>>, EngineError> {
        self.desktop
            .get_or_init(|| prepare(self).map_err(|e| e.0))
            .as_ref()
            .map(Option::as_ref)
            .map_err(|why| EngineError(why.clone()))
    }
}

pub(crate) fn load(
    registry: Arc<ContentRegistry>,
    players: &[ReplayPlayer],
) -> Result<(Arc<ContentRegistry>, Option<Mechanics>), EngineError> {
    let Some(prepared) = registry.desktop_pack()? else {
        return Ok((registry, None));
    };
    let seats: BTreeMap<i32, Arc<SeatRules>> = players
        .iter()
        .filter_map(|player| {
            prepared
                .civilizations
                .get(&player.civ_id)
                .map(|rules| (player.player_id, Arc::clone(rules)))
        })
        .collect();
    let registry = Arc::clone(&prepared.registry);
    for seat in seats.values() {
        super::district::validate(&seat.mechanics, &registry)
            .map_err(|why| EngineError(why.to_owned()))?;
        super::chain::validate_references(&registry, &seat.mechanics).map_err(EngineError)?;
        super::temple::validate_references(&registry, &seat.mechanics).map_err(EngineError)?;
        if let Some(rule) = &seat.mechanics.mercenary {
            super::mercenary::validate_references(&registry, rule).map_err(EngineError)?;
        }
    }
    Ok((
        registry,
        Some(Mechanics {
            seats: crate::engine::IdRows::from_map(seats),
            exclusive: prepared.exclusive.clone(),
            plunder: BTreeMap::new(),
            raids: BTreeMap::new(),
            tithes: BTreeMap::new(),
            pastures: BTreeMap::new(),
            slaughter: BTreeMap::new(),
            livestock_orders: BTreeMap::new(),
            packed: BTreeMap::new(),
            patrols: BTreeMap::new(),
            mercenary_sales: BTreeMap::new(),
            fame: Default::default(),
            veterans: Default::default(),
            landings: Default::default(),
            captives: Default::default(),
            capture_totals: Default::default(),
            temple_projects: Default::default(),
            temple_levels: Default::default(),
            subversion: Default::default(),
            districts: Default::default(),
            chain: Default::default(),
            rail: Default::default(),
            patent: Default::default(),
            district_layout: None,
            network_layout: None,
        }),
    ))
}
