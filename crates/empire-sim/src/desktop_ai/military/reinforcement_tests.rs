use std::sync::Arc;

use empire_contracts::generated::{
    AgeId, ResourceBundle, RevealMode, RulesetId, SimCommand, TerrainType,
};
use serde_json::{Value, json};

use crate::{
    content::ContentRegistry,
    desktop_ai::coordinator::Coordinator,
    engine::{Engine, MatchConfig},
};

// Two barracks, one damaged company. Only the eastern barracks is in refill
// range, while the western one can always recruit an entirely new company.
fn muster(home_edge: i32) -> (Engine, Coordinator, u32) {
    muster_with(home_edge, |_| {})
}

fn muster_with(
    home_edge: i32,
    configure: impl FnOnce(&mut MatchConfig),
) -> (Engine, Coordinator, u32) {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Feudal);
    config.reveal_mode = Some(RevealMode::Visible);
    config.players[0].is_ai = true;
    let map = &mut config.map;
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(0);
    map.player_starts = serde_json::from_value(json!([
        {"playerIndex":0,"tileX":3,"tileY":4}
    ]))
    .unwrap();
    // The player start also spawns a town and a lone scout around (3, 8).
    // Put the western barracks outside that scout's valid refill radius.
    map.placements = serde_json::from_value(json!([
        {"defId":"barracks","ownerId":0,"tileX":3,"tileY":17},
        {"defId":"barracks","ownerId":0,"tileX":16,"tileY":10},
        {"defId":"spearman","ownerId":0,"tileX":16,"tileY":14},
        {"defId":"spearman","ownerId":0,"tileX":17,"tileY":14},
        {"defId":"spearman","ownerId":0,"tileX":18,"tileY":14}
    ]))
    .unwrap();
    let indices: Vec<_> = (0..map.height * map.width)
        .map(|i| i32::from(i % map.width >= home_edge))
        .collect();
    map.territory = Some(serde_json::from_value(json!({
        "tileRegionIndices":indices,
        "regions":[
            {"id":"home","name":"Home","captureTile":{"x":3,"y":4},"values":[{"kind":"core_resource","tile":{"x":3,"y":4}}]},
            {"id":"east","name":"East","captureTile":{"x":22,"y":4},"values":[{"kind":"core_resource","tile":{"x":22,"y":4}}]}
        ]
    })).unwrap());
    configure(&mut config);
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    let world = engine.world_mut();
    let player = world.players.get_mut(&0).unwrap();
    player.resources = ResourceBundle {
        food: 1000,
        wood: 1000,
        stone: 1000,
        gold: 1000,
    };
    player.population_cap = 60;
    world.update_fog();
    let group = world
        .player_view(0)
        .unwrap()
        .regiments
        .into_iter()
        .find(|r| r.def_id == "spearman" && r.members.len() == 3)
        .expect("three-man eastern detachment")
        .id as u32;
    let ai = Coordinator::new(world).unwrap();
    (engine, ai, group)
}

fn orders(engine: &mut Engine, ai: &mut Coordinator, tick: u32) -> Vec<SimCommand> {
    engine.world_mut().tick = tick;
    ai.decide(engine.world(), &[], &[], None, |_| false)
}

fn assert_recruits(orders: &[SimCommand]) {
    assert!(
        orders.iter().any(|o| matches!(o, SimCommand::Train { .. })),
        "{orders:?}"
    );
    assert!(
        !orders
            .iter()
            .any(|o| matches!(o, SimCommand::Reinforce { .. })),
        "{orders:?}"
    );
}

#[test]
fn unsupplied_camp_does_not_block_home_recruitment() {
    let (mut engine, mut ai, group) = muster(12);
    let world = engine.world();
    assert!(
        world
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(world, 0, group)
            .is_none()
    );
    assert_recruits(&orders(&mut engine, &mut ai, 160));
}

#[test]
fn a_known_refit_hold_allows_recruitment_and_releases_at_expiry() {
    let (mut engine, mut ai, group) = muster(20);
    engine
        .world_mut()
        .regiments
        .as_mut()
        .unwrap()
        .refit_member(group, 320);
    assert_recruits(&orders(&mut engine, &mut ai, 160));
    let world = engine.world();
    let view = world.player_view(0).unwrap();
    assert!(view.refill_holds.contains(&(group as i32)));
    let visible: std::collections::BTreeSet<_> = view.own_entities.iter().map(|e| e.id).collect();
    let (_, foreign) = world.regiments.as_ref().unwrap().views_for(
        world,
        1,
        |id| visible.contains(&id),
        Vec::new(),
    );
    assert!(foreign.is_empty());
    assert!(orders(&mut engine, &mut ai, 320).iter().any(|order| {
        matches!(order, SimCommand::Reinforce { regiment_id, .. } if *regiment_id == group as i32)
    }));
}

