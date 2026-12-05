use std::sync::Arc;

use empire_contracts::generated::{
    DiplomaticRegionalTerms, RegionView, RevealMode, RulesetId, Vec2i,
};

use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

#[test]
fn an_occupier_demands_title_and_the_loser_discounts_only_known_lost_land() {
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
