use super::{Definitions, DoctrineCatalog, age_rank, has_tag, resolve_civ_doctrine};
use crate::content::ContentRegistry;
use crate::engine::PlayerView;
use empire_contracts::generated::{
    AbilityDef, AgeDef, CivAIProfile, CivilizationDef, EconomicPolicyDef, EntityDef,
    EntityDefFootprintPlacementRule, EntityKind, ImperialDoctrineDef, ProsperityTierDef,
    RoyalEdictDef, TechDef,
};
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};

/// Public content shared across seats. Effective stats and researched
/// technology enter independently through each seat's PlayerView.
pub struct AiCatalog {
    pub entities: Definitions,
    pub technologies: Vec<TechDef>,
    pub doctrines: Vec<ImperialDoctrineDef>,
    pub ages: Vec<AgeDef>,
    pub abilities: Vec<AbilityDef>,
    pub edicts: Vec<RoyalEdictDef>,
    pub policies: Vec<EconomicPolicyDef>,
    pub prosperity_tiers: Vec<ProsperityTierDef>,
    nations: BTreeMap<String, NationRules>,
}

pub struct NationRules {
    pub civilization: CivilizationDef,
    pub profile: CivAIProfile,
    pub disabled_entities: BTreeSet<String>,
    pub disabled_technologies: BTreeSet<String>,
    pub unique_units: BTreeSet<String>,
    pub unique_buildings: BTreeSet<String>,
    pub unique_technologies: BTreeSet<String>,
}

impl AiCatalog {
    pub fn from_registry(registry: &ContentRegistry) -> Result<Self, serde_json::Error> {
        let entities = registry.gameplay_entities()?;
        let technologies = definitions(registry, "techs")?;
        let doctrines = definitions(registry, "doctrines")?;
        let civilizations: Vec<CivilizationDef> = definitions(registry, "civilizations")?;
        let mut nations = BTreeMap::new();
        for civ in &civilizations {
            let profile = resolve_civ_doctrine(
                civ,
                DoctrineCatalog {
                    entities: &entities,
                    techs: &technologies,
                    doctrines: &doctrines,
                },
            );
            nations.insert(
                civ.id.clone(),
                NationRules::new(civ, &civilizations, profile),
            );
        }
        Ok(Self {
            entities: entities
                .into_iter()
                .map(|def| (def.id.clone(), def))
                .collect(),
            technologies,
            doctrines,
            ages: definitions(registry, "ages")?,
            abilities: definitions(registry, "abilities")?,
            edicts: definitions(registry, "edicts")?,
            policies: definitions(registry, "economicPolicies")?,
            prosperity_tiers: definitions(registry, "prosperityTiers")?,
            nations,
        })
    }

    pub fn nation(&self, id: &str) -> Option<&NationRules> {
        self.nations.get(id)
    }

    pub fn buildable<'view>(
        &self,
        view: &'view PlayerView,
        include_naval: bool,
    ) -> Vec<&'view EntityDef> {
        let disabled = self
            .nation(&view.civ_id)
            .map(|nation| &nation.disabled_entities);
        let rank = age_rank(view.age);
        let mut buildings: Vec<_> = view
            .resolved_defs
            .values()
            .filter(|def| {
                def.kind == EntityKind::Building
                    && def.cost.is_some()
                    && def.is_trade_waystation != Some(true)
                    && disabled.is_none_or(|ids| !ids.contains(&def.id))
                    && !has_tag(def, "age_landmark")
                    && !has_tag(def, "neutral_objective")
                    && age_rank(def.age) <= rank
                    && (include_naval || !naval_building(def))
            })
            .collect();
        buildings.sort_by(|a, b| a.id.encode_utf16().cmp(b.id.encode_utf16()));
        buildings
    }

    pub fn researchable<'a>(&'a self, view: &'a PlayerView) -> impl Iterator<Item = &'a TechDef> {
        let blocked = self.nation(&view.civ_id).map(|n| &n.disabled_technologies);
        let age = age_rank(view.age);
        self.technologies.iter().filter(move |tech| {
            blocked.is_none_or(|ids| !ids.contains(&tech.id)) && age_rank(tech.age) <= age
        })
    }
}

impl NationRules {
    fn new(
        civ: &CivilizationDef,
        civilizations: &[CivilizationDef],
        profile: CivAIProfile,
    ) -> Self {
        let unique_units: BTreeSet<_> = unique_units(civ).cloned().collect();
        let unique_buildings: BTreeSet<_> = unique_buildings(civ).cloned().collect();
        let unique_technologies: BTreeSet<_> = civ.unique_tech_ids.iter().cloned().collect();
        let mut disabled_entities: BTreeSet<_> = civ.disabled_entity_ids.iter().cloned().collect();
        let mut disabled_technologies: BTreeSet<_> =
            civ.disabled_tech_ids.iter().cloned().collect();
        for other in civilizations {
            for id in std::iter::once(&other.unique_unit_id)
                .chain(other.extra_unique_unit_ids.iter().flatten())
            {
                if !unique_units.contains(id) {
                    disabled_entities.insert(id.clone());
                }
            }
            for id in other
                .unique_building_id
                .iter()
                .chain(other.extra_unique_building_ids.iter().flatten())
            {
                if !unique_buildings.contains(id) {
                    disabled_entities.insert(id.clone());
                }
            }
            for id in &other.unique_tech_ids {
                if !unique_technologies.contains(id) {
                    disabled_technologies.insert(id.clone());
                }
            }
        }
        Self {
            civilization: civ.clone(),
            profile,
            disabled_entities,
            disabled_technologies,
            unique_units,
            unique_buildings,
            unique_technologies,
        }
    }
}

pub fn naval_building(def: &EntityDef) -> bool {
    def.kind == EntityKind::Building
        && (has_tag(def, "naval")
            || has_tag(def, "dock")
            || matches!(
                def.footprint.placement_rule,
                Some(
                    EntityDefFootprintPlacementRule::Coastal
                        | EntityDefFootprintPlacementRule::ShoreLand
                )
            ))
}

fn unique_units(civ: &CivilizationDef) -> impl Iterator<Item = &String> {
    std::iter::once(&civ.unique_unit_id).chain(civ.extra_unique_unit_ids.iter().flatten())
}

fn unique_buildings(civ: &CivilizationDef) -> impl Iterator<Item = &String> {
    civ.unique_building_id
        .iter()
        .chain(civ.extra_unique_building_ids.iter().flatten())
}

fn definitions<T: for<'de> Deserialize<'de>>(
    registry: &ContentRegistry,
    table: &str,
) -> Result<Vec<T>, serde_json::Error> {
    registry
        .table(table)
        .unwrap_or_default()
        .iter()
        .map(T::deserialize)
        .collect()
}
