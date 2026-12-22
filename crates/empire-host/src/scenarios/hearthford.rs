//! Three opt-in sorties, sharing the same start, seed and desktop ruleset.
//! The picker sends just an ID. The replay contains the entire objective and map.
use super::{ContentRegistry, MatchConfig, io};
use serde::Deserialize;
use serde_json::{Value, json};

const CHAPTERS: &[u8] =
    include_bytes!("../../../../packages/data/src/packs/desktop/hearthford/chapters.json");
const FIELD: &[u8] =
    include_bytes!("../../../../packages/data/src/packs/desktop/hearthford/field.json");

#[derive(Deserialize)]
struct Chapter {
    id: String,
    kind: String,
    brief: String,
    rules: Value,
}

fn chapters() -> io::Result<Vec<Chapter>> {
    serde_json::from_slice(CHAPTERS).map_err(io::Error::other)
}

pub fn challenge_catalog() -> io::Result<Vec<Value>> {
    Ok(chapters()?
        .into_iter()
        .map(|c| {
            json!({
                "id": c.id, "title": c.rules["chapter"], "kind": c.kind,
                "brief": c.brief, "limitSeconds": c.rules["limitSeconds"],
            })
        })
        .collect())
}

fn match_config(id: &str) -> io::Result<MatchConfig> {
    let c = chapters()?
        .into_iter()
        .find(|c| c.id == id)
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "找不到这个短局挑战"))?;
    let mut config: MatchConfig = serde_json::from_slice(FIELD).map_err(io::Error::other)?;
    let title = c.rules["chapter"]
        .as_str()
        .ok_or_else(|| io::Error::other("挑战缺少标题"))?;
    config.map.id = c.id;
    config.map.name = format!("风磨渡 · {title}");
    config.map.triggers.push(
        serde_json::from_value(json!({
            "id": "hearthford_objective", "name": title, "enabled": true, "looping": true,
            "event": "onTick", "conditions": [],
            "actions": [{ "type": "field_challenge", "params": c.rules }],
        }))
        .map_err(io::Error::other)?,
    );
    Ok(config)
}

pub fn spawn_challenge(
    id: &str,
    registry: &[u8],
    speed: super::SimSpeed,
    paused: bool,
) -> io::Result<(super::HostRuntime, super::BattlefieldMap)> {
    let config = match_config(id)?;
    let registry = ContentRegistry::from_json(registry).map_err(io::Error::other)?;
    super::match_files::spawn_engine(registry, config, speed, paused)
}

#[cfg(test)]
mod expedition;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn invalid_authoring_cannot_start_a_game_with_an_unreachable_goal() {
        let registry = std::sync::Arc::new(
            ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap(),
        );
        for defect in [
            "unknown post",
            "same post",
            "no time",
            "wrong seat",
            "duplicate",
            "missing market",
        ] {
            let mut config = match_config("hearthford_relief").unwrap();
            let triggers = &mut config.map.triggers;
            let action = &mut triggers.last_mut().unwrap().actions[0];
            let args = &mut action.params;
            match defect {
                "unknown post" => args.get_mut("opening").unwrap()["flags"] = json!(["zzz"]),
                "same post" => args.get_mut("opening").unwrap()["flags"] = json!(["west", "west"]),
                "no time" => {
                    args.insert("limitSeconds".into(), json!(1));
                }
                "wrong seat" => {
                    args.insert("seat".into(), json!(12));
                }
                "duplicate" => triggers.push(triggers.last().unwrap().clone()),
                _ => {
                    args.remove("market");
                }
            }
            assert!(
                empire_sim::engine::Engine::new_live(registry.clone(), config).is_err(),
                "{defect}"
            );
        }
    }

    #[test]
    fn all_sorties_play_from_one_map_without_mutating_skirmish_rules() {
        let catalog = challenge_catalog().unwrap();
        assert_eq!(catalog.len(), 3);
        assert!(match_config("blackwood_pass").is_err());
        let mut fingerprints = std::collections::BTreeSet::new();
        for entry in catalog {
            let config = match_config(entry["id"].as_str().unwrap()).unwrap();
            let registry = ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap();
            let (engine, viewer) = crate::match_files::create_engine(registry, config).unwrap();
            assert!(engine.world().hegemony_targets().is_none());
            assert!(engine.world().trial_reading(1).is_none());
            let task = engine.world().trial_reading(viewer).unwrap();
            assert_eq!(task.chapter, entry["title"]);
            assert_eq!(task.changed, 0);
            assert!(fingerprints.insert(engine.state_hash()));
        }
    }
}
