use std::collections::BTreeMap;

use empire_contracts::generated::{EntityDef, ResourceType, WorkPriority};
use serde::Deserialize;
use serde_json::Value;

use crate::{content::ContentRegistry, engine::EngineError};

const BUNDLED_PACK: &[u8] =
    include_bytes!("../../../../../packages/data/src/packs/desktop/content.json");

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct ResidentRules {
    pub resident_def_id: String,
    pub militia_def_id: String,
    pub house_tag: String,
    pub company_housing_tag: Option<String>,
    pub town_center_tag: String,
    pub market_tag: String,
    pub protection_tags: Vec<String>,
    pub storage_tags: Vec<String>,
    pub repair_tag: String,
    pub threat_tag: String,
    pub food_threshold: i32,
    pub market_radius_milli: i32,
    pub protection_radius_milli: i32,
    pub threat_radius_milli: i32,
    pub shelter_search_radius_milli: i32,
    pub shelter_release_radius_milli: Option<i32>,
    pub shelter_scan_ticks: u32,
    pub shelter_calm_ticks: u32,
    pub settlement_scan_ticks: u32,
    #[serde(default = "default_max_builders_per_foundation")]
    pub max_builders_per_foundation: usize,
    pub idle_walk: Option<IdleWalkRule>,
    pub birth_pacing: Option<BirthPacingRule>,
    pub tax_interval_ticks: u32,
    pub tiers: [ResidenceTier; 3],
    pub prosperity: ProsperityRule,
    pub adjacent_bonus_permille: i32,
    pub retry_route_ticks: u32,
    pub workplaces: BTreeMap<String, WorkplaceRule>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct BirthPacingRule {
    pub reserve: i32,
    // Absent on older/custom rules: only their original pacing applies.
    pub jobs_per_helper: Option<i32>,
    pub calm_ticks: u32,
    pub slowdowns: Vec<BirthSlowdown>,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct BirthSlowdown {
    pub surplus: i32,
    pub factor_permille: u32,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct IdleWalkRule {
    pub radius_tiles: i32,
    pub rest_min_ticks: u32,
    pub rest_max_ticks: u32,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct ResidenceTier {
    pub capacity: i32,
    pub birth_interval_ticks: u32,
    /// Satisfied ticks to advance from this tier. Unused at the final tier.
    pub upgrade_ticks: u32,
    pub required_needs: i32,
    pub tax_gold: i32,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct ProsperityRule {
    pub tier_weight: i32,
    pub needs_weight: i32,
    pub population_weight: i32,
    pub target_population: i32,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct WorkplaceRule {
    pub slots: i32,
    pub max_slots: i32,
    pub priority: WorkPriority,
    pub resource: ResourceType,
    pub batch_ticks: u32,
    pub batch_amount: i32,
}

impl ResidentRules {
    pub(super) fn release_radius(&self) -> i32 {
        self.shelter_release_radius_milli
            .map_or(self.shelter_search_radius_milli, |radius| {
                radius.max(self.threat_radius_milli)
            })
    }

    pub fn from_registry(registry: &ContentRegistry) -> Result<Self, EngineError> {
        let bundled;
        let triggers = registry.table("triggers").unwrap_or_default();
        let params = if let Some(params) = resident_params(triggers) {
            params
        } else {
            // A desktop_v1 session can start from the client's packaged legacy map registry.
            bundled = serde_json::from_slice::<Value>(BUNDLED_PACK)?;
            resident_params(bundled["triggers"].as_array().map_or(&[], Vec::as_slice))
                .ok_or_else(|| EngineError("desktop pack has no resident_economy action".into()))?
        };
        let rules = Self::deserialize(params)?;
        rules.validate(registry)?;
        Ok(rules)
    }

    pub fn workplace(&self, def: &EntityDef) -> Option<&WorkplaceRule> {
        self.workplaces.get(&def.id)
    }

    fn validate(&self, registry: &ContentRegistry) -> Result<(), EngineError> {
        for id in [&self.resident_def_id, &self.militia_def_id]
            .into_iter()
            .chain(self.workplaces.keys())
        {
            if registry.find_entity(id).is_none() {
                return Err(EngineError(format!(
                    "resident economy references unknown entity {id}"
                )));
            }
        }
        let weights = [
            self.prosperity.tier_weight,
            self.prosperity.needs_weight,
            self.prosperity.population_weight,
        ];
        if weights.iter().any(|&weight| weight < 0)
            || weights.into_iter().map(i64::from).sum::<i64>() != 1000
        {
            return Err(EngineError(
                "resident prosperity weights must be nonnegative and sum to 1000".into(),
            ));
        }
        let ranges = [
            self.market_radius_milli,
            self.protection_radius_milli,
            self.threat_radius_milli,
            self.shelter_search_radius_milli,
            self.shelter_release_radius_milli.unwrap_or_default(),
        ];
        if ranges.iter().any(|&radius| radius < 0)
            || self.food_threshold < 0
            || self.adjacent_bonus_permille < 0
        {
            return Err(EngineError(
                "resident radii, food threshold and adjacent bonus must be nonnegative".into(),
            ));
        }
        if self.settlement_scan_ticks == 0
            || self.idle_walk.is_some_and(|rule| {
                rule.radius_tiles <= 0
                    || rule.rest_min_ticks == 0
                    || rule.rest_max_ticks < rule.rest_min_ticks
            })
            || self.shelter_scan_ticks == 0
            || self.tax_interval_ticks == 0
            || self.retry_route_ticks == 0
            || self.prosperity.target_population <= 0
            || self.tiers.iter().any(|tier| {
                tier.capacity <= 0
                    || tier.birth_interval_ticks == 0
                    || tier.tax_gold < 0
                    || !(1..=3).contains(&tier.required_needs)
            })
        {
            return Err(EngineError(
                "resident economy has invalid intervals, taxes, needs or population capacity"
                    .into(),
            ));
        }
        if self.max_builders_per_foundation == 0 {
            return Err(EngineError(
                "resident foundations require at least one builder slot".into(),
            ));
        }
        if let Some(pacing) = &self.birth_pacing
            && (pacing.reserve < 0
                || pacing.jobs_per_helper.is_some_and(|n| n <= 0)
                || pacing.calm_ticks == 0
                || pacing
                    .slowdowns
                    .iter()
                    .any(|tier| tier.surplus <= pacing.reserve || tier.factor_permille <= 1000)
                || pacing.slowdowns.windows(2).any(|pair| {
                    pair[0].surplus >= pair[1].surplus
                        || pair[0].factor_permille > pair[1].factor_permille
                }))
        {
            return Err(EngineError(
                "resident birth pacing has invalid or unordered thresholds".into(),
            ));
        }
        for (id, rule) in &self.workplaces {
            if !(0..=rule.max_slots).contains(&rule.slots)
                || rule.batch_ticks == 0
                || rule.batch_amount <= 0
            {
                return Err(EngineError(format!(
                    "invalid workplace slots or production batch for {id}"
                )));
            }
        }
        Ok(())
    }
}

fn default_max_builders_per_foundation() -> usize {
    3
}

fn resident_params(triggers: &[Value]) -> Option<&Value> {
    triggers
        .iter()
        .rev()
        .filter(|trigger| trigger["event"] == "onTick" && trigger["enabled"] != false)
        .filter_map(|trigger| trigger["actions"].as_array())
        .flatten()
        .find(|action| action["type"] == "resident_economy")
        .map(|action| &action["params"])
}

#[test]
fn older_resident_rules_still_use_the_search_radius_for_release() {
    let pack: Value = serde_json::from_slice(BUNDLED_PACK).unwrap();
    let mut params = resident_params(pack["triggers"].as_array().unwrap())
        .unwrap()
        .clone();
    params
        .as_object_mut()
        .unwrap()
        .remove("shelterReleaseRadiusMilli");
    let rules = ResidentRules::deserialize(&params).unwrap();
    assert!(rules.shelter_release_radius_milli.is_none());
    assert_eq!(rules.release_radius(), rules.shelter_search_radius_milli);
}
