use empire_contracts::map::MapEntityPlacement;

use super::super::{Profiles, guard::Posts, objective_tests::district_scene};
use super::{AgeId, EntityActionState, PlayerView, Routes, SIM_TPS, SimCommand, market};

fn market_scene() -> (PlayerView, u32, u32, u32) {
    let mut engine = district_scene();
    let mut add = |def: &str, owner, x, y| {
        engine
            .world_mut()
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
    };
    let source = add("market", 0, 3, 8);
    let cart = add("trade_cart", 0, 7, 8);
    let remote = add("neutral_market", -1, 17, 8);
    add("villager", 0, 8, 8);
    add("villager", 0, 8, 9);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Feudal;
    view.resources.wood = 1000;
    view.resources.gold = 100;
    view.population_cap = view.population + 2;
    for region in view.regions.iter_mut().flatten() {
        region.controller_player_id = Some(0);
        region.owner_player_id = Some(0);
        region.occupied_value_permille = None;
    }
    (view, source, cart, remote)
}

fn plan(routes: &mut Routes, view: &PlayerView) -> Vec<SimCommand> {
    let mut commands = Vec::new();
    let policy = Profiles::default().for_civilization(&view.civ_id);
    routes.plan(view, policy, None, &mut commands);
    commands
}

#[test]
fn an_acquired_post_remains_a_destination_only_while_the_passage_is_secure() {
    let (mut view, source, cart, remote) = market_scene();
    view.resources.wood = 0;
    let index = view
        .visible_objectives
        .iter()
        .position(|e| e.id == remote)
        .unwrap();
    let mut post = view.visible_objectives.remove(index);
    post.owner_id = view.player_id;
    view.own_entities.push(post);
    view.own_entities.sort_by_key(|e| e.id);

    let mut routes = Routes::default();
    assert!(matches!(
        &plan(&mut routes, &view)[..],
        [SimCommand::Trade { entity_ids, target_market_id, .. }]
            if entity_ids == &[cart] && *target_market_id == remote as i32
    ));
    assert_eq!(routes.carts.get(&cart), Some(&(source, remote)));

    // A remembered lane must not outlive a change in ownership or in control of the road.
    let mut lost = view.clone();
    lost.own_entities.retain(|e| e.id != remote);
    assert!(plan(&mut routes.clone(), &lost).is_empty());
    let end = view.regions.as_mut().unwrap().last_mut().unwrap();
    end.owner_player_id = Some(1);
    end.controller_player_id = Some(1);
    assert!(plan(&mut routes, &view).is_empty());
    assert!(!routes.has_lane() && routes.carts.is_empty());
}

#[test]
fn a_lost_cart_does_not_send_the_next_one_straight_back_to_the_same_crossing() {
    let (mut view, source, cart, remote) = market_scene();
    view.resources.wood = 0;
    let mut routes = Routes::default();
    assert!(matches!(&plan(&mut routes, &view)[..],
        [SimCommand::Trade { entity_ids, .. }] if entity_ids == &[cart]));
    let replacement = view.own_entities.last().unwrap().id + 50;
    view.own_entities
        .iter_mut()
        .find(|e| e.id == cart)
        .unwrap()
        .id = replacement;
    view.own_entities.sort_by_key(|e| e.id);
    view.tick += 120;
    assert!(plan(&mut routes, &view).is_empty());
    assert!(routes.watch.tracks_failed_route(source, remote));
    assert!(!routes.watch.tracks_failed_route(source, remote + 1));
    view.tick += 90 * SIM_TPS;
    assert!(matches!(&plan(&mut routes, &view)[..],
        [SimCommand::Trade { entity_ids, .. }] if entity_ids == &[replacement]));
}

#[test]
fn a_surveyed_corner_is_not_proof_a_frontier_depot_is_still_clear() {
    let (mut view, _, _, _) = market_scene();
    let order = SimCommand::Build {
        player_id: 0,
        queued: None,
        builder_ids: vec![101],
        building_def_id: "market".into(),
        tile_x: 5,
        tile_y: 7,
        footprint_tiles_x: Some(4),
        footprint_tiles_y: Some(3),
    };
    assert!(super::public::inspection(&view, &order).is_none());
    let mut fog = view.fog.to_vec();
    fog[(9 * view.map_width + 8) as usize] = 1;
    view.fog = fog.into();
    assert!(view.is_explored(8, 9) && !view.is_visible(8, 9));
    let missing = super::public::inspection(&view, &order).unwrap();
    assert_eq!((missing.x, missing.y), (8500, 9500));
}

