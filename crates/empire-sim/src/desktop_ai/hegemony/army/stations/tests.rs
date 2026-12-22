use super::super::super::objective_tests::district_scene;
use super::super::{BTreeSet, CombatStance, SimCommand, groups};
use super::*;

fn raid_at_home() -> PlayerView {
    let mut view = district_scene().world().player_view(0).unwrap();
    let mut guard = view
        .own_entities
        .iter()
        .find(|e| soldier(&view, e))
        .unwrap()
        .clone();
    guard.id = 3;
    guard.x = 6_500;
    guard.y = 4_500;
    guard.regiment_id = None;
    guard.stance = CombatStance::Aggressive;
    let mut town = guard.clone();
    town.id = 1;
    town.x = 3_500;
    town.def_id = "town_center".into();
    let mut field = guard.clone();
    field.id = 2;
    field.x = 21_500;
    let mut enemy = guard.clone();
    enemy.id = 10;
    enemy.x = 9_500;
    enemy.owner_id = 1;
    view.visible_enemies = vec![enemy];
    view.regiments.clear();
    view.own_entities = vec![town, field, guard];
    view
}

#[test]
fn a_local_defender_intercepts_the_raider_and_the_other_column_is_free_to_break_the_clock() {
    let view = raid_at_home();
    let groups = groups::collect(&view, false, &BTreeSet::new());
    let intent = Intent {
        intercept: true,
        rival: Some(1),
        route: Some(Route::Diplomacy),
        ..Intent::default()
    };
    let mut commander = Orders::default();
    let mut issued = BTreeMap::new();
    let mut result = Tactical::default();
    commander.post_guards(&view, &groups, vec![], intent, &mut result, &mut issued);
    assert_eq!(result.claimed, BTreeSet::from([3]));
    assert!(
        matches!(&result.commands[..], [SimCommand::AttackTarget { entity_ids, target_entity_id: 10, .. }] if entity_ids == &[3])
    );
}

#[test]
fn the_last_interceptor_can_defend_a_fresh_race_but_never_misses_the_final_push() {
    let mut view = raid_at_home();
    let pick = |v: &PlayerView, remaining, reserve| {
        let groups = groups::collect(v, false, &BTreeSet::from([reserve]));
        let mobile: Vec<_> = groups.iter().collect();
        local_relief(v, &mobile, &BTreeMap::new(), 0, remaining)
    };
    let fresh = Some(600 * SIM_TPS as i32);
    assert_eq!(pick(&view, fresh, 2), Some((0, 10)));
    assert_eq!(pick(&view, Some(30 * SIM_TPS as i32), 2), None);
    assert_eq!(pick(&view, None, 2), None);
    assert_eq!(
        pick(&view, fresh, 3),
        None,
        "do not recall a distant column"
    );
    view.visible_enemies[0].def_id = "villager".into();
    assert_eq!(pick(&view, fresh, 2), None);
    view.visible_enemies.clear();
    view.own_entities[0].town_bell_active = true;
    assert_eq!(
        pick(&view, fresh, 2),
        None,
        "a bell is not a visible target"
    );
}

