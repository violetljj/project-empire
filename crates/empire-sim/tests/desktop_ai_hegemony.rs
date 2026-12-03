use std::{error::Error, sync::Arc};

use empire_contracts::generated::{
    AgeId, MapDocument, MapEntityPlacement, MapRegion, MapTerritory, PlayerStartSlot, RegionValue,
    RegionValueKind, ReplayPlayer, ReplayPlayerAiDifficulty, RevealMode, RulesetId, SimCommand,
    TerrainType, Vec2i, VictoryMode,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

#[path = "desktop_ai_hegemony/acceptance.rs"]
mod acceptance;

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");

fn players(registry: &ContentRegistry, count: usize) -> Vec<ReplayPlayer> {
    registry
        .table("civilizations")
        .expect("desktop civilizations")
        .iter()
        .take(count)
        .enumerate()
        .map(|(seat, civ)| ReplayPlayer {
            player_id: seat as i32,
            name: civ["displayName"]
                .as_str()
                .expect("civilization name")
                .into(),
            civ_id: civ["id"].as_str().expect("civilization id").into(),
            team: (seat / 2 + 1) as i32,
            color_index: seat as i32,
            is_ai: true,
            ai_difficulty: Some(ReplayPlayerAiDifficulty::Standard),
        })
        .collect()
}

fn match_config(map: MapDocument, players: Vec<ReplayPlayer>) -> MatchConfig {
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
    }
}

#[test]
fn an_enemy_countdown_orders_interception_on_the_next_military_beat() -> Result<(), Box<dyn Error>>
{
    let registry = Arc::new(ContentRegistry::from_json(REGISTRY)?);
    let mut seats = players(&registry, 2);
    seats[1].team = 2;
    seats[1].is_ai = false;
    seats[1].ai_difficulty = None;
    let mut config = match_config(review_map(), seats);
    config.starting_age = Some(AgeId::Feudal);
    config.reveal_mode = Some(RevealMode::Visible);
    let mut engine = Engine::new_live(registry, config)?;
    let mut first_clock = None;
    let mut response = None;
    for tick in 0_u32..16 {
        if engine
            .world()
            .hegemony_countdowns()
            .any(|clock| clock.player_id == 1 && clock.diplomacy.is_some())
        {
            first_clock.get_or_insert(tick);
        }
        engine.step(&[]);
        if engine.take_replay_commands().iter().any(|order| {
            matches!(order, SimCommand::AttackMove { player_id: 0, target, .. }
                if (17_500..=30_500).contains(&target.x) && (17_500..=22_500).contains(&target.y))
        }) {
            assert!(
                first_clock.is_some(),
                "interception preceded the public clock"
            );
            response.get_or_insert(tick);
        }
    }
    let clock = first_clock.expect("rival occupies the three districts");
    assert_eq!(response, Some(clock.next_multiple_of(8)));
    Ok(())
}

fn review_map() -> MapDocument {
    let size = 40;
    let starts = [(4, 7), (36, 7)];
    let regions = (0..5)
        .map(|index| {
            let tile = Vec2i {
                x: index * 8 + 4,
                y: 20,
            };
            MapRegion {
                id: format!("district-{index}"),
                name: format!("District {index}"),
                capture_tile: tile.clone(),
                values: vec![RegionValue {
                    kind: RegionValueKind::StrategicPass,
                    tile,
                }],
                blockers: None,
            }
        })
        .collect();
    let placements = [(0, 4, 17), (1, 20, 20), (1, 28, 20)]
        .into_iter()
        .map(|(owner_id, tile_x, tile_y)| MapEntityPlacement {
            def_id: "spearman".into(),
            owner_id,
            tile_x,
            tile_y,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        })
        .collect();
    MapDocument {
        format_version: 1,
        id: "interception_review".into(),
        template_id: "hegemony_review".into(),
        name: "Interception".into(),
        seed: 259,
        width: size,
        height: size,
        terrain: vec![TerrainType::Grass; (size * size) as usize],
        elevation: vec![0; (size * size) as usize],
        placements,
        player_starts: starts
            .into_iter()
            .enumerate()
            .map(|(seat, (tile_x, tile_y))| PlayerStartSlot {
                player_index: seat as i32,
                tile_x,
                tile_y,
            })
            .collect(),
        territory: Some(MapTerritory {
            regions,
            tile_region_indices: (0..size * size).map(|index| index % size / 8).collect(),
        }),
        bridges: None,
        triggers: Vec::new(),
    }
}
