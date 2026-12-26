//! A fresh league is the oracle. Reuse may omit work, not invent results.
use empire_sim::content::ContentRegistry;
use serde_json::Value;
use std::{fs, path::Path, process::Command};

struct Scratch<'a>(&'a Path);
impl Drop for Scratch<'_> {
    fn drop(&mut self) {
        fs::remove_dir_all(self.0).expect("clean trial test output");
    }
}

#[test]
fn encounters_replay_both_sides_without_writing_league_results() {
    let root = std::env::temp_dir().join(format!("empire-contacts-{}", std::process::id()));
    fs::create_dir(&root).unwrap();
    let _scratch = Scratch(&root);
    let mut suite: Value = serde_json::from_str(include_str!("../encounters.json")).unwrap();
    suite["cases"].as_array_mut().unwrap().truncate(1);
    suite["gaps"].as_array_mut().unwrap().truncate(1);
    fs::write(root.join("suite.json"), serde_json::to_vec(&suite).unwrap()).unwrap();
    let pack = ContentRegistry::bundled_desktop_pack().unwrap();
    fs::write(root.join("trial.json"), serde_json::to_vec(&pack).unwrap()).unwrap();
    let duel = |workers: &str| {
        let mut arena = Command::new(env!("CARGO_BIN_EXE_empire-sim-arena"));
        if workers == "1" {
            arena.args(["--trial-pack", "trial.json"]);
        }
        let result = arena
            .current_dir(&root)
            .args([
                "--desktop",
                "--encounters",
                "suite.json",
                "--workers",
                workers,
                "--out",
                workers,
                "--max-ticks",
                "4",
            ])
            .output()
            .unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        assert!(!root.join(workers).join("summary.json").exists());
        let record: Value =
            serde_json::from_slice(&fs::read(root.join(workers).join("encounters.json")).unwrap())
                .unwrap();
        assert_eq!(record["mode"], "desktop_encounters");
        assert_eq!(record["trialPackDigest"].is_string(), workers == "1");
        record["results"].clone()
    };
    let rows = duel("2");
    assert_eq!(rows, duel("1"));
    assert_eq!(rows.as_array().unwrap().len(), 2);
    assert_eq!(rows[0]["sides"][0], rows[1]["sides"][1]);
    for row in rows.as_array().unwrap() {
        // One home scout shares the test cavalry's definition, but it is
        // never part of the line and must stay out of its casualty totals.
        for (i, side) in row["sides"].as_array().unwrap().iter().enumerate() {
            assert_eq!(row["alive"][i], side["count"]);
        }
        assert_eq!(row["replayCheck"]["commandCount"], 2);
        assert_eq!(row["replayCheck"]["replayFinalStateHash"], row["stateHash"]);
    }
}