#[test]
fn an_outbound_intercept_preserves_both_working_stops_and_covers_a_visible_ambush() {
    use super::super::super::trade::Routes;
    use super::super::Field;
    use empire_contracts::generated::DiplomaticStance;
    let engine = district_scene();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.regiments.clear();
    view.treaty_remaining_ticks = 0;
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    for r in view.regions.iter_mut().flatten() {
        r.controller_player_id = Some(0);
        r.owner_player_id = Some(0);
        r.occupied_value_permille = None;
        r.capture.as_mut().unwrap().trade_guarded = Some(true);
    }
    let foot = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    let troop = |id, owner, x, y| {
        let mut e = foot.clone();
        e.id = id;
        e.owner_id = owner;
        e.x = x;
        e.y = y;
        e.regiment_id = None;
        e.stance = CombatStance::Aggressive;
        e.action = EntityActionState::Idle;
        e
    };
    let cart = |id, owner, x, y| {
        let mut e = troop(id, owner, x, y);
        e.def_id = "trade_cart".into();
        e.action = EntityActionState::Trading;
        e
    };
    let mut rider = troop(103, 0, 9500, 4500);
    rider.def_id = "scout_cavalry".into();
    view.own_entities = vec![
        troop(101, 0, 3500, 4500),
        troop(102, 0, 16500, 4500),
        rider,
        troop(104, 0, 17500, 15500),
        cart(105, 0, 13500, 15500),
    ];
    view.visible_enemies = vec![cart(201, 1, 4000, 4500), troop(202, 1, 15500, 15500)];
    let routes = Routes::default(); // commerce run by the economy deputy
    let mut orders = Orders::default();
    let decide = |orders: &mut Orders, view: &PlayerView| {
        orders.decide(
            view,
            &engine.world().regiments.as_ref().unwrap().rules,
            Intent {
                rival: Some(1),
                intercept: true,
                route: Some(Route::Economy),
                ..Default::default()
            },
            true,
            &routes,
            Field {
                blockers: None,
                reserved: &BTreeSet::new(),
                trade_priority: false,
                reserve_columns: 2,
                coordinated: true,
            },
        )
    };
    let commands = decide(&mut orders, &view);
    for id in [101, 102] {
        assert!(matches!(orders.issued[&id].task, Task::Guard(_)));
    }
    assert!(commands.iter().any(|c| matches!(c, SimCommand::AttackTarget {entity_ids, target_entity_id:201, ..} if entity_ids == &[103])));
    // The ward keeps moving. Follow its id instead of attacking a stale
    // ambush point as the column rounds the next bend.
    assert_eq!(orders.issued[&104].task, Task::Escort(105));
    assert!(commands.iter().any(|c| matches!(
        c, SimCommand::Guard { entity_ids, target_entity_id: 105, .. }
            if entity_ids == &[104]
    )));
    view.tick += 32;
    view.visible_enemies.pop();
    decide(&mut orders, &view);
    assert!(!orders.issued.contains_key(&104));
    // With two free soldiers the rider is the interceptor and the foot
    // soldier can fill the vacancy. Do not subtract the rider twice.
    let mut vacant = view.clone();
    vacant.own_entities.remove(3);
    vacant.own_entities[1].x = 18500;
    vacant.own_entities[1].y = 11500;
    let mut relief = Orders::default();
    decide(&mut relief, &vacant);
    assert!(matches!(relief.issued[&102].task, Task::Guard(_)));
    assert_eq!(relief.issued[&103].task, Task::Raid(201));

    // Local trade with no crossing in the ledger cannot requisition posts.
    for r in view.regions.iter_mut().flatten() {
        r.capture.as_mut().unwrap().trade_guarded = None;
    }
    view.tick += 32;
    decide(&mut orders, &view);
    assert!(
        !orders
            .issued
            .values()
            .any(|p| matches!(p.task, Task::Guard(_)))
    );
}

#[test]
fn a_vacancy_cannot_turn_a_passing_army_into_sentries_or_recall_a_distant_scout() {
    let mut view = raid_at_home();
    view.visible_enemies.clear();
    let mut marching = view.own_entities[1].clone();
    marching.action = EntityActionState::Moving;
    marching.x = 16_500;
    let mut small = view.own_entities[2].clone();
    small.x = 9500;
    view.own_entities = (100..=107)
        .map(|id| {
            let mut unit = marching.clone();
            unit.id = id;
            unit
        })
        .collect();
    small.id = 108;
    view.own_entities.push(small);
    let post = Vec2i { x: 16500, y: 4500 };
    let intent = Intent {
        rival: Some(1),
        intercept: true,
        route: Some(Route::Diplomacy),
        ..Default::default()
    };
    let assign = |at| {
        let groups = [
            Group {
                members: (100..=107).collect(),
                at: post.clone(),
                regiment: None,
                formation: None,
            },
            Group {
                members: vec![108],
                at,
                regiment: None,
                formation: None,
            },
        ];
        let mut orders = Orders::default();
        let mut result = Tactical {
            coordinated: true,
            working_road: true,
            ..Default::default()
        };
        orders.post_guards(
            &view,
            &groups,
            vec![Station {
                region: "frontier".into(),
                marker: post.clone(),
                approach: post.clone(),
            }],
            intent,
            &mut result,
            &mut BTreeMap::new(),
        );
        result.claimed
    };
    assert_eq!(assign(Vec2i { x: 9500, y: 4500 }), BTreeSet::from([108]));
    let far = Vec2i { x: 1500, y: 22500 };
    assert!(assign(far.clone()).is_empty());
    let scout = Group {
        members: vec![108],
        at: far,
        regiment: None,
        formation: None,
    };
    assert!(!can_reach_post(
        &view,
        &scout,
        &post,
        Some(4 * SIM_TPS as i32)
    ));
    assert!(can_reach_post(
        &view,
        &scout,
        &post,
        Some(120 * SIM_TPS as i32)
    ));
}

