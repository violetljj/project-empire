use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    nav::MovementSystem,
};
use empire_contracts::{generated::RulesetId, map::MapEntityPlacement};
use std::sync::Arc;

fn arena(desktop: bool) -> Engine {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.ruleset = desktop.then_some(RulesetId::DesktopV1);
    config.map.player_starts.clear();
    config.map.placements.clear();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    Engine::new(Arc::new(registry), config).unwrap()
}

fn put(w: &mut World, kind: &str, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(
        &MapEntityPlacement {
            def_id: kind.into(),
            owner_id: 0,
            tile_x: x,
            tile_y: y,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        },
        kind != "house",
    )
    .unwrap()
}

fn worker(w: &mut World, x: i32, y: i32) -> u32 {
    let id = put(w, "villager", x / 1000, y / 1000);
    let e = w.entities.get_mut(id).unwrap();
    (e.x, e.y) = (x, y);
    id
}

#[test]
fn movement_memory_follows_a_same_size_roster_change_and_live_pursuit_links() {
    let mut engine = arena(true);
    let w = engine.world_mut();
    let first = worker(w, 7500, 7500);
    let second = worker(w, 8500, 7500);
    let target = worker(w, 9500, 7500);
    let mut movement = MovementSystem::default();
    movement.step(w, &mut |_| {});

    w.entities.get_mut(first).unwrap().garrisoned_in_id = Some(target);
    let added = worker(w, 10500, 7500);
    w.tick += 1;
    movement.step(w, &mut |_| {});
    let active = [second, target, added];
    assert!(movement.memory.iter().map(|(id, _)| id).eq(active));
    assert!(w.entities.get(first).unwrap().previous_velocity.is_none());
    for id in [second, added] {
        let e = w.entities.get_mut(id).unwrap();
        e.replace_waypoints(vec![Vec2i { x: 8000, y: 8000 }]);
        movement
            .memory
            .get_mut(&id)
            .unwrap()
            .bind_target(e, Some(target));
    }

    // A save contains the motions, never a derived index. A replacement
    // command before the next tick must invalidate only its own link.
    let mut movement = MovementSystem::restore(super::super::SavedMovement {
        march: movement.march,
        memory: movement.memory.save(),
        deployment: movement.deployment,
    });
    let replacement = Vec2i { x: 11000, y: 8200 };
    w.entities
        .get_mut(added)
        .unwrap()
        .replace_waypoints(vec![replacement.clone()]);
    let expected: Vec<_> = movement
        .memory
        .iter()
        .filter_map(|(id, state)| {
            state
                .lookup_target(|| w.entities.get(id))
                .map(|to| (id, to))
        })
        .collect();
    assert_eq!(expected, [(second, target)]);
    movement.followers.refresh_targets(w, &mut movement.memory);
    let live = position(w.entities.get(target).unwrap());
    assert_eq!(
        w.entities.get(second).unwrap().waypoints.last(),
        Some(&live)
    );
    assert_eq!(
        w.entities.get(added).unwrap().waypoints.last(),
        Some(&replacement)
    );

    for (id, state) in movement.memory.iter() {
        movement.followers.record(id, state);
    }
    movement.followers.sample(w, &movement.memory);
    w.entities.get_mut(target).unwrap().x += 10;
    movement
        .followers
        .refresh_one(w, &mut movement.memory, target);
    let live = position(w.entities.get(target).unwrap());
    assert_eq!(
        w.entities.get(second).unwrap().waypoints.last(),
        Some(&live)
    );
    assert_eq!(
        w.entities.get(added).unwrap().waypoints.last(),
        Some(&replacement)
    );
}

