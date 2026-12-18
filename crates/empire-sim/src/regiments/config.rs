use empire_contracts::generated::{
    EntityDef, EntityKind, RegimentArchetype, RegimentDef, ResourceBundle,
};
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeSet;

use crate::{content::ContentRegistry, engine::EngineError};

const BUNDLED_PACK: &[u8] =
    include_bytes!("../../../../packages/data/src/packs/desktop/content.json");

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RegimentRules {
    profiles: [ArchetypeRule; 4],
    pub reinforce_radius_milli: i32,
    pub reinforce_tags: Vec<String>,
    pub spawn_search_radius_tiles: i32,
    pub charge_block_ticks: u32,
    pub(super) cohesion: Option<super::cohesion::Doctrine>,
    pub brace_angle_milli_deg: i32,
    pub brace_reach_milli: i32,
    pub blocked_strength_permille: i32,
    pub forecast_even_permille: i32,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ArchetypeRule {
    pub def_id: String,
    pub archetype: RegimentArchetype,
    pub regiment: RegimentDef,
    pub member_cost: ResourceBundle,
    pub reinforce_cost: ResourceBundle,
    pub spacing_milli: i32,
    counters: CounterTable,
}

#[derive(Clone, Debug, Deserialize)]
struct CounterTable {
    spear: i32,
    archer: i32,
    light_cavalry: i32,
    heavy_cavalry: i32,
}

impl CounterTable {
    fn against(&self, enemy: RegimentArchetype) -> i32 {
        match enemy {
            RegimentArchetype::Spear => self.spear,
            RegimentArchetype::Archer => self.archer,
            RegimentArchetype::LightCavalry => self.light_cavalry,
            RegimentArchetype::HeavyCavalry => self.heavy_cavalry,
        }
    }
}

fn doctrine(triggers: &[Value]) -> Option<&Value> {
    triggers
        .iter()
        .rev()
        .filter(|trigger| trigger["event"] == "onTick" && trigger["enabled"] != false)
        .filter_map(|trigger| trigger["actions"].as_array())
        .flatten()
        .find(|action| action["type"] == "regiment_doctrine")
        .map(|action| &action["params"])
}

fn cost_value(cost: &ResourceBundle) -> Option<i32> {
    [cost.food, cost.wood, cost.gold, cost.stone]
        .into_iter()
        .try_fold(0_i32, |sum, amount| {
            sum.checked_add(amount).filter(|_| amount >= 0)
        })
}

impl RegimentRules {
    pub fn from_registry(registry: &ContentRegistry) -> Result<Self, EngineError> {
        let bundled;
        let params = if let Some(params) = doctrine(registry.table("triggers").unwrap_or_default())
        {
            params
        } else {
            bundled = serde_json::from_slice::<Value>(BUNDLED_PACK)?;
            doctrine(bundled["triggers"].as_array().map_or(&[], Vec::as_slice))
                .ok_or_else(|| EngineError("desktop pack has no regiment_doctrine".into()))?
        };
        let rules = Self::deserialize(params)?;
        rules.validate()?;
        Ok(rules)
    }

    /// Complete unannotated base-pack definitions for the built-in desktop match.
    /// A pack supplying explicit unit metadata retains its declared cost and formation.
    pub fn apply_defaults(&self, def: &mut EntityDef) {
        if def.kind == EntityKind::Unit
            && def.regiment.is_none()
            && def.archetype.is_none()
            && let Some(profile) = self.profiles.iter().find(|p| p.def_id == def.id)
        {
            def.regiment = Some(profile.regiment.clone());
            def.archetype = Some(profile.archetype);
            def.cost = Some(profile.member_cost.clone());
        }
    }

    pub fn profile(&self, archetype: RegimentArchetype) -> &ArchetypeRule {
        self.profiles
            .iter()
            .find(|row| row.archetype == archetype)
            .expect("validated regiment doctrine covers each archetype once")
    }

    pub fn counter_permille(
        &self,
        attacker: RegimentArchetype,
        defender: RegimentArchetype,
    ) -> i32 {
        self.profile(attacker).counters.against(defender)
    }

    pub fn member_value(&self, archetype: RegimentArchetype) -> i32 {
        cost_value(&self.profile(archetype).member_cost).expect("validated regiment member cost")
    }

    fn validate(&self) -> Result<(), EngineError> {
        if self.reinforce_radius_milli <= 0
            || self.reinforce_tags.is_empty()
            || self.spawn_search_radius_tiles < 0
            || self.charge_block_ticks == 0
            || self.cohesion.as_ref().is_some_and(|d| !d.valid())
            || !(0..=180_000).contains(&self.brace_angle_milli_deg)
            || self.brace_reach_milli <= 0
            || !(0..=1000).contains(&self.blocked_strength_permille)
            || !(0..1000).contains(&self.forecast_even_permille)
        {
            return Err(EngineError(
                "invalid regiment range, angle or forecast threshold".into(),
            ));
        }
        let mut identifiers = BTreeSet::new();
        let mut archetypes = BTreeSet::new();
        for row in &self.profiles {
            if row.def_id.is_empty()
                || !identifiers.insert(&row.def_id)
                || !archetypes.insert(row.archetype as u8)
            {
                return Err(EngineError(
                    "regiment doctrine must map four distinct units to four different archetypes"
                        .into(),
                ));
            }
            let price =
                cost_value(&row.member_cost).and_then(|unit| unit.checked_mul(row.regiment.size));
            let reinforce = cost_value(&row.reinforce_cost)
                .and_then(|member| member.checked_mul(row.regiment.size));
            if row.regiment.size <= 0
                || row.spacing_milli <= 0
                || price.is_none_or(|v| v <= 0)
                || reinforce.is_none_or(|v| v <= 0)
                || self
                    .profiles
                    .iter()
                    .any(|other| row.counters.against(other.archetype) <= 0)
                || row.counters.against(row.archetype) != 1000
            {
                return Err(EngineError(format!(
                    "invalid cost, size, spacing or counter table for {}",
                    row.def_id
                )));
            }
        }
        Ok(())
    }
}
