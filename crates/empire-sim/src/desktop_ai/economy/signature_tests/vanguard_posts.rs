use super::*;
use crate::mechanics::{capture, estate, herd, influence, network as links, ward as districts};
use empire_contracts::generated::{ResourceBundle, ResourceType, SIM_TPS};

const POSTS: [(&str, &str, &str); 8] = [
    ("estate", "manor_grange", "manor_bill"),
    ("herd", "remount_corral", "herd_outrider"),
    ("ward", "ward_drum", "ward_bow"),
    ("mercenary", "caravan_court", "caravan_warden"),
    ("landingBuff", "fjord_beacon", "fjord_axe"),
    ("district", "cistern_gate", "cistern_guard"),
    ("capture", "snare_lodge", "sun_snare"),
    ("chain", "rail_hammer", "rail_maul"),
];

fn observe_city(engine: &Engine) -> PlayerView {
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.military_delegated = true;
    view
}

fn muster(engine: &Engine) -> Option<SimCommand> {
    let view = observe_city(engine);
    vanguard::train(&Sites::observe(&view, view.desktop_city.as_ref()?))
}

#[test]
fn dark_age_build_and_single_muster_use_the_same_prices_and_gates_as_the_planner() {
    for (rule, post, recruit) in POSTS {
        let mut e = opening_with_rival(rule, true);
        e.install_gameplay_systems();
        place_for(&mut e, "militia", 1, 22, 22);
        place(&mut e, "militia", 8, 9);
        if rule == "mercenary" {
            place(&mut e, "oasis_well", 4, 4);
            assert!(!influence::available(e.world(), 0, "militia"));
        }
        let w = e.world_mut();
        w.flags.instant_build = true;
        let seat = w.players.get_mut(&0).unwrap();
        seat.resources.food = 600;
        seat.resources.gold = 300;
        seat.resources.wood = 500;
        let mut view = observe_city(&e);
        assert_eq!(view.age, AgeId::Dark);
        let city = view.desktop_city.as_ref().unwrap();
        for (_, candidate, soldier) in POSTS {
            assert_eq!(city.available.contains(candidate), candidate == post);
            assert_eq!(
                !city.unavailable_recruits.contains(soldier),
                soldier == recruit
            );
        }
        let project = |v: &PlayerView| {
            vanguard::project(&Sites::observe(v, v.desktop_city.as_ref()?), town(v)?)
        };
        view.military_delegated = false;
        assert!(project(&view).is_none());
        view.military_delegated = true;
        let order = project(&view).unwrap_or_else(|| panic!("no site for {post}"));
        let price = view.resolved_defs[post].cost.as_ref().unwrap();
        e.step(&[order]);
        let view = observe_city(&e);
        let host = view
            .own_entities
            .iter()
            .find(|site| site.def_id == post)
            .unwrap_or_else(|| panic!("{post} not founded"));
        assert!(host.is_complete);
        assert!(host.rally_point.is_none(), "{post}");
        // Instant completion also pays the dynasty's existing 10% construction rebate.
        let rebate = if rule == "ward" { price.wood / 10 } else { 0 };
        assert_eq!(view.resources.wood, 500 - price.wood + rebate, "{post}");
        assert!(project(&view).is_none());
        if rule == "herd" {
            assert!(muster(&e).is_none());
            place(&mut e, "steppe_herd_horse", 5, 7);
        }
        let order = muster(&e).unwrap_or_else(|| panic!("no {recruit} offer"));
        let unit = &view.resolved_defs[recruit];
        assert_eq!(unit.population_cost, 1);
        assert!(unit.regiment.is_none());
        let cost = unit.cost.as_ref().unwrap();
        let before = e.world().players[&0].resources.clone();
        e.step(&[order]);
        let after = &e.world().players[&0].resources;
        assert_eq!(before.food - after.food, cost.food, "{recruit}");
        assert_eq!(before.wood - after.wood, cost.wood, "{recruit}");
        assert_eq!(before.gold - after.gold, cost.gold, "{recruit}");
        assert_eq!(
            e.world()
                .entities
                .iter()
                .filter(|a| a.def_id == recruit)
                .count(),
            1,
            "{recruit}"
        );
        if rule == "herd" {
            assert_eq!(herd::reservable_count(e.world(), 0, "steppe_herd_horse"), 0);
        }
    }
}

