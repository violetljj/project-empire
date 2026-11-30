use super::*;
use serde::Deserialize;
use std::{fs, path::PathBuf};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Oracle {
    config: MatchConfig,
    analytics: MatchAnalytics,
    player_views: BTreeMap<i32, serde_json::Value>,
    command_log: Vec<TickCommandBundle>,
    boundary_hashes: Vec<u32>,
    checksums: Vec<ReplayChecksum>,
}

/// The TS generator exercises its real match constructor, command dispatcher, hash and replay.
/// Only TickPipeline.step on that instance is disabled. Run the generator before this test.
#[test]
#[ignore = "run node tools/sim-parity/engine-empty.mjs to generate the independent TS oracle"]
fn engine_empty_ts_600() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../tools/sim-parity/out");
    let src = fs::read(dir.join("registry.json")).expect("generate engine-empty.mjs fixtures");
    let registry = Arc::new(ContentRegistry::from_json(&src).expect("TS registry"));
    let oracle: Oracle = serde_json::from_slice(
        &fs::read(dir.join("engine-empty.json")).expect("generate TS oracle"),
    )
    .expect("TS oracle schema");
    let replay_map = oracle.config.map.clone();
    let mut engine =
        Engine::new(Arc::clone(&registry), oracle.config).expect("construct same opening");
    assert_eq!(oracle.boundary_hashes.len(), 601);
    assert_eq!(engine.state_hash(), oracle.boundary_hashes[0], "opening");
    for (tick, &expected) in oracle.boundary_hashes.iter().skip(1).enumerate() {
        let commands = oracle
            .command_log
            .iter()
            .find(|b| b.tick == tick as u32)
            .map_or(&[][..], |b| b.commands.as_slice());
        engine.step(commands);
        assert_eq!(
            engine.state_hash(),
            expected,
            "first divergent boundary {}",
            tick + 1
        );
    }
    assert_eq!(
        engine.match_analytics(),
        oracle.analytics,
        "scoreboard, chronicle, landmarks and dossiers"
    );
    for (&pid, ts) in &oracle.player_views {
        let view = engine.player_view(pid).expect("seat");
        assert_eq!(
            serde_json::to_value(&view.resources).unwrap(),
            ts["resources"]
        );
        assert_eq!(view.population as i64, ts["population"].as_i64().unwrap());
        assert_eq!(
            view.population_cap as i64,
            ts["populationCap"].as_i64().unwrap()
        );
        for (key, rows) in [
            ("ownEntities", &view.own_entities),
            ("visibleEnemies", &view.visible_enemies),
            ("visibleResources", &view.discovered_resources),
            ("visibleObjectives", &view.visible_objectives),
        ] {
            let rust: Vec<_> = rows
                .iter()
                .map(|e| {
                    (
                        e.id,
                        e.owner_id,
                        e.def_id.as_str(),
                        e.x,
                        e.y,
                        e.hp,
                        e.max_hp,
                    )
                })
                .collect();
            let ts: Vec<_> = ts[key]
                .as_array()
                .unwrap()
                .iter()
                .map(|e| {
                    (
                        e["id"].as_u64().unwrap() as u32,
                        e["ownerId"].as_i64().unwrap() as i32,
                        e["defId"].as_str().unwrap(),
                        e["x"].as_i64().unwrap() as i32,
                        e["y"].as_i64().unwrap() as i32,
                        e["hp"].as_i64().unwrap() as i32,
                        e["maxHp"].as_i64().unwrap() as i32,
                    )
                })
                .collect();
            assert_eq!(rust, ts, "seat {pid} {key}");
        }
        for other in &view.other_players {
            let ts = ts["otherPlayers"]
                .as_array()
                .unwrap()
                .iter()
                .find(|p| p["playerId"] == other.player_id)
                .unwrap();
            assert_eq!(
                other.power as i64,
                ts["power"].as_i64().unwrap(),
                "public power"
            );
        }
    }
    let replay = engine.export_replay().expect("recorded engine");
    assert_eq!(replay.checksums, oracle.checksums);
    assert_eq!(replay.command_log, oracle.command_log);
    assert_eq!(replay.final_tick, Some(600));
    let bytes = serde_json::to_vec(&replay).expect("encode recording");
    let mut doc: ReplayDocument = serde_json::from_slice(&bytes).expect("decode recording");
    let mut replayed =
        open_replay(Arc::clone(&registry), replay_map.clone(), &doc).expect("reconstruct");
    play_replay(&mut replayed, &doc, 249).expect("advance first segment");
    play_replay(&mut replayed, &doc, 600).expect("resume same recording");
    assert_eq!(replayed.state_hash(), engine.state_hash());
    doc.checksums[2].state_hash ^= 1;
    let mut diverging = open_replay(registry, replay_map, &doc).expect("reconstruct");
    assert!(
        play_replay(&mut diverging, &doc, 600)
            .unwrap_err()
            .to_string()
            .contains("tick 200")
    );
}

#[test]
fn phase_positions_match_ts() {
    let index = |phase| PIPELINE.iter().position(|&p| p == phase).unwrap();
    assert!(index(Phase::Production) < index(Phase::Combat));
    assert!(index(Phase::Combat) < index(Phase::Movement));
    assert!(index(Phase::Movement) < index(Phase::Fog));
    assert!(index(Phase::Fog) < index(Phase::Victory));
    assert!(!PIPELINE.contains(&Phase::Terms));
}