// Twin Rivers 1304: the same 2x2 foundation covered a worker at the
// butcher's north face and a second resident. Translate X by -20 tiles.
fn corner(w: &mut World, wedged: bool) -> [u32; 2] {
    w.nav.stamp_obstacle(7, 9, 4, 4, 1, None);
    w.nav.stamp_obstacle(9, 15, 2, 2, 1, None);
    w.nav.stamp_obstacle(6, 14, 2, 2, 1, None);
    worker(w, 8302, 15353);
    let pair = if wedged {
        [worker(w, 9051, 14820), worker(w, 8500, 14720)]
    } else {
        [worker(w, 9157, 14689), worker(w, 8500, 14500)]
    };
    worker(w, 10704, 13394);
    put(w, "house", 8, 13);
    pair
}

fn check_release(w: &mut World, movement: &mut MovementSystem, pair: [u32; 2]) {
    let revision = w.nav.revision;
    let points = |w: &World| pair.map(|id| position(w.entities.get(id).unwrap()));
    let mut prev = points(w);
    for _ in 0..72 {
        w.tick += 1;
        movement.step(w, &mut |_| {});
        let next = points(w);
        assert!(sq(&next[0], &next[1]) >= 560_i128.pow(2));
        for (a, b) in prev.iter().zip(&next) {
            assert!(sq(a, b) <= 85_i128.pow(2), "no teleport");
            assert!(
                b.y >= 13280 && b.y <= a.y.max(14720),
                "no deeper wall contact"
            );
        }
        prev = next;
    }
    assert_eq!(w.nav.revision, revision);
    for id in pair {
        let e = w.entities.get(id).unwrap();
        assert!(e.x >= 10280, "both must reach the open east side: {prev:?}");
        assert!(movement.memory[&id].exit.is_none());
    }
}

#[test]
fn new_foundation_allows_two_workers_to_leave_without_crossing_the_older_shop() {
    let mut engine = arena(true);
    let w = engine.world_mut();
    let pair = corner(w, false);
    check_release(w, &mut MovementSystem::default(), pair);
}

#[test]
fn a_saved_pair_aiming_for_the_same_door_retries_even_without_a_map_edit() {
    let mut engine = arena(true);
    let w = engine.world_mut();
    w.tick = 6600;
    let pair = corner(w, true);
    let mut movement = MovementSystem::default();
    for id in pair {
        let mut motion = Motion::new(3625);
        motion.revision = w.nav.revision as i32;
        motion.exit = Some(Vec2i { x: 8500, y: 15500 });
        movement.memory.insert(id, motion);
    }
    let bytes = serde_json::to_vec(&movement.memory.save()).unwrap();
    movement.memory = super::super::Motions::restore(serde_json::from_slice(&bytes).unwrap());
    check_release(w, &mut movement, pair);
}

#[test]
fn a_sealed_wall_ring_does_not_grant_a_free_crossing() {
    let mut engine = arena(true);
    let w = engine.world_mut();
    let id = worker(w, 8500, 8500);
    for (x, y, width, height) in [(7, 7, 4, 1), (7, 10, 4, 1), (7, 8, 1, 2), (10, 8, 1, 2)] {
        w.nav.stamp_obstacle(x, y, width, height, 1, None);
    }
    put(w, "house", 8, 8);
    let mut movement = MovementSystem::default();
    for _ in 0..32 {
        w.tick += 1;
        movement.step(w, &mut |_| {});
    }
    assert_eq!(
        position(w.entities.get(id).unwrap()),
        Vec2i { x: 8500, y: 8500 }
    );
    w.nav.stamp_obstacle(10, 8, 1, 2, -1, None);
    for _ in 0..32 {
        w.tick += 1;
        movement.step(w, &mut |_| {});
    }
    assert!(w.entities.get(id).unwrap().x >= 10280);
}

#[test]
fn legacy_keeps_the_nearest_tile_for_fixed_command_tapes() {
    let mut engine = arena(false);
    let w = engine.world_mut();
    let pair = corner(w, false);
    let mut movement = MovementSystem::default();
    movement.collect(w, &mut |_| {});
    for id in pair {
        assert_eq!(movement.memory[&id].exit, Some(Vec2i { x: 8500, y: 15500 }));
    }
}
