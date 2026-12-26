use std::sync::Arc;

use empire_contracts::generated::{
    AgeId, MapEntityPlacement, ReplayPlayer, RulesetId, TerrainType,
};
use serde_json::Value;

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
};

mod resources;

fn config(civs: &[&str]) -> MatchConfig {
    let fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Castle);
    config.map.placements.clear();
    config.map.player_starts.clear();
    config.map.terrain.fill(TerrainType::Grass);
    config.map.elevation.fill(0);
    config.players = civs
        .iter()
        .enumerate()
        .map(|(seat, civ)| ReplayPlayer {
            player_id: seat as i32,
            name: format!("Seat {seat}"),
            civ_id: (*civ).to_owned(),
            team: seat as i32 + 1,
            color_index: seat as i32,
            is_ai: false,
            ai_difficulty: None,
        })
        .collect();
    config
}

pub(super) fn desktop(civs: &[&str]) -> Engine {
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config(civs)).unwrap();
    engine.install_gameplay_systems();
    engine
}

#[test]
fn outcome_steps_only_skip_unobserved_checkpoints() {
    let civs = ["aegis_kingdom", "steppe_khanate"];
    let mut control = desktop(&civs);
    let mut outcome = desktop(&civs);
    let mut measured = desktop(&civs);
    let mut recording = desktop(&civs);
    for e in [&mut control, &mut outcome, &mut recording, &mut measured] {
        e.world_mut().config.retain_history = Some(false);
        place(e.world_mut(), "archer", 0, 8, 9);
        place(e.world_mut(), "spearman", 1, 10, 9);
    }
    recording.world_mut().config.retain_history = Some(true);
    let start = outcome.checkpoint_hash();
    let mut residents = 0;
    for _ in 0..105 {
        control.step(&[]);
        recording.step_for_outcome();
        outcome.step_for_outcome();
        measured.step_for_outcome_with_observers(
            |s| {
                if matches!(s, super::TickStage::Economy(super::EconomyStage::Residents)) {
                    residents += 1;
                }
            },
            &|_, _, _| {},
        );
    }
    assert_eq!(residents, 105);
    assert_eq!(start, measured.checkpoint_hash());
    assert_eq!(control.state_hash(), measured.state_hash());
    assert_ne!(start, control.checkpoint_hash());
    assert_eq!(start, outcome.checkpoint_hash());
    assert_eq!(control.state_hash(), outcome.state_hash());
    assert_eq!(control.state_hash(), recording.state_hash());
    assert_eq!(control.checkpoint_hash(), recording.checkpoint_hash());
    assert_eq!(recording.export_replay().unwrap().checksums.len(), 2);
}

fn place(w: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(
        &MapEntityPlacement {
            def_id: def.to_owned(),
            owner_id: owner,
            tile_x: x,
            tile_y: y,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
            facing_milli_deg: 0,
        },
        true,
    )
    .unwrap_or_else(|e| panic!("place {def}: {e:?}"))
}
mod content;
mod softlocks;

#[test]
fn resuming_a_column_before_a_reversal_keeps_the_same_traffic_rules() {
    use empire_contracts::generated::{SimCommand, Vec2i};

    let mut live = desktop(&["aegis_kingdom"]);
    let units = [4, 5].map(|x| place(live.world_mut(), "spearman", 0, x, 6));
    let order = |x| SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: units.to_vec(),
        target: Vec2i { x, y: 6_500 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    live.step(&[order(12_500)]);
    for _ in 0..7 {
        live.step(&[]);
    }
    let save = live.capture_save().unwrap();
    let mut loaded = Engine::from_save(live.world().registry.clone(), save).unwrap();
    for engine in [&mut live, &mut loaded] {
        engine.step(&[order(1_500)]);
    }
    for _ in 0..12 {
        assert_eq!(live.state_hash(), loaded.state_hash());
        live.step(&[]);
        loaded.step(&[]);
    }
}

#[test]
fn audit_ii_p0_2_movement_requires_positions_on_the_desktop_map() {
    use empire_contracts::generated::{SimCommand, SimEvent, Vec2i};

    let mut engine = desktop(&["aegis_kingdom"]);
    let id = place(engine.world_mut(), "spearman", 0, 4, 4);
    let right_edge = engine.world().map.width * 1000;
    let order = |x| SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![id],
        target: Vec2i { x, y: 4_500 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    engine.step(&[order(right_edge)]);
    assert!(engine.world().events.iter().any(|e| matches!(e,
        SimEvent::CommandRejected { reason, .. } if reason == "outside_map")));
    engine.world_mut().events.clear();
    engine.step(&[order(5_500)]);
    assert!(
        !engine
            .world()
            .events
            .iter()
            .any(|e| matches!(e, SimEvent::CommandRejected { .. }))
    );
}
