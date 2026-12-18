use super::*;
use crate::{
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, OrderKind, QueuedOrder},
    nav::work::sq,
};
use empire_contracts::{
    generated::{RulesetId, SimCommand},
    map::MapEntityPlacement,
};
use std::sync::Arc;

// One street lane between the butcher on the right and a pasture on
// the lower left. The last two walls narrow an already staffed street.
fn corner(pinned: (i32, i32), helper: (i32, i32)) -> (Engine, u32, u32) {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.player_starts.clear();
    config.map.placements.clear();
    config.players[0].civ_id = "steppe_khanate".into();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.add_system(EconomySystem::default());
    let mut put = |kind: &str, tile_x, tile_y| {
        engine
            .world_mut()
            .spawn_entity_at_tile(
                &MapEntityPlacement {
                    def_id: kind.into(),
                    owner_id: 0,
                    tile_x,
                    tile_y,
                    facing_milli_deg: 0,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                },
                true,
            )
            .unwrap()
    };
    let yard = put("steppe_pasture", 12, 20);
    let shop = put("steppe_slaughter_site", 15, 19);
    let cook = put("villager", 17, 19);
    let shepherd = put("villager", 12, 19);
    engine.step(&[]);
    let w = engine.world_mut();
    let city = w.residents.as_ref().unwrap();
    assert_eq!(city.reserved_workplace(cook), Some(shop));
    assert_eq!(city.reserved_workplace(shepherd), Some(yard));
    for (id, pos) in [(cook, pinned), (shepherd, helper)] {
        let e = w.entities.get_mut(id).unwrap();
        (e.x, e.y) = pos;
    }
    w.nav.stamp_obstacle(12, 18, 2, 2, 1, None);
    w.nav.stamp_obstacle(14, 17, 2, 2, 1, None);
    (engine, cook, shepherd)
}

