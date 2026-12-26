// Simultaneous deployments are spaced at issue time. A different squad can
// still park across our slot later (or already own it in a saved battle).
// Accept the tangent, not a permanently marching soldier in a clear field.
use super::*;
use crate::nav::{MarchOrder, MotionGrid};

#[test]
fn arrival_checks_match_floor_distance_at_the_fractional_edge() {
    for limit in [-1, 0, 1, 18, 24, 320, 2500, 18_000, i32::MAX] {
        for x in [0, 1, limit, limit.saturating_add(1), i32::MIN] {
            for y in [0, 1, 3, limit, i32::MAX] {
                assert_eq!(
                    within_milli(dist_sq_big_int(0, 0, x, y), limit),
                    dist_milli(0, 0, x, y) <= i64::from(limit)
                );
            }
        }
    }
}

// The previous score used min(floor(distance) - diameter). With integral
// diameters a squared comparison can reject a losing turn without any roots.
pub(super) fn turn_space(
    frame: &AgentFrame,
    neighbors: &[i32],
    a: &OrcaAgent,
    point: &Vec2i,
    mut space: i64,
    required: i64,
) -> Option<i64> {
    if required > space {
        return None;
    }
    for &id in neighbors {
        let Some(b) = frame.get(id) else { continue };
        if b.id == a.id || b.layer != a.layer {
            continue;
        }
        let diameter = i64::from(a.radius + b.radius);
        let d2 = dist_sq_big_int(point.x, point.y, b.x, b.y);
        if d2 < i128::from(diameter + required).pow(2) {
            return None;
        }
        if d2 < i128::from(diameter + space).pow(2) {
            space = d2.isqrt() as i64 - diameter;
        }
    }
    Some(space)
}

#[test]
fn bounded_turn_space_matches_a_full_neighbor_minimum_in_both_directions() {
    let agent = |id, x, y, radius, layer| OrcaAgent {
        id,
        x,
        y,
        radius,
        layer: Some(layer),
        speed: 80,
        moving: true,
        vx: 0,
        vy: 0,
    };
    let a = agent(1, 0, 0, 280, 0);
    let mut frame = AgentFrame::default();
    frame.rebuild([
        a,
        agent(2, 600, 0, 320, 0),
        agent(3, 1100, 900, 200, 0),
        agent(4, -4300, 300, 400, 0),
        agent(5, 0, 0, 1000, 1),
    ]);
    for ids in [[1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1]] {
        for x in [-6000, -1200, -1, 0, 1, 600, 1240, 3200] {
            for y in [-751, 0, 300, 751] {
                let p = Vec2i { x, y };
                let reference = ids
                    .iter()
                    .filter_map(|&id| frame.get(id))
                    .filter(|b| b.id != a.id && b.layer == a.layer)
                    .map(|b| dist_milli(x, y, b.x, b.y) - i64::from(a.radius + b.radius))
                    .fold(2100, i64::min);
                for required in [
                    0,
                    1,
                    100,
                    2100,
                    2101,
                    reference.max(0),
                    (reference + 1).max(0),
                ] {
                    assert_eq!(
                        turn_space(&frame, &ids, &a, &p, 2100, required),
                        (reference >= required).then_some(reference)
                    );
                }
            }
        }
    }
}

pub(super) fn at_occupied_slot(
    world: &World,
    e: &Entity,
    order: &MarchOrder,
    spatial: &MotionGrid,
    p: TravelProfile<'_>,
    squared: i128,
) -> bool {
    if !within_milli(squared, (p.radius + 100).min(480))
        || order.group.attack_move
        || e.attack_move_target.is_some()
        || order.after_passage.is_some()
        || e.waypoints.as_slice() != std::slice::from_ref(&order.goal)
        || !clear_sweep(&world.nav, &position(e), &order.goal, p)
    {
        return false;
    }
    let goal = &order.goal;
    spatial
        .query_radius(e.x, e.y, 2 * p.radius + 800)
        .into_iter()
        .any(|id| {
            let Some(peer) = world.entities.get(id as u32) else {
                return false;
            };
            if peer.owner_id != e.owner_id
                || peer.hp <= 0
                || peer.action != Action::Idle
                || !peer.waypoints.is_empty()
                || !peer.command_queue.is_empty()
                || peer.garrisoned_in_id.is_some()
                || peer.tile_x.is_some()
            {
                return false;
            }
            let radius = world
                .get_def_for_entity(peer)
                .footprint
                .radius_milli
                .unwrap_or(300);
            let tangent = i64::from(p.radius + radius);
            let gap = dist_milli(e.x, e.y, peer.x, peer.y);
            // Close contact, free of penetration, and a slot materially INSIDE
            // the resting soldier's exclusion disc. A mere neighbour never counts.
            gap >= tangent - 8
                && gap <= tangent + 64
                && dist_milli(goal.x, goal.y, peer.x, peer.y) <= tangent - 64
        })
}
