use super::*;
use crate::blackwood;
use empire_contracts::generated::{
    MapEntityPlacement, RevealMode, RulesetId, SIM_TPS, TerrainType,
};
use empire_sim::rules::{SightSeat, SightSource};

mod observed_names;

fn opening() -> EngineRunner {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.reveal_mode = Some(RevealMode::Normal);
    let engine = Engine::new_live(Arc::new(registry), config).unwrap();
    EngineRunner::new(engine, 0)
}

// Make a complete survey, drop back into fog, then re-scout individual tiles.
// No advancing tick: even a temporary sighting between two pulls matters.
fn sight(runner: &mut EngineRunner, spot: Option<(i32, i32, i32)>) {
    let world = runner.engine.world_mut();
    let seats = [0, 1].map(|id| SightSeat {
        id,
        team: id + 1,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    let scout = spot.map(|(tile_x, tile_y, radius)| SightSource {
        id: u32::MAX,
        owner_id: 0,
        tile_x,
        tile_y,
        radius,
    });
    world.fog.update(&seats, scout.as_slice());
    runner.observe_world();
}

fn frame(runner: &EngineRunner) -> WorldView {
    let mut frame = WorldView::default();
    runner.write_view(&mut frame);
    let w = runner.engine.world();
    // Original full-map live test, independent of the retained ID list.
    let expected = w
        .entities
        .iter()
        .filter(|e| last_seen::live_actor(w, runner.viewer, e))
        .map(|e| e.id);
    assert!(expected.eq(frame.entities.iter().map(|e| e.id)));
    assert!(frame.remembered.windows(2).all(|w| w[0].id < w[1].id));
    frame
}

#[test]
fn building_losses_keep_the_decisive_hit_but_not_deletions_or_defeat_cleanup() {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Normal);
    config.players.iter_mut().for_each(|p| p.is_ai = false);
    let map = &mut config.map;
    map.player_starts.clear();
    map.territory = None;
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(0);
    map.placements = [
        ("militia", 0, 9),
        ("spearman", 0, 17),
        ("barracks", 1, 10),
        ("house", 1, 18),
        ("house", 0, 4),
    ]
    .map(|(def, owner_id, tile_x)| MapEntityPlacement {
        def_id: def.into(),
        tile_x,
        tile_y: 10,
        owner_id,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    })
    .into();
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let world = engine.world_mut();
    // Put both attackers at melee berth, not half a tile from their wall.
    for id in [1, 2] {
        world.entities.get_mut(id).unwrap().x += 120;
    }
    world.entities.get_mut(3).unwrap().hp = 1;
    let site = world.entities.get_mut(5).unwrap();
    site.is_complete = false;
    site.construction_work_done = 0;
    let mut game = EngineRunner::new(engine, 0);
    let attack = |id, target_entity_id| SimCommand::AttackTarget {
        player_id: 0,
        queued: None,
        entity_ids: vec![id],
        target_entity_id,
    };
    // Both enemy buildings are hit on the same tick. The barracks falls
    // to a sword, the house only to the defeated seat's subsequent cleanup.
    game.tick(&[
        attack(1, 3),
        attack(2, 4),
        SimCommand::DeleteEntity {
            player_id: 0,
            queued: None,
            entity_ids: vec![5],
        },
    ]);
    let world = game.engine.world();
    assert!(world.players[&1].defeated);
    assert_eq!(world.entities.get(4).unwrap().last_combat_tick, Some(0));
    assert_eq!(world.entities.get(5).unwrap().hp, 0);
    let held = frame(&game).building_losses;
    assert_eq!(held.as_slice(), [BuildingLoss { id: 3, tick: 0 }]);
    for _ in 1..SIM_TPS {
        game.tick(&[]);
    }
    assert!(Arc::ptr_eq(&held, &frame(&game).building_losses));
    game.tick(&[]);
    assert!(frame(&game).building_losses.is_empty());
    assert_eq!(held.len(), 1);
}

#[test]
fn destruction_in_fog_is_not_replayed_on_reveal() {
    let mut game = opening();
    sight(&mut game, Some((44, 44, 90)));
    sight(&mut game, None);
    let town = frame(&game)
        .remembered
        .iter()
        .find(|r| r.owner_id == 1 && r.def_id.as_ref() == "town_center")
        .unwrap()
        .id;
    game.tick_with(
        &[],
        |engine, _| {
            let w = engine.world_mut();
            w.entities.get_mut(town).unwrap().last_combat_tick = Some(w.tick as i32);
            w.kill_entity(town);
            w.tick += 1;
        },
        || (),
    );
    let hidden = frame(&game);
    assert!(hidden.building_losses.is_empty());
    assert!(hidden.remembered.iter().any(|r| r.id == town));
    sight(&mut game, Some((44, 44, 90)));
    game.tick_with(&[], |_, _| {}, || ());
    assert!(frame(&game).building_losses.is_empty());
}

#[test]
fn unchanged_memories_are_shared_and_reobservation_invalidates_even_between_pulls() {
    let mut game = opening();
    frame(&game);
    sight(&mut game, Some((44, 44, 90)));
    assert!(frame(&game).remembered.is_empty());
    sight(&mut game, None);
    let old = frame(&game);
    assert!(old.remembered.len() > 100);
    let mine = old
        .remembered
        .iter()
        .find(|r| r.def_id.as_ref() == "gold_mine")
        .unwrap();
    let tile = (mine.x.floor() as i32, mine.z.floor() as i32, 0);
    let actor = game.engine.world_mut().entities.get_mut(mine.id).unwrap();
    actor.facing_milli_deg += 90_000;
    let revised_angle = actor.facing_milli_deg as f32 / 1_000.;
    sight(&mut game, None);
    assert!(Arc::ptr_eq(&old.remembered, &frame(&game).remembered));

    sight(&mut game, Some(tile));
    sight(&mut game, None);
    let revised = frame(&game);
    assert!(!Arc::ptr_eq(&old.remembered, &revised.remembered));
    assert_eq!(old.remembered.len(), revised.remembered.len());
    let index = revised
        .remembered
        .binary_search_by_key(&mine.id, |r| r.id)
        .unwrap();
    assert_eq!(revised.remembered[index].facing_deg, revised_angle);
    assert_ne!(mine.facing_deg, revised_angle);

    game.engine.world_mut().entities.remove(mine.id).unwrap();
    sight(&mut game, None);
    assert!(Arc::ptr_eq(&revised.remembered, &frame(&game).remembered));
    sight(&mut game, Some(tile));
    assert!(frame(&game).remembered.iter().all(|r| r.id != mine.id));
    game.engine.world_mut().flags.reveal_mode = RevealMode::Visible;
    game.observe_world();
    assert!(frame(&game).remembered.is_empty());
}

#[test]
fn cached_sight_is_not_on_the_save_wire_or_required_for_restore() {
    let mut game = opening();
    sight(&mut game, Some((44, 44, 90)));
    sight(&mut game, None);
    let save = || rmp_serde::to_vec_named(&game.last_seen).unwrap();
    let before = save();
    let remembered = frame(&game).remembered;
    assert_eq!(save(), before);
    // The pre-cache format is a bare map from actor IDs to observations.
    let raw: BTreeMap<u32, serde_json::Value> = rmp_serde::from_slice(&before).unwrap();
    let record = raw[&remembered[0].id].as_object().unwrap();
    assert_eq!(record.len(), 3);
    for name in ["tile", "visible", "view"] {
        assert!(record.contains_key(name));
    }
    let restored: LastSeen = rmp_serde::from_slice(&before).unwrap();
    let mut rebuilt = Arc::default();
    restored.publish(&mut rebuilt);
    assert_eq!(rebuilt, remembered);
}

#[test]
#[ignore = "opt-in stable memory publication timing; not a framerate benchmark"]
fn steady_memory_publication() {
    use std::{hint::black_box, time::Instant};

    fn ns_per_call(n: u128, mut work: impl FnMut()) -> u128 {
        work();
        let mut times = [0; 7];
        for time in &mut times {
            let start = Instant::now();
            for _ in 0..n {
                work();
            }
            *time = start.elapsed().as_nanos() / n;
        }
        times.sort_unstable();
        times[3]
    }

    let mut game = opening();
    sight(&mut game, Some((44, 44, 90)));
    game.engine.world_mut().update_fog();
    game.observe_world();
    let mut current = frame(&game);
    let mut copied = Vec::new();
    let copy_ns = ns_per_call(64, || {
        game.last_seen.publish_copied(black_box(&mut copied));
    });
    let mut shared = Arc::default();
    let share_ns = ns_per_call(16_384, || {
        game.last_seen.publish(black_box(&mut shared));
    });
    assert!(copied.len() > 100);
    assert_eq!(copied.as_slice(), shared.as_ref());
    let host_ns = ns_per_call(16, || {
        game.observe_world();
        game.write_view(black_box(&mut current));
    });
    assert!(Arc::ptr_eq(&shared, &current.remembered));
    eprintln!(
        "steady fog: rows={} row_bytes={} copy_ns={copy_ns} share_ns={share_ns} current_observe_and_view_ns={host_ns}",
        copied.len(),
        size_of_val(copied.as_slice())
    );
}
