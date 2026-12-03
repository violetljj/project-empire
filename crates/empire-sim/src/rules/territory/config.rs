use crate::{content::ContentRegistry, engine::EngineError, math::StateHasher};
use serde::Deserialize;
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

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(in crate::rules) struct TerritoryConfig {
    pub capture_ticks: u32,
    pub capture_radius_tiles: i32,
    pub region_loss_weariness: i32,
    pub tribute_gold: i32,
    pub tribute_interval_ticks: u32,
    pub(super) hegemony: Option<HegemonyThresholds>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct HegemonyThresholds {
    pub economy: Option<EconomicThreshold>,
    pub min_region_permille: Option<i32>,
    pub diplomatic_hold_ticks: Option<i32>,
}

#[derive(Debug, Deserialize)]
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
        let config = Self::deserialize(params)?;
        if config.capture_ticks == 0
            || !(1..=256).contains(&config.capture_radius_tiles)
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
    }
}
