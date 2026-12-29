use std::sync::Arc;

mod shift;

use empire_contracts::generated::{
    ResidentState, RulesetId, SimCommand, SimCommandDraftRole, Vec2i,
};
use serde_json::Value;

use crate::{
    content::ContentRegistry,
    economy::{EconomySystem, world_helpers::placement},
    engine::{Engine, MatchConfig},
};

pub(super) fn town() -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../fixtures/settlement.json")).unwrap();
    let catalogue: Value =
        serde_json::from_str(include_str!("../../ai/fixtures/pure.json")).unwrap();
    fixture["registry"]["entities"]
        .as_array_mut()
        .unwrap()
        .extend(
            catalogue["definitions"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|d| {
                    matches!(
                        d["id"].as_str(),
                        Some(
                            "mining_camp"
                                | "lumber_camp"
                                | "militia"
                                | "palisade_wall"
                                | "barracks"
                        )
                    )
                })
                .cloned(),
        );
    let registry = Arc::new(
        ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"]).unwrap()).unwrap(),
    );
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.placements.clear();
    config.map.player_starts.clear();
    let mut engine = Engine::new(registry, config).unwrap();
    engine.add_system(EconomySystem::default());
    engine
}

pub(super) fn place(engine: &mut Engine, def: &str, x: i32, y: i32) -> u32 {
    engine
        .world_mut()
        .spawn_entity_at_tile(&placement(def.into(), 0, x, y), true)
        .unwrap()
}

#[test]
fn opening_a_workplace_releases_birth_progress_accumulated_at_the_slower_rate() {
    let mut engine = town();
    let house = place(&mut engine, "house", 8, 8);
    for x in 4..11 {
        place(&mut engine, "villager", x, 6);
    }
    let rules = &mut engine.world_mut().residents.as_mut().unwrap().rules;
    rules.settlement_scan_ticks = 1;
    rules.tiers[0].capacity = 12;
    rules.tiers[0].birth_interval_ticks = 10;
    rules.birth_pacing.as_mut().unwrap().calm_ticks = 1;
    for _ in 0..13 {
        engine.step(&[]);
    }
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people.len(), 7);
    assert_eq!(city.homes[&house].birth_ticks, 12);

    let post = place(&mut engine, "farm", 12, 8);
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people.len(), 8);
    assert_eq!(city.homes[&house].birth_ticks, 0);
    assert_eq!(city.jobs[&post].assigned, city.jobs[&post].slots);
}

#[test]
fn simultaneous_households_draw_from_one_workforce_budget_without_evictions() {
    let mut engine = town();
    let homes = [5, 9, 13].map(|x| place(&mut engine, "house", x, 8));
    for x in 4..9 {
        place(&mut engine, "villager", x, 6);
    }
    let rules = &mut engine.world_mut().residents.as_mut().unwrap().rules;
    rules.settlement_scan_ticks = 1;
    rules.tiers[0].capacity = 8;
    rules.tiers[0].birth_interval_ticks = 2;
    rules.prosperity.target_population = 6;
    let pace = rules.birth_pacing.as_mut().unwrap();
    pace.reserve = 3;
    pace.jobs_per_helper = Some(1);
    for _ in 0..24 {
        engine.step(&[]);
    }
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people.len(), 6);
    assert_eq!(city.player_view(0).workforce_target, Some(6));
    assert!(homes.iter().any(|id| city.homes[id].birth_ticks >= 2));
    let site = place(&mut engine, "farm", 12, 12);
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    let goal = city.player_view(0).workforce_target.unwrap();
    assert!(goal > 6);
    assert!(city.people.len() > 6 && city.people.len() <= goal as usize);
    let before = city.people.len();
    engine.world_mut().entities.get_mut(site).unwrap().hp = 0;
    for _ in 0..4 {
        engine.step(&[]);
    }
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.player_view(0).workforce_target, Some(6));
    assert_eq!(city.people.len(), before);
}

