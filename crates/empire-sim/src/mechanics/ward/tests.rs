use super::*;
use std::sync::Arc;

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    mechanics::network,
};
use empire_contracts::{generated::TerrainType, map::MapEntityPlacement};
use serde_json::{Value, json};

fn fixture() -> Engine {
    let fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.map.placements.clear();
    config.map.player_starts.clear();
    config.map.terrain.fill(TerrainType::Grass);
    config.map.elevation.fill(0);
    let mut registry = fixture["registry"].clone();
    let mut cart = registry["entities"]
        .as_array()
        .unwrap()
        .iter()
        .find(|def| def["id"] == "villager")
        .unwrap()
        .clone();
    cart["id"] = json!("test_cart");
    cart["tags"] = json!(["unit", "trade"]);
    registry["entities"].as_array_mut().unwrap().push(cart);
    let civ = &config.players[0].civ_id;
    registry["triggers"] = json!([{"actions":[{"type":"civilization_mechanics", "params":{
        "civilizations":{(civ):{"mechanics":{
            "ward":{"gridSizeTiles":12,"snapStepTiles":2,"officialDefId":"ward_official","taxIntervalTicks":20,
                "taxPerBuilding":2,"taxPerCombination":7,"combinations":[{"id":"pair",
                "requiredTags":["house","market"],"productionBonusBps":1000,"gatherBonusBps":2000}]},
            "network":{"buildingTags":["house","market"],"linkRadiusTiles":6,"sharedVision":true,
                "visionPerNodeTiles":2,"tradeBonusPerNodeBps":1500}
        }}}
    }}]}]);
    let registry =
        Arc::new(ContentRegistry::from_json(&serde_json::to_vec(&registry).unwrap()).unwrap());
    let (registry, state) = crate::mechanics::load(registry, &config.players).unwrap();
    let mut engine = Engine::new(registry, config).unwrap();
    engine.world_mut().mechanics = state;
    engine
}

fn spawn(world: &mut World, def: &str, x: i32, y: i32) -> u32 {
    world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.to_owned(),
                owner_id: 0,
                tile_x: x,
                tile_y: y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
}

#[test]
fn completed_ward_boosts_the_whole_ward_until_a_required_building_is_lost() {
    let mut engine = fixture();
    let world = engine.world_mut();
    let house = spawn(world, "house", 2, 2);
    let farm = spawn(world, "farm", 2, 6);
    let rule = rule(world, 0).unwrap();
    let def = world.get_def_for_entity(world.entities.get(house).unwrap());
    assert_eq!(snap_tile(rule, def, 5, 7), (4, 6));
    assert_eq!(delivery(world, farm, 20), 20);
    spawn(world, "market", 14, 2); // Beyond the ward boundary.
    assert_eq!(delivery(world, farm, 20), 20);
    let market = spawn(world, "market", 6, 2);
    step(world);
    assert_eq!(delivery(world, farm, 20), 24);
    assert_eq!(
        hud(world, 0).0.unwrap()[0].combinations[0]
            .matched_tags
            .len(),
        2
    );
    world.tick = 9;
    assert_eq!(
        extra_production_ticks(world, world.entities.get(house).unwrap()),
        1
    );
    world.kill_entity(market);
    assert_eq!(delivery(world, farm, 20), 20);
    assert_eq!(
        hud(world, 0).0.unwrap()[0].combinations[0]
            .matched_tags
            .len(),
        1
    );
}

