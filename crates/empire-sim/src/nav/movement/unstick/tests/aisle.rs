//! Blackwood #1000, tick 8497, translated by (-5, -29) to the test arena.
//! A static map edit or a player move must not be needed to clear this bend.
use super::*;
use crate::nav::movement::Motion;
use empire_contracts::generated::CombatStance;

#[test]
fn the_cart_can_round_the_forest_bend_past_two_finished_walkers() {
    let mut engine = arena();
    let w = engine.world_mut();
    let mut motion = MovementSystem::default();
    w.tick = 8497;
    for (x, y, h) in [(6, 6, 3), (9, 6, 3), (7, 9, 2), (10, 9, 2)] {
        w.nav.stamp_obstacle(x, y, 1, h, 1, None);
    }
    let mut post = |unit, x, y, tx, ty| {
        let id = put(w, unit, 7500, 6500, None);
        motion.handle_command(
            w,
            &SimCommand::Move {
                player_id: 0,
                entity_ids: vec![id],
                target: Vec2i { x: tx, y: ty },
                queued: None,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            },
        );
        let e = w.entities.get_mut(id).unwrap();
        (e.x, e.y) = (x, y);
        e.action = Action::Idle;
        e.replace_waypoints(Vec::new());
        e.stance = CombatStance::Aggressive;
        id
    };
    let scout = post("scout_cavalry", 8603, 8350, 8097, 8441);
    let foot = post("militia", 7335, 8509, 7500, 8500);
    let cart = put(w, "trade_cart", 7871, 7698, None);
    let e = w.entities.get_mut(cart).unwrap();
    e.action = Action::Trading;
    e.replace_waypoints(vec![
        Vec2i { x: 8500, y: 8500 },
        Vec2i { x: 8500, y: 9500 },
        Vec2i { x: 9500, y: 15500 },
    ]);
    let mut retry = Motion::new(8496);
    retry.revision = w.nav.revision as i32;
    retry.reset_route(e, 8496);
    retry.checkpoint_now(e);
    retry.attempts = 38;
    retry.velocity = Vec2i { x: 2, y: 59 };
    motion.memory.insert(cart, retry);
    let revision = w.nav.revision;
    let lookup = |w: &World| {
        [scout, foot, cart].map(|id| {
            let e = w.entities.get(id).unwrap();
            (e.x, e.y)
        })
    };
    let mut last = lookup(w);
    for _ in 0..100 {
        w.tick += 1;
        motion.step(w, &mut |_| {});
        let next = lookup(w);
        for ((x, y), (px, py)) in next.into_iter().zip(last) {
            assert!(w.nav.is_walkable(x / 1000, y / 1000, LAND, None, None));
            assert!(
                dot(x - px, y - py, x - px, y - py) <= 180 * 180,
                "teleport {last:?} -> {next:?}"
            );
        }
        last = next;
    }
    assert_eq!(w.nav.revision, revision);
    assert!(last[2].1 > 11000, "did not leave the forest: {last:?}");
    assert!(
        last[0].0 > 9000 && last[0].1 > 9000,
        "missed the turnout: {last:?}"
    );
    assert_eq!(w.entities.get(scout).unwrap().action, Action::Idle);
}

