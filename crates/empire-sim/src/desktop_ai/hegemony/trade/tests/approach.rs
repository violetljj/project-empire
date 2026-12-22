use super::super::super::objectives::land_near;
use super::super::{dispatch::Stage, point};
use super::{EntityActionState, PlayerView, Routes, SIM_TPS, SimCommand, market_scene, plan};

#[test]
fn home_deliveries_yield_to_assignments_cargo_danger_and_the_real_crossing() {
    let (mut v, _, cart, remote) = market_scene();
    let mut routes = Routes::default();
    let mut first = v.clone();
    first.own_entities.retain(|e| e.id != cart);
    plan(&mut routes, &first);
    assert!(routes.has_lane());
    let index = v
        .visible_objectives
        .iter()
        .position(|e| e.id == remote)
        .unwrap();
    let mut depot = v.visible_objectives.remove(index);
    depot.def_id = "caravanserai_palace".to_owned();
    depot.owner_id = v.player_id;
    // Leave eight full tiles between centres without crossing the boundary.
    depot.x = 10_500;
    depot.y = 17_500;
    v.own_entities.push(depot);
    v.own_entities.sort_by_key(|e| e.id);
    let driver = v.own_entities.iter().position(|e| e.id == cart).unwrap();
    let offered = SimCommand::Trade {
        player_id: v.player_id,
        queued: None,
        entity_ids: vec![cart],
        target_market_id: remote as i32,
    };
    let can = |r: &Routes, v: &PlayerView| r.can_fill_wait(v, &offered, &[]);
    assert!(can(&routes, &v));
    let stop = SimCommand::Stop {
        player_id: v.player_id,
        queued: None,
        entity_ids: vec![cart],
    };
    assert!(!routes.can_fill_wait(&v, &offered, &[stop]));
    v.own_entities[driver].loaded_cart = true;
    assert!(!can(&routes, &v));
    v.own_entities[driver].loaded_cart = false;
    v.own_entities[driver].action = EntityActionState::Moving;
    assert!(!can(&routes, &v));
    v.own_entities[driver].action = EntityActionState::Idle;
    v.regions.as_mut().unwrap()[0].occupied_value_permille = Some(500);
    assert!(!can(&routes, &v));
    v.regions.as_mut().unwrap()[0].occupied_value_permille = None;
    v.own_entities
        .iter_mut()
        .find(|e| e.id == remote)
        .unwrap()
        .x = 17_500;
    assert!(!can(&routes, &v));
    v.tick += 31 * SIM_TPS;
    let issued = plan(&mut routes, &v);
    assert!(
        issued
            .iter()
            .any(|o| matches!(o,SimCommand::Trade{entity_ids,..}if entity_ids==&[cart]))
    );
}

#[test]
fn the_nearest_origin_can_take_over_an_empty_cart_but_not_a_new_order() {
    let (mut view, source, id, remote) = market_scene();
    let mut routes = Routes::default();
    routes.seek_existing(&view);
    assert_eq!(routes.passage.as_ref().unwrap().pair, (source, remote));
    routes.staging = Some(Stage {
        cart: id,
        pair: super::super::pair(source, remote),
        until: 40 * SIM_TPS,
    });
    let index = view.own_entities.iter().position(|e| e.id == id).unwrap();
    let origin = view.own_entities.iter().find(|e| e.id == source).unwrap();
    let target = land_near(&view, &point(origin), true);
    view.own_entities[index].action = EntityActionState::Moving;
    view.own_entities[index].march_goal = Some(target.clone());
    let try_at = |v: &PlayerView| {
        let mut r = routes.clone();
        let mut orders = Vec::new();
        r.finish_approach(v, &mut orders);
        assert_eq!(r.staging.is_none(), !orders.is_empty());
        assert_eq!(
            r.carts.get(&id).copied(),
            (!orders.is_empty()).then_some((source, remote))
        );
        orders
    };
    assert!(
        matches!(&try_at(&view)[..],[SimCommand::Trade{entity_ids,target_market_id,..}] if entity_ids==&[id] && *target_market_id==remote as i32)
    );
    view.own_entities[index].queued_waypoints = true;
    assert!(try_at(&view).is_empty());
    view.own_entities[index].queued_waypoints = false;
    view.own_entities[index].march_goal.as_mut().unwrap().x += 2000;
    assert!(try_at(&view).is_empty());
    view.own_entities[index].march_goal = Some(target);
    view.tick = 40 * SIM_TPS;
    assert!(try_at(&view).is_empty());
    view.tick = 20 * SIM_TPS;
    view.regions.as_mut().unwrap()[0].occupied_value_permille = Some(500);
    assert!(try_at(&view).is_empty());
    view.regions.as_mut().unwrap()[0].occupied_value_permille = None;
    let mut other = view
        .own_entities
        .iter()
        .find(|e| e.id == source)
        .unwrap()
        .clone();
    other.id += 200;
    other.x = view.own_entities[index].x;
    other.y = view.own_entities[index].y;
    view.own_entities.push(other);
    assert!(try_at(&view).is_empty());
}
