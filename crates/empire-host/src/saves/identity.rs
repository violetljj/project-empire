//! Match the rules actually loaded into a desktop world, not merely the
//! pack IDs. Names, hotkeys, artwork and the map-generation catalogue are
//! presentation or opening inputs and do not invalidate a playable image.
use std::sync::{LazyLock, OnceLock};

use empire_contracts::generated::{
    DESKTOP_REPLAY_SIMULATION_VERSION, REPLAY_SIMULATION_VERSION, RulesetId,
};
use empire_sim::engine::{Engine, EngineSave};
use serde_json::Value;

pub(crate) type Stamp = [u8; 32];

// Host rules independent of the shared replay schema. r1 covers challenges,
// autonomous AI, combat and rich-deposit yields. All participants and replay
// origins must agree; a resumable old save is not proof of reproducibility.
// r2 adds unilateral resignation. r3 seals the subsequent challenge, AI,
// combat and economy tuning. r4 includes the revised movement rules.
// r5 changes how blocked units resume movement. r6 seals the subsequent
// navigation and AI revisions. r7 adds lane relief and regroup rules.
// r8 adds competing neighbourhoods, reconstruction and multilateral AI.
// A compatible pack permits resuming older worlds, not replaying them.
pub(crate) const RULE_REVISION: u16 = 8;

pub(crate) fn resumable(revision: u16) -> bool {
    (1..=RULE_REVISION).contains(&revision)
}

pub(crate) fn desktop_rules() -> String {
    format!("{DESKTOP_REPLAY_SIMULATION_VERSION}.r{RULE_REVISION}")
}

#[derive(Default)]
pub(crate) struct Rulebook(OnceLock<Stamp>);

impl Rulebook {
    pub(crate) fn stamp(&self, engine: &Engine) -> Stamp {
        *self.0.get_or_init(|| calculate(engine))
    }
}

/// A migrated engine keeps the original version on its full command tape.
/// Its newly captured state and subsequent film use the active simulation.
pub(crate) fn active_version(image: &EngineSave) -> &'static str {
    match image.config().ruleset {
        Some(RulesetId::DesktopV1) => DESKTOP_REPLAY_SIMULATION_VERSION,
        _ => REPLAY_SIMULATION_VERSION,
    }
}

fn calculate(engine: &Engine) -> Stamp {
    let world = engine.world();
    let registry = &world.registry;
    let mut digest = blake3::Hasher::new();
    digest.update(b"empire-save-rules-v1");
    // Reuse one row buffer. The digest receives the same byte stream as
    // before without one allocation per scalar or a lookup for every key.
    let mut row_bytes = Vec::with_capacity(8192);
    for entity in registry.entities() {
        if let Some(row) = registry.raw_entity(&entity.id) {
            gameplay(&mut row_bytes, row);
            digest.update(&row_bytes);
            row_bytes.clear();
        }
    }
    for table in [
        "ages",
        "ageBranches",
        "techs",
        "civilizations",
        "triggers",
        "abilities",
        "edicts",
        "economicPolicies",
        "doctrines",
        "prosperityTiers",
        "turretUpgrades",
    ] {
        field(&mut row_bytes, table);
        digest.update(&row_bytes);
        row_bytes.clear();
        for row in registry.table(table).unwrap_or_default() {
            gameplay(&mut row_bytes, row);
            digest.update(&row_bytes);
            row_bytes.clear();
        }
    }
    // The regular registry holds the resolved unit and technology overlays.
    // Seat mechanics are additionally sourced from the desktop trigger pack.
    if world.config.ruleset == Some(RulesetId::DesktopV1)
        && !registry
            .table("triggers")
            .unwrap_or_default()
            .iter()
            .any(|t| {
                t["actions"].as_array().is_some_and(|actions| {
                    actions
                        .iter()
                        .any(|a| a["type"] == "civilization_mechanics")
                })
            })
    {
        static TRIGGERS: LazyLock<Stamp> = LazyLock::new(|| {
            let bytes = include_bytes!("../../../../packages/data/src/packs/desktop/content.json");
            let mut encoded = Vec::new();
            gameplay(&mut encoded, &trigger_rows(bytes));
            *blake3::hash(&encoded).as_bytes()
        });
        digest.update(&*TRIGGERS);
    }
    *digest.finalize().as_bytes()
}