#[test]
fn successive_post_guards_hold_separate_tiles_and_obey_an_explicit_rally() {
    use empire_contracts::generated::{EntityActionState, Vec2i};
    let mut e = opening_with_rival("estate", true);
    e.install_gameplay_systems();
    place_for(&mut e, "militia", 1, 22, 22);
    let host = place_for(&mut e, "manor_grange", 0, 3, 3);
    e.world_mut().flags.instant_build = true;
    let train = || SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: host,
        unit_def_id: "manor_bill".into(),
        count: 1,
    };
    e.step(&[train()]);
    e.step(&[train()]);
    let guards: Vec<_> = e
        .world()
        .entities
        .iter()
        .filter(|e| e.def_id == "manor_bill")
        .collect();
    assert_eq!(guards.len(), 2);
    assert_ne!((guards[0].x, guards[0].y), (guards[1].x, guards[1].y));
    assert!(
        guards
            .iter()
            .all(|g| g.action != EntityActionState::Moving && g.waypoints.is_empty())
    );

    let flag = SimCommand::SetRally {
        player_id: 0,
        queued: None,
        building_ids: vec![host as i32],
        target_entity_id: None,
        target: Vec2i { x: 12500, y: 3500 },
    };
    e.step(&[flag, train()]);
    for _ in 0..4 * SIM_TPS {
        e.step(&[]);
    }
    assert!(
        e.world()
            .entities
            .iter()
            .any(|g| g.def_id == "manor_bill" && g.x > 7000)
    );
}

#[test]
fn linked_grange_drums_and_beacon_change_production_or_buildable_territory() {
    let mut e = opening("estate");
    let near = place_for(&mut e, "manor_grange", 0, 5, 2);
    let far = place_for(&mut e, "manor_grange", 0, 17, 2);
    place(&mut e, "estate_manor", 2, 2);
    assert_eq!(
        estate::delivery(e.world_mut(), 0, near, ResourceType::Food, 8),
        10
    );
    assert_eq!(
        estate::delivery(e.world_mut(), 0, far, ResourceType::Food, 8),
        8
    );

    let mut e = opening("ward");
    place(&mut e, "ward_workshop", 2, 2);
    place(&mut e, "house", 2, 6);
    let drum = place_for(&mut e, "ward_drum", 0, 6, 2);
    let isolated = place_for(&mut e, "ward_drum", 0, 18, 2);
    let w = e.world_mut();
    w.tick = 9;
    assert_eq!(
        districts::extra_production_ticks(w, w.entities.get(drum).unwrap()),
        1
    );
    assert_eq!(
        districts::extra_production_ticks(w, w.entities.get(isolated).unwrap()),
        0
    );
    place(&mut e, "outpost", 6, 6);
    links::refresh(e.world_mut());
    assert_eq!(links::sight(e.world(), drum), Some(11));

    let mut e = opening("landingBuff");
    let corner = crate::economy::TileRect {
        x: 22,
        y: 22,
        width: 2,
        height: 2,
    };
    assert!(influence::can_build(e.world(), 0, "fjord_beacon", corner));
    assert!(!influence::can_build(e.world(), 0, "house", corner));
    place(&mut e, "fjord_beacon", 20, 22);
    assert!(influence::can_build(e.world(), 0, "house", corner));
}

