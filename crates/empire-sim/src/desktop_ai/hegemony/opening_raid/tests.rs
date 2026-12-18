use super::super::objective_tests::district_scene;
use super::*;

fn leave_a_frontier(view: &mut PlayerView) {
    let fog: Vec<_> = (0..view.map_width * view.map_height)
        .map(|i| if i % view.map_width >= 10 { 2 } else { 0 })
        .collect();
    view.fog = fog.into();
}

fn patrol() -> (PlayerView, PlunderMechanic) {
    let mut view = district_scene().world().player_view(0).unwrap();
    view.own_entities.retain(|e| e.def_id == "militia");
    let mut scout = view.own_entities[0].clone();
    view.own_entities.clear();
    scout.def_id = "scout_cavalry".into();
    scout.stance = CombatStance::Defensive;
    for id in 1..=8 {
        scout.id = id;
        scout.regiment_id = Some(if id <= 6 { 1 } else { 2 });
        view.own_entities.push(scout.clone());
    }
    (
        view,
        PlunderMechanic {
            rewards: vec![],
            age_costs: vec![],
        },
    )
}

#[test]
fn an_exhausted_survey_returns_the_company_even_before_the_age_changes() {
    let (mut view, rule) = patrol();
    let mut raid = OpeningRaid::default();
    let mut orders = vec![];
    leave_a_frontier(&mut view);
    raid.plan(&view, &rule, true, &[], &mut orders);
    assert!(
        matches!(&orders[..], [SimCommand::Move { entity_ids, .. }] if entity_ids == &[1,2,3,4,5,6])
    );
    orders.clear();
    raid.stances_for_patrol(&view, &mut orders);
    assert!(matches!(
        &orders[..],
        [SimCommand::SetStance {
            stance: CombatStance::NoAttack,
            ..
        }]
    ));
    for rider in &mut view.own_entities[..6] {
        rider.stance = CombatStance::NoAttack;
    }
    // A loss must not transfer the reconnaissance job to the second company.
    view.own_entities.drain(..4);
    view.tick += SCOUT_TRIAL_TICKS;
    view.fog = vec![2; view.fog.len()].into();
    orders.clear();
    raid.plan(&view, &rule, true, &[], &mut orders);
    raid.stances_for_patrol(&view, &mut orders);
    assert!(raid.members.is_empty());
    assert!(
        matches!(&orders[..], [SimCommand::SetStance { entity_ids, stance: CombatStance::Defensive, .. }] if entity_ids == &[5])
    );
    orders.clear();
    view.tick += RAID_REVIEW_TICKS;
    leave_a_frontier(&mut view);
    raid.plan(&view, &rule, true, &[], &mut orders);
    assert!(raid.members.is_empty() && orders.is_empty());
    view.tick += SCOUT_TRIAL_TICKS;
    raid.plan(&view, &rule, true, &[], &mut orders);
    assert_eq!(raid.members, BTreeSet::from([5, 6]));
}

#[test]
fn a_field_stance_already_given_to_any_survivor_takes_priority() {
    let (mut view, _) = patrol();
    let mut raid = OpeningRaid::default();
    for rider in &mut view.own_entities[..6] {
        raid.stances.insert(rider.id, rider.stance);
        rider.stance = CombatStance::NoAttack;
    }
    let mut orders = vec![SimCommand::SetStance {
        player_id: 0,
        queued: None,
        entity_ids: vec![6],
        stance: CombatStance::Aggressive,
    }];
    raid.release(&view, &mut orders);
    assert_eq!(orders.len(), 1);
}

#[test]
fn a_solo_scout_does_not_borrow_a_field_regiment() {
    let (mut view, rule) = patrol();
    view.own_entities[0].regiment_id = None;
    leave_a_frontier(&mut view);
    let mut raid = OpeningRaid::default();
    raid.plan(&view, &rule, true, &[], &mut vec![]);
    assert_eq!(raid.members, BTreeSet::from([1]));
}