#[test]
fn a_straggler_cannot_cancel_the_others_watch_but_one_scout_is_not_a_watch() {
    let mut view = raid_at_home();
    let soldier = view.own_entities[2].clone();
    view.own_entities = [1500, 12500, 13000, 14500]
        .into_iter()
        .enumerate()
        .map(|(i, x)| {
            let mut u = soldier.clone();
            u.id = 101 + i as u32;
            u.action = EntityActionState::Idle;
            u.x = x;
            u
        })
        .collect();
    let post = Station {
        region: "frontier".into(),
        marker: Vec2i { x: 16500, y: 4500 },
        approach: Vec2i { x: 16500, y: 4500 },
    };
    let group = Group {
        members: vec![101, 102, 103, 104],
        at: Vec2i { x: 10375, y: 4500 },
        formation: None,
        regiment: None,
    };
    let result = Tactical {
        coordinated: true,
        ..Default::default()
    };
    assert!(!on_post(&view, &group.at, &post));
    assert_eq!(
        bridge_watch(&view, &[&group], &post, &result)
            .unwrap()
            .members,
        group.members
    );
    view.own_entities[3].x = 13500;
    assert!(bridge_watch(&view, &[&group], &post, &result).is_none());
    view.own_entities[3].x = 14500;
    view.own_entities[1].action = EntityActionState::Moving;
    assert!(bridge_watch(&view, &[&group], &post, &result).is_none());
    let skeleton = Group {
        members: vec![101, 103, 104],
        at: Vec2i { x: 9667, y: 4500 },
        formation: None,
        regiment: None,
    };
    assert!(bridge_watch(&view, &[&skeleton], &post, &result).is_none());
    view.own_entities[1].action = EntityActionState::Idle;
    view.own_entities[0].stance = CombatStance::NoAttack;
    assert!(bridge_watch(&view, &[&group], &post, &result).is_none());
    view.own_entities[0].stance = CombatStance::Aggressive;
    view.own_entities[1].x = 7500;
    assert!(bridge_watch(&view, &[&group], &post, &result).is_none());
    view.own_entities[2].x = 8500;
    assert!(bridge_watch(&view, &[&group], &post, &result).is_none());
}

#[test]
fn a_split_watch_reserves_one_company_without_either_stopping_or_recalling_it() {
    let mut view = raid_at_home();
    view.visible_enemies.clear();
    let soldier = view.own_entities[2].clone();
    view.own_entities.clear();
    for (i, x) in [1500, 12500, 13000, 14500, 2500].into_iter().enumerate() {
        let mut u = soldier.clone();
        u.id = 101 + i as u32;
        u.x = x;
        u.action = if i == 0 {
            EntityActionState::Moving
        } else {
            EntityActionState::Idle
        };
        view.own_entities.push(u);
    }
    let outpost = &mut view.regions.as_mut().unwrap()[1];
    outpost.owner_player_id = Some(0);
    outpost.controller_player_id = Some(0);
    outpost.occupied_value_permille = None;
    outpost.capture = None;
    let groups = [
        Group {
            members: vec![101, 102, 103, 104],
            at: Vec2i { x: 10375, y: 4500 },
            formation: None,
            regiment: None,
        },
        Group {
            members: vec![105],
            at: Vec2i { x: 2500, y: 4500 },
            formation: None,
            regiment: None,
        },
    ];
    let intent = Intent {
        intercept: true,
        rival: Some(1),
        route: Some(Route::Diplomacy),
        ..Intent::default()
    };
    let mut commander = Orders {
        bridgehead: Some(("frontier".into(), 40)),
        next_plan: 60,
        ..Default::default()
    };
    let review = |o: &mut Orders, v: &PlayerView, n| {
        let mut result = Tactical {
            coordinated: true,
            ..Default::default()
        };
        o.post_guards(
            v,
            &groups[..n],
            vec![],
            intent,
            &mut result,
            &mut BTreeMap::new(),
        );
        assert!(result.commands.is_empty());
        result.claimed
    };
    assert!(review(&mut commander, &view, 1).is_empty());
    assert_eq!(
        review(&mut commander, &view, 2),
        BTreeSet::from([101, 102, 103, 104])
    );
    assert_eq!(commander.next_plan, 40);
    view.tick = 40;
    assert!(review(&mut commander, &view, 2).is_empty());
    assert_eq!(commander.bridgehead, None);
}