#[test]
fn courtyards_are_transit_only_and_cistern_service_needs_a_live_peer() {
    let mut e = opening("mercenary");
    place(&mut e, "oasis_well", 9, 6);
    let market = place_for(&mut e, "market", 0, 1, 5);
    place(&mut e, "caravan_court", 11, 5);
    let mut view = observe_city(&e);
    view.age = AgeId::Feudal;
    view.resources.wood = 500;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(network::caravan(&sites).is_none());
    assert!(matches!(network::extend(&sites, town(&view).unwrap()),
        Some(SimCommand::Build{building_def_id,..}) if building_def_id == "market"));
    let other = place_for(&mut e, "market", 0, 20, 5);
    assert!(links::domestic_route(e.world(), 0, other, Some(market)));
    assert_eq!(links::trade_yield(e.world(), 0, market, 100), 116);

    let mut e = opening("district");
    let gate = place_for(&mut e, "cistern_gate", 0, 2, 2);
    let price = ResourceBundle {
        food: 55,
        wood: 15,
        gold: 0,
        stone: 0,
    };
    let stock = e.world().players[&0].resources.food;
    links::training_refund(e.world_mut(), 0, gate, &price);
    assert_eq!(e.world().players[&0].resources.food, stock);
    place(&mut e, "aqueduct_cistern", 7, 2);
    links::training_refund(e.world_mut(), 0, gate, &price);
    assert_eq!(e.world().players[&0].resources.food, stock + 5);
}

#[test]
fn hunters_share_the_temple_horizon_and_capture_but_cannot_net_horses() {
    let mut e = opening_with_rival("capture", true);
    let hut = place_for(&mut e, "snare_lodge", 0, 7, 2);
    let pyramid = place_for(&mut e, "sun_pyramid", 0, 1, 2);
    links::refresh(e.world_mut());
    let temple_sight = e
        .world()
        .definition(0, "sun_pyramid")
        .unwrap()
        .vision_radius_tiles;
    assert_eq!(links::sight(e.world(), hut), Some(temple_sight.max(7) + 1));
    assert_eq!(
        links::sight(e.world(), hut),
        links::sight(e.world(), pyramid)
    );
    let hunter = place_for(&mut e, "sun_snare", 0, 5, 5);
    let infantry = place_for(&mut e, "militia", 1, 5, 6);
    let rider = place_for(&mut e, "scout_cavalry", 1, 6, 5);
    assert!(!capture::try_hit(e.world_mut(), hunter, rider, 100));
    assert!(capture::try_hit(e.world_mut(), hunter, infantry, 100));
    assert!(capture::held(e.world(), infantry));
}

#[test]
fn a_manned_remount_pen_breeds_a_usable_horse_within_one_cycle() {
    use crate::{
        economy::EconomySystem,
        engine::{Phase, TickSystem},
    };
    let mut e = opening("herd");
    place(&mut e, "remount_corral", 3, 3);
    place(&mut e, "villager", 5, 3);
    let w = e.world_mut();
    let mut economy = EconomySystem::default();
    for tick in 0..15 * SIM_TPS {
        w.tick = tick;
        economy.run(Phase::Economy, w);
    }
    assert_eq!(herd::reservable_count(w, 0, "steppe_herd_horse"), 1);
}

