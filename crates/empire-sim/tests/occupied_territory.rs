use std::sync::Arc;

use empire_contracts::generated::{EntityActionState as Action, MapEntityPlacement, RegionView};
use empire_sim::{
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, Phase, TickSystem, World},
    rules::RulesSystem,
};
use serde_json::{Value, json};

fn fixture(options: Value) -> (Engine, Arc<ContentRegistry>) {
    let mut registry: Value = serde_json::from_slice(include_bytes!(
        "../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut params = json!({
        "captureTicks": 4, "captureRadiusTiles": 2, "regionLossWeariness": 4,
        "tributeGold": 10, "tributeIntervalTicks": 80
    });
    params
        .as_object_mut()
        .unwrap()
        .extend(options.as_object().unwrap().clone());
    registry["triggers"] =
        json!([{"event":"onTick","actions":[{"type":"limited_war","params":params}]}]);
    let villager = registry["entities"]
        .as_array_mut()
        .unwrap()
        .iter_mut()
        .find(|e| e["id"] == "villager")
        .unwrap();
    villager["gatherer"]["gatherPerTickMilli"]["gold"] = 1.into();
    let registry =
        Arc::new(ContentRegistry::from_json(&serde_json::to_vec(&registry).unwrap()).unwrap());
    let settlement: Value =
        serde_json::from_str(include_str!("../src/economy/fixtures/settlement.json")).unwrap();
    let mut config = settlement["config"].clone();
    let original = config["players"][0].clone();
    config["players"] = Value::Array(
        (0..3)
            .map(|seat| {
                let mut player = original.clone();
                player["playerId"] = seat.into();
                player["team"] = seat.into();
                player
            })
            .collect(),
    );
    config["ruleset"] = "desktop_v1".into();
    let map = &mut config["map"];
    map["width"] = 36.into();
    map["height"] = 24.into();
    map["terrain"] = json!(vec!["grass"; 36 * 24]);
    map["elevation"] = json!(vec![0; 36 * 24]);
    map["placements"] = json!([]);
    let centers = [6, 18, 30];
    map["playerStarts"] = Value::Array(
        centers
            .iter()
            .enumerate()
            .map(|(seat, x)| json!({"playerIndex":seat,"tileX":x,"tileY":3}))
            .collect(),
    );
    let regions: Vec<_> = centers
        .iter()
        .enumerate()
        .map(|(seat, x)| {
            let tile = json!({"x":x,"y":14});
            json!({"id":format!("region-{seat}"),"name":format!("Region {seat}"),"captureTile":tile,
            "values":[{"kind":"strategic_pass","tile":tile}]})
        })
        .collect();
    map["territory"] = json!({"regions":regions,
        "tileRegionIndices":(0..36*24).map(|tile| tile % 36 / 12).collect::<Vec<_>>()});
    let config: MatchConfig = serde_json::from_value(config).unwrap();
    let mut engine = Engine::new(Arc::clone(&registry), config).unwrap();
    engine.add_system(RulesSystem);
    (engine, registry)
}