#[test]
fn idle_neighbours_take_distinct_walks_and_give_way_to_orders_and_work() {
    use crate::nav::MovementSystem;
    use std::collections::BTreeSet;
    let mut engine = town();
    engine.add_system(MovementSystem::default());
    place(&mut engine, "house", 8, 8);
    let a = place(&mut engine, "villager", 7, 8);
    let b = place(&mut engine, "villager", 7, 8);
    engine
        .world_mut()
        .residents
        .as_mut()
        .unwrap()
        .rules
        .settlement_scan_ticks = 1;
    let stock = engine.world().players[&0].resources.clone();
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    let goals: BTreeSet<_> = [a, b]
        .iter()
        .map(|id| {
            let p = &city.people[id];
            let at = engine
                .world()
                .entities
                .get(*id)
                .unwrap()
                .waypoints
                .last()
                .unwrap();
            assert_eq!(p.state, ResidentState::Idle);
            (at.x, at.y)
        })
        .collect();
    assert_eq!(goals.len(), 2);
    let before = {
        let actor = engine.world().entities.get(b).unwrap();
        (actor.x, actor.y)
    };
    engine.step(&[]);
    let actor = engine.world().entities.get(b).unwrap();
    assert_ne!((actor.x, actor.y), before);
    assert_eq!(engine.world().players[&0].resources, stock);

    let field = place(&mut engine, "farm", 12, 8);
    engine.step(&[SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![a],
        target: Vec2i { x: 4500, y: 4500 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people[&a].job, None);
    assert_eq!(city.people[&b].job, Some(field));
    assert_eq!(
        engine.world().entities.get(a).unwrap().march_goal,
        Some(Vec2i { x: 4500, y: 4500 })
    );
}

#[test]
fn a_posted_resident_finishes_a_manual_march_before_returning_to_work() {
    use crate::nav::MovementSystem;
    let mut engine = town();
    engine.add_system(MovementSystem::default());
    let farm = place(&mut engine, "farm", 8, 8);
    let worker = place(&mut engine, "villager", 7, 8);
    engine.step(&[]);
    let food = engine.world().players[&0].resources.food;
    let goal = Vec2i { x: 4500, y: 4500 };
    engine.step(&[SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![worker],
        target: goal.clone(),
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }]);
    let mut visited = false;
    for _ in 0..500 {
        let world = engine.world();
        let actor = world.entities.get(worker).unwrap();
        assert_eq!(
            world.residents.as_ref().unwrap().people[&worker].job,
            Some(farm)
        );
        visited |= (actor.x - goal.x).abs() < 300 && (actor.y - goal.y).abs() < 300;
        if actor.carry_amount > 0 || world.players[&0].resources.food > food {
            assert!(visited, "work resumed before the ordered destination");
            return;
        }
        engine.step(&[]);
    }
    panic!("worker did not resume the reserved job");
}

#[test]
fn a_house_waits_for_food_and_a_full_birth_interval() {
    let mut engine = town();
    let house = place(&mut engine, "house", 6, 6);
    let city = engine.world_mut().residents.as_mut().unwrap();
    city.rules.settlement_scan_ticks = 1;
    city.rules.tiers[0].birth_interval_ticks = 3;
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .resources
        .food = 0;
    for _ in 0..4 {
        engine.step(&[]);
    }
    let occupants = |e: &Engine| {
        e.world()
            .residents
            .as_ref()
            .unwrap()
            .entity_view(house)
            .residents
    };
    assert_eq!(occupants(&engine), Some(0));
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .resources
        .food = 1;
    for _ in 0..2 {
        engine.step(&[]);
    }
    assert_eq!(occupants(&engine), Some(0));
    engine.step(&[]);
    assert_eq!(occupants(&engine), Some(1));
}

#[test]
fn a_draft_group_keeps_identity_and_returns_to_its_reserved_workplace() {
    let mut engine = town();
    let farmer = place(&mut engine, "villager", 7, 8);
    let field = place(&mut engine, "farm", 8, 8);
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people[&farmer].job, Some(field));
    let center = Vec2i {
        x: engine.world().entities.get(farmer).unwrap().x,
        y: engine.world().entities.get(farmer).unwrap().y,
    };
    engine.step(&[SimCommand::Draft {
        player_id: 0,
        queued: None,
        center,
        radius: 1000,
        role: SimCommandDraftRole::Militia,
    }]);
    let city = engine.world().residents.as_ref().unwrap();
    let drafted = city.entity_view(farmer);
    assert_eq!(drafted.resident_state, Some(ResidentState::Drafted));
    assert_eq!(
        engine.world().entities.get(farmer).unwrap().def_id,
        city.rules.militia_def_id
    );
    assert_eq!(city.people[&farmer].job, Some(field));
    engine.step(&[SimCommand::Disband {
        player_id: 0,
        queued: None,
        draft_group_id: drafted.draft_group_id.unwrap(),
    }]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(
        engine.world().entities.get(farmer).unwrap().def_id,
        city.resident_def_id()
    );
    assert_eq!(city.people[&farmer].job, Some(field));
    assert_eq!(city.entity_view(farmer).draft_group_id, None);
}

#[test]
fn drafted_repairers_restore_a_damaged_wall_without_a_manual_repair_order() {
    let mut engine = town();
    let resident = place(&mut engine, "villager", 7, 8);
    let wall = place(&mut engine, "palisade_wall", 8, 8);
    let damaged = {
        let wall = engine.world_mut().entities.get_mut(wall).unwrap();
        wall.hp -= 26;
        wall.hp
    };
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .resources
        .wood = 8;
    let actor = engine.world().entities.get(resident).unwrap();
    let center = Vec2i {
        x: actor.x,
        y: actor.y,
    };
    engine.step(&[SimCommand::Draft {
        player_id: 0,
        queued: None,
        center,
        radius: 1000,
        role: SimCommandDraftRole::Repair,
    }]);
    let world = engine.world();
    assert_eq!(
        world
            .residents
            .as_ref()
            .unwrap()
            .entity_view(resident)
            .resident_state,
        Some(ResidentState::Drafted)
    );
    assert!(world.entities.get(wall).unwrap().hp > damaged);
    assert!(world.players[&0].resources.wood < 8);
}

#[test]
fn builders_keep_their_jobs_but_their_workplace_reports_the_missing_production() {
    use empire_contracts::generated::{WorkplaceOutput, WorkplaceStopReason};
    let mut engine = town();
    let a = place(&mut engine, "villager", 7, 6);
    let b = place(&mut engine, "villager", 7, 7);
    let field = place(&mut engine, "farm", 8, 6);
    engine.step(&[]);
    let house = engine
        .world_mut()
        .spawn_entity_at_tile(&placement("house".into(), 0, 14, 14), false)
        .unwrap();
    let help = |id| SimCommand::Gather {
        player_id: 0,
        queued: None,
        entity_ids: vec![id],
        resource_entity_id: house,
    };
    let site = |e: &Engine| e.world().residents.as_ref().unwrap().entity_view(field);
    engine.step(&[help(a), help(b)]);
    assert_eq!(
        site(&engine).stop_reason,
        Some(WorkplaceStopReason::NoWorkers)
    );
    assert_eq!(site(&engine).workers.unwrap().assigned, 2);
    engine.step(&[SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![a, b],
    }]);
    assert_eq!(site(&engine).output, Some(WorkplaceOutput::Normal));
}

