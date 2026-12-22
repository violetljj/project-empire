use super::super::objective_tests::district_scene;
use super::*;

fn patrol() -> PlayerView {
    let engine = district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.own_entities.retain(|e| e.def_id == "militia");
    let actor = &mut view.own_entities[0];
    actor.regiment_id = None;
    actor.stance = CombatStance::Aggressive;
    actor.action = EntityActionState::Moving;
    view.regiments.clear();
    view
}

#[test]
fn levies_on_opposite_banks_are_not_a_single_squad() {
    let mut view = patrol();
    for (id, dx) in [(70001, 2000), (70002, -14000)] {
        let mut unit = view.own_entities[0].clone();
        unit.id = id;
        unit.x += dx;
        view.own_entities.push(unit);
    }
    let groups = groups::collect(&view, false, &BTreeSet::new());
    assert_eq!(
        groups.iter().map(|g| g.members.len()).collect::<Vec<_>>(),
        [2, 1]
    );
}

fn advance(view: &PlayerView, orders: &mut Orders, x: i32) -> Vec<SimCommand> {
    let groups = groups::collect(view, false, &BTreeSet::new());
    let mut previous = std::mem::take(&mut orders.issued);
    let mut result = Tactical::default();
    orders.issue(
        view,
        &groups[0],
        Task::Advance(Vec2i { x, y: 14500 }),
        &mut result,
        &mut previous,
    );
    assert!(result.claimed.contains(&groups[0].members[0]));
    result.commands
}

#[test]
fn moving_squad_keeps_its_path_but_obeys_a_new_goal_and_retries_real_stalls() {
    let mut view = patrol();
    let mut orders = Orders::default();
    assert!(matches!(
        advance(&view, &mut orders, 3500).as_slice(),
        [SimCommand::AttackMove { .. }]
    ));
    view.tick += RETRY + 1;
    // Sideways progress around an obstacle must count, not only direct closure.
    view.own_entities[0].y += 1100;
    assert!(advance(&view, &mut orders, 3500).is_empty());
    view.tick += 1;
    assert_eq!(advance(&view, &mut orders, 8500).len(), 1);
    view.tick += RETRY + 1;
    assert_eq!(advance(&view, &mut orders, 8500).len(), 1);
}

#[test]
fn coordinated_companies_keep_a_real_detour_but_will_answer_a_deadline() {
    let mut v = patrol();
    v.own_entities[0].x = 14_500;
    v.own_entities[0].y = 14_500;
    let mut orders = Orders {
        last_intent: Some(Intent::default()),
        ..Orders::default()
    };
    let issue = |v: &PlayerView, o: &mut Orders, x| {
        let g = groups::collect(v, false, &BTreeSet::new());
        let mut p = std::mem::take(&mut o.issued);
        let mut result = Tactical {
            coordinated: true,
            ..Tactical::default()
        };
        o.issue(
            v,
            &g[0],
            Task::Advance(Vec2i { x, y: 14_500 }),
            &mut result,
            &mut p,
        );
        result.commands.len()
    };
    assert_eq!(issue(&v, &mut orders, 1500), 1);
    v.tick += 32;
    v.own_entities[0].x -= 850;
    v.visible_attackers.push(1);
    assert_eq!(issue(&v, &mut orders, 27_500), 0);
    let mut enemy = v.own_entities[0].clone();
    enemy.owner_id = 1;
    enemy.id = 999;
    enemy.x = 27_000;
    v.visible_enemies.push(enemy);
    assert_eq!(issue(&v, &mut orders.clone(), 27_500), 1);
    v.visible_enemies.clear();
    orders.last_intent.as_mut().unwrap().intercept = true;
    assert_eq!(issue(&v, &mut orders, 27_500), 1);
    v.tick += RETRY;
    assert_eq!(issue(&v, &mut orders, 27_500), 1);
    v.tick += RETRY;
    assert_eq!(issue(&v, &mut orders, 27_500), 0);
    v.tick += RETRY;
    assert_eq!(issue(&v, &mut orders, 27_500), 1);
    assert!(orders.relieve_until.contains_key(&v.own_entities[0].id));
}

#[test]
fn an_unreachable_marker_is_cooled_even_during_interception() {
    let mut view = patrol();
    view.own_entities[0].x = 4500;
    view.own_entities[0].y = 4500;
    check_blocked_marker(view);
}