// Skip unrelated desktop art, map and template data while loading the
// triggers. For any non-standard envelope keep the legacy JSON projection.
fn trigger_rows(bytes: &[u8]) -> Value {
    #[derive(serde::Deserialize)]
    struct Rows {
        triggers: Value,
    }
    if bytes.iter().find(|c| !c.is_ascii_whitespace()) == Some(&b'{')
        && let Ok(rows) = serde_json::from_slice::<Rows>(bytes)
    {
        return rows.triggers;
    }
    // A desktop world can only be opened after this pack has parsed.
    let mut parsed: Value = serde_json::from_slice(bytes).expect("loaded desktop mechanics pack");
    parsed
        .get_mut("triggers")
        .map(Value::take)
        .unwrap_or_default()
}

fn field(bytes: &mut Vec<u8>, text: &str) {
    bytes.extend_from_slice(&(text.len() as u64).to_le_bytes());
    bytes.extend_from_slice(text.as_bytes());
}

fn member(bytes: &mut Vec<u8>, key: &str, value: &Value) {
    if matches!(
        key,
        "displayName"
            | "englishName"
            | "visualAssetKey"
            | "description"
            | "displayNameOverrides"
            | "tagline"
            | "archStyle"
            | "subtitle"
            | "hotkey"
            | "icon"
            | "name"
    ) {
        return;
    }
    field(bytes, key);
    gameplay(bytes, value);
}

fn gameplay(bytes: &mut Vec<u8>, value: &Value) {
    match value {
        Value::Object(obj) => {
            bytes.push(b'{');
            if obj.keys().is_sorted() {
                for (key, value) in obj {
                    member(bytes, key, value);
                }
            } else {
                // serde_json's preserve_order feature can be unified by
                // unrelated workspace dependencies. Never hash insertion order.
                let mut entries = obj.iter().collect::<Vec<_>>();
                entries.sort_unstable_by_key(|entry| entry.0);
                for (key, value) in entries {
                    member(bytes, key, value);
                }
            }
            bytes.push(b'}');
        }
        Value::Array(items) => {
            bytes.push(b'[');
            for item in items {
                gameplay(bytes, item);
            }
            bytes.push(b']');
        }
        Value::String(text) => {
            bytes.push(b's');
            field(bytes, text);
        }
        scalar => {
            bytes.push(b'v');
            let offset = bytes.len();
            bytes.extend_from_slice(&[0; 8]);
            // The compact JSON spelling used by Value::to_string, written
            // in place. This branch contains only finite numbers, bool or null.
            serde_json::to_writer(&mut *bytes, scalar).expect("write a JSON scalar to memory");
            let size = (bytes.len() - offset - 8) as u64;
            bytes[offset..offset + 8].copy_from_slice(&size.to_le_bytes());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn stamp(row: Value) -> blake3::Hash {
        let mut encoded = Vec::new();
        gameplay(&mut encoded, &row);
        blake3::hash(&encoded)
    }

    #[test]
    fn embedded_mechanics_keep_the_previous_projection() {
        let bytes = include_bytes!("../../../../packages/data/src/packs/desktop/content.json");
        for source in [
            bytes.as_slice(),
            br#"{"abilities":[]}"#,
            br#"[{"name":"x"}]"#,
        ] {
            let legacy: Value = serde_json::from_slice(source).unwrap();
            assert_eq!(trigger_rows(source), legacy["triggers"]);
        }
    }

    #[test]
    fn canonical_v1_spelling_survives_buffering() {
        // Frozen pre-buffering stream: sorted fields, UTF-8 byte lengths,
        // presentation-only keys skipped, compact JSON scalars.
        let legacy = b"{\x01\0\0\0\0\0\0\0a{\x05\0\0\0\0\0\0\0powerv\x04\0\0\0\0\0\0\0-0.5}\
                        \x01\0\0\0\0\0\0\0z[s\x03\0\0\0\0\0\0\0\xe6\xb1\x89v\x01\0\0\0\0\0\0\0\x37\
                        v\x05\0\0\0\0\0\0\0falsev\x04\0\0\0\0\0\0\0null]}";
        let data = json!({"z":["汉", 7, false, null], "a":{"hotkey":"T","power":-0.5}});
        assert_eq!(stamp(data), blake3::hash(legacy));
    }

    #[test]
    fn presentation_only_changes_do_not_reject_a_save() {
        let first =
            stamp(json!({"displayName":"甲","visualAssetKey":"asset-a","cost":{"gold":13}}));
        assert_eq!(
            first,
            stamp(json!({"cost":{"gold":13},"displayName":"乙","visualAssetKey":"asset-b"}))
        );
        assert_ne!(first, stamp(json!({"cost":{"gold":14}})));
    }
}