#[test]
fn a_new_march_after_long_idle_does_not_crawl_at_the_minimum_relay_step() {
    // U11 #west escort: 12 milli per tick never cleared the 15 milli
    // progress check, so the "rescue" shadowed the full move every frame.
    let mut engine = arena();
    let w = engine.world_mut();
    let mut motion = MovementSystem::default();
    let ids: Vec<_> = [7500, 8500, 9500]
        .into_iter()
        .map(|y| put(w, "spearman", 16500, y, None))
        .collect();
    motion.step(w, &mut |_| {});
    w.tick = 1000;
    motion.handle_command(
        w,
        &SimCommand::Move {
            player_id: 0,
            entity_ids: ids.clone(),
            target: Vec2i { x: 4500, y: 8500 },
            queued: None,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    );
    for _ in 0..40 {
        w.tick += 1;
        motion.step(w, &mut |_| {});
    }
    for id in ids {
        let unit = w.entities.get(id).unwrap();
        assert!(
            unit.x < 14500,
            "id {id} moved just {} milli in 2s",
            16500 - unit.x
        );
    }
}

// Two routes around a town block. The first corner is an occupied post,
// not the destination. Resetting the same A* or trying a local side step
// towards that post alone never allows this column to take the lower street.
#[test]
fn a_delayed_march_can_rejoin_after_a_guarded_corner() {
    use crate::nav::movement::Recovery;
    let mut engine = arena();
    let w = engine.world_mut();
    assert!(w.nav.street_traffic);
    let mut motion = MovementSystem::default();
    w.nav.stamp_obstacle(9, 7, 2, 3, 1, None);
    w.nav.stamp_obstacle(6, 5, 8, 1, 1, None);
    let guard = put(w, "spearman", 9500, 6500, None);
    w.entities.get_mut(guard).unwrap().stance = CombatStance::StandGround;
    let file = put(w, "spearman", 6500, 8500, None);
    let target = Vec2i { x: 13500, y: 8500 };
    motion.handle_command(
        w,
        &SimCommand::Move {
            player_id: 0,
            entity_ids: vec![file],
            target: target.clone(),
            queued: None,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    );
    let occupied = Vec2i { x: 9500, y: 6500 };
    w.entities.get_mut(file).unwrap().replace_waypoints(vec![
        Vec2i { x: 8500, y: 6500 },
        occupied.clone(),
        Vec2i { x: 11500, y: 6500 },
        target.clone(),
    ]);
    motion.collect(w, &mut |_| {});
    motion.frame.rebuild(motion.movers.iter().map(|b| b.a));
    // Second recovery attempt after five seconds without progress.
    let body = &motion.movers[motion.frame.index(file as i32).unwrap()];
    let state = motion.memory.get_mut(&file).unwrap();
    state.attempts = 1;
    state.last_travel = 0;
    w.tick = 101;
    assert!(motion.march.orders.contains_key(&file));
    Recovery {
        frame: &motion.frame,
        stalled: &motion.stalled,
        crews: &motion.crews,
        parked: &mut motion.parked,
        radii: &mut motion.parked_radii,
        march: &motion.march,
    }
    .recover(w, &body.a, state, body.profile, &mut motion.scratch);
    let path = &w.entities.get(file).unwrap().waypoints;
    assert_eq!(path.last(), Some(&target));
    assert!(
        !path.contains(&occupied) && path.iter().any(|q| q.y > 10000),
        "{path:?}"
    );
    for _ in 0..240 {
        w.tick += 1;
        motion.step(w, &mut |_| {});
        let guard = w.entities.get(guard).unwrap();
        assert_eq!((guard.x, guard.y), (9500, 6500));
        let unit = w.entities.get(file).unwrap();
        assert!((guard.x - unit.x).pow(2) + (guard.y - unit.y).pow(2) >= 600 * 600);
    }
    let unit = w.entities.get(file).unwrap();
    assert!(
        unit.x > 13000 && (unit.y - 8500).abs() < 500,
        "at {},{}",
        unit.x,
        unit.y
    );
}

// From a live delivery crossing the hauling line between two facing
// houses (tick 17577, translated by -54, -76). A solo 12-milli step
// would collide. No route, cargo, stance or order may be rewritten.
#[test]
fn a_loaded_caravan_can_open_a_packed_aisle_before_a_long_stall() {
    let mut game = arena();
    let w = game.world_mut();
    for y in [4, 7] {
        w.nav.stamp_obstacle(6, y, 2, 2, 1, None);
    }
    let cart = put(w, "trade_cart", 5813, 6546, Some((8500, 6500)));
    let e = w.entities.get_mut(cart).unwrap();
    e.action = Action::Trading;
    e.trade_gold_carried = 113;
    let crew = [
        (6492, 6281, 8500, 6500, 8),
        (6848, 6714, 15000, 6650, 8),
        (7225, 6290, 5500, 6500, 0),
        (7598, 6708, 5500, 6500, 0),
    ]
    .map(|(x, y, dx, dy, load)| {
        let id = put(w, "villager", x, y, Some((dx, dy)));
        w.entities.get_mut(id).unwrap().carry_amount = load;
        id
    });
    let mut motion = MovementSystem::default();
    motion.collect(w, &mut |_| {});
    motion.frame.rebuild(motion.movers.iter().map(|b| b.a));
    motion.stalled.insert(cart as i32);
    motion.stalled.extend(crew.map(|id| id as i32));
    w.tick = 12;
    let first = crew[0];
    for lock in 0..6 {
        let e = w.entities.get_mut(first).unwrap();
        e.owner_id = i32::from(lock == 0);
        e.guard_target_id = (lock == 1).then_some(cart);
        e.stance = if lock == 2 {
            CombatStance::StandGround
        } else {
            CombatStance::Aggressive
        };
        e.last_combat_tick = (lock == 3).then_some(10);
        e.explicit_attack_target_id = (lock == 4).then_some(cart);
        e.attack_cooldown_ticks = i32::from(lock == 5);
        motion.clear_files(w);
        assert!(
            motion.velocities.is_empty(),
            "must not move protected body {lock}"
        );
    }
    w.entities.get_mut(first).unwrap().attack_cooldown_ticks = 0;
    motion.clear_files(w);
    motion
        .contact
        .resolve(&motion.frame, &mut motion.velocities, |_| None);
    assert!(motion.velocities[&(cart as i32)].x > 0);
    assert!(motion.velocities.contains_key(&(first as i32)));
    for a in motion.frame.agents() {
        let end = |b: &OrcaAgent| {
            let d = motion.velocities.get(&b.id).map_or((0, 0), |v| (v.x, v.y));
            assert!(dot(d.0, d.1, d.0, d.1) <= i64::from(b.speed).pow(2));
            (b.x + d.0, b.y + d.1)
        };
        let (x, y) = end(a);
        for b in motion.frame.agents().iter().filter(|b| b.id > a.id) {
            let (u, v) = end(b);
            assert!(dot(u - x, v - y, u - x, v - y) >= i64::from(a.radius + b.radius).pow(2));
        }
    }
    let e = w.entities.get(cart).unwrap();
    assert_eq!(e.action, Action::Trading);
    assert_eq!(e.trade_gold_carried, 113);
    assert_eq!(e.waypoints[0].x, 8500);
    assert_eq!(w.entities.get(first).unwrap().carry_amount, 8);
}

#[test]
fn a_stalled_trader_without_a_blocker_keeps_normal_steering() {
    let mut game = arena();
    let w = game.world_mut();
    let cart = put(w, "trade_cart", 5500, 6500, Some((9500, 6500)));
    w.entities.get_mut(cart).unwrap().action = Action::Trading;
    let mut motion = MovementSystem::default();
    motion.collect(w, &mut |_| {});
    motion.frame.rebuild(motion.movers.iter().map(|b| b.a));
    motion.stalled.insert(cart as i32);
    w.tick = 12;
    motion.clear_files(w);
    assert!(motion.velocities.is_empty());
}

// Two discs at a convex wall: a 440-milli wagon in a one-tile street
// presses on an idle 360-milli rider. Axial relief hits the wall;
// the diagonal would pass through the front corner of the house.
// Coordinates from the second pinch on the oasis route, (-64,-66).
#[test]
fn an_idle_rider_can_turn_a_house_corner_without_being_moved_off_guard() {
    let mut game = arena();
    let w = game.world_mut();
    w.nav.stamp_obstacle(4, 5, 2, 2, 1, None);
    w.nav.stamp_obstacle(4, 8, 2, 2, 1, None);
    w.nav.stamp_obstacle(7, 5, 4, 4, 1, None);
    let cart = put(w, "trade_cart", 6558, 8009, Some((6500, 4500)));
    let rider = put(w, "scout_cavalry", 6224, 7282, None);
    let mut motion = MovementSystem::default();
    motion.collect(w, &mut |_| {});
    motion.frame.rebuild(motion.movers.iter().map(|b| b.a));
    motion.stalled.insert(cart as i32);
    w.tick = 100;
    w.entities.get_mut(rider).unwrap().stance = CombatStance::StandGround;
    motion.clear_files(w);
    assert!(!motion.velocities.contains_key(&(rider as i32)));
    motion.velocities.clear();
    w.entities.get_mut(rider).unwrap().stance = CombatStance::Aggressive;
    motion.clear_files(w);
    motion
        .contact
        .resolve(&motion.frame, &mut motion.velocities, |_| None);
    let shift = |id| {
        motion
            .velocities
            .get(&(id as i32))
            .cloned()
            .unwrap_or(Vec2i { x: 0, y: 0 })
    };
    let a = shift(cart);
    let b = shift(rider);
    assert!(a.y < 0 && b.x > 0 && b.y < 0, "wheel={a:?} rider={b:?}");
    let (dx, dy) = (-334 + b.x - a.x, -727 + b.y - a.y);
    assert!(dot(dx, dy, dx, dy) >= 800 * 800);
    assert!(dot(224 + b.x, 282 + b.y, 224 + b.x, 282 + b.y) >= 360 * 360);
    assert!(w.entities.get(rider).unwrap().waypoints.is_empty());
}
