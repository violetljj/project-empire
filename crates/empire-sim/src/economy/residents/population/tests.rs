use std::sync::Arc;

use empire_contracts::generated::{AgeId, RulesetId, SimCommand};

use crate::{
    content::ContentRegistry,
    economy::{EconomySystem, world_helpers::placement},
    engine::{Engine, MatchConfig},
};

fn town(house_capacity: i32, limit: Option<i32>, is_ai: bool) -> Engine {
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Feudal);
    config.max_population_cap = limit;
    config.players[0].is_ai = is_ai;
    config.map.placements.clear();
    config.map.player_starts.clear();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.add_system(EconomySystem::default());
    let stock = &mut engine.world_mut().players.get_mut(&0).unwrap().resources;
    stock.food = 1000;
    stock.wood = 1000;
    let rules = &mut engine.world_mut().residents.as_mut().unwrap().rules;
    rules.settlement_scan_ticks = 1;
    rules.tiers[0].capacity = house_capacity;
    rules.tiers[0].birth_interval_ticks = 2;
    rules.birth_pacing = None;
    engine
}

fn place(engine: &mut Engine, def: &str, x: i32, y: i32) -> u32 {
    engine
        .world_mut()
        .spawn_entity_at_tile(&placement(def.into(), 0, x, y), true)
        .unwrap()
}

fn ready(engine: &mut Engine) {
    for home in engine
        .world_mut()
        .residents
        .as_mut()
        .unwrap()
        .homes
        .values_mut()
    {
        home.birth_ticks = 2;
    }
}

fn train(building_id: u32, count: i32) -> SimCommand {
    SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id,
        unit_def_id: "spearman".into(),
        count,
    }
}

fn queued(engine: &Engine, camp: u32) -> usize {
    engine
        .world()
        .entities
        .get(camp)
        .unwrap()
        .production_queue
        .len()
}

#[test]
fn simultaneous_homes_share_one_vacancy_and_keep_the_other_timer() {
    let mut engine = town(2, None, false);
    let first = place(&mut engine, "house", 5, 8);
    let second = place(&mut engine, "house", 11, 8);
    let guard = place(&mut engine, "militia", 5, 5);
    place(&mut engine, "militia", 6, 5);
    place(&mut engine, "militia", 7, 5);
    engine.step(&[]);
    ready(&mut engine);
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(engine.world().players[&0].population_cap, 4);
    assert_eq!(engine.world().players[&0].population, 4);
    assert_eq!(city.homes[&first].birth_ticks, 0);
    assert_eq!(city.homes[&second].birth_ticks, 2);

    engine.world_mut().kill_entity(guard);
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people.len(), 2);
    assert_eq!(city.homes[&second].birth_ticks, 0);
    assert_eq!(engine.world().players[&0].population, 4);
}

#[test]
fn a_later_home_upgrade_releases_capacity_in_the_same_scan() {
    let mut engine = town(1, None, false);
    let first = place(&mut engine, "house", 5, 8);
    let second = place(&mut engine, "house", 11, 8);
    place(&mut engine, "villager", 11, 7);
    place(&mut engine, "militia", 7, 5);
    let tiers = &mut engine.world_mut().residents.as_mut().unwrap().rules.tiers;
    tiers[0].upgrade_ticks = 1;
    tiers[0].required_needs = 0;
    tiers[1].capacity = 2;
    engine.step(&[]);
    assert_eq!(engine.world().players[&0].population_cap, 2);
    ready(&mut engine);
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.homes[&second].tier, 1);
    assert_eq!(city.homes[&first].birth_ticks, 0);
    assert_eq!(engine.world().players[&0].population, 3);
    assert_eq!(engine.world().players[&0].population_cap, 3);
}

#[test]
fn a_paid_regiment_deploys_before_a_second_birth_for_humans_and_ai() {
    for is_ai in [false, true] {
        let mut engine = town(9, None, is_ai);
        let house = place(&mut engine, "house", 5, 8);
        let camp = place(&mut engine, "barracks", 11, 8);
        engine.step(&[]);
        ready(&mut engine);
        engine.step(&[train(camp, 2)]);
        assert_eq!(queued(&engine, camp), 2);
        assert_eq!(engine.world().players[&0].population, 1);
        ready(&mut engine);
        engine.world_mut().flags.instant_build = true;
        engine.step(&[]);
        let city = engine.world().residents.as_ref().unwrap();
        assert_eq!(city.people.len(), 1);
        assert_eq!(city.homes[&house].birth_ticks, 2);
        assert_eq!(engine.world().players[&0].population, 9);
        assert_eq!(queued(&engine, camp), 1);
    }
}

#[test]
fn cancellation_releases_a_birth_even_when_another_camp_has_a_long_queue() {
    let mut engine = town(16, None, false);
    let house = place(&mut engine, "house", 5, 8);
    let camp = place(&mut engine, "barracks", 11, 8);
    let other = place(&mut engine, "barracks", 5, 3);
    engine.step(&[]);
    ready(&mut engine);
    engine.step(&[train(camp, 1), train(other, 2)]);
    assert_eq!(queued(&engine, camp), 1);
    assert_eq!(queued(&engine, other), 2);
    assert_eq!(engine.world().players[&0].population, 0);
    assert_eq!(
        engine.world().residents.as_ref().unwrap().homes[&house].birth_ticks,
        2
    );
    engine.step(&[SimCommand::CancelTrain {
        player_id: 0,
        queued: None,
        building_id: camp,
        queue_index: 0,
    }]);
    assert_eq!(queued(&engine, camp), 0);
    assert_eq!(queued(&engine, other), 2);
    assert_eq!(engine.world().players[&0].population, 1);
    assert_eq!(
        engine.world().residents.as_ref().unwrap().homes[&house].birth_ticks,
        0
    );
}

#[test]
fn oversized_company_does_not_prevent_births_up_to_the_match_limit() {
    let mut engine = town(9, Some(3), false);
    place(&mut engine, "house", 5, 8);
    let camp = place(&mut engine, "barracks", 11, 8);
    engine.step(&[train(camp, 1)]);
    for _ in 0..4 {
        ready(&mut engine);
        engine.step(&[]);
    }
    assert_eq!(queued(&engine, camp), 1);
    assert_eq!(engine.world().players[&0].population_cap, 3);
    assert_eq!(engine.world().players[&0].population, 3);
}

#[test]
fn families_use_the_street_side_instead_of_a_pocket_between_bank_and_house() {
    for ai in [false, true] {
        for tiles in [1, 3] {
            let mut engine = town(2, None, ai);
            let home = place(&mut engine, "house", 5, 8);
            let world = engine.world_mut();
            // The closest north tile is clear, but all of its exits end in
            // trees or water. A diagonal between solids is not a street.
            for x in [4, 6] {
                world.nav.stamp_obstacle(x, 8 - tiles, 1, tiles, 1, None);
            }
            world.nav.stamp_obstacle(5, 7 - tiles, 1, 1, 1, None);
            let born = super::spawn_resident(world, home, 0, "villager").unwrap();
            let worker = world.entities.get(born).unwrap();
            assert_eq!((worker.x, worker.y), (4500, 8500));
            // Opening the far end restores the original distance/y/x order.
            world.nav.stamp_obstacle(5, 7 - tiles, 1, 1, -1, None);
            let next = super::spawn_resident(world, home, 0, "villager").unwrap();
            let worker = world.entities.get(next).unwrap();
            assert_eq!((worker.x, worker.y), (5500, 7500));
        }
    }
}
