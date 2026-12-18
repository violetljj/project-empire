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
    raid.plan(&view, &rule, true, &BTreeSet::new(), &[], &mut orders);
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
    raid.plan(&view, &rule, true, &BTreeSet::new(), &[], &mut orders);
    raid.stances_for_patrol(&view, &mut orders);
    assert!(raid.members.is_empty());
    assert!(
        matches!(&orders[..], [SimCommand::SetStance { entity_ids, stance: CombatStance::Defensive, .. }] if entity_ids == &[5])
    );
    orders.clear();
    view.tick += RAID_REVIEW_TICKS;
    leave_a_frontier(&mut view);
    raid.plan(&view, &rule, true, &BTreeSet::new(), &[], &mut orders);
    assert!(raid.members.is_empty() && orders.is_empty());
    view.tick += SCOUT_TRIAL_TICKS;
    raid.plan(&view, &rule, true, &BTreeSet::new(), &[], &mut orders);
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
    raid.plan(&view, &rule, true, &BTreeSet::new(), &[], &mut vec![]);
    assert_eq!(raid.members, BTreeSet::from([1]));
}

#[test]
fn a_withdrawal_survives_a_cached_raid_claim_and_expires_with_the_regiment_state() {
    use super::super::guard::withdrawals;
    use empire_contracts::generated::{RegimentArchetype, RegimentState, RegimentView};

    let (mut view, rule) = patrol();
    leave_a_frontier(&mut view);
    view.military_delegated = true;
    let rider = &view.own_entities[0];
    let regiment = RegimentView {
        id: 1,
        def_id: rider.def_id.clone(),
        archetype: RegimentArchetype::LightCavalry,
        members: (1..=6).collect(),
        size: 6,
        formation: rider.formation,
        stance: rider.stance,
        state: RegimentState::Engaged,
        center: point(rider),
        facing: 0,
    };
    // Visible enemy routs must not become local reservations.
    let mut enemy = regiment.clone();
    enemy.id = 3;
    enemy.members = vec![20, 21];
    enemy.state = RegimentState::Routing;
    view.regiments = vec![regiment, enemy];
    let ids: Vec<_> = (1..=6).collect();
    let mut raid = OpeningRaid::default();
    raid.plan(&view, &rule, true, &BTreeSet::new(), &[], &mut Vec::new());
    assert_eq!(raid.members.len(), ids.len());
    let mut commands = vec![
        SimCommand::SetStance {
            player_id: 0,
            queued: None,
            entity_ids: ids.clone(),
            stance: CombatStance::NoAttack,
        },
        SimCommand::Move {
            player_id: 0,
            queued: None,
            entity_ids: ids.clone(),
            target: Vec2i { x: 3500, y: 4500 },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    ];
    let original = commands.clone();
    let retreat = withdrawals(&view, &commands);
    assert_eq!(retreat, raid.members);
    raid.orders(&view, false, true, &retreat, &mut commands);
    assert_eq!(commands, original);
    assert!(raid.members.is_empty());
    for state in [RegimentState::Withdrawing, RegimentState::Routing] {
        view.regiments[0].state = state;
        assert_eq!(withdrawals(&view, &[]), retreat);
    }
    let mut relief = OpeningRaid::default();
    relief.plan(&view, &rule, true, &retreat, &[], &mut Vec::new());
    assert_eq!(relief.members, BTreeSet::from([7, 8]));
    view.regiments[0].state = RegimentState::Idle;
    assert!(withdrawals(&view, &[]).is_empty());
}

#[test]
fn blackwood_pass_scout_can_finish_a_survey_but_a_wounded_rider_can_still_escape() {
    use crate::desktop_ai::military;
    use empire_contracts::generated::{RegimentArchetype, RegimentState, RegimentView};

    let engine = district_scene();
    let rules = &engine.world().regiments.as_ref().unwrap().rules;
    let (mut view, _) = patrol();
    view.military_delegated = true;
    view.tick = 836;
    view.age = AgeId::Dark;
    view.hegemony_countdowns.clear();
    let regions = view.regions.as_mut().unwrap();
    regions.truncate(1);
    regions[0].controller_player_id = Some(0);
    regions[0].capture = None;
    view.own_entities.truncate(1);
    let rider = &mut view.own_entities[0];
    rider.x = 16_500;
    rider.y = 4_500;
    rider.hp = rider.max_hp;
    rider.action = EntityActionState::Moving;
    rider.stance = CombatStance::NoAttack;
    let group = RegimentView {
        id: 1,
        def_id: rider.def_id.clone(),
        archetype: RegimentArchetype::LightCavalry,
        members: vec![1],
        size: 6,
        formation: rider.formation,
        stance: rider.stance,
        state: RegimentState::Moving,
        center: point(rider),
        facing: 0,
    };
    let mut enemy = rider.clone();
    enemy.id = 20;
    enemy.owner_id = 1;
    enemy.def_id = "spearman".into();
    enemy.regiment_id = Some(2);
    enemy.x += 4000;
    enemy.stance = CombatStance::Aggressive;
    let spears = RegimentView {
        id: 2,
        def_id: enemy.def_id.clone(),
        archetype: RegimentArchetype::Spear,
        members: vec![20, 21, 22, 23],
        stance: enemy.stance,
        center: point(&enemy),
        ..group.clone()
    };
    view.visible_enemies = vec![enemy];
    view.regiments = vec![group, spears];
    let mut raid = OpeningRaid {
        dispatched: true,
        members: BTreeSet::from([1]),
        ..OpeningRaid::default()
    };
    let mut deputy = military::Controller::default();
    let mut proposed = deputy.decide(&view, rules).commands;
    assert!(
        matches!(proposed.as_slice(), [SimCommand::Move { entity_ids, .. }] if entity_ids == &[1])
    );
    // A first sighting is not a rout. No rogue recall on the military-only
    // beat between survey decisions, and no stale assignment on the next.
    let reserved = raid.withdrawals(&view, false, &mut deputy, rules, &mut proposed);
    assert!(reserved.is_empty() && proposed.is_empty());
    raid.orders(&view, false, true, &reserved, &mut proposed);
    assert!(raid.members.contains(&1));

    view.tick += military::DECISION_TICKS;
    view.own_entities[0].hp /= 2;
    let mut escape = deputy.decide(&view, rules).commands;
    let reserved = raid.withdrawals(&view, false, &mut deputy, rules, &mut escape);
    assert!(reserved.contains(&1));
    let old_patrol = raid.clone();
    raid.orders(&view, false, true, &reserved, &mut escape);
    assert!(raid.members.is_empty());
    assert!(
        matches!(escape.as_slice(), [SimCommand::Move { entity_ids, .. }] if entity_ids == &[1])
    );

    // Even a stale patrol cannot cancel a previous beat's real retreat.
    view.tick += military::DECISION_TICKS;
    view.own_entities[0].hp = view.own_entities[0].max_hp;
    let mut orders = Vec::new();
    assert!(
        old_patrol
            .withdrawals(&view, false, &mut deputy, rules, &mut orders)
            .contains(&1)
    );
    view.military_delegated = false;
    let original = escape.clone();
    assert!(
        old_patrol
            .withdrawals(&view, false, &mut deputy, rules, &mut escape)
            .is_empty()
    );
    assert_eq!(escape, original);
}
