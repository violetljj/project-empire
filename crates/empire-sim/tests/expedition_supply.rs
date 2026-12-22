use std::sync::Arc;

use empire_contracts::generated::{RulesetId, SimCommand, SimCommandProposeTermsKind, SimEvent};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    regiments::RegimentSystem,
    rules::RulesSystem,
};
use serde_json::{Value, json};

// Three strips on a 24×24 map: seat 0's home, seat 1's home, then neutral.
// A partial regiment of three two-population spears and its barracks start in seat 1's strip.
fn frontier(occupation: bool) -> (Engine, Vec<u32>) {
    let mut registry: Value = serde_json::from_slice(include_bytes!(
        "../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let spear = registry["entities"]
        .as_array_mut()
        .unwrap()
        .iter_mut()
        .find(|e| e["id"] == "spearman")
        .unwrap();
    spear["populationCost"] = json!(2);
    let mut params = json!({
        "captureTicks": 2, "captureRadiusTiles": 2, "regionLossWeariness": 1,
        "tributeGold": 30, "tributeIntervalTicks": 400
    });
    if occupation {
        params["reinforceOwnedRegionOnly"] = true.into();
        params["expeditionWearinessPerPop"] = 2.into();
        params["expeditionWearinessCap"] = 7.into();
    }
    registry["triggers"].as_array_mut().unwrap().push(json!({
        "id":"frontier-rules", "event":"onTick", "enabled":true,
        "actions":[{"type":"limited_war", "params":params}]
    }));
    let mut fixture: Value =
        serde_json::from_str(include_str!("../src/economy/fixtures/settlement.json")).unwrap();
    let config = &mut fixture["config"];
    let mut rival = config["players"][0].clone();
    rival["playerId"] = 1.into();
    rival["team"] = 1.into();
    config["players"].as_array_mut().unwrap().push(rival);
    let map = &mut config["map"];
    let regions: Vec<_> = [4, 12, 20]
        .into_iter()
        .map(|x| {
            json!({
                "id":format!("r{x}"), "name":format!("region {x}"), "captureTile":{"x":x,"y":15},
                "values":[{"kind":"strategic_pass","tile":{"x":x,"y":15}}]
            })
        })
        .collect();
    map["territory"] = json!({"regions":regions,
        "tileRegionIndices":(0..24*24).map(|i| (i%24)/8).collect::<Vec<_>>()});
    map["playerStarts"] = json!([
        {"playerIndex":0,"tileX":2,"tileY":2},{"playerIndex":1,"tileX":10,"tileY":2}
    ]);
    let placement = |id, owner, x, y| json!({"defId":id,"ownerId":owner,"tileX":x,"tileY":y});
    map["placements"] = json!([
        placement("town_center", 0, 1, 1),
        placement("town_center", 1, 10, 1),
        placement("barracks", 0, 10, 11),
        placement("spearman", 0, 11, 15),
        placement("spearman", 0, 12, 15),
        placement("spearman", 0, 13, 15)
    ]);
    let mut config: MatchConfig = serde_json::from_value(config.take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    let registry = ContentRegistry::from_json(&serde_json::to_vec(&registry).unwrap()).unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.add_system(RegimentSystem);
    engine.add_system(RulesSystem);
    let stock = &mut engine.world_mut().players.get_mut(&0).unwrap().resources;
    stock.food = 1_000;
    stock.wood = 1_000;
    let members = engine
        .world()
        .entities
        .iter()
        .filter(|e| e.def_id == "spearman")
        .map(|e| e.id)
        .collect();
    (engine, members)
}

fn sign_peace(engine: &mut Engine, subject_id: i32) {
    engine.step(&[SimCommand::ProposeTerms {
        player_id: 0,
        queued: None,
        target_player_id: 1,
        kind: SimCommandProposeTermsKind::Peace,
        subject_id,
    }]);
    let offer_id = engine.world().terms_offers.values().next().unwrap().id;
    engine.step(&[SimCommand::RespondTerms {
        player_id: 1,
        queued: None,
        offer_id,
        accept: true,
    }]);
    assert!(
        engine
            .world()
            .events
            .iter()
            .any(|event| matches!(event, SimEvent::TermsResolved { accepted: true, .. }))
    );
}

#[test]
fn occupation_disables_the_same_reinforcement_plan_used_by_the_command_until_cession() {
    let (mut engine, members) = frontier(true);
    let id = members[0];
    let command = SimCommand::Reinforce {
        player_id: 0,
        queued: None,
        regiment_id: id as i32,
    };
    let preview = |e: &Engine| {
        e.world()
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(e.world(), 0, id)
    };
    assert!(preview(&engine).is_none(), "enemy barracks location");
    engine.step(&[]);
    engine.step(&[]);
    let region = &engine.world().region_views(-1).unwrap()[1];
    assert_eq!(
        (region.owner_player_id, region.controller_player_id),
        (Some(1), Some(0))
    );
    let food = engine.world().players[&0].resources.food;
    assert!(preview(&engine).is_none(), "occupation alone is not supply");
    engine.step(std::slice::from_ref(&command));
    assert!(engine.world().events.iter().any(|event| matches!(event, SimEvent::CommandRejected { reason, .. } if reason == "Reinforcement unavailable")));
    assert_eq!(engine.world().players[&0].resources.food, food);
    sign_peace(&mut engine, 1);
    assert_eq!(
        engine.world().region_views(-1).unwrap()[1].owner_player_id,
        Some(0)
    );
    let cost = preview(&engine).expect("cession makes the same barracks usable");
    engine.step(&[command]);
    assert!(cost.food > 0);
    assert_eq!(engine.world().players[&0].resources.food, food - cost.food);
    assert!(
        engine
            .world()
            .entities
            .iter()
            .filter(|e| e.def_id == "spearman")
            .count()
            > members.len()
    );
}

#[test]
fn occupied_local_camp_explains_the_block_but_locates_a_valid_home_barracks() {
    use empire_sim::regiments::RefillBlock;
    let (mut engine, members) = frontier(true);
    let west = serde_json::from_value(json!({
        "defId":"barracks", "ownerId":0, "tileX":2, "tileY":11
    }))
    .unwrap();
    let home = engine
        .world_mut()
        .spawn_entity_at_tile(&west, true)
        .unwrap();
    engine.step(&[]);
    engine.step(&[]);
    engine.world_mut().update_fog();
    let quote = |e: &Engine, hide_flag: bool| {
        let w = e.world();
        let mut seat = w.player_view(0).unwrap();
        if hide_flag {
            let east = seat
                .regions
                .as_mut()
                .unwrap()
                .iter_mut()
                .find(|r| r.id == "r12")
                .unwrap();
            east.capture = None;
        }
        w.regiments
            .as_ref()
            .unwrap()
            .reinforcement_hint(w, &seat, members[0])
            .unwrap()
    };
    let blocked = quote(&engine, false);
    assert_eq!(blocked.camp, Some(home));
    assert_eq!(blocked.blocked, Some(RefillBlock::Occupation));
    assert!(blocked.cost.is_none());
    let hidden = quote(&engine, true);
    assert_eq!(hidden.camp, Some(home));
    assert_eq!(hidden.blocked, Some(RefillBlock::Outside));
    sign_peace(&mut engine, 1);
    let local = quote(&engine, false);
    assert_ne!(local.camp, Some(home));
    assert_eq!(local.blocked, None);
    assert!(local.count > 0 && local.cost.is_some());
}

#[test]
fn enemy_occupation_interrupts_supply_even_if_the_barracks_region_is_legally_ours() {
    let (mut engine, members) = frontier(true);
    let id = members[0];
    let world = engine.world_mut();
    // Soldiers remain close enough to reinforce, but do not defend the capture point.
    for id in &members {
        let soldier = world.entities.get_mut(*id).unwrap();
        soldier.x = 4_500;
        soldier.y = 9_500;
    }
    for (def, owner, x, y) in [("barracks", 0, 2, 11), ("spearman", 1, 4, 15)] {
        let placement = serde_json::from_value(json!({
            "defId":def, "ownerId":owner, "tileX":x, "tileY":y
        }))
        .unwrap();
        world.spawn_entity_at_tile(&placement, true).unwrap();
    }
    let preview = |e: &Engine| {
        e.world()
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(e.world(), 0, id)
    };
    assert!(
        preview(&engine).is_some(),
        "owned and controlled home barracks supplies the regiment"
    );
    engine.step(&[]);
    engine.step(&[]);
    let home = &engine.world().region_views(-1).unwrap()[0];
    assert_eq!(
        (home.owner_player_id, home.controller_player_id),
        (Some(0), Some(1))
    );
    assert!(
        preview(&engine).is_none(),
        "legal title alone is not supply"
    );
    let food = engine.world().players[&0].resources.food;
    engine.step(&[SimCommand::Reinforce {
        player_id: 0,
        queued: None,
        regiment_id: id as i32,
    }]);
    assert!(engine.world().events.iter().any(|e| matches!(e, SimEvent::CommandRejected { reason, .. } if reason == "Reinforcement unavailable")));
    assert_eq!(engine.world().players[&0].resources.food, food);
}

#[test]
fn expedition_counts_only_fielded_population_in_hostile_owned_regions_and_stops_at_peace() {
    let (mut engine, members) = frontier(true);
    let world = engine.world_mut();
    world.tick = 598;
    assert!(world.expedition_weariness_due().is_empty());
    world.tick += 1;
    assert_eq!(world.expedition_weariness_due()[&0], 7, "per-seat cap");
    world.entities.get_mut(members[0]).unwrap().x = 3_500; // home
    world.entities.get_mut(members[1]).unwrap().x = 20_500; // unclaimed
    assert_eq!(
        world.expedition_weariness_due()[&0],
        4,
        "one soldier, two population"
    );
    world.entities.get_mut(members[2]).unwrap().x = 3_500;
    assert!(
        world.expedition_weariness_due().is_empty(),
        "withdrawing all stops the charge"
    );
    world.entities.get_mut(members[2]).unwrap().x = 12_500;
    engine.step(&[]);
    assert_eq!(engine.world().players[&0].war_weariness, 4);
    assert_eq!(engine.world().players[&1].war_weariness, 0);
    // Seat 0 is the subject so seat 1 retains its land: peace itself stops the charge.
    sign_peace(&mut engine, 0);
    assert_eq!(
        engine.world().region_views(-1).unwrap()[1].owner_player_id,
        Some(1)
    );
    engine.world_mut().tick = 1_199;
    assert!(engine.world().expedition_weariness_due().is_empty());
    engine.step(&[]);
    assert!(engine.world().players[&0].war_weariness <= 4);
}

#[test]
fn absent_supply_and_expedition_settings_keep_reinforcement_available_abroad() {
    let (mut engine, members) = frontier(false);
    let world = engine.world_mut();
    world.tick = 599;
    assert!(world.expedition_weariness_due().is_empty());
    assert!(
        world
            .regiments
            .as_ref()
            .unwrap()
            .reinforce_cost(world, 0, members[0])
            .is_some()
    );
}