#[test]
fn foundations_fill_from_standby_then_low_priority_and_yield_to_manual_orders() {
    let mut engine = town();
    let mine = place(&mut engine, "mining_camp", 6, 6);
    let farm = place(&mut engine, "farm", 8, 8);
    let miner = place(&mut engine, "villager", 5, 6);
    let farmer = place(&mut engine, "villager", 7, 8);
    let idle = place(&mut engine, "villager", 12, 11);
    let city = engine.world_mut().residents.as_mut().unwrap();
    city.rules.max_builders_per_foundation = 2;
    for job in city.rules.workplaces.values_mut() {
        job.slots = 1;
    }
    engine.step(&[]);
    let house = engine
        .world_mut()
        .spawn_entity_at_tile(&placement("house".into(), 0, 12, 12), false)
        .unwrap();
    engine.step(&[]);
    let city = engine.world().residents.as_ref().unwrap();
    assert_eq!(city.people[&idle].auto_foundation, Some(house));
    assert_eq!(city.people[&miner].auto_foundation, Some(house));
    assert_eq!(city.people[&miner].job, Some(mine));
    assert_eq!(city.people[&farmer].auto_foundation, None);

    engine.step(&[SimCommand::Gather {
        player_id: 0,
        queued: None,
        entity_ids: vec![farmer],
        resource_entity_id: house,
    }]);
    let world = engine.world();
    let city = world.residents.as_ref().unwrap();
    assert_eq!(city.people[&farmer].job, Some(farm));
    assert_eq!(city.people[&farmer].auto_foundation, None);
    assert_eq!(city.people[&idle].auto_foundation, None);
    assert!(super::foundations::building(
        world.entities.get(farmer).unwrap(),
        house
    ));
    assert_eq!(
        world
            .entities
            .iter()
            .filter(|actor| super::foundations::building(actor, house))
            .count(),
        2
    );
}
