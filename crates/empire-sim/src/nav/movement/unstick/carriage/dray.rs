//! A wall placed against a file of haulers can clip one shoulder. Static
//! route recovery will not unclog two of them aiming at the same exit.
//! A neighbour may request a short move *along* the wall in that case.
use super::super::{Action, Vec2i, World, dot};
use crate::{
    engine::Entity,
    math::{MILLI_TILE, milli_to_tile},
    nav::{NavGrid, TravelProfile, clearance::Sweep},
};
use empire_contracts::generated::ResidentState;

pub(super) fn pinned(w: &World, e: &Entity) -> bool {
    e.action == Action::Idle
        && e.carry_amount > 0
        && e.waypoints.is_empty()
        && e.command_queue.is_empty()
        && e.attack_move_target.is_none()
        && w.residents.as_ref().is_some_and(|city| {
            city.reserved_workplace(e.id).is_some()
                && city.entity_view(e.id).resident_state == Some(ResidentState::Hauling)
        })
}

// A normal full-hull sweep from an already intersecting start always
// fails. Do not ignore any blocker or allow a deeper intersection. A
// non-negative derivative at t=0 suffices by convexity of distance².
pub(super) fn separates(nav: &NavGrid, a: &Vec2i, b: &Vec2i, p: TravelProfile<'_>) -> bool {
    let tx = milli_to_tile(a.x);
    let ty = milli_to_tile(a.y);
    if !nav.is_walkable(tx, ty, p.mask, p.team, None)
        || !nav.is_walkable(milli_to_tile(b.x), milli_to_tile(b.y), p.mask, p.team, None)
        || nav.segment_touches_bridge_railing(a, b)
    {
        return false;
    }
    let sweep = Sweep::new(a, b, p.radius);
    let mut separating = false;
    for y in milli_to_tile(a.y.min(b.y) - p.radius)..=milli_to_tile(a.y.max(b.y) + p.radius) {
        for x in milli_to_tile(a.x.min(b.x) - p.radius)..=milli_to_tile(a.x.max(b.x) + p.radius) {
            if nav.is_walkable(x, y, p.mask, p.team, None) || sweep.clears_tile(x, y) {
                continue;
            }
            let dx = a.x - a.x.clamp(x * MILLI_TILE, (x + 1) * MILLI_TILE);
            let dy = a.y - a.y.clamp(y * MILLI_TILE, (y + 1) * MILLI_TILE);
            // Treat adjacent squares on an uninterrupted face as one wall.
            // A tangent crosses the seam, but never approaches the face.
            if (dx != 0
                && !nav.is_walkable(x, ty, p.mask, p.team, None)
                && i64::from(dx) * i64::from(b.x - a.x) >= 0)
                || (dy != 0
                    && !nav.is_walkable(tx, y, p.mask, p.team, None)
                    && i64::from(dy) * i64::from(b.y - a.y) >= 0)
            {
                separating = true;
                continue;
            }
            if dot(dx, dy, dx, dy) >= i64::from(p.radius).pow(2)
                || dot(dx, dy, b.x - a.x, b.y - a.y) < 0
            {
                return false;
            }
            separating = true;
        }
    }
    separating
}

#[test]
fn a_clipped_shoulder_can_slide_over_a_seam_but_not_into_a_new_face() {
    use crate::nav::{LAND, movement::unstick::tests::arena};
    let mut game = arena();
    let nav = &mut game.world_mut().nav;
    let p = TravelProfile {
        mask: LAND,
        team: None,
        radius: 300,
        excluded_tiles: None,
    };
    nav.stamp_obstacle(6, 6, 1, 2, 1, None);
    let pos = |x, y| Vec2i { x, y };
    let a = pos(7271, 6994);
    assert!(separates(nav, &a, &pos(7271, 7030), p));
    assert!(separates(nav, &a, &pos(7299, 7030), p));
    assert!(!separates(nav, &a, &pos(7260, 7030), p));
    let b = pos(7271, 7681);
    nav.stamp_obstacle(7, 8, 1, 1, 1, None);
    assert!(!separates(nav, &b, &pos(7272, 7715), p));
    assert!(!separates(nav, &pos(7399, 6994), &pos(7280, 7003), p));
}
