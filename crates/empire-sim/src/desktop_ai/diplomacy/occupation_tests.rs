use std::sync::Arc;

use empire_contracts::generated::{
    DiplomaticRegionalTerms, DiplomaticRegionalTermsTributeByRegion, RegionView, RevealMode,
    RulesetId, Vec2i,
};

use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

fn negotiation_table() -> PlayerView {
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    let mut opponent = config.players[0].clone();
    opponent.player_id = 1;
    opponent.team = 1;
    config.players.push(opponent);
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.diplomacy_locked = Some(false);
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.world_mut().update_fog();
    let mut view = engine.world().player_view(0).unwrap();
    let rival = &mut view.other_players[0];
    rival.our_stance = DiplomaticStance::Enemy;
    rival.their_stance = DiplomaticStance::Enemy;
    rival.power = 0;
    view
}

#[test]
fn a_pact_needs_a_counterweight_and_cannot_buy_off_an_attack() {
    use DiplomaticStance::{Ally, Enemy, Neutral};
    let mut view = negotiation_table();
    view.team = 0;
    let partner = &mut view.other_players[0];
    partner.team = 1;
    partner.their_stance = Ally;
    partner.power = 100;
    let mut rival = partner.clone();
    rival.player_id = 2;
    rival.team = 2;
    rival.their_stance = Enemy;
    let answer = |view: &PlayerView| {
        let mut orders = Vec::new();
        answer_alliance(view, &mut orders);
        match orders.as_slice() {
            [] => None,
            [
                SimCommand::SetDiplomacy {
                    target_player_id: 1,
                    stance,
                    ..
                },
            ] => Some(*stance),
            _ => panic!("unexpected diplomatic orders: {orders:?}"),
        }
    };
    assert_eq!(answer(&view), None, "no third crown");
    view.other_players.push(rival);
    assert_eq!(answer(&view), Some(Ally));
    view.visible_attackers.push(1);
    assert_eq!(answer(&view), None);
    view.visible_attackers.clear();
    view.diplomacy_locked = true;
    assert_eq!(answer(&view), None);
    view.diplomacy_locked = false;
    view.other_players[0].our_stance = Ally;
    assert_eq!(answer(&view), None);
    view.other_players[1].defeated = true;
    assert_eq!(answer(&view), Some(Neutral));
}

#[test]
fn an_occupier_demands_title_and_the_loser_discounts_only_known_lost_land() {
    let mut view = negotiation_table();
    view.war_weariness = 70;
    view.regions = Some(vec![RegionView {
        id: "flank".into(),
        name: "flank".into(),
        values: Vec::new(),
        capture: None,
        capture_tile: Vec2i { x: 1, y: 1 },
        owner_player_id: Some(1),
        controller_player_id: Some(0),
        occupied_value_permille: Some(500),
    }]);
    let legacy = Controller::new(Personality::default());
    let occupied = legacy.clone().with_occupation_cost(Some(250));
    let proposes = |mut ai: Controller, subject| {
        ai.decide(&view).iter().any(|cmd| {
        matches!(cmd, SimCommand::ProposeTerms { subject_id, .. } if *subject_id == subject)
    })
    };
    assert!(
        proposes(legacy.clone(), 0),
        "without the switch a weary proposer offers concessions"
    );
    assert!(
        proposes(occupied.clone(), 1),
        "a stronger occupier asks for title instead"
    );

    let offer = DiplomaticOffer {
        id: 1,
        from_player_id: 1,
        to_player_id: 0,
        kind: TermsKind::Peace,
        subject_id: 0,
        tribute: None,
        tribute_rate_pct: None,
        expires_tick: 600,
        regional_terms: Some(DiplomaticRegionalTerms {
            cede_region_ids: Some(vec!["flank".into()]),
            tribute_by_region: None,
        }),
    };
    assert_eq!(occupied.cession_discount(&view, &offer, -300), 0);
    let flank = &mut view.regions.as_mut().unwrap()[0];
    flank.owner_player_id = Some(0);
    flank.controller_player_id = Some(1);
    assert_eq!(legacy.cession_discount(&view, &offer, -300), 0);
    assert_eq!(occupied.cession_discount(&view, &offer, -300), 4);
}

