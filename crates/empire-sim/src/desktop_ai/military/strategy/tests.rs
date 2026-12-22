use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, PlayerView},
};
use empire_contracts::generated::{RegionView, RevealMode, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

fn scene() -> PlayerView {
    scene_with_rules().0
}

fn scene_with_rules() -> (PlayerView, Arc<RegimentRules>) {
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
    (
        view,
        engine.world().regiments.as_ref().unwrap().rules.clone(),
    )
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
fn an_overcrowded_post_does_not_leave_a_second_line_disarmed_forever() {
    let mut v = scene();
    v.tick = 1200;
    let mut battle = Battle::observe(&v);
    let mut group = battle.own_regiments[0].clone();
    group.center = Vec2i { x: 10500, y: 13500 };
    let post = Vec2i { x: 10500, y: 8500 };
    assert!(!regrouped_at_post(&battle, &group, &post, 0));
    let mut friends = group.clone();
    friends.id += 100;
    friends.center = post.clone();
    friends.state = RegimentState::Idle;
    friends.members = (100..108).collect();
    battle.own_regiments.push(friends);
    assert!(!regrouped_at_post(&battle, &group, &post, 1000));
    assert!(regrouped_at_post(&battle, &group, &post, 0));
    battle.own_regiments.last_mut().unwrap().state = RegimentState::Routing;
    assert!(!regrouped_at_post(&battle, &group, &post, 0));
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

fn crowded_town() -> (PlayerView, RegimentView, super::super::Assignment) {
    use super::super::Assignment;
    let mut view = scene();
    view.tick = 600;
    let battle = Battle::observe(&view);
    let home = point(battle.town.unwrap());
    let mut group = battle.own_regiments[0].clone();
    group.center = Vec2i {
        x: home.x + 6200,
        y: home.y,
    };
    group.stance = CombatStance::NoAttack;
    group.state = RegimentState::Moving;
    let mut line = group.clone();
    line.id = 9000;
    line.center = home.clone();
    line.stance = CombatStance::Defensive;
    line.members = (9010..9020).collect();
    let actor = view
        .own_entities
        .iter()
        .find(|e| e.def_id == group.def_id)
        .unwrap()
        .clone();
    for &id in &line.members {
        let mut foot = actor.clone();
        foot.regiment_id = Some(line.id);
        foot.id = id as u32;
        foot.x = home.x + 3000;
        foot.y = home.y;
        foot.stance = CombatStance::Defensive;
        view.own_entities.push(foot);
    }
    view.regiments.push(line);
    (
        view,
        group,
        Assignment {
            mission: Mission::Retreat(home),
            last_order: 0,
            regroup: None,
        },
    )
}

#[test]
fn the_second_line_can_defend_a_blocked_gate_but_does_not_pursue_past_it() {
    use super::super::{Assignment, Profile, issue, will_issue};
    use empire_contracts::generated::{AIDifficulty, SimCommand};
    let (view, mut group, old) = crowded_town();
    let mut foe = group.clone();
    foe.id = 41;
    foe.center.x += 900;
    let mut outside = foe.clone();
    outside.center.x += 2000;
    let mut battle = Battle::observe(&view);
    let town = battle.town.unwrap().id;
    let guard = Mission::Guard(town);
    let case = |b: &Battle, g: &RegimentView, a: &Assignment| {
        rally::relief(b, g, Some(a), Personality::default())
    };
    assert_eq!(case(&battle, &group, &old), Some(guard.clone()));
    battle.enemies.push(&foe);
    let mission = case(&battle, &group, &old).unwrap();
    assert_eq!(mission, Mission::Relief(town, Some(foe.center.clone())));
    let mut orders = Vec::new();
    issue(&mut orders, &battle, &group, &mission, false);
    assert!(matches!(orders.as_slice(),[
        SimCommand::SetStance{stance:CombatStance::Defensive,..},
        SimCommand::AttackMove{target,..}
    ] if target==&foe.center));
    group.stance = CombatStance::Defensive;
    let revived = Assignment {
        mission: mission.clone(),
        last_order: view.tick,
        regroup: None,
    };
    let json = serde_json::to_vec(&revived).unwrap();
    let restored = serde_json::from_slice(&json).unwrap();
    assert_eq!(case(&battle, &group, &restored), Some(mission.clone()));
    assert!(!will_issue(
        &battle,
        &group,
        &mission,
        Some(&restored),
        Profile::for_level(AIDifficulty::Standard)
    ));
    battle.enemies.clear();
    battle.enemies.push(&outside);
    let hold = case(&battle, &group, &restored).unwrap();
    assert_eq!(hold, Mission::Relief(town, None));
    // Defenders keep their current local orders; never chase out of town.
    let mut stop = Vec::new();
    issue(&mut stop, &battle, &group, &hold, false);
    assert!(stop.is_empty());
    let mut stuck = group.clone();
    stuck.stance = CombatStance::NoAttack;
    assert_eq!(case(&battle, &stuck, &old), Some(hold.clone()));
    issue(&mut stop, &battle, &stuck, &hold, false);
    assert!(matches!(
        stop.as_slice(),
        [
            SimCommand::SetStance {
                stance: CombatStance::Defensive,
                ..
            },
            SimCommand::Stop { .. }
        ]
    ));
    let posted = Assignment {
        mission: hold.clone(),
        last_order: 0,
        regroup: None,
    };
    assert_eq!(case(&battle, &group, &posted), Some(hold.clone()));
    assert!(!will_issue(
        &battle,
        &group,
        &hold,
        Some(&posted),
        Profile::for_level(AIDifficulty::Standard)
    ));
    battle.enemies.clear();
    assert_eq!(case(&battle, &group, &posted), Some(guard));
}

#[test]
fn the_blocked_column_needs_time_and_effective_soldiers_not_a_roster() {
    let (view, mut group, mut old) = crowded_town();
    let eligible = |v: &PlayerView, g: &RegimentView, prior: &super::super::Assignment| {
        rally::relief(&Battle::observe(v), g, Some(prior), Personality::default()).is_some()
    };
    old.last_order = 1;
    assert!(!eligible(&view, &group, &old));
    old.last_order = 0;
    assert!(eligible(&view, &group, &old));
    for state in [
        RegimentState::Wavering,
        RegimentState::Withdrawing,
        RegimentState::Routing,
    ] {
        let mut v = view.clone();
        v.regiments.last_mut().unwrap().state = state;
        assert!(!eligible(&v, &group, &old));
    }
    for change in 0..6 {
        let mut v = view.clone();
        let soldier = v.own_entities.last_mut().unwrap();
        match change {
            0 => soldier.hp = 0,
            1 => soldier.garrisoned_in_id = Some(1),
            2 => soldier.stance = CombatStance::NoAttack,
            3 => soldier.x += 12000,
            4 => soldier.def_id = "villager".into(),
            _ => v.regiments.last_mut().unwrap().stance = CombatStance::NoAttack,
        }
        assert!(!eligible(&v, &group, &old));
    }
    group.center.x += 2000;
    assert!(!eligible(&view, &group, &old));
    group.center.x -= 2000;
    group.state = RegimentState::Routing;
    assert!(!eligible(&view, &group, &old));
    group.state = RegimentState::Moving;
    old.mission = Mission::Retreat(Vec2i { x: 10500, y: 8500 });
    assert!(!eligible(&view, &group, &old));
}

#[test]
fn a_posted_guard_can_absorb_a_shove_but_a_rout_or_real_departure_still_withdraws() {
    let v = scene();
    let mut battle = Battle::observe(&v);
    battle.districts.clear();
    let mut group = battle.own_regiments[0].clone();
    let town = battle.town.unwrap();
    let home = point(town);
    let guard = Mission::Guard(town.id);
    let foe = Vec2i {
        x: home.x + 10000,
        y: home.y,
    };
    group.stance = CombatStance::Defensive;
    group.state = RegimentState::Braced;
    group.center = Vec2i {
        x: home.x + 5587,
        y: home.y,
    };
    let choose = |g: &RegimentView, last: Option<&Mission>| withdraw(&battle, g, &foe, last);
    let retreat = Mission::Retreat(home.clone());
    assert_eq!(choose(&group, Some(&guard)), guard);
    assert_eq!(choose(&group, None), retreat);
    assert_eq!(choose(&group, Some(&Mission::Guard(town.id + 1))), retreat);
    for state in [
        RegimentState::Routing,
        RegimentState::Wavering,
        RegimentState::Withdrawing,
        RegimentState::Moving,
    ] {
        group.state = state;
        assert_eq!(choose(&group, Some(&guard)), retreat);
    }
    group.state = RegimentState::Engaged;
    group.center.x = home.x + 7000;
    assert_eq!(choose(&group, Some(&guard)), guard);
    group.stance = CombatStance::Aggressive;
    assert_eq!(choose(&group, Some(&guard)), retreat);
    group.stance = CombatStance::Defensive;
    group.center.x += 1;
    assert_eq!(choose(&group, Some(&guard)), retreat);
}

#[test]
fn a_failed_probe_gets_a_real_return_leg_without_delaying_a_capture() {
    use super::super::Assignment;
    let (mut view, rules) = scene_with_rules();
    let town = Battle::observe(&view).town.unwrap().id;
    let prior = Assignment {
        mission: Mission::Guard(town),
        last_order: 1000,
        regroup: None,
    };
    let decide = |view: &PlayerView| {
        let battle = Battle::observe(view);
        let mut group = battle.own_regiments[0].clone();
        group.stance = CombatStance::Defensive;
        group.state = RegimentState::Moving;
        choose(
            &battle,
            &group,
            &rules,
            Personality::default(),
            Some(&prior),
            false,
            &BTreeSet::new(),
        )
    };
    // One unexplored tile, still on the first search ring after 4 ticks.
    let mut fog = view.fog.to_vec();
    fog[2 * view.map_width as usize + 10] = 0;
    view.fog = fog.into();
    view.tick = 1004;
    assert!(matches!(decide(&view), Some(Mission::Guard(_))));
    view.tick = 1000 + 6 * empire_contracts::generated::SIM_TPS;
    assert!(matches!(decide(&view), Some(Mission::Scout(_))));
    view.tick = 1004;
    let post = &mut view.regions.as_mut().unwrap()[0];
    post.owner_player_id = None;
    post.controller_player_id = None;
    assert!(matches!(decide(&view), Some(Mission::Capture(_, _))));
}
