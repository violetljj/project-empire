use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::{
    generated::{RulesetId, SimCommand},
    map::MapEntityPlacement,
};
use std::sync::Arc;

mod aisle;
mod arrival;
mod column;

pub(super) fn arena() -> Engine {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.player_starts.clear();
    config.map.placements.clear();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    Engine::new(Arc::new(registry), config).unwrap()
}

pub(super) fn put(w: &mut World, unit: &str, x: i32, y: i32, head: Option<(i32, i32)>) -> u32 {
    let id = w
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: unit.into(),
                owner_id: 0,
                tile_x: x / 1000,
                tile_y: y / 1000,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap();
    let e = w.entities.get_mut(id).unwrap();
    (e.x, e.y) = (x, y);
    if let Some((x, y)) = head {
        e.action = Action::Moving;
        e.replace_waypoints(vec![Vec2i { x, y }]);
    }
    id
}

fn release(w: &mut World, give: u32, pass: u32) -> (Vec2i, Vec2i) {
    let mut movement = MovementSystem::default();
    movement.collect(w, &mut |_| {});
    movement.frame.rebuild(movement.movers.iter().map(|b| b.a));
    movement.stalled.extend([give as i32, pass as i32]);
    let phase = (6 - give % 6) % 6;
    w.tick = 12 + phase;
    movement.release_contacts(w);
    assert!(movement.velocities.is_empty());
    w.tick = 48 + phase;
    movement.release_contacts(w);
    movement
        .contact
        .resolve(&movement.frame, &mut movement.velocities, |_| None);
    (
        movement.velocities[&(give as i32)].clone(),
        movement.velocities[&(pass as i32)].clone(),
    )
}

// Blackwood 77959070, translated to the fixture's 24x24 grid.
#[test]
fn pine_corner_opens_for_the_front_rank_without_crossing_a_disc() {
    let mut engine = arena();
    let w = engine.world_mut();
    w.nav.stamp_obstacle(7, 7, 4, 1, 1, None);
    w.nav.stamp_obstacle(9, 9, 1, 1, 1, None);
    let give = put(w, "spearman", 8721, 8889, Some((8500, 8500)));
    let pass = put(w, "spearman", 8606, 8300, Some((9500, 8500)));
    put(w, "spearman", 8143, 8725, None);
    let (back, step) = release(w, give, pass);
    assert!(
        back.y >= 11 && step.x > 0 && step.y == 0,
        "{back:?} {step:?}"
    );
}

#[test]
fn two_pursuers_can_yield_at_a_forest_bend_but_not_while_firing() {
    // Blackwood 1207: #5708 and #5702, translated by (-6, -29) tiles.
    let mut engine = arena();
    let w = engine.world_mut();
    w.nav.stamp_obstacle(7, 9, 1, 1, 1, None);
    w.nav.stamp_obstacle(9, 8, 1, 1, 1, None);
    let give = put(w, "spearman", 8118, 8724, Some((8500, 8500)));
    let pass = put(w, "spearman", 8700, 8578, Some((8500, 9500)));
    let rider = put(w, "knight", 9590, 9382, None);
    let mut movement = MovementSystem::default();
    movement.collect(w, &mut |_| {});
    movement.frame.rebuild(movement.movers.iter().map(|b| b.a));
    // Restore the two pursuit jobs without re-planning the recorded bends.
    for id in [give, pass] {
        let e = w.entities.get_mut(id).unwrap();
        e.action = Action::Attacking;
        e.target_entity_id = Some(rider);
        movement.memory.get_mut(&id).unwrap().job_id = Some(rider);
        movement.stalled.insert(id as i32);
    }
    w.tick = 48 + (6 - give % 6) % 6;
    w.nav.street_traffic = false;
    movement.release_contacts(w);
    assert!(movement.velocities.is_empty());
    w.nav.street_traffic = true;
    w.entities.get_mut(give).unwrap().attack_cooldown_ticks = 1;
    movement.release_contacts(w);
    assert!(movement.velocities.is_empty());
    w.entities.get_mut(give).unwrap().attack_cooldown_ticks = 0;
    movement.release_contacts(w);
    movement
        .contact
        .resolve(&movement.frame, &mut movement.velocities, |_| None);
    assert!(movement.velocities[&(give as i32)].x < 0);
    assert!(movement.velocities[&(pass as i32)].y > 0);
}

