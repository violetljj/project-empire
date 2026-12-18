use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{RevealMode, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

fn frontier() -> (OpeningRaid, PlayerView, u32) {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    let mut other = config.players[0].clone();
    other.player_id = 1;
    other.team = 1;
    config.players.push(other);
    config.players[0].civ_id = "steppe_khanate".into();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.player_starts.clear();
    config.map.placements = serde_json::from_value(json!([
        {"defId":"town_center","ownerId":0,"tileX":8,"tileY":12},
        {"defId":"nomad_horse_archer","ownerId":0,"tileX":4,"tileY":7},
        {"defId":"nomad_horse_archer","ownerId":0,"tileX":4,"tileY":8},
        {"defId":"militia","ownerId":0,"tileX":7,"tileY":5},
        {"defId":"militia","ownerId":0,"tileX":8,"tileY":5},
        {"defId":"militia","ownerId":0,"tileX":9,"tileY":5},
        {"defId":"farm","ownerId":1,"tileX":20,"tileY":7}
    ]))
    .unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    player.age = AgeId::Feudal;
    player.diplomacy.insert(1, DiplomaticStance::Enemy);
    engine.world_mut().update_fog();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.military_delegated = true;
    view.treaty_remaining_ticks = 0;
    for e in &mut view.own_entities {
        e.stance = CombatStance::Defensive;
        e.action = EntityActionState::Idle;
    }
    let farm = view
        .visible_enemies
        .iter()
        .find(|e| e.def_id == "farm")
        .unwrap()
        .id;
    let mut raid = OpeningRaid::default();
    // First seen by the old opening patrol. Its stance, claim and live target
    // must not survive the age order, only the position can be remembered.
    view.age = AgeId::Dark;
    let mut orders = Vec::new();
    raid.orders(&view, true, false, &BTreeSet::new(), &mut orders);
    assert!(orders.iter().any(|o| matches!(o,
        SimCommand::AttackTarget { target_entity_id, .. } if *target_entity_id == farm
    )));
    let mut advancing = view.clone();
    advancing.desktop_city = None;
    raid.orders(&advancing, true, false, &BTreeSet::new(), &mut Vec::new());
    assert!(raid.members().is_empty());
    view.age = AgeId::Feudal;
    view.tick += 2_000;
    (raid, view, farm)
}

fn decide(raid: &mut OpeningRaid, view: &PlayerView) -> Vec<SimCommand> {
    let mut result = Vec::new();
    raid.orders(view, true, false, &BTreeSet::new(), &mut result);
    result
}

#[test]
fn a_remembered_worksite_is_only_a_waypoint_until_rediscovered() {
    let (raid, mut view, farm) = frontier();
    let mut raid: OpeningRaid =
        serde_json::from_value(serde_json::to_value(raid).unwrap()).unwrap();
    let mut hidden = view.clone();
    hidden.visible_enemies.clear();
    hidden.fog = vec![1; hidden.fog.len()].into();
    let orders = decide(&mut raid, &hidden);
    assert!(
        matches!(orders.as_slice(), [SimCommand::Move { entity_ids, target, .. }]
        if entity_ids.len() == 2 && target.x > 10_000 && target.x < 20_000)
    );
    hidden.tick += RAID_REVIEW_TICKS;
    assert!(decide(&mut raid, &hidden).is_empty());
    let mut empty_site = raid.clone();
    hidden.fog = view.fog.clone();
    assert!(decide(&mut empty_site, &hidden).is_empty());
    assert!(empty_site.members().is_empty());
    view.tick = hidden.tick;
    for actor in &mut view.own_entities {
        if raid.members().contains(&actor.id) {
            actor.x = 15_500;
            actor.action = EntityActionState::Moving;
        }
    }
    assert!(matches!(decide(&mut raid, &view).as_slice(),
        [SimCommand::AttackTarget { target_entity_id, .. }] if *target_entity_id == farm));
    view.tick += RAID_REVIEW_TICKS;
    assert!(decide(&mut raid, &view).is_empty());
    view.desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap()
        .plunder_balance = 999;
    assert!(decide(&mut raid, &view).is_empty());
    assert!(raid.members().is_empty());
}

#[test]
fn border_patrol_does_not_override_a_truce_a_field_order_or_a_home_alarm() {
    let (mut raid, mut view, _) = frontier();
    view.other_players[0].has_truce = true;
    assert!(decide(&mut raid, &view).is_empty());
    view.other_players[0].has_truce = false;
    let town = view
        .own_entities
        .iter()
        .position(|e| e.def_id == "town_center")
        .unwrap();
    view.own_entities[town].town_bell_active = true;
    assert!(decide(&mut raid, &view).is_empty());
    view.own_entities[town].town_bell_active = false;
    view.visible_enemies.clear();
    view.fog = vec![1; view.fog.len()].into();
    let mut light = view.clone();
    light.own_entities.retain(|e| e.def_id != "militia");
    let mut test = raid.clone();
    assert!(decide(&mut test, &light).is_empty());
    assert_eq!(decide(&mut raid, &view).len(), 1);
    let group = raid.members().clone();
    let mut retreat = raid.clone();
    let mut commands = vec![SimCommand::Stop {
        player_id: view.player_id,
        entity_ids: group.iter().copied().collect(),
        queued: None,
    }];
    let protected = commands.clone();
    view.tick += 8;
    raid.orders(&view, false, false, &BTreeSet::new(), &mut commands);
    assert_eq!(commands, protected);
    assert!(raid.members().is_empty());
    retreat.orders(&view, false, false, &group, &mut Vec::new());
    assert!(retreat.members().is_empty());
}

#[test]
fn a_relief_patrol_rechecks_a_known_farm_but_never_attacks_its_hidden_id() {
    let (mut raid, mut view, _) = frontier();
    view.age = AgeId::Dark;
    view.fog = vec![1; view.fog.len()].into();
    view.visible_enemies.clear();
    let mut truce = view.clone();
    truce.other_players[0].has_truce = true;
    assert!(decide(&mut raid.clone(), &truce).is_empty());
    let first = decide(&mut raid, &view);
    assert!(
        first.iter().any(
            |o| matches!(o, SimCommand::Move{target,..} if target.x>10_000 && target.x<20_000)
        )
    );
    assert!(
        !first
            .iter()
            .any(|o| matches!(o, SimCommand::AttackTarget { .. }))
    );
    view.tick += RAID_REVIEW_TICKS;
    assert!(
        !decide(&mut raid, &view)
            .iter()
            .any(|o| matches!(o, SimCommand::Move { .. }))
    );
}

#[test]
fn locally_exhausted_patrol_can_reach_another_known_frontier() {
    let (mut raid, mut view, _) = frontier();
    let at = Vec2i { x: 1500, y: 1500 };
    raid.dispatched = true;
    view.fog = vec![1; view.fog.len()].into();
    assert!(raid.relay(&view, &at, (19, 8)).is_none());
    let mut fog = view.fog.to_vec();
    fog[(view.map_width * 8 + 15) as usize] = 0;
    view.fog = fog.into();
    let next = raid.relay(&view, &at, (19, 8)).unwrap();
    let (x, y) = scout::tile(&next);
    assert!(view.is_explored(x, y));
    view.treaty_remaining_ticks = 1;
    assert!(raid.relay(&view, &at, (19, 8)).is_none());
    view.treaty_remaining_ticks = 0;
    view.other_players[0].has_truce = true;
    assert!(raid.relay(&view, &at, (19, 8)).is_none());
}