fn check_blocked_marker(mut view: PlayerView) {
    let mut orders = Orders::default();
    let group = groups::collect(&view, false, &BTreeSet::new());
    let at = Vec2i { x: 2500, y: 16500 };
    let far = distance(&group[0].at, &at) > 10_000_i64.pow(2);
    let leader = group[0].members[0];
    let region = "frontier".to_owned();
    orders.capture = Some(CaptureAttempt {
        region: region.clone(),
        at: at.clone(),
        started: 0,
        stalled_since: None,
        best_gap: None,
        best_progress: 0,
    });
    orders.issue(
        &view,
        &group[0],
        Task::Take {
            region: region.clone(),
            at,
        },
        &mut Tactical::default(),
        &mut BTreeMap::new(),
    );
    let issued = std::mem::take(&mut orders.issued);
    for tick in [32, 64, 64 + 20 * SIM_TPS] {
        view.tick = tick;
        let groups = groups::collect(&view, false, &BTreeSet::new());
        orders.review_capture(&view, &groups, &issued);
    }
    assert!(orders.capture.is_none());
    assert!(orders.resume_capture.contains_key(&region));
    if far {
        assert!(orders.relieve_until.contains_key(&leader));
        let mut later = view.clone();
        later.tick += 90 * SIM_TPS;
        let mut rested = orders.clone();
        rested.review_capture(&later, &[], &BTreeMap::new());
        assert!(rested.relieve_until.is_empty());
    }
    let flags = view.regions.as_mut().unwrap();
    let r = flags.iter_mut().find(|r| r.id == region).unwrap();
    r.controller_player_id = Some(1);
    let pick = target(
        &view,
        &[],
        Intent {
            intercept: true,
            rival: Some(1),
            ..Intent::default()
        },
        &orders.resume_capture,
        None,
        None,
        &[],
    );
    assert!(!matches!(pick, Some((Task::Take{region:id,..},_)) if region==id));
}

#[test]
fn a_nearby_free_flag_can_tie_the_public_leader_but_not_erase_a_larger_gap() {
    let mut view = patrol();
    let regions = view.regions.as_mut().unwrap();
    regions[0].owner_player_id = Some(1);
    regions[0].controller_player_id = Some(1);
    let mut second = regions[0].clone();
    second.id = "outer".into();
    second.occupied_value_permille = Some(500);
    regions.push(second);
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .diplomacy
        .controlled_region_milli = Some(500);
    assert!(matches!(pick(&view), Some(Task::Take{ region, .. }) if region == "frontier"));
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .diplomacy
        .controlled_region_milli = Some(0);
    assert!(matches!(pick(&view), Some(Task::Take{ region, .. }) if region != "frontier"));
}

fn pick(view: &PlayerView) -> Option<Task> {
    let groups = groups::collect(view, false, &BTreeSet::new());
    let intent = Intent {
        route: Some(super::super::Route::Diplomacy),
        rival: Some(1),
        intercept: true,
        ..Intent::default()
    };
    target(
        view,
        &groups,
        intent,
        &BTreeMap::new(),
        None,
        Some(&[]),
        &[],
    )
    .map(|r| r.0)
}

fn mark_frontier(view: &mut PlayerView, fog: u8) {
    let r = &mut view.regions.as_mut().unwrap()[1];
    let tile = &r.capture_tile;
    let mut grid = view.fog.to_vec();
    grid[(tile.y * view.map_width + tile.x) as usize] = fog;
    view.fog = grid.into();
    r.capture = None;
}

#[test]
fn a_hidden_stop_on_our_road_is_not_a_rival_but_a_shared_convoy_is() {
    let mut view = patrol();
    for r in view.regions.iter_mut().flatten() {
        r.controller_player_id = Some(0);
        r.owner_player_id = Some(0);
    }
    let mut post = view.own_entities[0].clone();
    post.def_id = "neutral_market".into();
    post.id = 70001;
    post.owner_id = -1;
    post.x = 16500;
    post.y = 4500;
    view.visible_enemies.clear();
    view.visible_objectives = vec![post.clone()];
    mark_frontier(&mut view, 1);
    let pick = |v: &PlayerView, road: &[&str]| {
        target(
            v,
            &[],
            Intent {
                route: Some(super::super::Route::Economy),
                rival: Some(1),
                intercept: true,
                ..Intent::default()
            },
            &BTreeMap::new(),
            None,
            None,
            road,
        )
        .map(|(task, _)| task)
    };
    assert!(matches!(pick(&view, &[]), Some(Task::Advance(_))));
    assert!(pick(&view, &["frontier"]).is_none());
    mark_frontier(&mut view, 2);
    let mut cart = post;
    cart.def_id = "trade_cart".into();
    cart.id = 70002;
    cart.owner_id = 1;
    cart.action = EntityActionState::Trading;
    view.visible_enemies.push(cart);
    assert_eq!(pick(&view, &["frontier"]), Some(Task::Raid(70002)));
}