#[test]
fn a_tax_visit_is_single_credit_and_a_dead_official_collects_nothing() {
    let run = || {
        let mut engine = fixture();
        let world = engine.world_mut();
        spawn(world, "house", 3, 3);
        spawn(world, "market", 7, 3);
        let official = spawn(world, "ward_official", 2, 3);
        // A second official in this ward cannot collect the same tax twice.
        spawn(world, "ward_official", 2, 4);
        let initial = world.players[&0].resources.gold;
        step(world);
        assert_eq!(world.players[&0].resources.gold, initial + 11);
        assert_eq!(hud(world, 0).1.unwrap()[0].tax_collected, 11);
        for id in officials(world, 0, rule(world, 0).unwrap()) {
            world.kill_entity(id);
        }
        assert!(
            world
                .entities
                .get(official)
                .is_none_or(|actor| actor.hp == 0)
        );
        world.tick += 20;
        step(world);
        assert_eq!(world.players[&0].resources.gold, initial + 11);
        assert!(hud(world, 0).1.unwrap().is_empty());
        engine.state_hash()
    };
    assert_eq!(run(), run());
}

#[test]
fn splitting_a_trade_and_lookout_network_removes_its_live_bonuses() {
    let mut engine = fixture();
    let world = engine.world_mut();
    let a = spawn(world, "market", 2, 4);
    let bridge = spawn(world, "house", 7, 4);
    let c = spawn(world, "market", 12, 4);
    let cart = spawn(world, "test_cart", 2, 8);
    use crate::{
        economy::EconomySystem,
        engine::{Phase, TickSystem},
    };
    use empire_contracts::generated::SimCommand;
    let mut economy = EconomySystem::default();
    let order = SimCommand::Trade {
        player_id: 0,
        queued: None,
        entity_ids: vec![cart],
        target_market_id: c as i32,
    };
    economy.command(&order, world);
    assert_eq!(
        world.entities.get(cart).unwrap().trade_home_market_id,
        Some(a)
    );
    world.update_fog();
    assert_eq!(
        network::hud(world, 0).unwrap()[0].entity_ids,
        [a, bridge, c]
    );
    assert_eq!(network::trade_yield(world, 0, a, 100), 130);
    assert_eq!(
        network::sight(world, c).unwrap(),
        world
            .get_def_for_entity(world.entities.get(a).unwrap())
            .vision_radius_tiles
            .max(
                world
                    .get_def_for_entity(world.entities.get(c).unwrap())
                    .vision_radius_tiles
            )
            + 4
    );
    world.kill_entity(bridge);
    economy.run(Phase::TradeAndGates, world);
    assert_eq!(world.entities.get(cart).unwrap().trade_home_market_id, None);
    world.update_fog();
    assert_eq!(network::hud(world, 0).unwrap().len(), 2);
    assert_eq!(network::trade_yield(world, 0, a, 100), 100);
    assert_eq!(network::sight(world, c), None);
}

#[test]
fn a_normally_trained_official_finishes_its_rally_and_patrols_two_wards() {
    use crate::{economy::EconomySystem, nav::MovementSystem};
    use empire_contracts::generated::SimCommand;

    let mut engine = fixture();
    engine.add_system(EconomySystem::default());
    engine.add_system(MovementSystem::default());
    let world = engine.world_mut();
    let workshop = spawn(world, "ward_workshop", 2, 8);
    let remote = spawn(world, "house", 15, 8);
    let unit_id = rule(world, 0).unwrap().official_def_id.clone();
    world.recompute_populations();
    engine.step(&[SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: workshop,
        unit_def_id: unit_id.clone(),
        count: 1,
    }]);
    let world = engine.world();
    assert_eq!(
        world.entities.get(workshop).unwrap().production_queue[0].id,
        unit_id
    );
    assert!(world.entities.get(workshop).unwrap().rally_point.is_some());
    let mut first_payment = None;
    for _ in 0..1400 {
        engine.step(&[]);
        let world = engine.world();
        let officials = hud(world, 0).1.unwrap();
        let Some(official) = officials.first().filter(|o| o.tax_collected > 0) else {
            continue;
        };
        let first = *first_payment.get_or_insert(official.tax_collected);
        let actor = world.entities.get(official.entity_id).unwrap();
        if official.tax_collected > first
            && can_interact(world, actor, world.entities.get(remote).unwrap())
        {
            return;
        }
    }
    panic!(
        "trained official did not visit and tax both wards: {:?}",
        hud(engine.world(), 0).1
    );
}
