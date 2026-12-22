//! Exercise actual delegation beats against two different fogged worlds.
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{ReplayPlayerAiDifficulty, RevealMode, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

#[test]
fn a_different_hidden_enemy_approach_does_not_change_the_opening_tape() {
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    let mut enemy = config.players[0].clone();
    enemy.player_id = 1;
    enemy.team = 1;
    enemy.color_index = 1;
    config.players.push(enemy);
    config.players[0].is_ai = true;
    config.players[0].ai_difficulty = Some(ReplayPlayerAiDifficulty::Grandmaster);
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Normal);
    config.retain_history = Some(true);
    let start = |x: i32, y: i32| {
        let mut c = config.clone();
        c.map.placements = serde_json::from_value(json!([
            {"defId":"town_center","ownerId":0,"tileX":3,"tileY":3},
            {"defId":"villager","ownerId":0,"tileX":5,"tileY":7},
            {"defId":"militia","ownerId":0,"tileX":7,"tileY":4},
            {"defId":"town_center","ownerId":1,"tileX":19,"tileY":19},
            {"defId":"militia","ownerId":1,"tileX":x,"tileY":y}
        ]))
        .unwrap();
        let mut game = Engine::new_live(Arc::clone(&registry), c).unwrap();
        game.world_mut().update_fog();
        game
    };
    let mut left = start(21, 14);
    let mut right = start(14, 21);
    assert_ne!(left.state_hash(), right.state_hash());
    let mut total = 0;
    for _ in 0..120 {
        for engine in [&mut left, &mut right] {
            let view = engine.world().desktop_player_view(0).unwrap();
            assert!(view.visible_enemies.is_empty());
            assert!(!view.is_visible(21, 14) && !view.is_visible(14, 21));
            engine.step(&[]);
        }
        let commands = left.take_replay_commands();
        assert_eq!(commands, right.take_replay_commands());
        total += commands.len();
    }
    assert!(total > 0, "compare real decisions, not two empty tapes");
}