#[test]
fn a_previously_empty_marker_can_be_rechecked_instead_of_storming_a_distant_keep() {
    let mut view = patrol();
    view.own_entities[0].y += 8000;
    let home = &mut view.regions.as_mut().unwrap()[0];
    home.owner_player_id = Some(1);
    home.controller_player_id = Some(1);
    mark_frontier(&mut view, 1);
    assert!(matches!(pick(&view), Some(Task::Take{region, ..}) if region == "frontier"));
    mark_frontier(&mut view, 0);
    assert!(matches!(pick(&view), Some(Task::Take{region, ..}) if region == "home"));
    mark_frontier(&mut view, 2);
    let flag = &mut view.regions.as_mut().unwrap()[1];
    flag.controller_player_id = Some(2);
    flag.owner_player_id = Some(2);
    assert!(matches!(pick(&view), Some(Task::Take{region, ..}) if region == "home"));
}

#[test]
fn a_missing_half_district_warrants_a_patrol_not_an_assumed_enemy() {
    let mut view = patrol();
    view.own_entities[0].y += 8000;
    let flag = &mut view.regions.as_mut().unwrap()[1];
    flag.owner_player_id = Some(1);
    flag.controller_player_id = Some(0);
    flag.occupied_value_permille = Some(500);
    mark_frontier(&mut view, 1);
    let control = |v: &mut PlayerView, value| {
        v.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .controlled_region_milli = Some(value);
    };
    control(&mut view, 1500);
    assert!(pick(&view).is_none());
    control(&mut view, 1000);
    assert!(matches!(pick(&view), Some(Task::Take{region, ..}) if region == "frontier"));
    check_blocked_marker(view.clone());
    view.treaty_remaining_ticks = 20;
    assert!(pick(&view).is_none());
    view.treaty_remaining_ticks = 0;
    mark_frontier(&mut view, 2);
    assert!(pick(&view).is_none(), "our flag was still safe on arrival");
    view.regions.as_mut().unwrap()[1].controller_player_id = Some(1);
    assert!(matches!(pick(&view), Some(Task::Take{region, ..}) if region == "frontier"));
}

#[test]
fn a_stalled_army_patrols_missing_friendly_land_even_without_a_public_race() {
    let mut view = patrol();
    view.own_entities[0].y += 8000;
    let r = view.regions.as_mut().unwrap();
    r[0].controller_player_id = Some(1);
    r[0].owner_player_id = Some(1);
    r[1].controller_player_id = Some(0);
    r[1].owner_player_id = Some(0);
    mark_frontier(&mut view, 1);
    let patrol = |view: &PlayerView, stalled| {
        let intent = Intent {
            stalled,
            rival: Some(1),
            ..Intent::default()
        };
        let groups = groups::collect(view, false, &BTreeSet::new());
        matches!(target(view,&groups,intent,&BTreeMap::new(),None,Some(&[]),&[]), Some((Task::Take{region, ..},_)) if region == "frontier")
    };
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .diplomacy
        .controlled_region_milli = Some(1000);
    assert!(!patrol(&view, true));
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .diplomacy
        .controlled_region_milli = Some(0);
    assert!(!patrol(&view, false));
    assert!(patrol(&view, true));
    mark_frontier(&mut view, 2);
    assert!(!patrol(&view, true));
}

#[test]
fn a_stationary_occupier_is_not_merged_with_a_passing_interception_band() {
    let mut view = patrol();
    let region = &mut view.regions.as_mut().unwrap()[1];
    region.owner_player_id = Some(1);
    region.controller_player_id = Some(0);
    region.occupied_value_permille = Some(500);
    let mut column = view.own_entities[0].clone();
    column.id = 70001;
    column.x += 1500;
    view.own_entities[0].action = EntityActionState::Idle;
    view.own_entities[0].stance = CombatStance::StandGround;
    view.own_entities.push(column);
    let groups = groups::collect(&view, true, &BTreeSet::new());
    assert_eq!(groups.len(), 2);
    let mut orders = Orders::default();
    let mut result = Tactical::default();
    orders.post_guards(
        &view,
        &groups,
        vec![],
        Intent {
            intercept: true,
            ..Intent::default()
        },
        &mut result,
        &mut BTreeMap::new(),
    );
    assert_eq!(result.claimed, BTreeSet::from([view.own_entities[0].id]));
    assert!(
        result.commands.is_empty(),
        "the local sentry is already settled"
    );
    let only = &groups[..1];
    let mut last_column = Tactical::default();
    orders.post_guards(
        &view,
        only,
        vec![],
        Intent {
            intercept: true,
            ..Intent::default()
        },
        &mut last_column,
        &mut BTreeMap::new(),
    );
    assert!(
        last_column.claimed.is_empty(),
        "do not consume the last interception force"
    );
}

