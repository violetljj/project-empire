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
fn rejected_refill_yields_even_when_its_retry_matches_the_next_muster() {
    let (mut engine, mut ai, group) = muster(20);
    engine
        .world_mut()
        .regiments
        .as_mut()
        .unwrap()
        .refit_member(group, 320);
    let refilling = |orders: &[SimCommand]| {
        orders.iter().any(|order| {
            matches!(order, SimCommand::Reinforce { regiment_id, .. }
                if *regiment_id == group as i32)
        })
    };
    // The refit timer is not exposed to the AI. An unchanged roster is.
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
