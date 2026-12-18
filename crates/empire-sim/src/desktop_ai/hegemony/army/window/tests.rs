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
    let groups = groups::collect(view, true, &BTreeSet::new());
    let mut result = Tactical::default();
    result.claimed.extend(110..=113); // caravan guards
    let mut previous = std::mem::take(&mut orders.issued);
    orders.standard_front(view, &groups, intent, &mut result, &mut previous);
    result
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
