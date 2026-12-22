//! Local intentions and placement advice. Pathfinding remains authoritative in
//! the simulation; the renderer must not receive a map of undiscovered walls.
mod ground;
mod ore;
mod plot;

#[cfg(test)]
mod tests;

use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState, Vec2i};
use empire_sim::engine::{PlayerView, QueuedOrder, World};
use glam::Vec2;

pub use ground::{Access, KnownGround};
pub use ore::{OreQuote, ore_quote, selected_ore};
pub use plot::{PlotAccess, plot_access};

use crate::runner::WorldView;

#[derive(Clone, Debug, Default, PartialEq)]
pub struct UnitRoute {
    /// The first pin refers to a known leg in progress, not just the queue.
    pub has_current: bool,
    /// Ground orders, in tiles. Never connect across a command that targets
    /// an entity: it can enter the fog before this order reaches the front.
    pub points: Vec<Vec2>,
    /// Full number of orders queued after the current one, including targets.
    pub queued: usize,
    /// Only a queued ground destination is safe to publish as the final pin.
    pub tail: Option<Vec2>,
}

fn tiles(point: &Vec2i) -> Vec2 {
    Vec2::new(point.x as f32, point.y as f32) / 1000.
}

pub(crate) fn project(
    world: &World,
    player: Option<&PlayerView>,
    routes: &mut BTreeMap<u32, UnitRoute>,
) {
    routes.clear();
    let Some(view) = player.filter(|view| view.tick == world.tick) else {
        return;
    };
    for unit in view
        .own_entities
        .iter()
        .filter(|e| e.queued_waypoints || e.action == EntityActionState::Moving)
    {
        let Some(actor) = world.entities.get(unit.id) else {
            continue;
        };
        if actor.owner_id != view.player_id
            || actor.garrisoned_in_id.is_some()
            || actor.hp <= 0
            || actor.action == EntityActionState::Dead
        {
            continue;
        }
        let ground = |order: &QueuedOrder| match order {
            QueuedOrder::Move { target, .. } => Some(tiles(target)),
            QueuedOrder::Target { .. } => None,
        };
        let mut route = UnitRoute {
            queued: actor.command_queue.len(),
            tail: actor.command_queue.last().and_then(ground),
            ..Default::default()
        };
        // Do not publish the pathfinder's waypoints or an adjusted slot on
        // unexplored terrain, nor the current destination of a pursuit.
        if actor.target_entity_id.is_none()
            && actor.guard_target_id.is_none()
            && actor.gather_target_id.is_none()
            && let Some(next) = actor
                .attack_move_target
                .as_ref()
                .or(actor.march_goal.as_ref())
            && view.is_visible(next.x.div_euclid(1000), next.y.div_euclid(1000))
        {
            route.has_current = true;
            route.points.push(tiles(next));
        }
        // These targets were set explicitly by this seat. Up to eight
        // steps fit along a readable dotted line; the count is not clipped.
        route
            .points
            .extend(actor.command_queue.iter().take(8).map_while(ground));
        if route.queued != 0 || !route.points.is_empty() {
            routes.insert(actor.id, route);
        }
    }
}

/// Run the same rank and spacing plan as a drawn-line order, without
/// promising that any particular slot will survive navigation repairs.
pub fn line_slots(view: &WorldView, selected: &[u32], start: Vec2, end: Vec2) -> Vec<(u32, Vec2)> {
    use super::{BattlefieldContext, Selection, frame::Frame, picking::milli, targeting};
    use empire_sim::nav::{FormationMember, plan_drawn_line_spaced};

    let context = BattlefieldContext::default();
    let frame = Frame::new(view, &context);
    let mut selection = Selection::default();
    selection.ids.extend(selected.iter().copied());
    let mut spacing = None;
    let members: Vec<_> = targeting::formation_members(&frame, &selection)
        .into_iter()
        .filter_map(|id| {
            let actor = frame.by_id(id)?;
            let def = actor.def?;
            def.locomotion.as_ref()?;
            if actor.view.regiment_id.is_some()
                && let Some((rules, kind)) = view.regiment_rules.as_deref().zip(def.archetype)
            {
                spacing = spacing.max(Some(rules.profile(kind).spacing_milli));
            }
            Some(FormationMember {
                id: i32::try_from(id).ok()?,
                x: actor.view.x,
                y: actor.view.y,
                rank: def.formation_rank,
                radius: def.footprint.radius_milli.unwrap_or(300),
            })
        })
        .collect();
    let point = |p: Vec2| milli(glam::Vec3::new(p.x, 0., p.y));
    plan_drawn_line_spaced(
        &members,
        &point(start),
        &point(end),
        targeting::line_angle(end - start),
        spacing,
    )
    .into_iter()
    .map(|(id, slot)| (id as u32, tiles(&slot)))
    .collect()
}