fn spawn(world: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: owner,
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

fn advance(engine: &mut Engine, ticks: usize) {
    for _ in 0..ticks {
        engine.step(&[]);
    }
}

fn region(engine: &Engine, index: usize) -> RegionView {
    engine.world().region_views(-1).unwrap().remove(index)
}

#[test]
fn empty_occupation_reclaims_but_moving_controller_or_hostile_troops_suppress_it() {
    let (mut engine, registry) = fixture(json!({"reclaimPermille":250}));
    let occupant = spawn(engine.world_mut(), "spearman", 0, 18, 14);
    advance(&mut engine, 4);
    assert_eq!(region(&engine, 1).controller_player_id, Some(0));
    assert_eq!(region(&engine, 1).owner_player_id, Some(1));
    // The view names the occupier's share while title and control differ (default: undiscounted).
    assert_eq!(region(&engine, 1).occupied_value_permille, Some(1000));

    engine
        .world_mut()
        .entities
        .get_mut(occupant)
        .unwrap()
        .action = Action::Moving;
    advance(&mut engine, 8);
    assert_eq!(region(&engine, 1).capture.unwrap().progress_permille, 0);
    let third_army = spawn(engine.world_mut(), "spearman", 2, 18, 14);
    engine
        .world_mut()
        .entities
        .get_mut(third_army)
        .unwrap()
        .action = Action::Moving;
    engine.world_mut().kill_entity(occupant);
    advance(&mut engine, 8);
    assert_eq!(region(&engine, 1).capture.unwrap().progress_permille, 0);
    engine.world_mut().kill_entity(third_army);
    advance(&mut engine, 4);
    let progress = region(&engine, 1).capture.unwrap();
    assert_eq!(
        (progress.player_id, progress.progress_permille),
        (Some(1), 250)
    );
    let mut resumed = Engine::from_save(registry, engine.capture_save().unwrap()).unwrap();
    for _ in 0..12 {
        engine.step(&[]);
        resumed.step(&[]);
        assert_eq!(engine.state_hash(), resumed.state_hash());
    }
    let home = region(&engine, 1);
    assert_eq!(
        (home.owner_player_id, home.controller_player_id),
        (Some(1), Some(1))
    );
    assert_eq!(home.occupied_value_permille, None);
    assert_eq!(home.capture.unwrap().progress_permille, 0);
}

#[test]
fn inactive_parameters_preserve_every_boundary_through_an_unguarded_occupation() {
    let (mut historic, _) = fixture(json!({}));
    let (mut neutral, _) = fixture(json!({"reclaimPermille":0, "occupiedValuePermille":1000,
        "reinforceOwnedRegionOnly":false,"expeditionWearinessPerPop":0,"expeditionWearinessCap":0}));
    assert_eq!(historic.state_hash(), neutral.state_hash());
    let a = spawn(historic.world_mut(), "spearman", 0, 18, 14);
    let b = spawn(neutral.world_mut(), "spearman", 0, 18, 14);
    for boundary in 0..80 {
        if boundary == 4 {
            historic.world_mut().kill_entity(a);
            neutral.world_mut().kill_entity(b);
        }
        historic.step(&[]);
        neutral.step(&[]);
        assert_eq!(
            historic.state_hash(),
            neutral.state_hash(),
            "boundary {}",
            boundary + 1
        );
    }
    assert_eq!(region(&historic, 1).controller_player_id, Some(0));
    assert_eq!(region(&historic, 1).capture.unwrap().player_id, None);
}

fn trade_leg(world: &mut World, cart: u32, home: u32, remote: u32, leg: &str, x: i32) {
    let cart = world.entities.get_mut(cart).unwrap();
    cart.action = Action::Trading;
    cart.trade_home_market_id = Some(home);
    cart.trade_remote_market_id = Some(remote);
    cart.trade_leg = Some(leg.into());
    cart.x = x * 1000 + 500;
}

#[test]
fn diplomatic_clock_and_display_agree_at_a_fractional_boundary() {
    for (target, expected) in [(500, true), (501, false)] {
        let (mut engine, _) = fixture(json!({"occupiedValuePermille":500,"hegemony":{
            "minRegionPermille":target,"diplomaticHoldTicks":80}}));
        spawn(engine.world_mut(), "spearman", 0, 6, 14);
        spawn(engine.world_mut(), "spearman", 0, 18, 14);
        advance(&mut engine, 5);
        let score = engine.world().hegemony_progress(0).unwrap().diplomacy;
        assert_eq!(score.controlled_region_milli, Some(1500));
        assert_eq!(score.total_regions, 3);
        assert_eq!(score.threshold_met, expected);
        assert_eq!(score.countdown_ticks.is_some(), expected);
    }
}

#[test]
fn two_half_weight_districts_and_distinct_completed_trade_routes_meet_their_thresholds() {
    let (mut engine, registry) = fixture(json!({"occupiedValuePermille":500,"hegemony":{
        "minRegionPermille":666,"diplomaticHoldTicks":80,
        "economy":{"minGuardedTradeRoutes":1,"minWealth":1,"holdTicks":80}}}));
    let world = engine.world_mut();
    spawn(world, "spearman", 0, 6, 14);
    spawn(world, "spearman", 0, 18, 14);
    let home = spawn(world, "market", 0, 5, 17);
    let remote = spawn(world, "market", 0, 17, 17);
    let other = spawn(world, "market", 0, 29, 17);
    let first = spawn(world, "trade_cart", 0, 6, 17);
    let second = spawn(world, "trade_cart", 0, 6, 17);
    trade_leg(world, first, home, remote, "to_remote", 6);
    trade_leg(world, second, home, remote, "to_remote", 6);
    advance(&mut engine, 4);
    for cart in [first, second] {
        trade_leg(engine.world_mut(), cart, home, remote, "to_home", 18);
    }
    advance(&mut engine, 1);
    let first_score = engine.world().hegemony_progress(0).unwrap();
    assert_eq!(
        first_score.economy.held_ticks, 0,
        "two carts on the same half-valued route are not two routes"
    );
    assert_eq!(first_score.diplomacy.controlled_regions, 1);
    assert_eq!(first_score.diplomacy.controlled_region_milli, Some(1500));
    assert!(!first_score.diplomacy.threshold_met);
    spawn(engine.world_mut(), "spearman", 0, 30, 14);
    trade_leg(engine.world_mut(), second, home, other, "to_remote", 6);
    advance(&mut engine, 4);
    trade_leg(engine.world_mut(), second, home, other, "to_home", 30);
    // One cart is exchanging; the other must actually move this tick to
    // contribute its half of the two distinct guarded routes.
    engine.world_mut().entities.get_mut(first).unwrap().x += 100;
    advance(&mut engine, 1);
    let score = engine.world().hegemony_progress(0).unwrap();
    assert_eq!(score.economy.guarded_trade_routes, 1);
    assert_eq!(score.economy.held_ticks, 1);
    assert_eq!(score.diplomacy.controlled_regions, 2);
    assert_eq!(score.diplomacy.controlled_region_milli, Some(2000));
    assert!(score.diplomacy.threshold_met);
    let mut resumed = Engine::from_save(registry, engine.capture_save().unwrap()).unwrap();
    engine.step(&[]);
    resumed.step(&[]);
    assert_eq!(engine.state_hash(), resumed.state_hash());
    assert_eq!(
        engine.world().hegemony_progress(0),
        resumed.world().hegemony_progress(0)
    );
}

#[test]
fn harvesting_uses_the_source_region_and_accumulates_fractional_work_across_save() {
    let (mut engine, registry) = fixture(json!({"occupiedValuePermille":500}));
    spawn(engine.world_mut(), "spearman", 0, 18, 14);
    advance(&mut engine, 4);
    let mut economy = EconomySystem::default();
    // The worker stands across the district border from the node. Only the one
    // actually harvesting for the occupier receives the reduced work rate.
    let mut miners = Vec::new();
    for (owner, x) in [(0, 12), (0, 8), (2, 16)] {
        let node = spawn(engine.world_mut(), "gold_mine", -1, x, 20);
        let miner = spawn(engine.world_mut(), "villager", owner, x - 1, 20);
        let world = engine.world_mut();
        let (nx, ny) = {
            let e = world.entities.get(node).unwrap();
            (e.x, e.y)
        };
        let e = world.entities.get_mut(miner).unwrap();
        e.x = nx - 650;
        e.y = ny;
        e.gather_target_id = Some(node);
        e.action = Action::Gathering;
        miners.push(miner);
    }
    let amounts = |world: &World| {
        miners
            .iter()
            .map(|id| world.entities.get(*id).unwrap().gather_accum_milli)
            .collect::<Vec<_>>()
    };
    economy.run(Phase::Economy, engine.world_mut());
    assert_eq!(amounts(engine.world()), [0, 1, 1]);
    let mut resumed = Engine::from_save(registry, engine.capture_save().unwrap()).unwrap();
    economy.run(Phase::Economy, engine.world_mut());
    EconomySystem::default().run(Phase::Economy, resumed.world_mut());
    assert_eq!(amounts(engine.world()), [1, 2, 2]);
    assert_eq!(engine.state_hash(), resumed.state_hash());
}

#[test]
fn resident_delivery_applies_the_workplace_discount_once_before_stock_score_and_analytics() {
    fn delivery(rate: i32) -> (i32, i32, i32, i32) {
        let (mut engine, _) = fixture(json!({"occupiedValuePermille":rate}));
        spawn(engine.world_mut(), "spearman", 0, 18, 14);
        advance(&mut engine, 4);
        let world = engine.world_mut();
        let villagers: Vec<_> = world
            .entities
            .iter()
            .filter(|e| e.owner_id == 0 && e.def_id == "villager")
            .map(|e| e.id)
            .collect();
        for id in villagers {
            world.kill_entity(id);
        }
        // This farm is on occupied soil; the destination market is on home soil.
        spawn(world, "farm", 0, 14, 18);
        spawn(world, "market", 0, 7, 18);
        let farmer = spawn(world, "villager", 0, 13, 18);
        let initial = world.players[&0].resources.food;
        let score = world.players[&0].score;
        let collected = |w: &World| {
            w.analytics
                .as_ref()
                .unwrap()
                .seat_totals(0)
                .unwrap()
                .resources_collected
                .food
        };
        let before = collected(world);
        engine.add_system(EconomySystem::default());
        engine.add_system(empire_sim::nav::MovementSystem::default());
        let mut cargo = 0;
        for _ in 0..600 {
            engine.step(&[]);
            let w = engine.world();
            let carried = w.entities.get(farmer).unwrap().carry_amount;
            if cargo > 0 && carried == 0 {
                return (
                    cargo,
                    w.players[&0].resources.food - initial,
                    w.players[&0].score - score,
                    collected(w) - before,
                );
            }
            cargo = cargo.max(carried);
        }
        panic!("the resident never completed the farm-to-market round trip");
    }
    assert_eq!(delivery(1000), (8, 8, 8, 8));
    assert_eq!(delivery(500), (8, 4, 4, 4));
}