#[test]
fn missiles_survive_save_and_reload_without_turning_a_javelin_into_a_charge() {
    use empire_contracts::generated::{CombatStance, DiplomaticStance};
    for (rule, recruit, projectile) in [
        ("herd", "herd_outrider", "spear"),
        ("ward", "ward_bow", "arrow"),
        ("landingBuff", "fjord_axe", "axe"),
    ] {
        let mut e = opening_with_rival(rule, true);
        e.install_gameplay_systems();
        let actor = place_for(&mut e, recruit, 0, 2, 3);
        let target = place_for(&mut e, "militia", 1, 5, 3);
        e.world_mut().entities.get_mut(target).unwrap().stance = CombatStance::NoAttack;
        e.world_mut()
            .players
            .get_mut(&0)
            .unwrap()
            .diplomacy
            .insert(1, DiplomaticStance::Enemy);
        e.world_mut().update_fog();
        let mut orders = vec![SimCommand::AttackTarget {
            player_id: 0,
            queued: None,
            entity_ids: vec![actor],
            target_entity_id: target,
        }];
        if projectile == "spear" {
            orders.push(SimCommand::UseAbility {
                player_id: 0,
                queued: None,
                entity_ids: vec![actor],
                ability_id: "forced_march".to_owned(),
            });
        }
        e.step(&orders);
        for _ in 0..20 {
            if e.world()
                .projectiles
                .iter()
                .any(|p| p.source_entity_id == actor)
            {
                break;
            }
            e.step(&[]);
        }
        let shot = e
            .world()
            .projectiles
            .iter()
            .find(|p| p.source_entity_id == actor)
            .unwrap_or_else(|| panic!("no missile: {recruit}"));
        assert_eq!(shot.kind, projectile);
        assert_eq!(shot.charge_bonus, 0);
        let mut restored =
            Engine::from_save(e.world().registry.clone(), e.capture_save().unwrap()).unwrap();
        for _ in 0..12 {
            e.step(&[]);
            restored.step(&[]);
        }
        assert_eq!(e.state_hash(), restored.state_hash());
        let struck = e.world().entities.get(target).unwrap();
        assert!(struck.hp < struck.max_hp, "{recruit} must hit its target");
    }
}

#[test]
fn live_computer_opens_a_paid_queue_then_replays_the_same_orders() {
    use empire_contracts::generated::{ReplayPlayerAiDifficulty, TerrainType};
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    for (rule, post, recruit) in POSTS {
        let mut config = opening_with_rival(rule, true).world().config.clone();
        config.retain_history = Some(true);
        config.players[0].is_ai = true;
        config.players[0].ai_difficulty = Some(ReplayPlayerAiDifficulty::Standard);
        config.map.terrain.fill(TerrainType::Grass);
        config.map.elevation.fill(0);
        let setup = |e: &mut Engine| {
            place(e, "town_center", 3, 3);
            place(e, post, 8, 3);
            place(e, "militia", 2, 5);
            place_for(e, "town_center", 1, 18, 18);
            place_for(e, "militia", 1, 17, 18);
            if rule == "herd" {
                place(e, "steppe_herd_horse", 7, 3);
            }
            if rule == "mercenary" {
                place(e, "oasis_well", 4, 8);
            }
            let p = e.world_mut().players.get_mut(&0).unwrap();
            p.resources.food = 380;
            p.resources.wood = 150;
            p.resources.gold = 100;
            e.world_mut().update_fog();
        };
        let mut live = Engine::new_live(Arc::clone(&registry), config.clone()).unwrap();
        let mut repeat = Engine::new_live(Arc::clone(&registry), config.clone()).unwrap();
        let mut replay = Engine::new(Arc::clone(&registry), config).unwrap();
        replay.install_gameplay_systems();
        setup(&mut live);
        setup(&mut repeat);
        setup(&mut replay);
        let mut recruited = false;
        for _ in 0..=2 * DECISION_TICKS {
            live.step(&[]);
            repeat.step(&[]);
            let orders = live.take_replay_commands();
            assert_eq!(orders, repeat.take_replay_commands(), "{post}");
            replay.step(&orders);
            recruited |= orders.iter().any(|order| {
                matches!(order, SimCommand::Train { unit_def_id, count: 1, .. } if unit_def_id == recruit)
            });
        }
        assert!(recruited, "AI failed to order {recruit}");
        assert!(live.world().entities.iter().any(
            |host| host.def_id == post && host.production_queue.iter().any(|q| q.id == recruit)
        ));
        assert_eq!(live.state_hash(), repeat.state_hash(), "{post}");
        assert_eq!(live.state_hash(), replay.state_hash(), "{post}");
    }
}