#[test]
fn a_fresh_flag_has_a_short_local_picket_while_another_column_breaks_the_lead() {
    use super::super::Route;
    let mut view = patrol();
    view.visible_enemies.clear();
    mark_frontier(&mut view, 2);
    let region = &mut view.regions.as_mut().unwrap()[1];
    region.owner_player_id = Some(0);
    region.controller_player_id = Some(0);
    region.occupied_value_permille = None;
    let guard = &mut view.own_entities[0];
    let id = guard.id;
    guard.action = EntityActionState::Idle;
    guard.stance = CombatStance::StandGround;
    let mut relief = guard.clone();
    relief.id = 70001;
    relief.x = 5500;
    view.own_entities.push(relief);
    let mut taken = Orders::default();
    taken.issued.insert(
        id,
        Issued {
            task: Task::Take {
                region: "frontier".into(),
                at: point(&view.own_entities[0]),
            },
            tick: view.tick,
            start: view.tick,
            retries: 0,
            at: None,
            members: vec![id],
        },
    );
    let post = |view: &PlayerView, orders: &mut Orders, route| {
        let groups = groups::collect(view, true, &BTreeSet::new());
        let mut prior = std::mem::take(&mut orders.issued);
        let mut result = Tactical::default();
        orders.post_guards(
            view,
            &groups,
            vec![],
            Intent {
                route: Some(route),
                intercept: true,
                rival: Some(1),
                ..Intent::default()
            },
            &mut result,
            &mut prior,
        );
        assert!(
            result.commands.is_empty(),
            "never summon a distant replacement"
        );
        result.claimed
    };
    let mut orders = taken.clone();
    assert_eq!(
        post(&view, &mut orders, Route::Diplomacy),
        BTreeSet::from([id])
    );
    view.tick += 20 * SIM_TPS;
    assert_eq!(
        post(&view, &mut orders, Route::Diplomacy),
        BTreeSet::from([id])
    );
    view.tick += 20 * SIM_TPS;
    assert!(post(&view, &mut orders, Route::Diplomacy).is_empty());
    assert!(post(&view, &mut taken.clone(), Route::Economy).is_empty());
    let mut alone = view.clone();
    alone.own_entities.truncate(1);
    assert!(post(&alone, &mut taken.clone(), Route::Diplomacy).is_empty());
    view.own_entities[0].x = 6500;
    assert!(post(&view, &mut taken, Route::Diplomacy).is_empty());
}

#[test]
fn casualties_do_not_restart_the_survivors_march_but_a_recruit_needs_orders() {
    let mut view = patrol();
    let mut follower = view.own_entities[0].clone();
    follower.id = 70001;
    follower.x += 500;
    view.own_entities.push(follower.clone());
    let mut orders = Orders::default();
    assert_eq!(advance(&view, &mut orders, 3500).len(), 1);
    view.own_entities.remove(0);
    view.tick += 8;
    assert!(advance(&view, &mut orders, 3500).is_empty());
    follower.id += 1;
    view.own_entities.push(follower);
    assert_eq!(advance(&view, &mut orders, 3500).len(), 1);
}

#[test]
fn siege_and_escorts_do_not_merge_or_wait_for_the_global_stalemate() {
    use super::super::Route;
    let mut view = patrol();
    let mut engine = view.own_entities[0].clone();
    engine.def_id = "battering_ram".into();
    engine.id = 70001;
    view.own_entities.push(engine);
    let mut fort = view.own_entities[0].clone();
    fort.id = 71001;
    fort.owner_id = 1;
    fort.def_id = "town_center".into();
    fort.x = 4500;
    view.visible_enemies = vec![fort];
    let groups = groups::collect(&view, false, &BTreeSet::new());
    assert_eq!(groups.len(), 2);
    let mut result = Tactical::default();
    let intent = Intent {
        rival: Some(1),
        route: Some(Route::Diplomacy),
        ..Intent::default()
    };
    Orders::default().breach(&view, &groups, intent, &mut result, &mut BTreeMap::new());
    assert!(result.commands.iter().any(|order| matches!(order,
        SimCommand::AttackTarget { entity_ids, target_entity_id: 71001, .. } if entity_ids == &[70001])));
    assert!(
        result
            .commands
            .iter()
            .any(|order| matches!(order, SimCommand::AttackMove { .. }))
    );
}