#[test]
fn tuning_one_seat_replays_only_its_games_and_preserves_the_original_journal() {
    let root = std::env::temp_dir().join(format!("empire-trial-{}", std::process::id()));
    fs::create_dir(&root).unwrap();
    let _scratch = Scratch(&root);
    let run = |dir: &str, args: &[&str], success: bool| {
        let output = Command::new(env!("CARGO_BIN_EXE_empire-sim-arena"))
            .current_dir(&root)
            .args(["--out", dir, "--workers", "2"])
            .args(args)
            .output()
            .unwrap();
        assert_eq!(
            output.status.success(),
            success,
            "{}: {}",
            dir,
            String::from_utf8_lossy(&output.stderr)
        );
    };
    let read = |path: &str| fs::read(root.join(path)).unwrap();
    let json = |path: &str| serde_json::from_slice::<Value>(&read(path)).unwrap();
    let write = |pack: &Value| {
        fs::write(root.join("trial.json"), serde_json::to_vec(pack).unwrap()).unwrap()
    };
    let duel = ["--desktop", "--matches", "2", "--max-ticks", "4"];
    run("base", &duel, true);
    let source = read("base/checkpoint.jsonl");
    let mut pack = ContentRegistry::bundled_desktop_pack().unwrap();
    let steppe = pack["civilizations"]
        .as_array_mut()
        .unwrap()
        .iter_mut()
        .find(|row| row["id"] == "steppe_khanate")
        .unwrap();
    steppe["startingResources"]["food"] = 777.into();
    write(&pack);
    let reuse = ["--reuse-from", "base", "--trial-pack", "trial.json"];
    run("trial", &reuse, true);
    let timing = json("trial/timing.json");
    assert_eq!(timing["completedThisRun"], 1);
    assert_eq!(timing["reusedGames"], 1);
    let games = json("trial/games.json");
    let base = json("base/games.json");
    assert_ne!(games[0]["stateHash"], base[0]["stateHash"]);
    assert_eq!(games[1], base[1]);
    run(
        "fresh",
        &[&duel[..], &["--trial-pack", "trial.json"]].concat(),
        true,
    );
    assert_eq!(read("fresh/games.json"), read("trial/games.json"));
    assert_eq!(read("fresh/summary.json"), read("trial/summary.json"));
    let journal = String::from_utf8(read("fresh/checkpoint.jsonl")).unwrap();
    let edited = journal.replacen(r#""food":777"#, r#""food":778"#, 1);
    assert_ne!(journal, edited);
    let receipt = read("fresh/timing.json");
    fs::write(root.join("fresh/checkpoint.jsonl"), edited).unwrap();
    run("fresh", &["--resume"], false);
    assert_eq!(read("fresh/timing.json"), receipt);
    run(
        "mismatched",
        &["--reuse-from", "fresh", "--trial-pack", "trial.json"],
        false,
    );
    assert_eq!(read("base/checkpoint.jsonl"), source);
    // Two read handles on one completed batch (settings and rows) may
    // coexist. Reproduction must work even if trial.json is now stale.
    run(
        "same",
        &["--reuse-from", "trial", "--trial-pack", "trial"],
        true,
    );
    assert_eq!(json("same/timing.json")["completedThisRun"], 0);
    assert_eq!(read("same/games.json"), read("trial/games.json"));

    // A change to an unseated civ can reuse every row, but cannot skip
    // the desktop pack checks that are normally run at match setup.
    let mut invalid = ContentRegistry::bundled_desktop_pack().unwrap();
    let rules = invalid["triggers"]
        .as_array_mut()
        .unwrap()
        .iter_mut()
        .flat_map(|t| t["actions"].as_array_mut().unwrap())
        .find(|a| a["type"] == "civilization_mechanics")
        .unwrap();
    rules["params"]["civilizations"]["xuanyao_dynasty"]["mechanics"]["ageProgress"]["transitions"]
        [0]["threshold"] = 0.into();
    run(
        "fixed-pair",
        &[
            "--desktop",
            "--civA",
            "aegis_kingdom",
            "--civB",
            "steppe_khanate",
            "--max-ticks",
            "4",
        ],
        true,
    );
    write(&invalid);
    run(
        "invalid",
        &["--reuse-from", "fixed-pair", "--trial-pack", "trial.json"],
        false,
    );
    assert!(!root.join("invalid/timing.json").exists());

    // The captured trial, not a mutable file path, is the resume identity.
    pack["entities"].as_array_mut().unwrap().reverse();
    write(&pack);
    run(
        "captured",
        &[&duel[..], &["--trial-pack", "trial"]].concat(),
        true,
    );
    assert_eq!(read("captured/games.json"), read("trial/games.json"));
    run(
        "not-a-trial",
        &[&duel[..], &["--trial-pack", "base"]].concat(),
        false,
    );
    run("trial", &["--resume", "--trial-pack", "trial.json"], false);
    run("trial", &["--resume"], true);
    assert_eq!(json("trial/timing.json")["completedThisRun"], 0);
    run("global", &reuse, true);
    assert_eq!(json("global/timing.json")["reusedGames"], 0);
    run("seed", &[&reuse[..], &["--seed", "99"]].concat(), false);
    run("legacy", &["--trial-pack", "trial.json"], false);
    run(
        "both",
        &[
            "--desktop",
            "--registry",
            "trial.json",
            "--trial-pack",
            "trial.json",
        ],
        false,
    );
    pack["triggers"].as_array_mut().unwrap().pop();
    write(&pack);
    run("missing", &reuse, false);
}
