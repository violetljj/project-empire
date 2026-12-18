use super::*;
use crate::desktop_ai::coordinator::hegemony::objective_tests::district_scene;
use empire_contracts::generated::{RegimentArchetype, RegimentView};

#[test]
fn a_repeatedly_lost_public_countdown_releases_a_flank_but_a_sustained_one_does_not() {
    let mut race = Race::default();
    assert!(!race.contested(100, Some((1, 300)), 100));
    assert!(!race.contested(125, Some((1, 275)), 100));
    assert!(!race.contested(150, Some((0, 300)), 100));
    assert!(race.contested(175, Some((1, 300)), 100));
    assert!(race.contested(220, Some((1, 255)), 100));
    assert!(!race.contested(280, Some((1, 195)), 100));
    // A brief lapse followed by the same realm is also a restart, not a new leader.
    assert!(!race.contested(290, None, 100));
    assert!(!race.contested(300, Some((1, 300)), 100));
    assert!(race.contested(320, Some((1, 310)), 100));
}

#[test]
fn scouting_does_not_cancel_orders_for_the_rest_of_the_field_army() {
    let squad = BTreeSet::from([8, 9]);
    let mut move_army = SimCommand::AttackMove {
        player_id: 0,
        queued: None,
        entity_ids: vec![4, 8, 9, 12],
        target: Vec2i { x: 0, y: 0 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    assert!(keep_unclaimed(&mut move_army, &squad));
    assert!(
        matches!(move_army, SimCommand::AttackMove { entity_ids, .. } if entity_ids == [4, 12])
    );
    let mut stop = SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![8, 9],
    };
    assert!(!keep_unclaimed(&mut stop, &squad));
}

fn lone_company() -> PlayerView {
    let mut view = district_scene().world().player_view(0).unwrap();
    let mut rider = view
        .own_entities
        .iter()
        .find(|e| soldier(&view, e))
        .unwrap()
        .clone();
    let mut hall = rider.clone();
    hall.def_id = "town_center".into();
    hall.id = 1;
    hall.x = 3_500;
    hall.y = 4_500;
    hall.regiment_id = None;
    view.own_entities = vec![hall];
    rider.def_id = "scout_cavalry".into();
    rider.regiment_id = Some(1);
    rider.action = EntityActionState::Idle;
    rider.stance = CombatStance::Defensive;
    rider.x = 5_500;
    rider.y = 4_500;
    view.regiments = vec![RegimentView {
        id: 1,
        def_id: rider.def_id.clone(),
        archetype: RegimentArchetype::LightCavalry,
        members: (2..=7).collect(),
        size: 6,
        formation: rider.formation,
        stance: rider.stance,
        state: RegimentState::Idle,
        center: point(&rider),
        facing: 0,
    }];
    for id in 2..=7 {
        rider.id = id;
        view.own_entities.push(rider.clone());
    }
    view.age = AgeId::Feudal;
    view.military_delegated = true;
    for district in view.regions.as_mut().unwrap() {
        let owned = (district.id == "home").then_some(0);
        district.controller_player_id = owned;
        district.owner_player_id = owned;
    }
    view.hegemony_countdowns.clear();
    view.visible_attackers.clear();
    view.tick = 4_000;
    view
}

#[test]
fn one_free_mobile_company_can_reach_a_known_neutral_flag_from_an_armed_town() {
    let mut view = lone_company();
    let mut expedition = Expedition::default();
    let mut orders = Vec::new();
    expedition.plan(&view, 1800, &mut orders, true, &BTreeSet::new(), &[]);
    assert!(orders.is_empty());
    view.tick += 1800;
    expedition.plan(&view, 1800, &mut orders, true, &BTreeSet::new(), &[]);
    assert!(
        matches!(&orders[..], [SimCommand::Move { entity_ids, target, .. }]
        if entity_ids == &[2,3,4,5,6,7] && target.x > 10_000)
    );
    // On the very next beat the town bell takes precedence over the old mission.
    view.own_entities[0].town_bell_active = true;
    view.tick += 8;
    let original = orders.clone();
    expedition.plan(&view, 1800, &mut orders, true, &BTreeSet::new(), &[]);
    assert!(expedition.members().is_empty());
    assert_eq!(orders, original);
}

#[test]
fn a_last_company_under_orders_in_retreat_or_without_local_cover_stays_put() {
    let mut view = lone_company();
    let send = |view: &PlayerView, reserved: BTreeSet<u32>| {
        let mut expedition = Expedition::default();
        expedition.review(view, 0, true, &reserved)
    };
    assert!(send(&view, BTreeSet::from([4])).is_none());
    view.own_entities[1].guard_target_id = Some(1);
    assert!(send(&view, BTreeSet::new()).is_none());
    view.own_entities[1].guard_target_id = None;
    view.regiments[0].state = RegimentState::Withdrawing;
    assert!(send(&view, BTreeSet::new()).is_none());
    view.regiments[0].state = RegimentState::Idle;
    view.own_entities[0].def_id = "house".into();
    assert!(send(&view, BTreeSet::new()).is_none());
    view.own_entities[0].def_id = "town_center".into();
    assert!(send(&view, BTreeSet::new()).is_some());
    view.own_entities.pop();
    view.regiments[0].members.pop();
    assert!(send(&view, BTreeSet::new()).is_none());
}

#[test]
fn a_scout_hit_abroad_does_not_lock_the_home_column_but_a_seen_incursion_does() {
    use crate::desktop_ai::difficulty::Profile;
    use empire_contracts::generated::AIDifficulty;

    let mut view = lone_company();
    let mut controller = super::super::Controller::default();
    let profile = Profile::for_level(AIDifficulty::Standard);
    let patience = profile.patrol_delay.unwrap();
    // We know which seat attacked the scout, not where its troops are now.
    view.visible_attackers = vec![1];
    assert!(profile.patrol_active(&view));
    let mut orders = Vec::new();
    for _ in 0..2 {
        assert!(!controller.hold_patrol(&view));
        controller
            .expedition
            .plan(&view, patience, &mut orders, true, &BTreeSet::new(), &[]);
        view.tick += patience;
    }
    assert!(matches!(&orders[..], [SimCommand::Move { .. }]));

    let mut raider = view.own_entities[1].clone();
    raider.id = 10;
    raider.owner_id = 1;
    view.visible_enemies.push(raider);
    assert!(controller.hold_patrol(&view));
    view.visible_enemies.clear();
    view.tick += SIM_TPS;
    assert!(controller.hold_patrol(&view));
    // Continued contact abroad does not renew the local warning.
    view.tick += 180 * SIM_TPS;
    assert!(!controller.hold_patrol(&view));
    view.military_delegated = false;
    assert!(!profile.patrol_active(&view));
    assert!(controller.hold_patrol(&view));
}