#[test]
fn occupied_main_exit_cannot_spend_a_refill_on_a_sealed_side_yard() {
    let (mut engine, _, group) = muster_with(20, |config| {
        // An empty northern pocket, and a full three-deep southern file.
        // The last man can step east around the bend, out of the spawn line.
        let map = &mut config.map;
        for y in 8..=16 {
            for x in 14..=21 {
                if !matches!(
                    (x, y),
                    (16..=19, 10..=12) | (17, 9) | (17, 13..=15) | (18, 15)
                ) {
                    map.terrain[(y * map.width + x) as usize] = TerrainType::DeepWater;
                }
            }
        }
        for (i, man) in map.placements[2..].iter_mut().enumerate() {
            man.tile_x = 17;
            man.tile_y = 13 + i as i32;
        }
    });
    let w = engine.world_mut();
    let mut ai = super::Controller::default();
    let rules = w.regiments.as_ref().unwrap().rules.clone();
    let mut request = |w: &crate::engine::World| {
        ai.decide(&w.player_view(0).unwrap(), &rules).commands.iter().any(|order| {
            matches!(order, SimCommand::Reinforce { regiment_id, .. } if *regiment_id == group as i32)
        })
    };
    w.tick = 160;
    assert!(
        w.regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(w, 0, group)
            .is_none()
    );
    assert!(!request(w));
    let rear = w
        .entities
        .iter()
        .find(|a| a.def_id == "spearman" && a.y == 15500)
        .unwrap()
        .id;
    w.entities.get_mut(rear).unwrap().x += 1000;
    w.tick += super::DECISION_TICKS;
    assert!(
        w.regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(w, 0, group)
            .is_some()
    );
    assert!(request(w));
}

#[test]
fn rejected_refill_yields_even_when_its_retry_matches_the_next_muster() {
    let (mut engine, mut ai, group) = muster(20);
    // Block all exits at the eastern camp without changing the player's
    // observations. Only the simulation can know this purchase will fail.
    engine.world_mut().nav.stamp_obstacle(15, 9, 6, 5, 1, None);
    let refilling = |orders: &[SimCommand]| {
        orders.iter().any(|order| {
            matches!(order, SimCommand::Reinforce { regiment_id, .. }
                if *regiment_id == group as i32)
        })
    };
    assert!(refilling(&orders(&mut engine, &mut ai, 160)));
    let world = engine.world();
    assert!(
        world
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(world, 0, group)
            .is_none()
    );
    assert!(!refilling(&orders(&mut engine, &mut ai, 168)));
    engine.world_mut().nav.stamp_obstacle(15, 9, 6, 5, -1, None);
    let mut restored: Coordinator =
        serde_json::from_slice(&serde_json::to_vec(&ai).unwrap()).unwrap();
    assert_recruits(&orders(&mut engine, &mut restored, 320));
    assert!(refilling(&orders(&mut engine, &mut restored, 328)));
    let world = engine.world();
    assert!(
        world
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(world, 0, group)
            .is_some()
    );
}

#[test]
fn one_bed_is_enough_but_it_cannot_be_promised_to_a_second_draft() {
    let (mut engine, _, group) = muster(20);
    let world = engine.world_mut();
    world.tick = 160;
    let rules = world.regiments.as_ref().unwrap().rules.clone();
    let price = crate::regiments::reinforce_price(
        world.definition(0, "spearman").unwrap(),
        rules.profile(world.regiments.as_ref().unwrap().groups[&group].archetype),
    );
    let player = world.players.get_mut(&0).unwrap();
    player.population_cap = player.population + 1;
    player.resources = price.clone();
    let view = world.player_view(0).unwrap();
    let draft = SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: view
            .own_entities
            .iter()
            .find(|e| e.def_id == "barracks")
            .unwrap()
            .id,
        unit_def_id: "spearman".into(),
        count: 1,
    };
    let mut ai = super::Controller::default();
    let profile = super::Profile::for_level(empire_contracts::generated::AIDifficulty::Standard);
    let asks = |d: super::Decision| {
        d.commands.into_iter().any(|cmd| {
            matches!(cmd,
        SimCommand::Reinforce{regiment_id,..} if regiment_id==group as i32)
        })
    };
    assert!(!asks(ai.decide_at(&view, &rules, profile, &[draft])));
    world.tick += super::DECISION_TICKS;
    assert!(asks(ai.decide(&world.player_view(0).unwrap(), &rules)));
    assert_eq!(
        world
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(world, 0, group),
        Some(price)
    );
}

#[test]
fn a_detached_member_does_not_create_a_fake_vacancy() {
    let (mut engine, mut ai, group) = muster(20);
    let world = engine.world_mut();
    let member = world.regiments.as_ref().unwrap().groups[&group].members[0];
    let host = world
        .entities
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap()
        .id;
    world.entities.get_mut(member).unwrap().garrisoned_in_id = Some(host);
    assert!(
        world
            .player_view(0)
            .unwrap()
            .refill_holds
            .contains(&(group as i32))
    );
    assert!(
        !orders(&mut engine, &mut ai, 160).iter().any(|cmd| matches!(
       cmd, SimCommand::Reinforce{regiment_id,..} if *regiment_id == group as i32))
    );
}