fn leave_post(id: u32, goal: &Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![id],
        target: goal.clone(),
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

#[test]
fn a_move_issued_during_an_exit_still_gets_room_and_resumes_its_route() {
    let (mut engine, cook, _) = corner((14820, 19061), (14674, 19637));
    let w = engine.world_mut();
    let mut m = MovementSystem::default();
    w.tick += 1;
    m.step(w, &mut |_| {});
    assert!(m.memory[&cook].exit.is_some());
    let goal = Vec2i { x: 14500, y: 22500 };
    assert!(m.handle_command(w, &leave_post(cook, &goal)));
    let worker = w.entities.get(cook).unwrap();
    assert_eq!(worker.action, Action::Moving);
    assert!(worker.waypoints.is_empty(), "the starting hull is clipped");
    for _ in 0..160 {
        w.tick += 1;
        m.step(w, &mut |_| {});
        if m.memory[&cook].exit.is_none() {
            break;
        }
    }
    assert!(m.memory[&cook].exit.is_none(), "the helper never yielded");
    let worker = w.entities.get(cook).unwrap();
    assert_eq!(worker.march_goal.as_ref(), Some(&goal));
    assert_eq!(worker.waypoints.last(), Some(&goal));
}

#[test]
fn an_assigned_worker_keeps_a_move_through_the_economy_and_exit_phases() {
    let (mut engine, cook, _) = corner((14767, 19098), (14320, 19465));
    engine.add_system(MovementSystem::default());
    let goal = Vec2i { x: 14500, y: 22500 };
    engine.step(&[leave_post(cook, &goal)]);
    for _ in 0..160 {
        let worker = engine.world().entities.get(cook).unwrap();
        assert_eq!(worker.action, Action::Moving, "the old dock took over");
        assert_eq!(worker.march_goal.as_ref(), Some(&goal));
        if worker.waypoints.last() == Some(&goal) {
            return;
        }
        engine.step(&[]);
    }
    panic!("the assigned worker never acquired its requested route");
}

#[test]
fn an_arrived_order_does_not_disable_the_return_to_work() {
    // Same street, with no one in the way: a completed march still has
    // a formation goal but must no longer suppress the resident's job.
    let (mut engine, cook, _) = corner((14500, 19600), (13000, 22350));
    engine.add_system(MovementSystem::default());
    let goal = Vec2i { x: 14500, y: 22500 };
    engine.step(&[leave_post(cook, &goal)]);
    for _ in 0..100 {
        let worker = engine.world().entities.get(cook).unwrap();
        if worker.action == Action::Idle {
            break;
        }
        engine.step(&[]);
    }
    let worker = engine.world().entities.get(cook).unwrap();
    assert_eq!(worker.action, Action::Idle);
    assert!(worker.y > 22000, "the move must reach the far end");
    engine.step(&[]);
    let worker = engine.world().entities.get(cook).unwrap();
    assert_eq!(worker.action, Action::Moving);
    assert!(worker.march_goal.is_none(), "autonomous delivery resumed");
    assert!(worker.waypoints.last().is_some_and(|at| at.y < 22000));
}

#[test]
fn both_corners_clear_by_a_short_step_towards_the_existing_post() {
    // Two T27 saved pairs, translated to the same lane in a small fixture.
    for (cook, shepherd) in [
        ((14820, 19061), (14674, 19637)),
        ((14767, 19098), (14320, 19465)),
    ] {
        let (mut engine, a, b) = corner(cook, shepherd);
        let w = engine.world_mut();
        let mut m = MovementSystem::default();
        let mut y = shepherd.1;
        for _ in 0..160 {
            w.tick += 1;
            m.step(w, &mut |_| {});
            let worker = &m.movers[m.frame.index(b as i32).unwrap()];
            let e = w.entities.get(b).unwrap();
            assert_eq!(e.x, shepherd.0);
            assert!((0..=56).contains(&(e.y - y)));
            let end = Vec2i { x: e.x, y: e.y };
            assert!(clear_sweep(
                &w.nav,
                &Vec2i { x: e.x, y },
                &end,
                worker.profile
            ));
            y = e.y;
            let other = w.entities.get(a).unwrap();
            assert!(
                sq(
                    &Vec2i {
                        x: other.x,
                        y: other.y
                    },
                    &end
                ) >= 560_i128.pow(2)
            );
        }
        assert!(y > shepherd.1 && y - shepherd.1 <= 560);
        assert!(m.memory[&a].exit.is_none());
        for id in [a, b] {
            let body = &m.movers[m.frame.index(id as i32).unwrap()];
            let pos = body.a.position();
            assert!(clear_sweep(&w.nav, &pos, &pos, body.profile));
        }
    }
}

#[test]
fn queued_work_combat_cargo_and_walls_all_veto_a_nudge() {
    let (mut engine, a, b) = corner((14820, 19061), (14674, 19637));
    let w = engine.world_mut();
    let mut m = MovementSystem::default();
    m.collect(w, &mut |_| {});
    m.frame.rebuild(m.movers.iter().map(|b| b.a));
    m.stalled.insert(a as i32);
    let check = |m: &mut MovementSystem, w: &World| {
        m.release_doorways(w);
        assert!(!m.velocities.contains_key(&(b as i32)));
    };
    w.entities
        .get_mut(b)
        .unwrap()
        .command_queue
        .push(QueuedOrder::Target {
            kind: OrderKind::Repair,
            target_id: a,
        });
    check(&mut m, w);
    let helper = w.entities.get_mut(b).unwrap();
    assert_eq!(helper.command_queue.len(), 1);
    helper.command_queue.clear();
    helper.last_combat_tick = Some(w.tick as i32);
    check(&mut m, w);
    let helper = w.entities.get_mut(b).unwrap();
    helper.last_combat_tick = None;
    helper.carry_amount = 10;
    check(&mut m, w);
    w.entities.get_mut(b).unwrap().carry_amount = 0;
    m.release_doorways(w);
    assert!(m.velocities.remove(&(b as i32)).is_some());
    w.nav.stamp_obstacle(14, 20, 1, 1, 1, None);
    w.entities.get_mut(b).unwrap().y = 19675;
    m.collect(w, &mut |_| {});
    m.frame.rebuild(m.movers.iter().map(|b| b.a));
    check(&mut m, w);
}
