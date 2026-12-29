//! Opt-in launch-map balance check. Each seed is played with both team assignments.
use super::{MapSkeletonDef, generate, generate_desktop};
use crate::{
    batch::single_threaded,
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{
    MapDocument, ReplayPlayer, ReplayPlayerAiDifficulty, RulesetId, SimEvent,
};
use serde::Serialize;
use std::{
    env,
    path::Path,
    process::Command,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    thread,
};

struct Batch<'a> {
    map: &'a MapSkeletonDef,
    seats: i32,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Game {
    seed: i64,
    leg: usize,
    teams: Vec<Vec<String>>,
    ticks: u32,
    winner_team: Option<i32>,
    reason: String,
    ages: Vec<String>,
    scores: Vec<i32>,
    final_hash: u32,
}

fn roster(civs: &[String], pair: usize, seats: i32) -> Vec<Vec<String>> {
    let size = seats as usize / 2;
    let offset = size + (pair / 2) % (civs.len() - 2 * size + 1);
    [pair, pair + offset]
        .into_iter()
        .map(|start| {
            (0..size)
                .map(|i| civs[(start + i) % civs.len()].clone())
                .collect()
        })
        .collect()
}

fn play(
    registry: &Arc<ContentRegistry>,
    map: MapDocument,
    teams: Vec<Vec<String>>,
    leg: usize,
    ruleset: RulesetId,
    max_ticks: u32,
) -> Game {
    let seed = map.seed;
    let players = teams
        .iter()
        .enumerate()
        .flat_map(|(team, civs)| {
            civs.iter().enumerate().map(move |(slot, civ)| {
                let player_id = (team * civs.len() + slot) as i32;
                ReplayPlayer {
                    player_id,
                    team: team as i32 + 1,
                    color_index: player_id,
                    civ_id: civ.clone(),
                    name: civ.clone(),
                    is_ai: true,
                    ai_difficulty: Some(ReplayPlayerAiDifficulty::Standard),
                }
            })
        })
        .collect();
    let config = MatchConfig {
        ruleset: Some(ruleset),
        seed,
        map,
        players,
        max_population_cap: None,
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        reveal_mode: None,
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: Some(false),
    };
    let mut engine = Engine::new_live(Arc::clone(registry), config).unwrap();
    while engine.world().tick < max_ticks
        && engine.world().game_over.is_none()
        && !engine.world().all_players_defeated
    {
        engine.step(&[]);
    }
    let world = engine.world();
    let (winner_team, reason) = match &world.game_over {
        Some(SimEvent::GameOver {
            winner_team,
            reason,
            ..
        }) => (Some(*winner_team), reason.clone()),
        _ if world.all_players_defeated => (None, "mutual_elimination".into()),
        _ => (None, "timeout".into()),
    };
    Game {
        seed,
        leg,
        teams,
        ticks: world.tick,
        winner_team,
        reason,
        ages: world
            .players
            .values()
            .map(|p| format!("{:?}", p.age))
            .collect(),
        scores: world.players.values().map(|p| p.score).collect(),
        final_hash: engine.state_hash(),
    }
}

fn setting<T: std::str::FromStr>(key: &str, default: T) -> T {
    env::var(key).map_or(default, |v| {
        v.parse().unwrap_or_else(|_| panic!("invalid {key}={v}"))
    })
}

#[test]
#[ignore = "long-running: cargo test --release -p empire-sim launch_map_balance -- --ignored --nocapture"]
fn launch_map_balance() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let output = Command::new("node")
        .current_dir(&root)
        .args([
            "--experimental-strip-types",
            "tools/map-preview/skeletons.mjs",
        ])
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let maps: Vec<MapSkeletonDef> = serde_json::from_slice(&output.stdout).unwrap();
    let registry_bytes =
        std::fs::read(root.join("crates/empire-client/src/host/registry.generated.json")).unwrap();
    let registry = Arc::new(ContentRegistry::from_json(&registry_bytes).unwrap());
    let civs: Vec<String> = registry
        .table("civilizations")
        .unwrap()
        .iter()
        .map(|row| row["id"].as_str().unwrap().to_owned())
        .collect();
    let selected = env::var("EMPIRE_MAP_SKELETON").ok();
    let seats = setting("EMPIRE_MAP_SEATS", 0);
    let seed = setting("EMPIRE_MAP_SEED", 1000_i64);
    let ruleset = match env::var("EMPIRE_RULESET").as_deref() {
        Ok("desktop_v1") => RulesetId::DesktopV1,
        Ok("legacy") | Err(env::VarError::NotPresent) => RulesetId::Legacy,
        _ => panic!("EMPIRE_RULESET must be legacy or desktop_v1"),
    };
    let max_ticks = setting("EMPIRE_MAP_BALANCE_TICKS", 54_000);
    let workers = setting("EMPIRE_MAP_BALANCE_WORKERS", 8_usize);
    let pairs = setting("EMPIRE_MAP_BALANCE_PAIRS", 10_usize);
    let max_win_percent = env::var("EMPIRE_MAP_BALANCE_MAX_WIN_PERCENT")
        .ok()
        .map(|value| value.parse::<usize>().expect("expected a win percentage"));
    assert!(workers > 0 && max_ticks > 0 && pairs > 0);
    assert!(max_win_percent.is_none_or(|percent| percent <= 100));
    let games_per_batch = pairs.checked_mul(2).expect("too many seed pairs");
    let batches: Vec<_> = maps
        .iter()
        .filter(|map| {
            selected
                .as_ref()
                .map_or(map.id != "blackwood_pass", |id| map.id == *id)
        })
        .flat_map(|map| {
            map.sizes
                .iter()
                .filter(move |size| seats == 0 || size.seats == seats)
                // Rotating two teams is not a valid trial for independent crowns.
                .filter(move |size| super::default_team_size(map, size.seats) * 2 == size.seats)
                .map(move |size| Batch {
                    map,
                    seats: size.seats,
                })
        })
        .collect();
    assert!(
        !batches.is_empty(),
        "no matching two-team skeleton and seat count"
    );
    let count = batches.len() * games_per_batch;
    // Re-run specific unfinished legs at a longer horizon with the same roster and seed.
    let subset = env::var("EMPIRE_MAP_BALANCE_GAMES").ok();
    let games: Vec<_> = if let Some(selection) = &subset {
        let mut games: Vec<usize> = selection.split(',').map(|n| n.parse().unwrap()).collect();
        games.sort_unstable();
        games.dedup();
        assert!(games.iter().all(|&i| i < count), "game index out of range");
        games
    } else {
        (0..count).collect()
    };
    let next = AtomicUsize::new(0);
    let mut played = thread::scope(|scope| {
        let mut threads = Vec::new();
        for _ in 0..workers.min(games.len()) {
            let (next, batches, registry, civs, games) =
                (&next, &batches, &registry, &civs, &games);
            threads.push(scope.spawn(move || {
                single_threaded(|| {
                    let mut rows = Vec::new();
                    while let Some(&game) = games.get(next.fetch_add(1, Ordering::Relaxed)) {
                        let batch = &batches[game / games_per_batch];
                        let pair = (game / 2) % pairs;
                        let leg = game % 2;
                        let mut teams = roster(civs, pair, batch.seats);
                        teams.rotate_left(leg);
                        let generate = if ruleset == RulesetId::DesktopV1 {
                            generate_desktop
                        } else {
                            generate
                        };
                        let map = generate(
                            registry,
                            batch.map,
                            seed + pair as i64 * 97,
                            batch.seats,
                            false,
                        )
                        .unwrap()
                        .map;
                        let result = play(registry, map, teams, leg, ruleset, max_ticks);
                        println!(
                            "BALANCE_GAME {} {} {}",
                            batch.map.id,
                            batch.seats,
                            serde_json::to_string(&result).unwrap()
                        );
                        rows.push((game, result));
                    }
                    rows
                })
            }));
        }
        threads
            .into_iter()
            .flat_map(|thread| thread.join().unwrap())
            .collect::<Vec<_>>()
    });
    if subset.is_some() {
        return;
    }
    played.sort_unstable_by_key(|(index, _)| *index);
    let mut all_passed = true;
    for (batch, rows) in batches
        .into_iter()
        .zip(played.chunks_exact(games_per_batch))
    {
        let wins = [1, 2].map(|team| {
            rows.iter()
                .filter(|(_, r)| r.winner_team == Some(team))
                .count()
        });
        let timeouts = rows.iter().filter(|(_, r)| r.reason == "timeout").count();
        let draws = rows.len() - wins.iter().sum::<usize>() - timeouts;
        let passed = wins.iter().all(|&wins| {
            let percent = 100 * wins;
            match max_win_percent {
                Some(max) => percent <= max * rows.len(),
                None => (45 * rows.len()..=55 * rows.len()).contains(&percent),
            }
        });
        all_passed &= passed;
        println!(
            "BALANCE_SUMMARY {}",
            serde_json::json!({
                "map": batch.map.id, "seats": batch.seats, "ruleset": ruleset,
                "games": rows.len(), "maxTicks": max_ticks, "wins": wins,
                "seedPairs": pairs, "maxWinPercent": max_win_percent.unwrap_or(55),
                "timeouts": timeouts, "draws": draws, "passed": passed,
            })
        );
    }
    assert!(
        all_passed,
        "at least one team missed the requested win-rate limits over all games"
    );
}
