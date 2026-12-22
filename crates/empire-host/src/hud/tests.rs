use std::{
    sync::Arc,
    thread,
    time::{Duration, Instant},
};

use empire_contracts::generated::{
    DesktopHudActionKind as Kind, ProductionQueueItemView, ProductionQueueItemViewKind as QueueKind,
};

use super::*;
use crate::input::{BattlefieldContext, Selection, frame::Frame};

mod camp_controls;
mod fourth_pair;
mod second_pair;
mod third_pair;

#[test]
fn only_the_action_id_is_accepted_from_the_command_card() {
    let request = decode_action(r#"{"type":"action","actionId":"build/house"}"#);
    assert!(request.is_some_and(|request| request.action_id == "build/house"));
    for malformed in [
        r#"{"type":"action","actionId":"build/house","playerId":1}"#,
        r#"{"type":"action","actionId":""}"#,
        r#"{"type":"action","actionId":4}"#,
    ] {
        assert!(decode_action(malformed).is_none());
    }
}

#[test]
fn session_buttons_control_the_clock_and_only_exit_a_finished_match() {
    use crate::SimSpeed;
    use empire_contracts::generated::SimCommandProposeTermsKind;

    let (host, _) =
        crate::blackwood::spawn(crate::blackwood::TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let click = |id: &str| {
        let message = serde_json::json!({ "type": "action", "actionId": id }).to_string();
        apply_match_action(&decode_action(&message).unwrap(), &host)
    };
    let views = host.subscribe_views().unwrap();
    let next = || views.recv_timeout(Duration::from_secs(2)).unwrap();
    assert!(next().paused);
    assert_eq!(click("match/exit"), Some(false));
    assert_eq!(click("match/speed/3"), Some(false));
    assert_eq!(click("build/house"), None);
    for (id, expected) in [
        ("0.5", SimSpeed::Half),
        ("1", SimSpeed::Normal),
        ("2", SimSpeed::Double),
        ("4", SimSpeed::Quadruple),
        ("8", SimSpeed::Octuple),
        ("0.5", SimSpeed::Half),
    ] {
        assert_eq!(click(&format!("match/speed/{id}")), Some(true));
        let view = next();
        assert!(view.paused);
        assert_eq!(view.speed, expected);
    }
    assert_eq!(click("match/pause"), Some(true));
    assert!(!next().paused);
    assert_eq!(click("match/pause"), Some(true));
    while !next().paused {}

    host.submit(SimCommand::ProposeTerms {
        player_id: 1,
        queued: None,
        target_player_id: 0,
        subject_id: 1,
        kind: SimCommandProposeTermsKind::Surrender,
    })
    .unwrap();
    host.step().unwrap();
    let frame = next();
    let offer = frame
        .player_view
        .as_ref()
        .unwrap()
        .incoming_offers
        .first()
        .unwrap();
    host.submit(SimCommand::RespondTerms {
        player_id: 0,
        queued: None,
        offer_id: offer.id,
        accept: true,
    })
    .unwrap();
    host.step().unwrap();
    assert!(next().outcome.is_some());
    assert_eq!(click("match/exit"), Some(true));
    assert!(host.take_lobby_request());
    assert!(!host.take_lobby_request());
}

#[test]
fn publishes_the_local_seats_civilization() {
    let (host, _) = crate::blackwood::spawn(
        crate::blackwood::TEST_REGISTRY,
        crate::SimSpeed::Normal,
        true,
    )
    .expect("built-in Blackwood host");
    let state = HudState::for_frame(&host.sample_view().current, &[], None).expect("local seat");
    let wire: Value = serde_json::from_str(&state.wire()).expect("HUD wire");
    assert_eq!(wire["civId"], "aegis_kingdom");
    assert_eq!(state.payload().speed, 1.0);
    assert!(state.payload().paused);
    assert_eq!(wire.get("outcome"), Some(&Value::Null));
    assert_eq!(wire.get("summary"), Some(&Value::Null));
    assert!(
        ["prosperity", "needGaps", "residentCounts"]
            .iter()
            .all(|key| wire.get(key).is_none())
    );
}

#[test]
fn regiment_showcase_has_population_room_without_a_city_advisor() {
    use crate::runner::SimRunner;
    use empire_sim::content::ContentRegistry;

    let registry = ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap();
    let mut runner = crate::scenarios::regiment_clash::showcase(Arc::new(registry)).unwrap();
    for tick in 0..=1 {
        if tick > 0 {
            runner.tick(&[]);
        }
        for seat in [0, 1] {
            let view = runner.engine().player_view(seat).unwrap();
            assert!(view.population > 0 && view.population <= view.population_cap);
        }

        let mut frame = WorldView {
            tick,
            ..WorldView::default()
        };
        runner.write_view(&mut frame);
        assert!(frame.city_player.is_some());
        let state = HudState::for_frame(&frame, &[], None).unwrap();
        let wire: Value = serde_json::from_str(&state.wire()).unwrap();
        for key in ["prosperity", "needGaps", "residentCounts"] {
            assert!(wire.get(key).is_none(), "unexpected advisor field {key}");
        }
    }
}

#[test]
fn a_remembered_tree_keeps_its_name_but_not_a_live_remaining_yield() {
    let (host, _) = crate::blackwood::spawn(
        crate::blackwood::TEST_REGISTRY,
        crate::SimSpeed::Normal,
        true,
    )
    .expect("built-in Blackwood host");
    let opening = host.sample_view().current;
    let mut frame = WorldView {
        tick: opening.tick,
        entities: opening.entities.clone(),
        model_ids: opening.model_ids.clone(),
        player_view: opening.player_view.clone(),
        ..WorldView::default()
    };
    let seat = Arc::make_mut(frame.player_view.as_mut().expect("local seat"));
    let tree = seat
        .discovered_resources
        .iter_mut()
        .find(|e| {
            seat.resolved_defs[&e.def_id]
                .tags
                .iter()
                .any(|t| t == "tree")
        })
        .expect("known tree");
    let (id, key) = (tree.id, tree.def_id.clone());
    tree.resource_remaining = Some(37);
    seat.fog = vec![2; seat.fog.len()].into();
    let inspect = |f: &WorldView| {
        HudState::for_frame(f, &[id], None)
            .expect("HUD")
            .state
            .selection
    };
    let visible = inspect(&frame);
    let stock = visible[0].stock.as_ref().expect("visible yield");
    assert_eq!(
        stock.resource,
        empire_contracts::generated::ResourceType::Wood
    );
    assert_eq!(stock.remaining, 37);
    assert!(stock.max_gatherers > 0);
    // With managed residents the tree is terrain, not a harvest order.
    let mut city = WorldView {
        tick: frame.tick,
        player_view: frame.player_view.clone(),
        resident_def_id: Some(Arc::from("villager")),
        ..WorldView::default()
    };
    let managed = inspect(&city);
    assert!(managed[0].stock.is_none());
    let ground = managed[0].ground.as_ref().unwrap();
    assert!(ground.blocks_movement);
    assert_eq!(
        ground.region_id.is_some(),
        ground.flag_distance_milli.is_some()
    );
    for (def, rate, direct) in [
        ("rich_gold_mine", Some(180), false),
        ("stone_mine", None, false),
        ("shore_fish", None, true),
    ] {
        let local = Arc::make_mut(city.player_view.as_mut().unwrap());
        local
            .discovered_resources
            .iter_mut()
            .find(|e| e.id == id)
            .unwrap()
            .def_id = def.into();
        let hud = inspect(&city);
        let supply = hud[0].stock.as_ref().unwrap();
        assert_eq!(supply.deposit_rate_pct, rate);
        assert_eq!(supply.remaining, 37);
        assert_eq!(supply.max_gatherers > 0, direct);
    }
    let local = Arc::make_mut(city.player_view.as_mut().unwrap());
    local.fog = vec![1; local.fog.len()].into();
    let hidden = inspect(&city);
    assert!(hidden[0].ground.is_none() && hidden[0].stock.is_none());
    let seat = Arc::make_mut(frame.player_view.as_mut().expect("local seat"));
    seat.fog = vec![1; seat.fog.len()].into();
    let remembered = inspect(&frame);
    assert_eq!(remembered[0].def_id, key);
    assert!(remembered[0].stock.is_none());

    // Reuse that tile with a live boar. Anger is an observation, not a
    // permanent property of a remembered food source or of the carcass.
    let seat = Arc::make_mut(frame.player_view.as_mut().expect("local seat"));
    let animal = seat
        .discovered_resources
        .iter_mut()
        .find(|e| e.id == id)
        .unwrap();
    animal.def_id = "wild_boar".into();
    animal.wildlife_enraged = true;
    animal.resource_felled = false;
    let hidden = inspect(&frame);
    assert!(hidden[0].wildlife.is_none() && hidden[0].wildlife_enraged.is_none());
    let seat = Arc::make_mut(frame.player_view.as_mut().expect("local seat"));
    seat.fog = vec![2; seat.fog.len()].into();
    let live = inspect(&frame);
    assert!(live[0].wildlife.is_some());
    assert_eq!(live[0].wildlife_enraged, Some(true));
    city.player_view = frame.player_view.clone();
    let hunt = inspect(&city);
    assert!(hunt[0].stock.is_none() && hunt[0].wildlife.is_some());
    let seat = Arc::make_mut(frame.player_view.as_mut().expect("local seat"));
    seat.discovered_resources
        .iter_mut()
        .find(|e| e.id == id)
        .unwrap()
        .resource_felled = true;
    let fallen = inspect(&frame);
    assert!(fallen[0].wildlife.is_none() && fallen[0].wildlife_enraged.is_none());
    assert_eq!(fallen[0].stock.as_ref().unwrap().remaining, 37);
}

#[test]
fn idle_hud_actions_count_and_cycle_selectable_units() {
    let (host, _) = crate::blackwood::spawn(
        crate::blackwood::TEST_REGISTRY,
        crate::SimSpeed::Normal,
        true,
    )
    .expect("built-in Blackwood host");
    let opening = host.sample_view().current;
    let mut frame = WorldView {
        tick: opening.tick,
        entities: opening.entities.clone(),
        model_ids: opening.model_ids.clone(),
        player_view: opening.player_view.clone(),
        ..WorldView::default()
    };
    let view = Arc::make_mut(frame.player_view.as_mut().expect("local seat"));
    let mut villagers = Vec::new();
    for entity in &mut view.own_entities {
        entity.queued_waypoints = true;
        if entity.def_id == "villager" && villagers.len() < 2 {
            entity.action = EntityActionState::Idle;
            entity.queued_waypoints = false;
            villagers.push(entity.id);
        }
    }
    let [first, second] = villagers[..] else {
        panic!("two starting villagers")
    };
    let state = HudState::for_frame(&frame, &[], None).expect("local seat");
    let wire: Value = serde_json::from_str(&state.wire()).expect("HUD wire");
    assert_eq!(
        wire["idle"],
        serde_json::json!({"villagers": 2, "military": 0})
    );
    let mut gate = CancelGate::default();
    let villager = DesktopHudActionRequest {
        action_id: "select/idle_villager".into(),
        slot: None,
        name: None,
    };
    let military = DesktopHudActionRequest {
        action_id: "select/idle_military".into(),
        slot: None,
        name: None,
    };
    let Some(HudAction::Target(HudTarget::SelectIdle(role @ IdleSelection::Villager))) =
        state.resolve(&villager, &mut gate)
    else {
        panic!("the worker action targets idle villagers");
    };
    assert!(state.payload().actions.iter().any(|button| {
        button.id == military.action_id && button.kind == Kind::Target && !button.enabled
    }));
    assert!(state.resolve(&military, &mut gate).is_none());
    let context = BattlefieldContext::default();
    let input = Frame::new(&frame, &context);
    let mut selection = Selection::default();
    for id in [first, second, first] {
        assert!(selection.select_next_idle(&input, |actor| actor.tags(role.tag())));
        assert_eq!(selection.ids.first().copied(), Some(id));
    }
}

#[test]
fn blackwood_hud_executes_a_local_queue_command_and_rejects_a_stale_cancel() {
    let (host, _) = crate::blackwood::spawn(
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        crate::SimSpeed::Normal,
        true,
    )
    .expect("built-in Blackwood host");
    let frame = host.sample_view().current;
    let state = HudState::for_frame(&frame, &[], None).expect("published seat");
    let center = state.town_center.expect("a completed town center") as u32;
    let rally = state.rally_target.clone().expect("prototype rally point");
    let command = SimCommand::SetRally {
        player_id: state.state.player_id,
        queued: None,
        building_ids: vec![center as i32],
        target: rally,
        target_entity_id: None,
    };
    assert!(state.permits(&command));
    let mut wrong_seat = command.clone();
    if let SimCommand::SetRally { player_id, .. } = &mut wrong_seat {
        *player_id += 1;
    }
    assert!(!state.permits(&wrong_seat));
    let readonly = HudContext {
        read_only: true,
        ..HudContext::default()
    };
    let state = HudState::for_frame(&frame, &[center, u32::MAX], None).expect("local frame");
    assert_eq!(state.state.selection.len(), 1);
    assert_eq!(state.state.selection[0].entity_id, center);
    let wire = state.wire();
    assert_eq!(
        serde_json::from_str::<DesktopHudState>(&wire).expect("typed wire"),
        state.state
    );
    let request = DesktopHudActionRequest {
        action_id: format!("train/{center}/villager"),
        slot: None,
        name: None,
    };
    let wire: Value = serde_json::from_str(&wire).expect("HUD wire");
    let action = |id: &str| {
        wire["actions"]
            .as_array()
            .expect("command card")
            .iter()
            .find(|action| action["id"] == id)
            .expect("advertised button")
    };
    let train = action(&request.action_id);
    let rally = action("target/rally");
    assert_eq!(
        (
            wire["names"]["town_center"].as_str(),
            train["cost"]["food"].as_i64(),
            train["hotkey"].as_str(),
            rally.get("cost"),
            rally["hotkey"].as_str(),
        ),
        (Some("城镇中心"), Some(50), Some("Q"), None, Some("G"))
    );
    assert!(
        HudState::for_frame(&frame, &[center], Some(readonly)).is_some_and(|frozen| frozen
            .resolve(&request, &mut CancelGate::default())
            .is_none()
            && !frozen.permits(&command))
    );
    let worker = frame
        .player_view
        .as_ref()
        .expect("local seat")
        .own_entities
        .iter()
        .find(|entity| entity.def_id == "villager")
        .expect("opening villager");
    let build = DesktopHudActionRequest {
        action_id: "build/house".into(),
        slot: None,
        name: None,
    };
    let mut cancellations = CancelGate::default();
    assert!(state.resolve(&build, &mut cancellations).is_none());
    let worker_state =
        HudState::for_frame(&frame, &[worker.id], None).expect("worker command card");
    assert!(
        matches!(worker_state.resolve(&build, &mut cancellations), Some(HudAction::Build(id)) if id == "house")
    );
    let Some(HudAction::Command(train)) = state.resolve(&request, &mut cancellations) else {
        panic!("local town center exposes training");
    };
    host.submit(train.clone())
        .expect("submit the advertised train order");
    host.step().expect("simulate the submitted order");
    let deadline = Instant::now() + Duration::from_secs(1);
    let advanced = loop {
        let frame = host.sample_view().current;
        if frame.tick > state.tick {
            break frame;
        }
        assert!(
            Instant::now() < deadline,
            "host must execute the queued order"
        );
        thread::sleep(Duration::from_millis(1));
    };
    let mut view = advanced
        .player_view
        .as_ref()
        .expect("view after training")
        .as_ref()
        .clone();
    let queue = &mut view
        .own_entities
        .iter_mut()
        .find(|entity| entity.id == center)
        .expect("training center")
        .production_queue;
    assert!(
        matches!(queue.as_slice(), [item] if item.kind == QueueKind::Unit && item.id == "villager")
    );
    let trained = HudState::for_frame(&advanced, &[center], None).expect("trained frame");
    let action = trained
        .state
        .actions
        .iter()
        .find(|action| action.kind == Kind::CancelTrain)
        .expect("cancel action");
    let cancel = DesktopHudActionRequest {
        action_id: action.id.clone(),
        slot: None,
        name: None,
    };
    assert!(matches!(
        trained.resolve(&cancel, &mut cancellations),
        Some(HudAction::Command(SimCommand::CancelTrain { .. }))
    ));
    assert!(trained.resolve(&cancel, &mut cancellations).is_none());
    let duplicate = queue.first().expect("one training entry").clone();
    queue.push(ProductionQueueItemView {
        progress_ticks: 0,
        ..duplicate
    });
    let mut fixture = WorldView {
        tick: advanced.tick,
        player_view: Some(Arc::new(view)),
        ..WorldView::default()
    };
    let queued = HudState::for_frame(&fixture, &[center], None).expect("current queue");
    assert_eq!(queued.state.production_queue.len(), 2);
    let previous = DesktopHudActionRequest {
        action_id: queued
            .state
            .actions
            .iter()
            .find(|action| action.id.starts_with(&format!("cancel/{center}/0/")))
            .expect("first cancel action")
            .id
            .clone(),
        slot: None,
        name: None,
    };
    let view =
        Arc::get_mut(fixture.player_view.as_mut().expect("fixture view")).expect("unique fixture");
    view.own_entities
        .iter_mut()
        .find(|entity| entity.id == center)
        .expect("center")
        .production_queue
        .remove(0);
    let updated = HudState::for_frame(&fixture, &[center], None).expect("updated queue");
    assert!(
        queued
            .resolve(&previous, &mut CancelGate::default())
            .is_some()
    );
    assert!(
        updated
            .resolve(&previous, &mut CancelGate::default())
            .is_none()
    );

    let xuanyao = frame
        .civilization_defs
        .iter()
        .find(|civ| civ.id == "xuanyao_dynasty")
        .cloned()
        .expect("Xuanyao technology discount");
    let view =
        Arc::get_mut(fixture.player_view.as_mut().expect("fixture view")).expect("unique fixture");
    view.civ_id.clone_from(&xuanyao.id);
    view.age = AgeId::Feudal;
    view.resources.gold = 46;
    fixture.local_civilization = Some(Arc::new(xuanyao));
    fixture.tech_defs = Arc::clone(&frame.tech_defs);
    let discounted = HudState::for_frame(&fixture, &[center], None).expect("discounted research");
    let loom = discounted
        .payload()
        .actions
        .iter()
        .find(|action| action.kind == Kind::Research && action.id.ends_with("/loom"))
        .expect("loom button");
    assert_eq!(
        (loom.cost.as_ref().map(|cost| cost.gold), loom.enabled),
        (Some(45), true)
    );
}

#[test]
fn a_tech_explains_its_live_prerequisite_and_removes_the_hint_when_ready() {
    let (host, _) = crate::blackwood::spawn(
        crate::blackwood::TEST_REGISTRY,
        crate::SimSpeed::Normal,
        true,
    )
    .expect("Blackwood host");
    let mut frame = (*host.sample_view().current).clone();
    let idle = HudState::for_frame(&frame, &[], None).expect("local seat");
    let town = idle.town_center.expect("town center") as u32;
    let action = format!("research/{town}/loom");
    let wire = |hud: &HudState| serde_json::from_str::<serde_json::Value>(&hud.wire()).unwrap();
    assert!(wire(&idle).get("orderNotes").is_none());
    let view = Arc::make_mut(frame.player_view.as_mut().unwrap());
    view.resources.gold = 500;
    view.age = AgeId::Feudal;
    let techs = Arc::make_mut(&mut frame.tech_defs);
    let required = techs
        .iter()
        .find(|t| t.id == "wheelbarrow")
        .expect("prerequisite")
        .clone();
    techs
        .iter_mut()
        .find(|t| t.id == "loom")
        .expect("loom")
        .requires_tech_ids = vec![required.id.clone()];
    let card = |f: &WorldView| HudState::for_frame(f, &[town], None).expect("town orders");
    let offered = |h: &HudState| {
        h.state
            .actions
            .iter()
            .find(|a| a.id == action)
            .unwrap()
            .enabled
    };
    let blocked = card(&frame);
    assert!(!offered(&blocked));
    assert_eq!(
        wire(&blocked)["orderNotes"][&action],
        format!("先研究「{}」", required.display_name)
    );
    Arc::make_mut(frame.player_view.as_mut().unwrap())
        .researched_tech_ids
        .insert(required.id);
    let ready = card(&frame);
    assert!(offered(&ready));
    assert!(wire(&ready)["orderNotes"].get(&action).is_none());
}

#[test]
fn branch_buildings_share_the_civilization_page_without_moving_common_buildings() {
    let rule: AgeBranchMechanic = serde_json::from_value(serde_json::json!({
        "transitions": [{"targetAge": "castle", "choices": [
            {"id":"riders", "displayName":"Riders", "unlockEntityDefIds":["arena"], "unlockTechIds":[]},
            {"id":"healers", "displayName":"Healers", "unlockEntityDefIds":["hospice"], "unlockTechIds":[]}
        ]}]
    }))
    .unwrap();
    let faith = ["religious".to_owned()];
    let stable = ["military".to_owned()];
    assert_eq!(build_page("arena", &stable, Some(&rule)), "civ");
    assert_eq!(build_page("hospice", &faith, Some(&rule)), "civ");
    assert_eq!(build_page("shrine", &faith, Some(&rule)), "tech");
    assert_eq!(build_page("barracks", &stable, Some(&rule)), "mil");
    assert_eq!(build_page("hospice", &faith, None), "tech");
}

#[test]
fn guard_order_is_local_military_only_and_the_click_matches_the_key() {
    use empire_contracts::generated::CombatStance::{Aggressive, StandGround};

    let (host, _) = crate::blackwood::spawn(
        crate::blackwood::TEST_REGISTRY,
        crate::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let opening = host.sample_view().current;
    let mut frame = WorldView {
        tick: opening.tick,
        player_view: opening.player_view.clone(),
        ..WorldView::default()
    };
    let view = frame.player_view.as_deref().unwrap();
    let soldier = view
        .own_entities
        .iter()
        .find(|e| {
            view.resolved_defs[&e.def_id]
                .tags
                .iter()
                .any(|tag| tag == "military")
        })
        .unwrap()
        .id;
    let worker = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "villager")
        .unwrap()
        .id;
    let read = |f: &WorldView| HudState::for_frame(f, &[worker, soldier], None).unwrap();
    let first = read(&frame);
    let request = DesktopHudActionRequest {
        action_id: "stance/stand_ground".into(),
        slot: None,
        name: None,
    };
    let mut gate = CancelGate::default();
    let button = first.resolve(&request, &mut gate).unwrap();
    assert!(std::ptr::eq(button, first.resolve_hotkey("D").unwrap()));
    assert!(matches!(button,
        HudAction::Command(SimCommand::SetStance { player_id: 0, stance: StandGround, entity_ids, .. })
        if entity_ids == &[soldier]));
    let view = Arc::make_mut(frame.player_view.as_mut().unwrap());
    view.own_entities
        .iter_mut()
        .find(|e| e.id == soldier)
        .unwrap()
        .stance = StandGround;
    let holding = read(&frame);
    assert!(holding.resolve(&request, &mut gate).is_none());
    assert!(matches!(
        holding.resolve_hotkey("D"),
        Some(HudAction::Command(SimCommand::SetStance {
            stance: Aggressive,
            ..
        }))
    ));
    frame.observing = true;
    assert!(read(&frame).resolve_hotkey("D").is_none());
}