#[test]
fn keep_the_road_open_unless_peace_buys_a_title_recovery_or_a_trade_window() {
    use empire_contracts::generated::AgeId;

    let mut view = negotiation_table();
    view.military_delegated = true;
    view.other_players[0].age = AgeId::Imperial;
    view.hegemony_progress = Some(
        serde_json::from_value(serde_json::json!({
            "economy":{"guardedTradeRoutes":0,"wealth":5000,"heldTicks":0,"thresholdMet":false},
            "diplomacy":{"controlledRegions":2,"totalRegions":7,"thresholdMet":false}
        }))
        .unwrap(),
    );
    let mut guard = view.own_entities[0].clone();
    guard.regiment_id = Some(1);
    for id in 80001..=80006 {
        guard.id = id;
        view.own_entities.push(guard.clone());
    }
    let controller = Controller::new(Personality::default());
    view.war_weariness = i32::from(controller.personality.terms_floor)
        + i32::from(controller.personality.aggression_permille / 100);
    view.incoming_offers.push(DiplomaticOffer {
        id: 7,
        from_player_id: 1,
        to_player_id: 0,
        kind: TermsKind::Peace,
        subject_id: 0,
        tribute: None,
        tribute_rate_pct: None,
        regional_terms: None,
        expires_tick: 600,
    });
    let accepts = |view: &PlayerView, review| {
        let orders = controller.clone().decide_at(view, review);
        let [
            SimCommand::RespondTerms {
                offer_id: 7,
                accept,
                ..
            },
        ] = orders.as_slice()
        else {
            panic!("missing explicit response: {orders:?}");
        };
        *accept
    };
    assert!(accepts(&view, false));
    assert!(!accepts(&view, true));
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .economy
        .guarded_trade_routes = 1;
    assert!(accepts(&view, true));
    view.hegemony_progress
        .as_mut()
        .unwrap()
        .economy
        .guarded_trade_routes = 0;
    view.war_weariness = 100;
    assert!(accepts(&view, true));
    view.other_players[0].war_weariness = 100;
    assert!(!accepts(&view, true));
    // A battered force can buy time to refit. Do not count an ally's
    // losses as our own or override the conquest objective.
    {
        use empire_contracts::generated::{RegimentArchetype, RegimentState, RegimentView};
        let mut weak = view.clone();
        weak.conquest = false;
        weak.other_players[0].power = weak.power_ratings.get(&0).map_or(0, |p| p.total);
        weak.regiments = (0..2)
            .map(|id| RegimentView {
                id,
                def_id: guard.def_id.clone(),
                archetype: RegimentArchetype::LightCavalry,
                members: (80001 + id * 3..=80003 + id * 3).collect(),
                size: 6,
                formation: guard.formation,
                stance: guard.stance,
                state: RegimentState::Idle,
                center: Vec2i {
                    x: guard.x,
                    y: guard.y,
                },
                facing: 0,
            })
            .collect();
        assert!(accepts(&weak, true));
        let mut compensation = weak.incoming_offers[0].clone();
        compensation.regional_terms = Some(
            serde_json::from_value(serde_json::json!({
                "tributeByRegion":[{"regionId":"home","gold":30,"intervalTicks":400}]
            }))
            .unwrap(),
        );
        assert!(!recovery_offer(&weak, &compensation));
        compensation.subject_id = 1;
        assert!(recovery_offer(&weak, &compensation));
        compensation
            .regional_terms
            .as_mut()
            .unwrap()
            .cede_region_ids = Some(vec!["gate".into()]);
        assert!(!recovery_offer(&weak, &compensation));
        weak.regiments[1].members = vec![90001, 90002];
        assert!(!accepts(&weak, true));
        weak.regiments[1].members = vec![80004, 80005];
        weak.conquest = true;
        assert!(!accepts(&weak, true));
    }
    view.incoming_offers[0].subject_id = 1;
    view.incoming_offers[0].regional_terms = Some(DiplomaticRegionalTerms {
        cede_region_ids: Some(vec!["flank".into()]),
        tribute_by_region: None,
    });
    // Subject 1 pays tribute but receives our occupied land. Neither that
    // nor a reciprocal exchange counts as a net acquisition for us.
    view.regions = Some(vec![RegionView {
        id: "flank".into(),
        name: "flank".into(),
        values: Vec::new(),
        capture: None,
        capture_tile: Vec2i { x: 1, y: 1 },
        owner_player_id: Some(0),
        controller_player_id: Some(1),
        occupied_value_permille: Some(500),
    }]);
    assert!(!accepts(&view, true));
    assert_eq!(armistice::land_balance(&view, &view.incoming_offers[0]), -1);
    let mut other = view.regions.as_ref().unwrap()[0].clone();
    other.owner_player_id = Some(1);
    other.controller_player_id = Some(0);
    other.id = "gate".into();
    view.regions.as_mut().unwrap().push(other);
    let ids = |view: &mut PlayerView, names: &[&str]| {
        view.incoming_offers[0]
            .regional_terms
            .as_mut()
            .unwrap()
            .cede_region_ids = Some(names.iter().map(|id| id.to_string()).collect());
    };
    ids(&mut view, &["gate", "flank"]);
    assert!(!accepts(&view, true));
    ids(&mut view, &["gate"]);
    assert!(accepts(&view, true));
    view.fog = vec![1; view.fog.len()].into();
    assert!(!accepts(&view, true));
}

