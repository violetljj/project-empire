use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, PlayerView},
};
use empire_contracts::generated::{RegionView, RevealMode, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

fn scene() -> PlayerView {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.placements = serde_json::from_value(json!([
        {"defId":"town_center","ownerId":0,"tileX":9,"tileY":18},
        {"defId":"spearman","ownerId":0,"tileX":10,"tileY":10}
    ]))
    .unwrap();
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    let engine = Engine::new(registry, config).unwrap();
    let mut view = engine.player_view(0).unwrap();
    let flag = |id, x, y| RegionView {
        id: String::from(id),
        name: String::from(id),
        capture_tile: Vec2i { x, y },
        owner_player_id: Some(0),
        controller_player_id: Some(0),
        values: Vec::new(),
        occupied_value_permille: None,
        capture: None,
    };
    view.regions = Some(vec![flag("front", 10, 8), flag("rear", 11, 16)]);
    view
}

#[test]
fn a_rear_post_beats_a_nearer_friendly_flag_on_the_enemy_line() {
    let view = scene();
    let mut battle = Battle::observe(&view);
    let group = battle.own_regiments[0].clone();
    let mut enemy = group.clone();
    enemy.center = Vec2i { x: 10500, y: 6500 };
    battle.enemies.push(&enemy);
    let old = Vec2i { x: 10500, y: 8500 };
    assert!(!battle.still_safe(&group.center, &old));
    assert_eq!(
        withdraw(&battle, &group, &enemy.center, Some(&Mission::Retreat(old))),
        Mission::Retreat(Vec2i { x: 11500, y: 16500 })
    );
    // A farther flag directly across the contact isn't an escape either.
    assert!(!battle.clear_retreat(&group.center, &Vec2i { x: 10500, y: 500 }));
}

#[test]
fn reaching_an_outer_post_does_not_ping_pong_with_a_guard_order() {
    let view = scene();
    let mut battle = Battle::observe(&view);
    let mut group = battle.own_regiments[0].clone();
    let mut enemy = group.clone();
    enemy.center = Vec2i { x: 10500, y: 1500 };
    battle.enemies.push(&enemy);
    let post = Vec2i { x: 10500, y: 8500 };
    let retreat = Mission::Retreat(post.clone());
    group.center.y = 10000;
    let hold = withdraw(&battle, &group, &enemy.center, Some(&retreat));
    assert_eq!(hold, Mission::Hold("front".into(), post));
    group.center.y = 11100;
    assert_eq!(withdraw(&battle, &group, &enemy.center, Some(&hold)), hold);
    battle.districts.remove(0);
    assert!(matches!(
        withdraw(&battle, &group, &enemy.center, Some(&hold)),
        Mission::Retreat(_)
    ));
}

#[test]
fn retries_do_not_perpetually_renew_a_blocked_probe() {
    use super::super::{Assignment, Profile, will_issue};
    let mut view = scene();
    let profile = Profile::for_level(empire_contracts::generated::AIDifficulty::Standard);
    let goal = Vec2i { x: 15500, y: 15500 };
    let old = Assignment {
        mission: Mission::Scout(goal.clone()),
        last_order: 0,
        regroup: None,
    };
    for tick in [120, 240, 360] {
        view.tick = tick;
        let battle = Battle::observe(&view);
        let mut group = battle.own_regiments[0].clone();
        group.state = empire_contracts::generated::RegimentState::Idle;
        let selected = scouting_goal(
            group.id,
            (10, 10),
            Some((&goal, tick - old.last_order)),
            |_, _| true,
        )
        .unwrap();
        let next = Mission::Scout(selected);
        assert_eq!(
            will_issue(&battle, &group, &next, Some(&old), profile),
            tick >= 300
        );
    }
}