#[test]
fn never_erase_a_returning_shipment_during_a_short_queue_or_a_change_of_depot() {
    let (mut view, _, cart, _) = market_scene();
    view.resources.wood = 0;
    let mut routes = Routes::default();
    assert!(matches!(
        plan(&mut routes, &view).as_slice(),
        [SimCommand::Trade { .. }]
    ));
    let idx = view.own_entities.iter().position(|e| e.id == cart).unwrap();
    view.own_entities[idx].action = EntityActionState::Trading;
    view.own_entities[idx].loaded_cart = true;
    view.tick += 120;
    assert!(plan(&mut routes, &view).is_empty());
    view.tick += 24 * SIM_TPS;
    assert!(plan(&mut routes, &view).is_empty());
    // A new plan sees the same returning cart, but did not send it.
    assert!(plan(&mut Routes::default(), &view).is_empty());
    view.tick += 36 * SIM_TPS;
    assert!(matches!(plan(&mut routes,&view).as_slice(),
        [SimCommand::Stop {entity_ids,..}] if entity_ids == &[cart]));
}

#[test]
fn failed_road_suspends_dispatch_without_rebuying_the_cart_and_expires_even_when_alone() {
    let (mut view, source, cart, remote) = market_scene();
    view.resources.wood = 0;
    let mut routes = Routes::default();
    assert!(matches!(
        &plan(&mut routes, &view)[..],
        [SimCommand::Trade { entity_ids, .. }] if entity_ids == &[cart]
    ));
    let idx = view.own_entities.iter().position(|e| e.id == cart).unwrap();
    view.own_entities[idx].action = EntityActionState::Trading;
    view.tick += 120;
    assert!(plan(&mut routes, &view).is_empty());
    view.tick += 24 * SIM_TPS;
    assert!(matches!(
        &plan(&mut routes, &view)[..],
        [SimCommand::Stop { entity_ids, .. }] if entity_ids == &[cart]
    ));
    view.own_entities[idx].action = EntityActionState::Idle;
    view.tick += 120;
    assert!(plan(&mut routes, &view).is_empty());
    assert!(!routes.has_lane());
    assert!(routes.watch.tracks_failed_route(source, remote));

    // With a builder and materials, the failed pair is not a veto on a
    // different source. The previous cart remains available after the move.
    let mut richer = view.clone();
    richer.resources.wood = 1000;
    richer.tick += 30 * SIM_TPS;
    assert!(matches!(
        &plan(&mut routes.clone(), &richer)[..],
        [SimCommand::Build { building_def_id, .. }] if building_def_id == "market"
    ));

    view.tick += 90 * SIM_TPS;
    assert!(matches!(
        &plan(&mut routes, &view)[..],
        [SimCommand::Trade { entity_ids, .. }] if entity_ids == &[cart]
    ));
}

#[test]
fn a_frontier_depot_needs_real_demand_cart_money_and_a_rebuild_cooldown() {
    let (mut view, source, cart, _) = market_scene();
    let mut local = view.clone();
    let mut second = local
        .own_entities
        .iter()
        .find(|e| e.id == source)
        .unwrap()
        .clone();
    second.id = local.own_entities.last().unwrap().id + 1;
    second.x = 17_500;
    local.own_entities.push(second);
    local.visible_objectives.clear();
    assert!(plan(&mut Routes::default(), &local).is_empty());

    view.own_entities.retain(|e| e.id != source && e.id != cart);
    view.resources.wood = view.resolved_defs["market"].cost.as_ref().unwrap().wood;
    assert!(plan(&mut Routes::default(), &view).is_empty());
    view.resources.wood = 1000;
    let mut routes = Routes::default();
    assert!(matches!(
        &plan(&mut routes, &view)[..],
        [SimCommand::Build { building_def_id, .. }] if building_def_id == "market"
    ));
    view.tick += 30 * SIM_TPS;
    assert!(plan(&mut routes, &view).is_empty());
}

#[test]
fn a_builder_walking_to_the_frontier_is_not_a_stalled_construction_site() {
    let (mut view, source, _, _) = market_scene();
    let worker = view
        .own_entities
        .iter_mut()
        .find(|e| e.def_id == "villager")
        .unwrap();
    let id = worker.id;
    worker.x = 20_500;
    worker.y = 8_500;
    let mut site = market::Construction::default();
    let order = SimCommand::Build {
        player_id: view.player_id,
        queued: None,
        building_def_id: "market".into(),
        builder_ids: vec![id],
        tile_x: 3,
        tile_y: 8,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    };
    site.started(&view, &order);
    for e in &mut view.own_entities {
        if e.id == source {
            e.is_complete = false;
            e.construction_work_done = 0;
        } else if e.id == id {
            e.action = EntityActionState::Building;
            e.target_entity_id = Some(source);
            e.x = 13_500;
        }
    }
    view.tick += 30 * SIM_TPS;
    assert!(site.upkeep(&view).is_empty());
    view.tick += 30 * SIM_TPS;
    assert!(matches!(
        &site.upkeep(&view)[..],
        [SimCommand::Stop { .. }, SimCommand::Gather { resource_entity_id, .. }] if *resource_entity_id == source
    ));
}

