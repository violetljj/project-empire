use std::{collections::BTreeMap, sync::OnceLock};

use serde::Deserialize;
use serde_json::Value;

use crate::{content::ContentRegistry, engine::EngineError};

use super::{diplomacy, military};

const PACK: &[u8] = include_bytes!("../../../../packages/data/src/packs/desktop/content.json");

#[derive(Clone, Copy, Debug, Deserialize)]
pub(super) struct Profile {
    pub military: military::Personality,
    pub diplomacy: diplomacy::Personality,
}

#[derive(Debug, Deserialize)]
pub(super) struct Profiles {
    pub default: Profile,
    #[serde(default)]
    civilizations: BTreeMap<String, Profile>,
}

impl Profiles {
    pub(super) fn bundled() -> &'static Self {
        static BUNDLED: OnceLock<Profiles> = OnceLock::new();
        BUNDLED.get_or_init(|| {
            let pack: Value =
                serde_json::from_slice(PACK).expect("bundled desktop pack is valid JSON");
            let triggers = pack["triggers"]
                .as_array()
                .expect("bundled desktop triggers");
            Self::read(params(triggers).expect("bundled desktop AI personalities"))
                .expect("bundled desktop AI personality values")
        })
    }

    pub(super) fn registry_override(
        registry: &ContentRegistry,
    ) -> Result<Option<Self>, EngineError> {
        registry
            .table("triggers")
            .and_then(params)
            .map(Self::read)
            .transpose()
    }

    pub(super) fn for_civilization(&self, id: &str) -> Profile {
        self.civilizations.get(id).copied().unwrap_or(self.default)
    }

    fn read(value: &Value) -> Result<Self, EngineError> {
        let profiles = Self::deserialize(value)?;
        for (id, profile) in std::iter::once(("default", &profiles.default)).chain(
            profiles
                .civilizations
                .iter()
                .map(|(id, profile)| (id.as_str(), profile)),
        ) {
            if profile.military.aggression_permille > 1000
                || profile.military.retreat_threshold_permille > 1000
                || profile.military.guard_fraction_permille > 1000
                || profile.diplomacy.aggression_permille > 1000
                || profile.diplomacy.terms_floor > 100
            {
                return Err(EngineError(format!("invalid desktop AI personality {id}")));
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
        .find(|action| action["type"] == "desktop_ai_personalities")
        .map(|action| &action["params"])
}
