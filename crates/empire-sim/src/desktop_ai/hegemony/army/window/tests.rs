use super::super::super::{Route, objective_tests::district_scene};
use super::super::{BTreeSet, CombatStance, EntityActionState, SimCommand, groups};
use super::*;

fn scene() -> PlayerView {
    let mut view = district_scene().world().player_view(0).unwrap();
    view.conquest = false;
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    view.regiments.clear();
    let mut unit = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    unit.regiment_id = None;
    unit.stance = CombatStance::Aggressive;
    unit.action = EntityActionState::Moving;
    view.own_entities = (101..=113)
        .map(|id| {
            let mut actor = unit.clone();
            actor.id = id;
            if id == 101 {
                actor.def_id = "battering_ram".into();
            }
            actor
        })
        .collect();
    unit.id = 70100;
    unit.def_id = "town_center".into();
    unit.owner_id = 1;
    unit.x = 4500;
    view.visible_enemies = vec![unit];
    view
}

fn plan(orders: &mut Orders, view: &PlayerView, intent: Intent) -> Tactical {
    run_front(orders, view, intent, false)
}

fn run_front(
    orders: &mut Orders,
    view: &PlayerView,
    intent: Intent,
    coordinated: bool,
) -> Tactical {
    let groups = groups::collect(view, true, &BTreeSet::new());
    let mut result = Tactical {
        coordinated,
        ..Tactical::default()
    };
    result.claimed.extend(110..=113); // caravan guards
    let mut previous = std::mem::take(&mut orders.issued);
    orders.standard_front(view, &groups, intent, &mut result, &mut previous);
    result
}

fn battery_scene() -> PlayerView {
    let mut view = scene();
    let mut ram = view.own_entities[0].clone();
    ram.id = 114;
    ram.x = 7500; // outside the first engine's loose band
    view.own_entities.push(ram);
    for id in 115..=122 {
        let mut troop = view.own_entities[1].clone();
        troop.id = id;
        view.own_entities.push(troop);
    }
    view
}

#[test]
fn separate_batteries_share_the_wall_and_keep_half_the_line_free() {
    let mut view = battery_scene();
    let mut orders = Orders::default();
    let campaign = Intent {
        rival: Some(1),
        ..Intent::default()
    };
    let result = run_front(&mut orders, &view, campaign, true);
    assert_eq!(result.claimed, (101..=114).collect());
    assert_eq!(result.commands.len(), 4);
    for id in [101, 114] {
        assert!(result.commands.iter().any(|c| matches!(c,
            SimCommand::AttackTarget { entity_ids, target_entity_id: 70100, .. }
            if entity_ids == &[id]
        )));
    }
    for id in [102, 106] {
        assert!(matches!(orders.issued[&id].task, Task::Advance(_)));
    }
    view.tick += 1;
    assert!(
        run_front(&mut orders, &view, campaign, true)
            .commands
            .is_empty()
    );
    let last_seen = point(&view.visible_enemies[0]);
    view.visible_enemies.clear();
    view.fog = vec![1; view.fog.len()].into();
    let march = run_front(&mut orders, &view, campaign, true);
    // The town no longer contributes a visible blocking footprint. Both
    // escorts adjust their approach along with the two retargeted engines.
    let approach = land_near(&view, &last_seen, false);
    assert_eq!(march.commands.len(), 4);
    assert!(
        march
            .commands
            .iter()
            .all(|c| matches!(c, SimCommand::AttackMove { target, .. } if target == &approach))
    );
    for id in [101, 102, 106, 114] {
        assert_eq!(orders.issued[&id].task, Task::Advance(approach.clone()));
    }
    view.tick += 1;
    assert!(
        run_front(&mut orders, &view, campaign, true)
            .commands
            .is_empty()
    );
    view.tick += MEMORY;
    run_front(&mut orders, &view, campaign, true);
    assert!(orders.issued.is_empty());
}

#[test]
fn market_breach_keeps_mobile_columns_free_and_does_not_split_between_markets() {
    let mut view = battery_scene();
    for (id, x) in [(71000, 6500), (72000, 14500)] {
        let mut market = view.visible_enemies[0].clone();
        market.id = id;
        market.def_id = "market".into();
        market.x = x;
        view.visible_enemies.push(market);
    }
    let mut orders = Orders::default();
    let intercept = Intent {
        rival: Some(1),
        intercept: true,
        route: Some(Route::Economy),
        ..Intent::default()
    };
    let result = run_front(&mut orders, &view, intercept, true);
    assert_eq!(
        result.claimed,
        BTreeSet::from([101, 110, 111, 112, 113, 114])
    );
    assert_eq!(result.commands.len(), 2);
    assert!(result.commands.iter().all(|c| matches!(
        c,
        SimCommand::AttackTarget {
            target_entity_id: 71000,
            ..
        }
    )));
    view.own_entities[0].stance = CombatStance::NoAttack;
    run_front(&mut orders, &view, intercept, true);
    assert!(!orders.issued.contains_key(&101));
    assert_eq!(orders.issued[&114].task, Task::Raid(71000));
}

