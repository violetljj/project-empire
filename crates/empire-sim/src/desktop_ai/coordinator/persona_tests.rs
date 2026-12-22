use crate::{
    content::ContentRegistry,
    desktop_ai::Persona::{self, *},
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{ReplayPlayerAiDifficulty, RevealMode, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

fn game(ai: bool) -> (Arc<ContentRegistry>, MatchConfig) {
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    config.players[0].is_ai = true;
    config.players[0].ai_difficulty = Some(ReplayPlayerAiDifficulty::Standard);
    let mut enemy = config.players[0].clone();
    enemy.player_id = 1;
    enemy.team = 1;
    enemy.color_index = 1;
    enemy.is_ai = ai;
    enemy.ai_difficulty = ai.then_some(ReplayPlayerAiDifficulty::Standard);
    config.players.push(enemy);
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Normal);
    config.retain_history = Some(true);
    config.map.placements = serde_json::from_value(json!([
        {"defId":"town_center","ownerId":0,"tileX":3,"tileY":3},
        {"defId":"villager","ownerId":0,"tileX":5,"tileY":7},
        {"defId":"militia","ownerId":0,"tileX":7,"tileY":4},
        {"defId":"town_center","ownerId":1,"tileX":19,"tileY":19},
        {"defId":"militia","ownerId":1,"tileX":17,"tileY":17}
    ]))
    .unwrap();
    (registry, config)
}

#[test]
fn invalid_choices_do_not_reset_the_valid_seat_or_change_the_world() {
    let (registry, config) = game(false);
    let mut replay = Engine::new(Arc::clone(&registry), config.clone()).unwrap();
    assert!(replay.set_desktop_ai_personas(&[(0, Merchant)]).is_err());
    let mut live = Engine::new_live(registry, config).unwrap();
    let start = live.state_hash();
    live.set_desktop_ai_personas(&[(0, Sentinel)]).unwrap();
    for invalid in [0, 1, 44] {
        assert!(
            live.set_desktop_ai_personas(&[(0, Merchant), (invalid, Native)])
                .is_err()
        );
        assert_eq!(live.desktop_ai_personas(), [(0, Sentinel)]);
    }
    assert_eq!(live.state_hash(), start);
    live.set_desktop_ai_personas(&[]).unwrap();
    assert!(live.desktop_ai_personas().is_empty());
}

#[test]
fn replacing_automation_priorities_never_reactivates_a_disabled_controller() {
    let (registry, config) = game(false);
    let mut live = Engine::new_live(registry, config).unwrap();
    live.disable_controller(0);
    live.set_desktop_ai_personas(&[(0, Aggressor)]).unwrap();
    for _ in 0..120 {
        live.step(&[]);
        assert!(
            live.take_replay_commands()
                .iter()
                .all(|c| c.player_id() != 0)
        );
    }
}

#[test]
fn native_is_exact_and_resuming_restores_personas_and_commands() {
    let (registry, config) = game(true);
    let mut baseline = Engine::new_live(Arc::clone(&registry), config.clone()).unwrap();
    let mut explicit = Engine::new_live(Arc::clone(&registry), config.clone()).unwrap();
    explicit
        .set_desktop_ai_personas(&[(0, Native), (1, Native)])
        .unwrap();
    assert!(explicit.desktop_ai_personas().is_empty());
    let mut custom = Engine::new_live(Arc::clone(&registry), config).unwrap();
    let choices: Vec<Persona> = serde_json::from_value(json!(["merchant", "aggressor"])).unwrap();
    custom
        .set_desktop_ai_personas(&[(1, choices[1]), (0, choices[0])])
        .unwrap();
    for _ in 0..120 {
        for engine in [&mut baseline, &mut explicit, &mut custom] {
            engine.step(&[]);
        }
    }
    assert_eq!(baseline.state_hash(), explicit.state_hash());
    let tape = baseline.export_replay().unwrap().command_log;
    assert!(!tape.is_empty());
    assert_eq!(tape, explicit.export_replay().unwrap().command_log);
    let image = custom.capture_save().unwrap();
    let mut resumed = Engine::from_save(registry, image).unwrap();
    assert_eq!(
        resumed.desktop_ai_personas(),
        [(0, Merchant), (1, Aggressor)]
    );
    assert!(resumed.set_desktop_ai_personas(&[]).is_err());
    for _ in 0..120 {
        custom.step(&[]);
        resumed.step(&[]);
    }
    assert_eq!(resumed.state_hash(), custom.state_hash());
    assert_eq!(
        resumed.export_replay().unwrap().command_log,
        custom.export_replay().unwrap().command_log
    );
}