#[test]
fn narrow_shop_front_allows_a_villager_to_back_up_for_a_spearman() {
    let mut engine = arena();
    let w = engine.world_mut();
    w.nav.stamp_obstacle(8, 9, 2, 2, 1, None);
    w.nav.stamp_obstacle(11, 11, 4, 4, 1, None);
    let give = put(w, "villager", 10282, 10492, Some((10500, 11500)));
    let pass = put(w, "spearman", 10743, 10844, Some((10500, 10500)));
    put(w, "villager", 10241, 11150, None);
    let (back, step) = release(w, give, pass);
    assert!(back.y < 0 && step.y < 0, "{back:?} {step:?}");
}

#[test]
fn a_cart_may_ask_only_a_nearby_idle_walker_to_edge_round_a_corner() {
    use empire_contracts::generated::CombatStance;
    let mut engine = arena();
    let w = engine.world_mut();
    let id = put(w, "spearman", 5500, 5500, None);
    let mut movement = MovementSystem::default();
    movement.handle_command(
        w,
        &SimCommand::Move {
            player_id: 0,
            entity_ids: vec![id],
            target: Vec2i { x: 7500, y: 5500 },
            queued: None,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    );
    let e = w.entities.get_mut(id).unwrap();
    e.action = Action::Idle;
    e.replace_waypoints(Vec::new());
    e.x = 7500;
    e.stance = CombatStance::Aggressive;
    let eligible = |w: &World| can_edge_aside(&movement.march, w, w.entities.get(id).unwrap());
    assert!(eligible(w));
    w.entities.get_mut(id).unwrap().stance = CombatStance::StandGround;
    assert!(!eligible(w));
    w.entities.get_mut(id).unwrap().stance = CombatStance::Aggressive;
    w.entities.get_mut(id).unwrap().guard_target_id = Some(21);
    assert!(!eligible(w));
    w.entities.get_mut(id).unwrap().guard_target_id = None;
    w.entities.get_mut(id).unwrap().last_combat_tick = Some(100);
    w.tick = 120;
    assert!(!eligible(w));
    w.tick = 200;
    assert!(eligible(w));
    w.entities.get_mut(id).unwrap().x += 2000;
    assert!(!eligible(w));
}

#[test]
fn a_lost_route_retries_without_a_map_edit_and_keeps_its_order() {
    let mut engine = arena();
    let w = engine.world_mut();
    let id = put(w, "spearman", 5500, 5500, None);
    let mut movement = MovementSystem::default();
    let target = Vec2i { x: 12500, y: 5500 };
    movement.handle_command(
        w,
        &SimCommand::Move {
            player_id: 0,
            queued: None,
            entity_ids: vec![id],
            target: target.clone(),
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    );
    w.entities
        .get_mut(id)
        .unwrap()
        .replace_waypoints(Vec::new());
    w.tick = 48 - id % 48;
    movement.collect(w, &mut |_| {});
    let e = w.entities.get(id).unwrap();
    assert_eq!(e.waypoints.last(), Some(&target));
    assert_eq!(e.action, Action::Moving);
}

#[test]
fn a_packed_barracks_exit_needs_the_third_man_to_give_way_too() {
    use empire_contracts::generated::CombatStance;
    let mut engine = arena();
    let w = engine.world_mut();
    // Three touching spearmen. Neither a sidestep between the walls nor
    // advancing only the first two can make room for the file to leave.
    for y in [7, 9] {
        w.nav.stamp_obstacle(6, y, 8, 1, 1, None);
    }
    let lead = put(w, "spearman", 7500, 8500, Some((12500, 8500)));
    let middle = put(w, "spearman", 8100, 8500, None);
    let front = put(w, "spearman", 8700, 8500, None);
    let ids = [lead, middle, front];
    for id in ids {
        w.entities.get_mut(id).unwrap().stance = CombatStance::Defensive;
    }
    let mut movement = MovementSystem::default();
    movement.collect(w, &mut |_| {});
    movement.frame.rebuild(movement.movers.iter().map(|b| b.a));
    movement.stalled.insert(lead as i32);
    w.tick = 120;
    w.entities.get_mut(front).unwrap().stance = CombatStance::StandGround;
    movement.release_contacts(w);
    assert!(movement.velocities.is_empty());
    w.entities.get_mut(front).unwrap().stance = CombatStance::Defensive;
    w.entities.get_mut(front).unwrap().owner_id = 1;
    movement.release_contacts(w);
    assert!(movement.velocities.is_empty());
    w.entities.get_mut(front).unwrap().owner_id = 0;
    movement.release_contacts(w);
    movement
        .contact
        .resolve(&movement.frame, &mut movement.velocities, |_| None);
    assert_eq!(movement.velocities.len(), 3);
    let mut end = 0;
    for (id, x) in ids.into_iter().zip([7500, 8100, 8700]) {
        let step = &movement.velocities[&(id as i32)];
        assert!(step.x > 0 && step.y == 0 && x + step.x >= end + 600);
        end = x + step.x;
    }
}

#[test]
fn a_missed_bend_needs_the_next_whole_leg_clear_and_is_not_an_arrival() {
    for (modern, elapsed, wall, through_gate, turn) in [
        (false, 48, false, false, false),
        (true, 6, false, false, false),
        (true, 48, true, false, false),
        (true, 48, false, true, false),
        (true, 48, false, false, true),
    ] {
        let mut engine = arena();
        let w = engine.world_mut();
        w.nav.street_traffic = modern;
        let id = put(w, "spearman", 8100, 8500, Some((7500, 8500)));
        let mut movement = MovementSystem::default();
        movement.collect(w, &mut |_| {});
        let body = movement
            .movers
            .iter()
            .find(|b| b.a.id == id as i32)
            .unwrap();
        let m = movement.memory.get_mut(&id).unwrap();
        if wall {
            w.nav.stamp_obstacle(10, 8, 1, 1, 1, None);
        }
        let bend = Vec2i { x: 7500, y: 8500 };
        let end = Vec2i { x: 12500, y: 8500 };
        let mut route = vec![bend.clone()];
        if through_gate {
            route.push(Vec2i { x: 11250, y: 8500 });
        }
        route.push(end.clone());
        w.entities.get_mut(id).unwrap().replace_waypoints(route);
        w.tick = elapsed;
        super::super::finish(w, &mut movement.march, m, body, &movement.spatial);
        let e = w.entities.get(id).unwrap();
        assert_eq!(e.waypoints.first(), Some(if turn { &end } else { &bend }));
        assert_eq!(e.waypoints.last(), Some(&end));
        assert_eq!(e.action, Action::Moving);
        assert_eq!((e.x, e.y), (8100, 8500));
    }
}

// Five touching bodies at staggered pine corners on the north road.
// Translation of the junction in the two-river traffic save (#1097).
#[test]
fn a_turn_can_need_more_clearance_from_the_rear_than_the_front_row() {
    let mut engine = arena();
    let w = engine.world_mut();
    for (x, y) in [(11, 8), (10, 10), (12, 10)] {
        w.nav.stamp_obstacle(x, y, 1, 1, 1, None);
    }
    let left = put(w, "spearman", 10851, 9263, Some((15500, 9500)));
    let front = put(w, "spearman", 11784, 9790, Some((11500, 9500)));
    let middle = put(w, "spearman", 11184, 9763, Some((14500, 9500)));
    let worker = put(w, "villager", 11506, 9280, Some((14500, 9500)));
    let carrier = put(w, "villager", 12067, 9283, Some((9500, 9500)));
    let mut movement = MovementSystem::default();
    movement.collect(w, &mut |_| {});
    movement.frame.rebuild(movement.movers.iter().map(|b| b.a));
    let crowd = [left, front, middle, worker, carrier];
    movement.stalled.extend(crowd.iter().map(|&id| id as i32));
    w.tick = 120;
    // The remaining requests are just joining the queue.
    for id in [left, middle, worker, carrier] {
        movement.memory.get_mut(&id).unwrap().last_travel = 105;
    }
    movement.clear_files(w);
    movement
        .contact
        .resolve(&movement.frame, &mut movement.velocities, |_| None);
    assert!(
        movement
            .velocities
            .get(&(front as i32))
            .is_some_and(|v| v.x < 0),
        "{:?}",
        movement.velocities
    );
    for &unit in &crowd {
        let a = movement.frame.get(unit as i32).unwrap();
        let end = |id: i32| {
            let p = movement.frame.get(id).unwrap().position();
            let Some(v) = movement.velocities.get(&id) else {
                return p;
            };
            Vec2i {
                x: p.x + v.x,
                y: p.y + v.y,
            }
        };
        let p = end(a.id);
        let profile = movement.movers[movement.frame.index(a.id).unwrap()].profile;
        assert!(clear_sweep(&w.nav, &a.position(), &p, profile));
        let (dx, dy) = (p.x - a.x, p.y - a.y);
        assert!(dot(dx, dy, dx, dy) <= i64::from(a.speed).pow(2));
        for &other in crowd.iter().filter(|&&id| id != unit) {
            let b = movement.frame.get(other as i32).unwrap();
            let q = end(b.id);
            let (dx, dy) = (p.x - q.x, p.y - q.y);
            assert!(dot(dx, dy, dx, dy) >= i64::from(a.radius + b.radius).pow(2));
        }
    }
}

#[test]
fn a_packed_bridge_line_may_face_out_but_a_crossing_must_continue() {
    use super::super::recovery::reached_slot;
    use crate::nav::{MarchGroup, MarchOrder};
    for (deck, travel, facing, gap, front_deck, attack, leaves, done) in [
        (true, 70, true, 610, true, false, false, true),
        (false, 70, true, 610, true, false, false, false),
        (true, 30, true, 610, true, false, false, false),
        (true, 70, false, 610, true, false, false, false),
        (true, 70, true, 1050, true, false, false, false),
        (true, 70, true, 610, false, false, false, false),
        (true, 70, true, 610, true, true, false, false),
        (true, 70, true, 610, true, false, true, false),
    ] {
        let mut engine = arena();
        let w = engine.world_mut();
        if deck {
            w.nav.stamp_bridge(7, 6, 3, 3, 1);
        }
        if deck && !front_deck {
            w.nav.stamp_bridge(8, 7, 1, 1, -1);
        }
        let id = put(w, "spearman", 8500, 8110, Some((8500, 6010)));
        let peer = put(w, "spearman", 8500, 8110 - gap, None);
        let goal = Vec2i { x: 8500, y: 6010 };
        w.entities.get_mut(peer).unwrap().facing_milli_deg = 270000;
        let mut m = MovementSystem::default();
        m.collect(w, &mut |_| {});
        let p = m
            .movers
            .iter()
            .find(|b| b.a.id == id as i32)
            .unwrap()
            .profile;
        let group = Arc::new(MarchGroup {
            id: 2,
            size: 12,
            target: goal.clone(),
            facing: Vec2i { x: 0, y: -1000 },
            arrival_facing_milli_deg: facing.then_some(270000),
            attack_move: attack,
        });
        for key in [id, peer] {
            m.march.orders.insert(
                key,
                MarchOrder {
                    serial: 4,
                    group: group.clone(),
                    profile: p,
                    goal: goal.clone(),
                    shared: false,
                    revision: w.nav.revision,
                    after_passage: None,
                },
            );
        }
        let e = w.entities.get_mut(id).unwrap();
        e.replace_waypoints(vec![goal]);
        if leaves {
            e.waypoints.push(Vec2i { x: 8500, y: 3500 });
        }
        w.tick = travel;
        let state = m.memory.get_mut(&id).unwrap();
        state.attempts = 5;
        assert_eq!(
            reached_slot(
                w,
                w.entities.get(id).unwrap(),
                &m.march,
                &m.spatial,
                p,
                state,
                2100 * 2100
            ),
            done
        );
    }
}
