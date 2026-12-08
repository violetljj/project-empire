use super::*;
use crate::{
    ai::{BudgetObservation, Fortifications, OrderHistory, ResourceObservations, difficulty_rules},
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{
    MapDocument, MapEntityPlacement, RevealMode, TerrainType, VictoryCountdown,
};
use std::sync::Arc;

#[test]
fn only_grandmaster_reserves_one_monk_during_a_friendly_sacred_countdown() {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../fixtures/tactics.json")).expect("tactics fixture");
    let registry = ContentRegistry::from_json(&fixture["registry"].to_string().into_bytes())
        .expect("tactics content");
    let placement = |def_id: &str, owner_id, tile_x| MapEntityPlacement {
        def_id: def_id.into(),
        owner_id,
        tile_x,
        tile_y: 8,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    };
    let mut engine = Engine::new(
        Arc::new(registry),
        MatchConfig {
            ruleset: None,
            seed: 1,
            map: MapDocument {
                format_version: 1,
                id: "sacred-guard".into(),
                name: "Sacred guard".into(),
                template_id: "open_plains".into(),
                seed: 1,
                width: 32,
                height: 32,
                elevation: vec![0; 1024],
                terrain: vec![TerrainType::Grass; 1024],
                player_starts: Vec::new(),
                placements: vec![
                    placement("monk", 0, 10),
                    placement("monk", 0, 17),
                    placement("sacred_site", -1, 8),
                ],
                bridges: None,
                territory: None,
                triggers: Vec::new(),
            },
            players: serde_json::from_value(fixture["config"]["players"].clone()).expect("seats"),
            max_population_cap: None,
            victory_mode: None,
            diplomacy_locked: None,
            starting_age: None,
            starting_resources_mode: None,
            reveal_mode: Some(RevealMode::Visible),
            treaty_minutes: None,
            seasons_enabled: None,
            retain_history: None,
        },
    )
    .expect("guard fixture engine");
    engine.world_mut().update_fog();
    let mut view = engine.player_view(0).expect("sacred guard's view");
    let [guard, spare] = view.own_entities.as_mut_slice() else {
        panic!("expected two monks");
    };
    let (guard_id, spare_id) = (guard.id, spare.id);
    guard.action = Action::Gathering;
    view.visible_objectives[0].sacred_owner_id = Some(view.player_id);
    let clock = VictoryCountdown {
        kind: VictoryCountdownKind::SacredSites,
        owner_player_id: view.player_id,
        owner_team: view.team,
        remaining_ticks: 800,
        total_ticks: 1200,
    };
    let resources = ResourceObservations::default();
    let forts = Fortifications::new(view.map_width, view.map_height);
    let mut monks = CivicMonks::default();
    for (difficulty, countdown, reserve) in [
        (AIDifficulty::Hard, Some(clock.clone()), false),
        (AIDifficulty::Grandmaster, None, false),
        (
            AIDifficulty::Grandmaster,
            Some(VictoryCountdown {
                owner_player_id: 1,
                owner_team: view.team + 1,
                ..clock.clone()
            }),
            false,
        ),
        (AIDifficulty::Grandmaster, Some(clock), true),
    ] {
        view.victory_countdown = countdown;
        let rules = difficulty_rules(difficulty);
        let frame = TacticalFrame::new(&view, &view.resolved_defs, &resources, &forts, None, rules);
        let mut history = OrderHistory::default();
        let mut budget = OrderBudget::new(
            BudgetObservation {
                tick: 0,
                resources: &view.resources,
                victory_countdown: view.victory_countdown.is_some(),
                enemy_contact: false,
            },
            rules,
            &mut history,
        );
        monks.reserve_sacred_guard(&frame, &mut budget, difficulty);
        assert!(budget.available(spare_id));
        assert_eq!(budget.available(guard_id), !reserve);
        if reserve {
            assert!(
                matches!(budget.commands(), [SimCommand::Stop { entity_ids, .. }]
                if entity_ids == &[guard_id])
            );
        } else {
            assert!(budget.commands().is_empty());
        }
    }
}
