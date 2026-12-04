use std::{error::Error, sync::Arc};

use empire_contracts::generated::{
    MapEntityPlacement, MapSkeletonDef, ReplayPlayer, RulesetId, SimEvent, VictoryMode,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    mapgen::skeleton,
};

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");
const GOLDEN_BASIN: &str = include_str!("fixtures/task265-golden-basin.json");

#[test]
fn desktop_golden_basin_without_regions_cannot_win_by_sacred_countdown()
-> Result<(), Box<dyn Error>> {
    let registry = Arc::new(ContentRegistry::from_json(REGISTRY)?);
    let definition: MapSkeletonDef = serde_json::from_str(GOLDEN_BASIN)?;
    let mut map = skeleton::generate_desktop(&registry, &definition, 1000, 2, false)
        .map_err(|error| error.message)?
        .map;
    assert!(map.territory.take().is_some());
    let monks: Vec<_> = map
        .placements
        .iter()
        .filter(|site| site.def_id == "sacred_site")
        .map(|site| MapEntityPlacement {
            def_id: "monk".into(),
            owner_id: 0,
            tile_x: site.tile_x,
            tile_y: site.tile_y,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        })
        .collect();
    assert!(!monks.is_empty());
    map.placements.extend(monks);
    let players: Vec<_> = registry
        .table("civilizations")
        .expect("playable civilizations")
        .iter()
        .take(2)
        .enumerate()
        .map(|(seat, civ)| ReplayPlayer {
            player_id: seat as i32,
            name: format!("Seat {seat}"),
            civ_id: civ["id"].as_str().expect("civilization ID").into(),
            team: seat as i32 + 1,
            color_index: seat as i32,
            is_ai: false,
            ai_difficulty: None,
        })
        .collect();
    let mut engine = Engine::new_live(
        registry,
        MatchConfig {
            ruleset: Some(RulesetId::DesktopV1),
            seed: map.seed,
            map,
            players,
            max_population_cap: None,
            victory_mode: Some(VictoryMode::Standard),
            diplomacy_locked: None,
            starting_age: None,
            starting_resources_mode: None,
            reveal_mode: None,
            treaty_minutes: None,
            seasons_enabled: None,
            retain_history: Some(true),
        },
    )?;
    let mut captured = false;
    for _ in 0..5_200 {
        engine.step(&[]);
        captured |= engine
            .world()
            .events
            .iter()
            .any(|event| matches!(event, SimEvent::SacredSiteCaptured { owner_id: 0, .. }));
        assert!(
            !engine
                .world()
                .events
                .iter()
                .any(|event| { matches!(event, SimEvent::VictoryCountdownStarted { .. }) })
        );
        engine.world_mut().events.clear();
    }
    assert!(captured, "test must hold a sacred site");
    assert_eq!(engine.world().tick, 5_200);
    assert!(engine.world().game_over.is_none());
    Ok(())
}
