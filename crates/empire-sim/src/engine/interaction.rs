use super::{
    Entity, World,
    transport::{at, distance, profile},
};
use crate::{economy::compute_interact_reach, nav::plan_route};
use empire_contracts::generated::Vec2i;
fn bounds(w: &World, target: &Entity) -> Option<(i32, i32, i32, i32)> {
    let (x, y) = target.tile_x.zip(target.tile_y)?;
    let d = &w.get_def_for_entity(target).footprint;
    let width = target.footprint_tiles_x.or(d.tiles_x).unwrap_or(1);
    let height = target.footprint_tiles_y.or(d.tiles_y).unwrap_or(1);
    Some((x, y, x + width, y + height))
}

fn face(w: &World, target: &Entity, from: &Vec2i) -> Vec2i {
    let Some((tx, ty, max_x, max_y)) = bounds(w, target) else {
        return at(target);
    };
    Vec2i {
        x: from.x.clamp(tx * 1000 - 1, max_x * 1000),
        y: from.y.clamp(ty * 1000 - 1, max_y * 1000),
    }
}
pub fn can_interact(w: &World, actor: &Entity, target: &Entity) -> bool {
    let src = at(actor);
    let reach = compute_interact_reach(w.get_def_for_entity(target), 280);
    let p = profile(w, actor);
    distance(&src, &at(target)) <= i64::from(reach).pow(2)
        && w.nav
            .can_travel(&src, &face(w, target, &src), p.mask, p.team, None)
}
pub fn interaction_path(w: &World, actor: &Entity, target: &Entity) -> Vec<Vec2i> {
    let src = at(actor);
    let dest = at(target);
    let p = profile(w, actor);
    let d = w.get_def_for_entity(target);
    let Some((tx, ty, max_x, max_y)) = bounds(w, target) else {
        return plan_route(&w.nav, &src, &dest, p, None);
    };
    // The trade cart can stop at the street, but a repair crew must be
    // able to touch one of the shops. Use the same dock as construction.
    let size = (max_x - tx, max_y - ty);
    if actor.action == empire_contracts::generated::EntityActionState::Repairing
        && super::plots::open(&d.footprint, size)
    {
        return crate::nav::frontage::direct(&w.nav, &src, &dest, size, &d.footprint, p);
    }
    interaction_faces(w, actor, target, (tx, ty, max_x, max_y))
        .into_iter()
        .map(|q| plan_route(&w.nav, &src, &q, p, None))
        .find(|r| !r.is_empty())
        .unwrap_or_default()
}

/// Another legal unloading place on the same market, never a remote payment.
pub(crate) fn trade_faces(w: &World, actor: &Entity) -> Vec<Vec2i> {
    let market = if actor.trade_leg.as_deref() == Some("to_home") {
        actor.trade_home_market_id
    } else {
        actor.trade_remote_market_id
    };
    let Some(target) = market.and_then(|id| w.entities.get(id)) else {
        return Vec::new();
    };
    let Some(rect) = bounds(w, target) else {
        return Vec::new();
    };
    interaction_faces(w, actor, target, rect)
}

fn interaction_faces(
    w: &World,
    actor: &Entity,
    target: &Entity,
    (tx, ty, max_x, max_y): (i32, i32, i32, i32),
) -> Vec<Vec2i> {
    let p = profile(w, actor);
    let src = at(actor);
    let dest = at(target);
    let reach = i64::from(compute_interact_reach(w.get_def_for_entity(target), 280)).pow(2);
    let mut faces = Vec::new();
    for y in ty - 1..=max_y {
        for x in tx - 1..=max_x {
            if x != tx - 1 && x != max_x && y != ty - 1 && y != max_y {
                continue;
            }
            let q = Vec2i {
                x: x * 1000 + 500,
                y: y * 1000 + 500,
            };
            if w.nav.is_walkable(x, y, p.mask, p.team, None)
                && distance(&q, &dest) <= reach
                && w.nav
                    .can_travel(&q, &face(w, target, &q), p.mask, p.team, None)
            {
                faces.push(q)
            }
        }
    }
    faces.sort_by_key(|q| (distance(&src, q), q.y, q.x));
    faces
}