// Both armies are visiting the other's flag. A draft one beat too early
// recognizes only the first occupation, cancelling our counter-capture.
#[test]
fn reprice_an_uncontested_counter_capture_before_offering_land() {
    use empire_contracts::generated::RegionViewCapture;
    let mut view = negotiation_table();
    view.military_delegated = true;
    view.war_weariness = 21;
    let occupied = RegionView {
        id: "home".into(),
        name: "home".into(),
        values: Vec::new(),
        capture: None,
        capture_tile: Vec2i { x: 1, y: 1 },
        owner_player_id: Some(0),
        controller_player_id: Some(1),
        occupied_value_permille: Some(500),
    };
    let mut away = occupied.clone();
    away.id = "flank".into();
    away.owner_player_id = Some(1);
    away.capture_tile = Vec2i { x: 17, y: 15 };
    away.capture = Some(RegionViewCapture {
        player_id: Some(0),
        progress_permille: 900,
        contested: false,
        trade_guarded: None,
    });
    view.regions = Some(vec![occupied, away]);
    let base = Controller::new(Personality::default()).with_occupation_cost(Some(250));
    let offers = |ai: &mut Controller, view: &PlayerView, review| {
        ai.decide_at(view, review).iter().any(|c| {
            matches!(
                c,
                SimCommand::ProposeTerms {
                    kind: SimCommandProposeTermsKind::Peace,
                    ..
                }
            )
        })
    };
    assert!(offers(&mut base.clone(), &view, false));
    let mut ai = base.clone();
    assert!(!offers(&mut ai, &view, true));
    assert!(!armistice::finishing_capture(&view, 2));
    // No retry penalty was spent: when the flag is disputed peace can be offered now.
    view.tick += DECISION_TICKS;
    view.regions.as_mut().unwrap()[1]
        .capture
        .as_mut()
        .unwrap()
        .contested = true;
    assert!(offers(&mut ai, &view, true));
    view.regions.as_mut().unwrap()[1].capture = None;
    assert!(offers(&mut base.clone(), &view, true));
}

// A courier left as we were taking a flag. On arrival the old paper
// would cede our home without recognising the new occupation.
#[test]
fn do_not_sign_away_a_title_on_a_superseded_offer() {
    let mut v = negotiation_table();
    v.military_delegated = true;
    v.war_weariness = 36;
    let home = RegionView {
        id: "home".into(),
        name: "home".into(),
        values: Vec::new(),
        capture: None,
        capture_tile: Vec2i { x: 1, y: 1 },
        owner_player_id: Some(0),
        controller_player_id: Some(1),
        occupied_value_permille: Some(500),
    };
    let mut other = home.clone();
    other.id = "gate".into();
    other.capture_tile = Vec2i { x: 17, y: 15 };
    std::mem::swap(&mut other.owner_player_id, &mut other.controller_player_id);
    v.regions = Some(vec![home, other]);
    v.incoming_offers.push(DiplomaticOffer {
        id: 31,
        from_player_id: 1,
        to_player_id: 0,
        kind: TermsKind::Peace,
        subject_id: 0,
        tribute: None,
        tribute_rate_pct: None,
        expires_tick: 600,
        regional_terms: Some(DiplomaticRegionalTerms {
            cede_region_ids: Some(vec!["home".into()]),
            tribute_by_region: None,
        }),
    });
    let agrees = |v: &PlayerView, review| {
        let mut ai = Controller::new(Personality::default());
        let reply = ai.decide_at(v, review);
        let [
            SimCommand::RespondTerms {
                offer_id: 31,
                accept,
                ..
            },
        ] = reply.as_slice()
        else {
            panic!("expected a response, got {reply:?}");
        };
        *accept
    };
    assert!(agrees(&v, false));
    assert!(!agrees(&v, true));
    let mut fog = v.fog.to_vec();
    fog[(15 * v.map_width + 17) as usize] = 1;
    let old = std::mem::replace(&mut v.fog, fog.into());
    assert!(agrees(&v, true), "a stale sighting cannot price the letter");
    v.fog = old;
    v.incoming_offers[0]
        .regional_terms
        .as_mut()
        .unwrap()
        .cede_region_ids = Some(vec!["home".into(), "gate".into()]);
    assert!(agrees(&v, true));
}

#[test]
fn a_costly_truce_requires_pressure_and_an_affordable_first_payment() {
    let offer = DiplomaticOffer {
        id: 1,
        from_player_id: 2,
        to_player_id: 1,
        kind: TermsKind::Peace,
        subject_id: 1,
        tribute: None,
        tribute_rate_pct: None,
        regional_terms: Some(DiplomaticRegionalTerms {
            cede_region_ids: Some(vec!["flank".into()]),
            tribute_by_region: Some(vec![DiplomaticRegionalTermsTributeByRegion {
                region_id: "home".into(),
                gold: 30,
                interval_ticks: 400,
            }]),
        }),
        expires_tick: 600,
    };
    let mut front = Front {
        lost: 1,
        occupied: 0,
        advantage: -120,
        ours: 22,
        theirs: 5,
        contact: true,
    };
    assert!(!front.accepts(1, 100, &offer, 19, -1, 0));
    front.ours = 40;
    assert!(!front.accepts(1, 29, &offer, 19, -1, 0));
    assert!(front.accepts(1, 30, &offer, 19, -1, 0));
}
