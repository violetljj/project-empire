//! Load a desktop balance trial without changing the process-wide bundled rules.
//! A replay, the live game and any parallel workers must see the same immutable input.
use super::{ContentRegistry, RegistryWire};
use crate::engine::EngineError;
use serde_json::Value;
use std::{collections::BTreeSet, sync::Arc};

impl ContentRegistry {
    pub fn bundled_desktop_pack() -> Result<Value, serde_json::Error> {
        serde_json::from_slice(include_bytes!(
            "../../../../packages/data/src/packs/desktop/content.json"
        ))
    }

    /// Pair a vanilla registry with a *complete* desktop pack. This is not a
    /// partial patch: never silently fall back to a missing bundled trigger.
    pub fn from_json_with_desktop_pack(json: &[u8], pack: Value) -> Result<Self, EngineError> {
        let mut data: RegistryWire = serde_json::from_slice(json)?;
        if data
            .tables
            .get("triggers")
            .is_some_and(|rows| !rows.is_empty())
        {
            return Err(EngineError(
                "desktop trials require a base registry without triggers".into(),
            ));
        }
        if pack["id"] != "desktop" || pack["ruleset"] != "desktop_v1" {
            return Err(EngineError("expected the desktop_v1 content pack".into()));
        }
        for name in ["entities", "techs", "civilizations", "triggers"] {
            let mut ids = BTreeSet::new();
            let rows = pack[name]
                .as_array()
                .ok_or_else(|| EngineError(format!("missing desktop {name}")))?;
            for row in rows {
                let id = row["id"]
                    .as_str()
                    .ok_or_else(|| EngineError(format!("invalid id in desktop {name}")))?;
                if id.is_empty() || !ids.insert(id) {
                    return Err(EngineError(format!(
                        "invalid or duplicate desktop {name} id: {id}"
                    )));
                }
            }
        }
        let bundled = Self::bundled_desktop_pack()?;
        if action_types(&pack)? != action_types(&bundled)? {
            return Err(EngineError(
                "trial must retain all desktop trigger actions".into(),
            ));
        }
        // AI, population, regiments and victory rules all consult this table.
        // Entity/technology overlays are still applied once by mechanics::load.
        data.tables.insert(
            "triggers".into(),
            pack["triggers"].as_array().expect("checked above").clone(),
        );
        let mut registry = Self::from_wire(data, Default::default())?;
        registry.desktop_source = Some(Arc::new(pack));
        // Invalid rules must fail before a checkpoint can publish a result,
        // even if all fixtures are reusable and no engine will be started.
        registry.desktop_pack()?;
        Ok(registry)
    }
}

fn action_types(pack: &Value) -> Result<Vec<&str>, EngineError> {
    let mut types = Vec::new();
    for trigger in pack["triggers"]
        .as_array()
        .ok_or_else(|| EngineError("missing desktop triggers".into()))?
    {
        let actions = trigger["actions"]
            .as_array()
            .ok_or_else(|| EngineError("missing desktop actions".into()))?;
        for action in actions {
            if !action["params"].is_object() {
                return Err(EngineError("missing desktop action params".into()));
            }
            types.push(
                action["type"]
                    .as_str()
                    .ok_or_else(|| EngineError("missing desktop action type".into()))?,
            );
        }
    }
    types.sort_unstable();
    Ok(types)
}