#[test]
fn a_short_lead_keeps_the_screen_but_fog_only_allows_a_march() {
    let mut view = scene();
    let mut orders = Orders::default();
    let campaign = Intent {
        rival: Some(1),
        ..Intent::default()
    };
    let result = plan(&mut orders, &view, campaign);
    assert!(matches!(
        result.commands.as_slice(),
        [
            SimCommand::AttackTarget {
                target_entity_id: 70100,
                ..
            },
            SimCommand::AttackMove { .. }
        ]
    ));
    assert_eq!(
        result.claimed,
        (101..=105).chain(110..=113).collect::<BTreeSet<_>>()
    );
    view.tick += 1;
    let leading = Intent {
        route: Some(Route::Economy),
        ..Intent::default()
    };
    let kept = plan(&mut orders, &view, leading);
    assert!(kept.commands.is_empty());
    assert_eq!(kept.claimed, result.claimed);
    view.visible_enemies.clear();
    view.fog = vec![1; view.fog.len()].into();
    let march = plan(&mut orders, &view, campaign);
    assert!(
        march
            .commands
            .iter()
            .all(|c| matches!(c, SimCommand::AttackMove { .. }))
    );
    assert!(matches!(orders.issued[&101].task, Task::Advance(_)));
    view.tick += MEMORY;
    plan(&mut orders, &view, campaign);
    assert!(orders.issued.is_empty() && orders.sighting.is_none());
}

#[test]
fn a_flag_column_is_not_an_escort_and_a_home_alarm_releases_the_siege() {
    let mut view = scene();
    let mut orders = Orders::default();
    let campaign = Intent {
        rival: Some(1),
        ..Intent::default()
    };
    orders.issued.insert(
        102,
        Issued {
            task: Task::Take {
                region: "frontier".into(),
                at: point(&view.own_entities[1]),
            },
            tick: 0,
            start: 0,
            retries: 0,
            at: None,
            members: (102..=105).collect(),
        },
    );
    let result = plan(&mut orders, &view, campaign);
    assert!(result.claimed.contains(&106) && !result.claimed.contains(&102));
    assert!(stand_down(&view, Some(10 * SIM_TPS as i32)));
    assert!(!stand_down(&view, Some(90 * SIM_TPS as i32)));
    let mut home = view.visible_enemies[0].clone();
    home.id = 70200;
    home.owner_id = 0;
    home.town_bell_active = true;
    view.own_entities.push(home);
    plan(&mut orders, &view, campaign);
    assert!(orders.issued.is_empty() && orders.sighting.is_none());
    view.own_entities.pop();
    view.own_entities.truncate(5);
    assert!(plan(&mut orders, &view, campaign).commands.is_empty());
}

fn staggered() -> PlayerView {
    let mut view = battery_scene();
    view.own_entities[0].x = 14_500;
    view.own_entities[13].x = 23_500;
    view
}

#[test]
fn the_vanguard_waits_once_for_a_reachable_wave_and_resumes_after_reload() {
    let mut view = staggered();
    let mut orders = Orders::default();
    let intent = Intent {
        rival: Some(1),
        ..Default::default()
    };
    let start = run_front(&mut orders, &view, intent, true);
    assert!(start.commands.iter().any(|c| matches!(c,
        SimCommand::Stop { entity_ids, .. } if entity_ids == &[101])));
    assert!(matches!(orders.issued[&101].task, Task::Muster(_)));
    assert!(matches!(orders.issued[&114].task, Task::Advance(_)));
    let mut blocked: Orders =
        serde_json::from_value(serde_json::to_value(&orders).unwrap()).unwrap();
    // Catching up makes a single loose band. Both engines get the live
    // target without waiting out the clock or releasing the caravan guards.
    let mut joined = view.clone();
    joined.tick += 5 * SIM_TPS;
    joined.own_entities[13].x = 17_500;
    let released = run_front(&mut orders, &joined, intent, true);
    assert!(released.commands.iter().any(|c| matches!(c,
        SimCommand::AttackTarget { target_entity_id: 70100, entity_ids, .. } if entity_ids == &[101,114])));
    assert!((110..=113).all(|id| !orders.issued.contains_key(&id)));
    for seconds in [4, 8, 12] {
        view.tick += 4 * SIM_TPS;
        run_front(&mut blocked, &view, intent, true);
        if seconds < 8 {
            assert!(matches!(blocked.issued[&101].task, Task::Muster(_)));
        } else {
            assert_eq!(blocked.issued[&101].task, Task::Raid(70100));
        }
    }
}

#[test]
fn a_remote_engine_does_not_borrow_an_escort_or_delay_the_breach() {
    let mut view = staggered();
    view.own_entities[13].y = 23_500;
    let mut orders = Orders::default();
    let intent = Intent {
        rival: Some(1),
        ..Default::default()
    };
    run_front(&mut orders, &view, intent, true);
    assert_eq!(orders.issued[&101].task, Task::Raid(70100));
    assert!(matches!(orders.issued[&114].task, Task::Advance(_)));
    assert_eq!(orders.issued.len(), 3);
    // An actual deadline or a near kill takes priority over synchronization.
    for race in [false, true] {
        let mut rush = staggered();
        if !race {
            rush.visible_enemies[0].hp = 1;
        }
        run_front(
            &mut orders,
            &rush,
            Intent {
                intercept: race,
                ..intent
            },
            true,
        );
        assert_eq!(orders.issued[&101].task, Task::Raid(70100));
    }
}

#[test]
fn a_lost_sighting_cannot_release_a_muster_into_a_blind_attack() {
    let mut view = staggered();
    let mut orders = Orders::default();
    let intent = Intent {
        rival: Some(1),
        ..Default::default()
    };
    run_front(&mut orders, &view, intent, true);
    assert!(matches!(orders.issued[&101].task, Task::Muster(_)));
    view.visible_enemies.clear();
    view.fog = vec![1; view.fog.len()].into();
    view.tick += 32;
    run_front(&mut orders, &view, intent, true);
    assert!(matches!(orders.issued[&101].task, Task::Advance(_)));
    assert!(
        !orders
            .issued
            .values()
            .any(|p| matches!(p.task, Task::Raid(_)))
    );
}
