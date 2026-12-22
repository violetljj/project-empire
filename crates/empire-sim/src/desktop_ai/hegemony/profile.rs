use std::{collections::BTreeMap, sync::OnceLock};

use empire_contracts::generated::{ResourceBundle, SIM_TPS};
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::desktop_ai::Persona;
use crate::{content::ContentRegistry, engine::EngineError};

const PACK: &[u8] = include_bytes!("../../../../../packages/data/src/packs/desktop/content.json");

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) enum Route {
    Economy,
    Diplomacy,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Personality {
    pub route: Route,
    pub lead_permille: i32,
    pub war_lead_permille: i32,
    pub stalemate_ticks: u32,
    pub mobilize_ticks: u32,
    pub caravans: u8,
    pub campaign_units: u8,
}

impl Personality {
    pub(super) fn styled(self, persona: Persona) -> Self {
        let (route, lead_permille, war_lead_permille, stale, mobilize, caravans, campaign_units) =
            match persona {
                Persona::Native => return self,
                Persona::Merchant => (Route::Diplomacy, 105, 150, 6, 5, 5, 14),
                Persona::Sentinel => (Route::Diplomacy, 150, 225, 9, 11, 4, 14),
                Persona::Aggressor => (Route::Diplomacy, 60, 50, 5, 4, 3, 20),
            };
        Self {
            route,
            lead_permille,
            war_lead_permille,
            stalemate_ticks: stale * 60 * SIM_TPS,
            mobilize_ticks: mobilize * 60 * SIM_TPS,
            caravans,
            campaign_units,
        }
    }
}

#[derive(Default)]
pub(in crate::desktop_ai::coordinator) struct Profiles {
    default: Option<Personality>,
    civilizations: BTreeMap<String, Personality>,
    pub(super) market_age_cost: Option<ResourceBundle>,
}

impl Profiles {
    pub fn load(registry: &ContentRegistry) -> Result<Self, EngineError> {
        let mut profiles = registry
            .table("triggers")
            .and_then(params)
            .map_or_else(|| Ok(Self::default()), Self::read)?;
        profiles.market_age_cost = registry
            .table("ages")
            .and_then(|ages| ages.iter().find(|age| age["id"] == "feudal"))
            .and_then(|age| ResourceBundle::deserialize(&age["advanceCost"]).ok());
        Ok(profiles)
    }

    pub(super) fn for_civilization(&self, id: &str) -> Personality {
        self.civilizations
            .get(id)
            .copied()
            .or(self.default)
            .unwrap_or_else(|| {
                let bundled = Self::bundled();
                bundled
                    .civilizations
                    .get(id)
                    .copied()
                    .or(bundled.default)
                    .expect("bundled hegemony default")
            })
    }

    fn bundled() -> &'static Self {
        static BUNDLED: OnceLock<Profiles> = OnceLock::new();
        BUNDLED.get_or_init(|| {
            let pack: Value = serde_json::from_slice(PACK).expect("bundled desktop pack");
            let triggers = pack["triggers"]
                .as_array()
                .expect("bundled desktop triggers");
            Self::read(params(triggers).expect("bundled desktop personalities"))
                .expect("bundled desktop hegemony personalities")
        })
    }

    fn read(value: &Value) -> Result<Self, EngineError> {
        let read = |profile: &Value| -> Result<Option<Personality>, EngineError> {
            if profile.is_null() {
                return Ok(None);
            }
            let rules = Personality::deserialize(profile)?;
            if !(0..=1000).contains(&rules.war_lead_permille)
                || !(0..=1000).contains(&rules.lead_permille)
                || rules.stalemate_ticks == 0
                || !(1..=20).contains(&rules.caravans)
                || rules.campaign_units == 0
            {
                return Err(EngineError(
                    "invalid desktop AI hegemony personality".into(),
                ));
            }
            Ok(Some(rules))
        };
        let mut profiles = Self {
            default: read(&value["default"])?,
            ..Self::default()
        };
        if let Some(civilizations) = value["civilizations"].as_object() {
            for (id, profile) in civilizations {
                if let Some(rules) = read(profile)? {
                    profiles.civilizations.insert(id.clone(), rules);
                }
            }
        }
        Ok(profiles)
    }
}

fn params(triggers: &[Value]) -> Option<&Value> {
    triggers
        .iter()
        .rev()
        .filter(|trigger| trigger["event"] == "onTick" && trigger["enabled"] != false)
        .filter_map(|trigger| trigger["actions"].as_array())
        .flatten()
        .find(|action| action["type"] == "desktop_ai_hegemony")
        .map(|action| &action["params"])
}
