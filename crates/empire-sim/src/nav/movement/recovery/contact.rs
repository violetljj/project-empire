// Simultaneous deployments are spaced at issue time. A different squad can
// still park across our slot later (or already own it in a saved battle).
// Accept the tangent, not a permanently marching soldier in a clear field.
use super::*;
use crate::nav::{MarchOrder, MotionGrid};

pub(super) fn at_occupied_slot(
    world: &World,
    e: &Entity,
    order: &MarchOrder,
    spatial: &MotionGrid,
    p: TravelProfile<'_>,
    distance: i64,
) -> bool {
    if distance > i64::from((p.radius + 100).min(480))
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
