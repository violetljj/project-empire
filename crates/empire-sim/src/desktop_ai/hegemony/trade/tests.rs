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