#[test]
fn staffed_trade_posts_are_assigned_before_distant_gaps_and_lost_flags_are_dropped() {
    let (mut view, _, _, _) = market_scene();
    view.own_entities.retain(|e| e.def_id == "militia");
    for actor in &mut view.own_entities {
        actor.x = 3_500;
        actor.y = 4_500;
        actor.action = EntityActionState::Idle;
    }
    let mut posts = Posts::default();
    let route = ["frontier", "home"];
    assert_eq!(posts.positions(&view, Some(&route), 1)[0].region, "home");
    view.regions.as_mut().unwrap()[0].occupied_value_permille = Some(500);
    assert_eq!(
        posts.positions(&view, Some(&route), 1)[0].region,
        "frontier"
    );
}

#[test]
fn a_new_cart_can_depart_on_a_finished_passage_during_a_race_without_new_spending() {
    let (mut view, _, cart, remote) = market_scene();
    let policy = Profiles::default().for_civilization(&view.civ_id);
    let mut routes = Routes::default();
    let mut hiring = view.clone();
    hiring.own_entities.retain(|e| e.id != cart);
    plan(&mut routes, &hiring);
    assert!(!routes.can_resume(&hiring));
    assert!(routes.can_resume(&view));
    assert!(routes.working_stops(&view).is_none());
    // Even if a resurvey would be due, neither replan nor buy a depot.
    let mut commands = Vec::new();
    view.tick += 60 * SIM_TPS;
    routes.manage(&view, policy, None, &mut commands, true);
    assert!(
        matches!(&commands[..], [SimCommand::Trade { entity_ids, target_market_id, .. }]
        if entity_ids == &[cart] && *target_market_id == remote as i32)
    );
    view.own_entities
        .iter_mut()
        .find(|e| e.id == cart)
        .unwrap()
        .action = EntityActionState::Trading;
    assert_eq!(routes.working_stops(&view).unwrap().len(), 2);
    commands.clear();
    routes.manage(&view, policy, None, &mut commands, true);
    assert!(commands.is_empty());
    view.visible_objectives.clear();
    assert!(!routes.can_resume(&view));
    assert!(routes.working_stops(&view).is_none());
    routes.manage(&view, policy, None, &mut commands, true);
    assert!(commands.is_empty());
}

#[test]
fn a_guarded_route_counts_other_markets_before_buying_a_ninth_cart() {
    use empire_contracts::generated::{ProductionQueueItemView, ProductionQueueItemViewKind};
    let (mut view, source, cart, _) = market_scene();
    let mut policy = Profiles::default().for_civilization(&view.civ_id);
    policy.caravans = 5;
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .economy
        .guarded_trade_routes = 1;
    view.resources.wood = 100;
    let mut next = view.own_entities.last().unwrap().id + 100;
    let mut copy = view
        .own_entities
        .iter()
        .find(|e| e.id == cart)
        .unwrap()
        .clone();
    view.own_entities.retain(|e| e.id != cart);
    copy.action = EntityActionState::Moving;
    for _ in 0..6 {
        copy.id = next;
        next += 1;
        view.own_entities.push(copy.clone());
    }
    let mut depot = view
        .own_entities
        .iter()
        .find(|e| e.id == source)
        .unwrap()
        .clone();
    depot.production_queue.push(ProductionQueueItemView {
        kind: ProductionQueueItemViewKind::Unit,
        id: "trade_cart".to_owned(),
        branch_id: None,
        progress_ticks: 120,
        total_ticks: 720,
    });
    for x in [4500, 5500] {
        depot.id = next;
        next += 1;
        depot.x = x;
        view.own_entities.push(depot.clone());
    }
    let buy = |v: &PlayerView| {
        let mut commands = Vec::new();
        Routes::default().plan(v, policy, None, &mut commands);
        commands.into_iter().find_map(|order| match order {
            SimCommand::Train {
                building_id,
                unit_def_id,
                ..
            } if unit_def_id == "trade_cart" => Some(building_id),
            _ => None,
        })
    };
    assert_eq!(buy(&view), None);
    view.own_entities
        .last_mut()
        .unwrap()
        .production_queue
        .clear();
    // The nearer depot has both a free queue and a shorter haul.
    assert_eq!(buy(&view), Some(depot.id));
    view.own_entities.last_mut().unwrap().production_queue = depot.production_queue;
    view.own_entities.last_mut().unwrap().hp = 0;
    assert_eq!(buy(&view), Some(source));
}

mod approach;
