use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, open_replay, play_replay},
    mapgen::generate_fair_map,
};
use empire_contracts::{
    generated::{
        AgeId, ReplayPlayer, ReplayPlayerAiDifficulty as Difficulty, SIM_TPS, SimEvent,
        SimEventPlayerDefeatedReason, TermsKind, VictoryMode,
    },
    map::MapGeneratorConfig,
};
use std::{collections::BTreeMap, fs, path::Path, sync::Arc, time::Instant};

#[test]
#[ignore = "runs a full native match and replays its generated commands"]
fn native_ai_plays_to_victory() {
    let report = run_match(true);
    assert!(report.imperial, "no seat secured the Imperial Age");
    assert!(report.losses >= 20 && report.orders.get("attack_move").copied().unwrap_or(0) > 0);
    assert!(report.game_over, "match did not reach a proper outcome");
    assert!(
        report.surrendered,
        "no seat surrendered through the terms system"
    );
}

#[test]
#[ignore = "runs a native match with diplomacy enabled until a real peace offer is accepted"]
fn native_ai_negotiates_peace_after_fighting() {
    let report = run_match(false);
    assert!(
        report.losses >= 20,
        "the seats did not fight before negotiating"
    );
    assert!(
        report.peace,
        "no peace offer was accepted by the opposing AI"
    );
}

#[derive(Default)]
struct MatchReport {
    orders: BTreeMap<&'static str, usize>,
    losses: usize,
    imperial: bool,
    peace: bool,
    surrendered: bool,
    game_over: bool,
}

fn run_match(locked: bool) -> MatchReport {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let registry = Arc::new(
        ContentRegistry::from_json(
            &fs::read(root.join("crates/empire-client/src/host/registry.generated.json"))
                .expect("read the native desktop content bundle"),
        )
        .expect("parse the native content registry"),
    );
    let seed = 1000;
    let map = generate_fair_map(
        &registry,
        &MapGeneratorConfig {
            template_id: "open_plains".into(),
            seed,
            width: 64,
            height: 64,
            player_count: 2,
        },
    )
    .expect("generate the normal Open Plains skirmish");
    let players = [
        ("aegis_kingdom", Difficulty::Standard),
        ("steppe_khanate", Difficulty::Hard),
    ]
    .into_iter()
    .enumerate()
    .map(|(seat, (civ, difficulty))| ReplayPlayer {
        player_id: seat as i32,
        name: civ.into(),
        civ_id: civ.into(),
        team: seat as i32 + 1,
        color_index: seat as i32,
        is_ai: true,
        ai_difficulty: Some(difficulty),
    })
    .collect();
    let mut engine = Engine::new_live(
        Arc::clone(&registry),
        MatchConfig {
            ruleset: None,
            seed,
            map: map.clone(),
            players,
            max_population_cap: None,
            victory_mode: Some(VictoryMode::Conquest),
            diplomacy_locked: Some(locked),
            starting_age: Some(AgeId::Dark),
            starting_resources_mode: None,
            reveal_mode: None,
            treaty_minutes: None,
            seasons_enabled: None,
            retain_history: Some(true),
        },
    )
    .expect("start the same live match engine as the desktop host");
    let start = Instant::now();
    let mut report = MatchReport::default();
    let mut rejections: BTreeMap<String, usize> = BTreeMap::new();
    for _ in 0..55 * 60 * SIM_TPS {
        engine.step(&[]);
        for order in engine.take_replay_commands() {
            *report.orders.entry(order.wire_type()).or_default() += 1;
        }
        for event in std::mem::take(&mut engine.world_mut().events) {
            match event {
                SimEvent::AgeAdvanced {
                    tick,
                    player_id,
                    new_age,
                } => {
                    report.imperial |= new_age == AgeId::Imperial;
                    println!("{tick}: seat {player_id} entered {new_age:?}");
                }
                SimEvent::EntityDied { owner_id, .. } if owner_id >= 0 && !report.surrendered => {
                    report.losses += 1
                }
                SimEvent::CommandRejected { reason, .. } => {
                    *rejections.entry(reason).or_default() += 1
                }
                SimEvent::TermsResolved { kind, accepted, .. } => {
                    report.peace |= accepted && kind == TermsKind::Peace;
                    println!("{event:?}");
                }
                SimEvent::PlayerDefeated { reason, .. } => {
                    report.surrendered |= reason == SimEventPlayerDefeatedReason::Surrender;
                    println!("{event:?}");
                }
                SimEvent::TermsOffered { .. } | SimEvent::GameOver { .. } => println!("{event:?}"),
                _ => (),
            }
        }
        let world = engine.world();
        if world.tick.is_multiple_of(120 * SIM_TPS) {
            let ratings = world.power_ratings();
            let seats: Vec<_> = world
                .players
                .values()
                .map(|p| {
                    (
                        p.player_id,
                        p.age,
                        p.population,
                        p.resources.clone(),
                        p.war_weariness,
                        ratings[&p.player_id].total,
                        ratings[&p.player_id].military,
                    )
                })
                .collect();
            println!(
                "{}: {:?}, losses {}, {} ms",
                world.tick,
                seats,
                report.losses,
                start.elapsed().as_millis()
            );
        }
        if world.game_over.is_some() || report.peace && !locked {
            break;
        }
    }
    report.game_over = engine.world().game_over.is_some();
    println!(
        "tick {} hash {} losses {} orders {:?} rejections {rejections:?}",
        engine.world().tick,
        engine.state_hash(),
        report.losses,
        report.orders,
    );
    let doc = engine
        .export_replay()
        .expect("export the native AI recording");
    if let Some(directory) = std::env::var_os("EMPIRE_NATIVE_AI_REPLAY_DIR") {
        let name = if locked {
            "conquest.json"
        } else {
            "peace.json"
        };
        fs::write(
            Path::new(&directory).join(name),
            serde_json::to_vec(&doc).expect("encode recording"),
        )
        .expect("save recording");
    }
    let mut playback = open_replay(registry, map, &doc).expect("open the native recording");
    playback.install_gameplay_systems();
    play_replay(&mut playback, &doc, engine.world().tick).expect("replay generated AI commands");
    assert_eq!(
        playback.state_hash(),
        engine.state_hash(),
        "final full state hash"
    );
    report
}
