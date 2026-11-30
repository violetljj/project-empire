use std::{collections::BTreeMap, fs, path::Path, sync::Arc, time::Instant};

use crate::{
    combat::CombatSystem,
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, SeatController},
    nav::MovementSystem,
    rules::RulesSystem,
};
use empire_contracts::generated::{
    AIDifficulty, AgeId, ReplayPlayerAiDifficulty, SimCommand,
    SimCommandSetPlayerAutopilotDifficulty, TickCommandBundle,
};
use serde::Deserialize;

use super::super::{AiCatalog, opening_controller::OpeningController};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Trace {
    config: MatchConfig,
    hashes: Vec<u32>,
    command_log: Vec<TickCommandBundle>,
    decisions: Vec<Decision>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Decision {
    tick: u32,
    player_id: i32,
    age: AgeId,
    commands: Vec<SimCommand>,
}

#[test]
#[ignore = "generate an independent TS command matrix, then point EMPIRE_OPENING_TRACE at a trace"]
fn dark_age_opening_matches_typescript_decisions() {
    let trace_path = std::env::var("EMPIRE_OPENING_TRACE").expect("absolute TS trace path");
    let registry_path = Path::new(&trace_path).with_file_name("registry.json");
    let registry = Arc::new(
        ContentRegistry::from_json(&fs::read(registry_path).expect("TS registry"))
            .expect("registry"),
    );
    let catalog = Arc::new(AiCatalog::from_registry(&registry).expect("AI public rules"));
    let trace: Trace =
        serde_json::from_slice(&fs::read(&trace_path).expect("TS trace")).expect("trace JSON");
    assert!(!trace.decisions.is_empty(), "trace needs live TS decisions");
    let mut seats: BTreeMap<_, _> = trace
        .config
        .players
        .iter()
        .filter(|p| p.is_ai)
        .map(|p| {
            let difficulty = match p
                .ai_difficulty
                .unwrap_or(ReplayPlayerAiDifficulty::Standard)
            {
                ReplayPlayerAiDifficulty::Casual => AIDifficulty::Casual,
                ReplayPlayerAiDifficulty::Standard => AIDifficulty::Standard,
                ReplayPlayerAiDifficulty::Hard => AIDifficulty::Hard,
                ReplayPlayerAiDifficulty::Grandmaster => AIDifficulty::Grandmaster,
            };
            (
                p.player_id,
                OpeningController::new(Arc::clone(&catalog), difficulty),
            )
        })
        .collect();
    let mut engine = Engine::new(registry, trace.config).expect("TS opening config");
    engine.add_system(EconomySystem::default());
    engine.add_system(RulesSystem);
    engine.add_system(MovementSystem::default());
    engine.add_system(CombatSystem::default());
    let mut decisions = trace.decisions.iter().peekable();
    let mut bundles = trace.command_log.iter().peekable();
    let mut samples: BTreeMap<i32, Vec<f64>> = BTreeMap::new();
    let mut matched = 0;
    for (boundary, expected_hash) in trace.hashes.into_iter().enumerate() {
        let at = boundary as u32;
        assert_eq!(
            engine.state_hash(),
            expected_hash,
            "fixed orders diverged before decision at {at}"
        );
        let commands = if bundles.peek().is_some_and(|b| b.tick == at) {
            bundles.next().map_or(&[][..], |b| b.commands.as_slice())
        } else {
            &[]
        };
        for order in commands {
            if let SimCommand::SetPlayerAutopilot {
                player_id,
                enabled,
                difficulty,
                ..
            } = order
            {
                if *enabled {
                    let difficulty = match difficulty
                        .unwrap_or(SimCommandSetPlayerAutopilotDifficulty::Grandmaster)
                    {
                        SimCommandSetPlayerAutopilotDifficulty::Casual => AIDifficulty::Casual,
                        SimCommandSetPlayerAutopilotDifficulty::Standard => AIDifficulty::Standard,
                        SimCommandSetPlayerAutopilotDifficulty::Hard => AIDifficulty::Hard,
                        SimCommandSetPlayerAutopilotDifficulty::Grandmaster => {
                            AIDifficulty::Grandmaster
                        }
                    };
                    seats.insert(
                        *player_id,
                        OpeningController::new(Arc::clone(&catalog), difficulty),
                    );
                } else {
                    seats.remove(player_id);
                }
            }
        }
        for (player, seat) in &mut seats {
            let expected = if decisions
                .peek()
                .is_some_and(|row| row.tick == at && row.player_id == *player)
            {
                decisions.next()
            } else {
                None
            };
            let Some(view) = engine.player_view(*player) else {
                continue;
            };
            if view.age != AgeId::Dark || view.defeated {
                assert!(!expected.is_some_and(|e| e.age == AgeId::Dark));
                continue;
            }
            if decisions.peek().is_none() && expected.is_none() {
                continue;
            }
            assert_eq!(
                seat.should_decide(at, *player),
                expected.is_some(),
                "cadence: tick={at}, seat={player}"
            );
            let Some(expected) = expected else {
                continue;
            };
            let started = Instant::now();
            let actual = seat.decide(&view);
            samples
                .entry(*player)
                .or_default()
                .push(started.elapsed().as_secs_f64() * 1000.0);
            assert_eq!(
                actual, expected.commands,
                "decision {matched}: tick={at}, seat={player}, civ={}",
                view.civ_id
            );
            matched += 1;
        }
        if decisions.peek().is_none() {
            break;
        }
        engine.step(commands);
        engine.world_mut().events.clear();
    }
    assert!(matched > 0);
    for (seat, mut samples) in samples {
        samples.sort_by(f64::total_cmp);
        let p99 = samples[(samples.len() * 99).div_ceil(100) - 1];
        println!(
            "seat {seat}: {} decisions, {:.4} ms mean, {p99:.4} ms P99",
            samples.len(),
            samples.iter().sum::<f64>() / samples.len() as f64
        );
    }
}
