use super::{BTreeSet, Campaign, PlayerView, SimCommand, scene};
use empire_contracts::generated::{
    DiplomaticOffer,
    SimCommandProposeTermsKind::{Peace, Surrender},
    TermsKind,
};

#[test]
fn only_a_viable_first_hunt_needs_its_last_front_open() {
    let (mut view, [_, a, b], _) = scene("capture", "eagle_scout", "sun_pyramid");
    view.diplomacy_locked = false;
    view.incoming_offers = vec![DiplomaticOffer {
        id: 17,
        from_player_id: 1,
        to_player_id: 0,
        kind: TermsKind::Peace,
        subject_id: 1,
        tribute: None,
        tribute_rate_pct: None,
        regional_terms: None,
        expires_tick: 2000,
    }];
    let proposal = |kind| SimCommand::ProposeTerms {
        player_id: 0,
        queued: None,
        target_player_id: 1,
        subject_id: 0,
        kind,
    };
    let reply = |accept| SimCommand::RespondTerms {
        player_id: 0,
        queued: None,
        offer_id: 17,
        accept,
    };
    let decide = |view: &PlayerView, field: BTreeSet<u32>| {
        let mut orders = vec![proposal(Peace), proposal(Surrender), reply(true)];
        let rule = super::super::rules(view).unwrap();
        Campaign::default().hunt_diplomacy(
            view,
            rule.capture.as_ref().unwrap(),
            &field,
            &mut orders,
        );
        orders
    };
    assert_eq!(
        decide(&view, BTreeSet::new()),
        vec![proposal(Surrender), reply(false)]
    );
    assert_eq!(
        decide(&view, BTreeSet::from([a, b])),
        vec![proposal(Surrender), reply(true)]
    );
    view.war_weariness = 100;
    assert_eq!(
        decide(&view, BTreeSet::new()),
        vec![proposal(Peace), proposal(Surrender), reply(true)]
    );
}

