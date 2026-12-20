use super::super::super::{objective_tests::district_scene, strategy::Operation};
use super::super::{EntityActionState, SimCommand, groups};
use super::*;

fn field() -> PlayerView {
    let mut view = district_scene().world().desktop_player_view(0).unwrap();
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    view.treaty_remaining_ticks = 0;
    view.regiments.clear();
    let mut soldier = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    soldier.x = 4500;
    soldier.regiment_id = None;
    soldier.stance = CombatStance::Aggressive;
    soldier.action = EntityActionState::Moving;
    view.own_entities = (101..=113)
        .map(|id| {
            let mut unit = soldier.clone();
            unit.id = id;
            if id == 101 {
                unit.def_id = "battering_ram".into();
            }
            if id == 110 {
                unit.stance = CombatStance::NoAttack;
            }
            unit
        })
        .collect();
    soldier.def_id = "town_center".into();
    soldier.owner_id = 1;
    soldier.id = 70100;
    soldier.x = 16_500;
    view.visible_enemies = vec![soldier];
    view
}

fn dispatch(view: &PlayerView, orders: &mut Orders) -> Tactical {
    let groups = groups::collect(view, true, &Default::default());
    let mut result = Tactical::default();
    result.claimed.extend(106..=109);
    let mut previous = std::mem::take(&mut orders.issued);
    let intent = Intent {
        rival: Some(1),
        operation: Some(Operation::Secure),
        ..Intent::default()
    };
    orders.reinforce(view, &groups, intent, &mut result, &mut previous);
    result
}

#[test]
fn siege_targets_visible_walls_while_the_line_screens_and_the_picket_stays() {
    let mut view = field();
    let mut orders = Orders::default();
    let result = dispatch(&view, &mut orders);
    // One retreating member protects the whole column; the picket already
    // claimed by the flag planner never receives another command.
    assert_eq!(result.claimed, (101..=109).collect());
    assert!(matches!(&orders.issued[&101].task, Task::Raid(70100)));
    assert!(matches!(&orders.issued[&102].task, Task::Advance(_)));
    assert_eq!(orders.issued.len(), 2);
    view.tick += 32;
    assert!(dispatch(&view, &mut orders).commands.is_empty());
    view.visible_enemies.clear();
    view.regions.as_mut().unwrap()[1].controller_player_id = Some(1);
    view.fog = vec![1; view.fog.len()].into();
    view.tick += 32;
    let march = dispatch(&view, &mut orders);
    assert!(
        march
            .commands
            .iter()
            .any(|c| matches!(c, SimCommand::AttackMove { .. }))
    );
    assert!(
        !march
            .commands
            .iter()
            .any(|c| matches!(c, SimCommand::AttackTarget { .. }))
    );
    assert!(matches!(orders.issued[&101].task, Task::Advance(_)));
}

#[test]
fn the_capture_party_keeps_its_orders_when_its_screen_arrives() {
    let mut view = field();
    view.visible_enemies.clear();
    let regions = view.regions.as_mut().unwrap();
    regions[0].controller_player_id = Some(0);
    regions[1].controller_player_id = None;
    regions[1].owner_player_id = None;
    let field = super::super::Field {
        blockers: Some(&[]),
        reserved: &Default::default(),
        trade_priority: false,
        reserve_columns: 1,
        coordinated: false,
    };
    let groups = groups::collect(&view, true, field.reserved);
    let mut result = Tactical::default();
    let mut orders = Orders::default();
    let intent = Intent {
        rival: Some(1),
        operation: Some(Operation::Expand),
        ..Intent::default()
    };
    assert!(orders.campaign(
        &view,
        &groups,
        intent,
        &field,
        &mut result,
        &mut BTreeMap::new()
    ));
    assert!(matches!(&orders.issued[&102].task, Task::Take { region, .. } if region == "frontier"));
    assert!(matches!(orders.issued[&106].task, Task::Advance(_)));
    assert_eq!(result.claimed, (101..=109).collect());
    for id in 101..=109 {
        let movements = result.commands.iter().filter(|order| {
            matches!(order, SimCommand::AttackMove { entity_ids, .. } if entity_ids.contains(&id))
        });
        assert_eq!(movements.count(), 1);
    }
}

#[test]
fn no_wave_during_peace_under_a_home_alarm_or_with_only_a_few_spares() {
    let mut view = field();
    let quiet = |v: &PlayerView| {
        let mut orders = Orders::default();
        let result = dispatch(v, &mut orders);
        assert!(result.commands.is_empty() && orders.issued.is_empty());
        assert_eq!(result.claimed, (106..=109).collect());
    };
    view.treaty_remaining_ticks = 1;
    quiet(&view);
    view.treaty_remaining_ticks = 0;
    view.diplomacy.remove(&1);
    quiet(&view);
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    let mut home = view.visible_enemies[0].clone();
    home.id = 70200;
    home.owner_id = 0;
    home.town_bell_active = true;
    view.own_entities.push(home);
    quiet(&view);
    view.own_entities.truncate(4);
    quiet(&view);
}
