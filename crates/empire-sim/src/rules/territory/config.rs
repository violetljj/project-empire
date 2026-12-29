use crate::{content::ContentRegistry, engine::EngineError, math::StateHasher};
use serde::{Deserialize, Serialize};
use serde_json::Value;

const DESKTOP_PACK: &[u8] =
    include_bytes!("../../../../../packages/data/src/packs/desktop/content.json");

fn params(triggers: &[Value]) -> Option<&Value> {
    triggers
        .iter()
        .rev()
        .filter(|trigger| trigger["event"] == "onTick" && trigger["enabled"] != false)
        .filter_map(|trigger| trigger["actions"].as_array())
        .flatten()
        .find(|action| action["type"] == "limited_war")
        .map(|action| &action["params"])
}

pub(crate) fn limited_war_params(registry: &ContentRegistry) -> Option<Value> {
    if let Some(value) = params(registry.table("triggers").unwrap_or_default()) {
        return Some(value.clone());
    }
    let bundled: Value = serde_json::from_slice(DESKTOP_PACK).ok()?;
    params(bundled["triggers"].as_array()?).cloned()
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub(in crate::rules) struct TerritoryConfig {
    #[serde(default)]
    pub inward_muster: bool,
    pub capture_ticks: u32,
    pub capture_radius_tiles: i32,
    pub wild_guard_radius_tiles: Option<i32>,
    pub region_loss_weariness: i32,
    pub tribute_gold: i32,
    pub tribute_interval_ticks: u32,
    pub(super) hegemony: Option<HegemonyThresholds>,
    #[serde(flatten)]
    pub(super) occupation: OccupationRules,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(default, rename_all = "camelCase")]
pub(crate) struct OccupationRules {
    pub reclaim_permille: i32,
    pub occupied_value_permille: i32,
    pub reinforce_owned_region_only: bool,
    pub expedition_weariness_per_pop: i32,
    pub expedition_weariness_cap: i32,
    pub occupied_cession_cost_permille: Option<i32>,
}

impl Default for OccupationRules {
    fn default() -> Self {
        Self {
            reclaim_permille: 0,
            occupied_value_permille: 1000,
            reinforce_owned_region_only: false,
            expedition_weariness_per_pop: 0,
            expedition_weariness_cap: 0,
            occupied_cession_cost_permille: None,
        }
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct HegemonyThresholds {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub battle: Option<super::hegemony::BattleRule>,
    pub economy: Option<EconomicThreshold>,
    pub min_region_permille: Option<i32>,
    pub diplomatic_hold_ticks: Option<i32>,
    /// When absent, scenarios keep the original consecutive-hold rule.
    pub diplomatic_lead_decay: Option<i32>,
    /// Late councils hear twice as much evidence per tick of an actual lead.
    pub diplomatic_council_tick: Option<u32>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct EconomicThreshold {
    pub min_guarded_trade_routes: i32,
    pub min_wealth: i32,
    pub hold_ticks: i32,
}

impl TerritoryConfig {
    pub fn load(registry: &ContentRegistry, map_template: &str) -> Result<Self, EngineError> {
        let value = limited_war_params(registry)
            .ok_or_else(|| EngineError("desktop pack must define limited_war".into()))?;
        let params = value["maps"][map_template]
            .get("limitedWar")
            .unwrap_or(&value);
        let mut config = Self::deserialize(params)?;
        if let Some(radius) = value["maps"][map_template].get("wildGuardRadiusTiles") {
            config.wild_guard_radius_tiles = Some(i32::deserialize(radius)?);
        }
        config.validate()
    }

    pub(super) fn validate(self) -> Result<Self, EngineError> {
        let config = self;
        if config.capture_ticks == 0
            || !(0..=1000).contains(&config.occupation.reclaim_permille)
            || !(0..=1000).contains(&config.occupation.occupied_value_permille)
            || config.occupation.expedition_weariness_per_pop < 0
            || !(0..=100).contains(&config.occupation.expedition_weariness_cap)
            || config
                .occupation
                .occupied_cession_cost_permille
                .is_some_and(|n| !(0..=1000).contains(&n))
            || !(1..=256).contains(&config.capture_radius_tiles)
            || config
                .wild_guard_radius_tiles
                .is_some_and(|r| !(config.capture_radius_tiles..=256).contains(&r))
            || !(1..=100).contains(&config.region_loss_weariness)
            || config.tribute_gold <= 0
            || !(1..=i32::MAX as u32).contains(&config.tribute_interval_ticks)
            || config.hegemony.as_ref().is_some_and(|hegemony| {
                hegemony
                    .min_region_permille
                    .is_some_and(|n| !(1..=1000).contains(&n))
                    || hegemony.diplomatic_hold_ticks.is_some_and(|n| n <= 0)
                    || (hegemony.diplomatic_hold_ticks.is_some()
                        && hegemony.min_region_permille.is_none())
                    || hegemony
                        .diplomatic_lead_decay
                        .is_some_and(|rate| rate < 1 || hegemony.diplomatic_hold_ticks.is_none())
                    || hegemony.diplomatic_council_tick.is_some_and(|at| {
                        at == 0 || at > i32::MAX as u32 || hegemony.diplomatic_lead_decay.is_none()
                    })
                    || hegemony
                        .battle
                        .is_some_and(|b| !b.valid() || hegemony.diplomatic_lead_decay.is_none())
                    || hegemony.economy.as_ref().is_some_and(|e| {
                        e.min_guarded_trade_routes <= 0 || e.min_wealth <= 0 || e.hold_ticks <= 0
                    })
            })
        {
            return Err(EngineError("invalid limited_war parameters".into()));
        }
        Ok(config)
    }

    pub fn write_hash(&self, hash: &mut StateHasher) {
        if self.inward_muster {
            hash.write_string("inward_muster");
        }
        if let Some(radius) = self.wild_guard_radius_tiles {
            hash.write_string("wild_guard_radius");
            hash.write_int(radius);
        }
        let thresholds = self.hegemony.as_ref();
        let economic = thresholds.and_then(|h| h.economy.as_ref());
        for value in [
            self.capture_ticks as i32,
            self.capture_radius_tiles,
            self.region_loss_weariness,
            self.tribute_gold,
            self.tribute_interval_ticks as i32,
            thresholds.and_then(|h| h.min_region_permille).unwrap_or(0),
            thresholds
                .and_then(|h| h.diplomatic_hold_ticks)
                .unwrap_or(0),
            economic.map_or(0, |e| e.min_guarded_trade_routes),
            economic.map_or(0, |e| e.min_wealth),
            economic.map_or(0, |e| e.hold_ticks),
        ] {
            hash.write_int(value);
        }
        if let Some(rate) = thresholds.and_then(|h| h.diplomatic_lead_decay) {
            hash.write_string("diplomatic_lead_decay");
            hash.write_int(rate);
        }
        if let Some(at) = thresholds.and_then(|h| h.diplomatic_council_tick) {
            hash.write_string("diplomatic_council_tick");
            hash.write_int(at as i32);
        }
        if let Some(battle) = thresholds.and_then(|t| t.battle) {
            battle.hash(hash);
        }
        let rules = &self.occupation;
        if rules != &OccupationRules::default() {
            hash.write_string("occupation_rules");
            for value in [
                rules.reclaim_permille,
                rules.occupied_value_permille,
                i32::from(rules.reinforce_owned_region_only),
                rules.expedition_weariness_per_pop,
                rules.expedition_weariness_cap,
                rules.occupied_cession_cost_permille.unwrap_or(-1),
            ] {
                hash.write_int(value);
            }
        }
    }
}

impl super::Territory {
    pub(crate) fn restore_profile(
        &mut self,
        registry: &ContentRegistry,
        template: &str,
        version: &str,
    ) -> Result<bool, EngineError> {
        let Some(pack) = limited_war_params(registry) else {
            return Ok(false);
        };
        let local = pack["maps"][template].get("limitedWar").unwrap_or(&pack);
        let Some(changes) = local["snapshotOverrides"][version].as_object() else {
            return Ok(false);
        };
        // Local maps with their own limitedWar (e.g. the four-second demo)
        // never inherit a historical override intended for standard play.
        let mut rules = serde_json::to_value(&self.config)?;
        for (name, delta) in changes {
            let field = &mut rules[name];
            if let (Some(row), Some(patch)) = (field.as_object_mut(), delta.as_object()) {
                row.extend(patch.clone());
            } else {
                field.clone_from(delta);
            }
        }
        self.config = TerritoryConfig::deserialize(rules)?.validate()?;
        Ok(true)
    }
}