#[test]
fn a_real_hunting_party_can_decline_a_title_but_not_after_its_first_capture() {
    use empire_contracts::generated::{
        CombatStance, DesktopHudCaptive, DesktopHudCaptiveStatus, DiplomaticRegionalTerms,
        RegionView, Vec2i,
    };
    let (mut view, ids, shrine) = scene("capture", "eagle_scout", "sun_pyramid");
    view.diplomacy_locked = false;
    let hostile = empire_contracts::generated::DiplomaticStance::Enemy;
    view.other_players = vec![crate::engine::PublicSeat {
        player_id: 1,
        civ_id: "neighbour".into(),
        team: 1,
        defeated: false,
        age: empire_contracts::generated::AgeId::Feudal,
        score: 0,
        war_weariness: 0,
        overlord_id: None,
        our_stance: hostile,
        has_truce: false,
        their_stance: hostile,
        power: 1,
    }];
    view.regions = Some(vec![RegionView {
        id: "occupied".to_owned(),
        name: "outpost".to_owned(),
        values: vec![],
        capture: None,
        capture_tile: Vec2i { x: 4, y: 5 },
        owner_player_id: Some(1),
        controller_player_id: Some(0),
        occupied_value_permille: Some(500),
    }]);
    view.fog = vec![2; view.fog.len()].into();
    view.hegemony_progress = Some(
        serde_json::from_value(serde_json::json!({
            "economy":{"guardedTradeRoutes":0,"wealth":5000,"heldTicks":0,"thresholdMet":false},
            "diplomacy":{"controlledRegions":2,"totalRegions":5,"thresholdMet":false}
        }))
        .unwrap(),
    );
    view.incoming_offers = vec![DiplomaticOffer {
        id: 9,
        from_player_id: 1,
        to_player_id: 0,
        kind: TermsKind::Peace,
        subject_id: 1,
        tribute: None,
        tribute_rate_pct: None,
        expires_tick: 2000,
        regional_terms: Some(DiplomaticRegionalTerms {
            cede_region_ids: Some(vec!["occupied".into()]),
            tribute_by_region: None,
        }),
    }];
    let accepts = |v: &PlayerView| {
        let rule = super::super::rules(v).unwrap();
        let mut commands = vec![SimCommand::RespondTerms {
            player_id: 0,
            queued: None,
            offer_id: 9,
            accept: true,
        }];
        Campaign::default().hunt_diplomacy(
            v,
            rule.capture.as_ref().unwrap(),
            &BTreeSet::new(),
            &mut commands,
        );
        match commands.as_slice() {
            [
                SimCommand::RespondTerms {
                    offer_id: 9,
                    accept,
                    ..
                },
            ] => *accept,
            _ => panic!("must answer the pending offer exactly once: {commands:?}"),
        }
    };
    assert!(accepts(&view));
    for u in view.own_entities.iter_mut().filter(|e| ids.contains(&e.id)) {
        u.x = 22_500;
        u.y = 18_500;
        u.stance = CombatStance::Aggressive;
    }
    assert!(!accepts(&view));
    let mut weary = view.clone();
    weary.war_weariness = 60;
    assert!(accepts(&weary));
    let mut retreat = view.clone();
    for u in retreat
        .own_entities
        .iter_mut()
        .filter(|e| ids[..2].contains(&e.id))
    {
        u.stance = CombatStance::NoAttack;
    }
    assert!(accepts(&retreat));
    let mut lead = view.clone();
    lead.hegemony_progress
        .as_mut()
        .unwrap()
        .diplomacy
        .threshold_met = true;
    assert!(accepts(&lead));
    let mut alarm = view.clone();
    alarm.own_entities[0].town_bell_active = true;
    assert!(accepts(&alarm));
    let mut enemy = view
        .own_entities
        .iter()
        .find(|e| e.id == ids[0])
        .unwrap()
        .clone();
    enemy.owner_id = 1;
    enemy.id = 999;
    enemy.x = 5_000;
    enemy.y = 6_000;
    let mut attacked = view.clone();
    attacked.visible_enemies.push(enemy);
    assert!(accepts(&attacked));
    attacked.incoming_offers[0].regional_terms = None;
    assert!(accepts(&attacked));
    // A distant front is not a threat to settlement or shrine.
    let mut far = attacked.clone();
    far.visible_enemies.last_mut().unwrap().x = 22_500;
    far.visible_enemies.last_mut().unwrap().y = 22_500;
    assert!(!accepts(&far));
    far.war_weariness = 90;
    assert!(accepts(&far));
    let hud = view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap();
    hud.captives = Some(vec![DesktopHudCaptive {
        entity_id: 900,
        former_owner_id: 1,
        target_entity_id: Some(ids[0]),
        building_id: None,
        status: DesktopHudCaptiveStatus::Escorting,
    }]);
    assert!(accepts(&view));
    let captive = &mut view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap()
        .captives
        .as_mut()
        .unwrap()[0];
    captive.status = DesktopHudCaptiveStatus::Held;
    captive.target_entity_id = None;
    captive.building_id = Some(shrine);
    assert!(accepts(&view));
}

#[test]
fn chartering_a_remote_market_does_not_redirect_the_first_hunt() {
    let (mut view, _, _) = scene("capture", "eagle_scout", "sun_pyramid");
    let mut post = view.own_entities[0].clone();
    post.id = 901;
    post.owner_id = 1;
    post.def_id = "neutral_market".into();
    post.x = 14500;
    post.y = 13500;
    let patrol = |view: &PlayerView| {
        let mut campaign = Campaign::default();
        let mut commands = vec![];
        campaign.orders(
            view,
            &mut commands,
            &mut BTreeSet::new(),
            false,
            &BTreeSet::new(),
        );
        let goal = commands
            .into_iter()
            .find_map(|c| match c {
                SimCommand::Move { target, .. } => Some(target),
                _ => None,
            })
            .expect("a free patrol should depart");
        (campaign.enemy_position, goal)
    };
    let open = patrol(&view);
    assert!(open.0.is_none());
    view.visible_enemies.push(post.clone());
    assert_eq!(patrol(&view), open);
    view.visible_enemies.clear();
    view.neutral_entities.push(post.clone());
    assert_eq!(patrol(&view), open);
    view.neutral_entities.clear();
    post.def_id = "town_center".into();
    view.visible_enemies.push(post.clone());
    assert_eq!(patrol(&view).0, Some(super::super::point(&post)));
}
