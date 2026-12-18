use std::sync::Arc;

use empire_contracts::generated::{
    DiplomaticRegionalTerms, RegionView, RevealMode, RulesetId, Vec2i,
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
