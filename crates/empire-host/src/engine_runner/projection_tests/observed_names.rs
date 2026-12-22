use super::*;
use crate::hud::HudState;
use empire_contracts::generated::{AgeId, DiplomaticStance};
use serde_json::Value;

/// Four players field a militia line; viewer, enemy, ally and truce partner
/// can all have different unit titles. No command may see through fog.
fn council() -> EngineRunner {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Dark);
    config.reveal_mode = Some(RevealMode::Normal);
    let template = config.players[0].clone();
    config.players = (0..4)
        .map(|id| {
            let mut seat = template.clone();
            seat.player_id = id;
            seat.team = id + 1;
            seat.color_index = id;
            seat.is_ai = false;
            seat.name = format!("not-a-unit-name-{id}");
            seat
        })
        .collect();
    let map = &mut config.map;
    map.player_starts.clear();
    map.territory = None;
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(0);
    map.placements = [(0, 9), (1, 10), (1, 11), (2, 12), (3, 13), (1, 45)]
        .map(|(owner_id, tile_x)| MapEntityPlacement {
            owner_id,
            tile_x,
            tile_y: 10,
            def_id: "militia".into(),
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        })
        .into();
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    for (other, relation) in [
        (1, DiplomaticStance::Enemy),
        (2, DiplomaticStance::Ally),
        (3, DiplomaticStance::Neutral),
    ] {
        for (a, b) in [(0, other), (other, 0)] {
            engine
                .world_mut()
                .players
                .get_mut(&a)
                .unwrap()
                .diplomacy
                .insert(b, relation);
        }
    }
    EngineRunner::new(engine, 0)
}

fn observe(game: &mut EngineRunner, frame: &mut WorldView, x: Option<i32>) {
    let seats = [0, 1, 2, 3].map(|id| SightSeat {
        id,
        team: id + 1,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    let scout = x.map(|tile_x| SightSource {
        id: u32::MAX,
        owner_id: 0,
        tile_x,
        tile_y: 10,
        radius: 4,
    });
    game.engine.world_mut().fog.update(&seats, scout.as_slice());
    game.observe_world();
    frame.tick = game.engine.world().tick;
    game.write_view(frame);
}

fn upgrade(game: &mut EngineRunner, seat: i32, tech: &str) {
    let world = game.engine.world_mut();
    world
        .players
        .get_mut(&seat)
        .unwrap()
        .researched_tech_ids
        .insert(tech.into());
    world.rebuild_resolved_defs(seat).unwrap();
}

fn labels(frame: &WorldView, ids: &[u32]) -> Value {
    let hud = HudState::for_frame(frame, ids, None).unwrap();
    if ids.len() == 1 {
        assert!(hud.payload().inspect.is_none());
    }
    let wire: Value = serde_json::from_str(&hud.wire()).unwrap();
    wire["names"].clone()
}

#[test]
fn visible_rival_names_are_separate_from_our_research_and_allies() {
    let mut game = council();
    let mut frame = WorldView::default();
    upgrade(&mut game, 0, "man_at_arms");
    upgrade(&mut game, 2, "man_at_arms");
    upgrade(&mut game, 2, "long_swordsman");
    observe(&mut game, &mut frame, Some(11));
    let seat = frame.player_view.as_deref().unwrap();
    assert!(seat.visible_enemies.iter().any(|e| e.id == 2));
    assert!(seat.allied_entities.iter().any(|e| e.id == 4));
    assert!(seat.neutral_entities.iter().any(|e| e.id == 5));
    assert_eq!(frame.observed_unit_name(1), None);
    assert_eq!(frame.observed_unit_name(2), Some("民兵"));
    assert_eq!(frame.observed_unit_name(3), Some("民兵"));
    assert_eq!(frame.observed_unit_name(4), Some("长剑士"));
    assert_eq!(frame.observed_unit_name(5), Some("民兵"));
    assert_eq!(frame.observed_unit_name(6), None, "hidden twin");
    let names = labels(&frame, &[1, 2, 3, 4, 5, 6]);
    assert_eq!(names["militia"], "武装剑士");
    assert_eq!(names["seen/1/militia"], "民兵");
    assert_eq!(names["seen/2/militia"], "长剑士");
    assert_eq!(names["seen/3/militia"], "民兵");
    let single = labels(&frame, &[2]);
    assert_eq!(single["seen/1/militia"], "民兵");
    assert!(single["seen/2/militia"].is_null());
    assert!(single["seen/3/militia"].is_null());
    assert!(!single.to_string().contains("not-a-unit-name"));
    frame.observing = true;
    assert_eq!(labels(&frame, &[4])["seen/2/militia"], "长剑士");
}

#[test]
fn losing_sight_retires_the_name_even_after_a_rival_upgrades_in_fog() {
    let mut game = council();
    let mut frame = WorldView::default();
    observe(&mut game, &mut frame, Some(11));
    assert_eq!(frame.observed_unit_name(2), Some("民兵"));
    observe(&mut game, &mut frame, None);
    assert_eq!(frame.observed_unit_name(2), None);
    upgrade(&mut game, 1, "man_at_arms");
    observe(&mut game, &mut frame, None);
    assert_eq!(frame.observed_unit_name(2), None);
    assert!(labels(&frame, &[2])["seen/1/militia"].is_null());
    observe(&mut game, &mut frame, Some(45));
    assert_eq!(frame.observed_unit_name(2), None);
    assert_eq!(frame.observed_unit_name(6), Some("武装剑士"));
    assert!(labels(&frame, &[2])["seen/1/militia"].is_null());
    observe(&mut game, &mut frame, Some(11));
    let names = labels(&frame, &[1, 2]);
    assert_eq!(names["militia"], "民兵");
    assert_eq!(names["seen/1/militia"], "武装剑士");
    assert_eq!(frame.observed_unit_name(6), None);
}
