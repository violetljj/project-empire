use std::collections::BTreeSet;

use empire_contracts::generated::{EntityActionState as Action, EntityDefFootprintShape, Vec2i};

use super::jobs::{Crews, position, siege_path, work_path, work_target};
use super::state::Motion;
use crate::engine::{Entity, World};
use crate::math::dist_milli;
use crate::nav::{
    AgentFrame, MarchPlanner, NavGrid, OrcaAgent, ParkedPath, ParkedQuery, TravelProfile,
    clear_shortcut, clear_sweep, find_clearance_path, toward,
};

const TURNS: [(i32, i32); 6] = [
    (707, 707),
    (707, -707),
    (0, 1000),
    (0, -1000),
    (-707, 707),
    (-707, -707),
];

pub(super) type ParkedRadii = Vec<((Option<i32>, bool), i32)>;

pub(super) struct Recovery<'a> {
    pub frame: &'a AgentFrame,
    pub stalled: &'a BTreeSet<i32>,
    pub crews: &'a Crews,
    pub parked: &'a mut ParkedPath,
    pub radii: &'a mut ParkedRadii,
    pub march: &'a MarchPlanner,
}

impl Recovery<'_> {
    pub fn recover(
        &mut self,
        world: &mut World,
        a: &OrcaAgent,
        state: &mut Motion,
        p: TravelProfile<'_>,
        neighbors: &mut Vec<i32>,
    ) {
        state.since = world.tick;
        state.attempts += 1;
        state.escape = None;
        let id = a.id as u32;
        let Some(e) = world.entities.get(id) else {
            return;
        };
        let Some(end) = e.waypoints.last().cloned() else {
            return;
        };
        let from = position(e);
        let mut direct = None;
        if e.waypoints.len() > 1
            && self.march.orders.contains_key(&id)
            && !state.engaged
            && *direct.get_or_insert_with(|| clear_shortcut(&world.nav, &from, &end, p))
            && let Some(e) = world.entities.get_mut(id)
        {
            let target = state.target(e);
            e.replace_waypoints(vec![end.clone()]);
            state.bind_target(e, target);
            state.docking = false;
        }
        let Some(e) = world.entities.get(id) else {
            return;
        };
        let Some(head) = e.waypoints.first().cloned() else {
            return;
        };
        let delta = toward(&from, &head, 18_000);
        let local = Vec2i {
            x: from.x + delta.x,
            y: from.y + delta.y,
        };
        let mut replacement = Vec::new();
        if dist_milli(from.x, from.y, end.x, end.y) <= 4200
            && state.attempts % 3 == 2
            && let Some(target) = state.job_id.and_then(|id| world.entities.get(id))
        {
            // Only repairs at a covered market register a movement job.
            if work_target(e) == Some(target.id) || e.action == Action::Repairing {
                replacement = work_path(
                    world,
                    &self.frame.spatial,
                    self.crews,
                    e,
                    target,
                    p,
                    state.attempts as usize,
                );
            } else if world.get_def_for_entity(target).footprint.shape
                == EntityDefFootprintShape::Grid
                && world.get_def_for_entity(e).combat.is_some()
            {
                replacement =
                    siege_path(world, &self.frame.spatial, self.crews, e, target, p, true);
            }
        }
        if replacement.is_empty()
            && state.attempts.is_multiple_of(3)
            && !*direct.get_or_insert_with(|| clear_shortcut(&world.nav, &from, &end, p))
        {
            replacement = find_clearance_path(&world.nav, &from, &end, p, None);
        }
        if !replacement.is_empty() {
            if let Some(e) = world.entities.get_mut(id) {
                e.replace_waypoints(replacement);
            }
            state.docking = false;
            state.parked_failures = 0;
        } else {
            let include_stalled = e.waypoints.len() == 1 || state.attempts >= 2;
            let skip_fine =
                state.parked_failures >= 3 && !(state.parked_failures + 1).is_multiple_of(8);
            let largest_radius = self.largest_parked_radius(a, include_stalled);
            let stalled = |id| self.stalled.contains(&id);
            let query = ParkedQuery {
                include_stalled,
                skip_fine_on_exhaustion: skip_fine,
                largest_radius,
            };
            let (detour, blocked) = self
                .parked
                .around(&world.nav, a, &local, p, self.frame, query, stalled);
            if detour.is_empty() {
                state.parked_failures = if blocked {
                    state.parked_failures + 1
                } else {
                    0
                };
                state.escape = self.bypass(&world.nav, a, &head, p, state, neighbors);
            } else {
                state.parked_failures = 0;
                if let Some(e) = world.entities.get_mut(id) {
                    if e.waypoints.len() == 1 && local == head {
                        state.bind_target(e, None);
                    }
                    e.waypoints.splice(0..usize::from(local == head), detour);
                }
                state.docking = true;
            }
        }
        if let Some(e) = world.entities.get(id) {
            state.route = Some(e.waypoints_revision);
            state.observe_head(e, false);
            state.checkpoint_now(e);
        }
    }

    /// The agent frame and stalled set stay fixed for this entire steering pass.
    fn largest_parked_radius(&mut self, a: &OrcaAgent, include_stalled: bool) -> i32 {
        let key = (a.layer, include_stalled);
        if let Some((_, radius)) = self.radii.iter().find(|(cached, _)| *cached == key) {
            return *radius;
        }
        let radius = ParkedQuery::for_frame(
            self.frame,
            a,
            include_stalled,
            |id| self.stalled.contains(&id),
            false,
        )
        .largest_radius;
        self.radii.push((key, radius));
        radius
    }

    fn bypass(
        &self,
        nav: &NavGrid,
        a: &OrcaAgent,
        target: &Vec2i,
        p: TravelProfile<'_>,
        state: &mut Motion,
        neighbors: &mut Vec<i32>,
    ) -> Option<Vec2i> {
        let from = a.position();
        let axis = toward(&from, target, 1000);
        if axis.x == 0 && axis.y == 0 {
            return None;
        }
        let reach = (3 * p.radius).max(1050);
        self.frame
            .spatial
            .query_radius_into(a.x, a.y, 2 * reach, neighbors);
        let (mut best, mut score, mut side) = (None, i64::MIN, state.side.unwrap_or(1));
        for (forward, lateral) in TURNS {
            let point = Vec2i {
                x: a.x
                    + ((i64::from(axis.x) * i64::from(forward)
                        - i64::from(axis.y) * i64::from(lateral))
                        * i64::from(reach)
                        / 1_000_000) as i32,
                y: a.y
                    + ((i64::from(axis.y) * i64::from(forward)
                        + i64::from(axis.x) * i64::from(lateral))
                        * i64::from(reach)
                        / 1_000_000) as i32,
            };
            if !clear_sweep(nav, &from, &point, p) {
                continue;
            }
            let space = neighbors
                .iter()
                .filter_map(|&id| self.frame.get(id))
                .filter(|b| b.id != a.id && b.layer == a.layer)
                .map(|b| dist_milli(point.x, point.y, b.x, b.y) - i64::from(a.radius + b.radius))
                .fold(i64::from(2 * reach), i64::min);
            let next_side = lateral.signum();
            let rank = space
                + i64::from(
                    forward / 3
                        + if state.side == Some(next_side) {
                            p.radius
                        } else {
                            0
                        },
                );
            if space >= 0 && rank > score {
                (best, score, side) = (Some(point), rank, next_side);
            }
        }
        if best.is_some() {
            state.side = Some(side);
        }
        best
    }
}

pub(super) fn reached_slot(
    world: &World,
    e: &Entity,
    march: &MarchPlanner,
    spatial: &crate::nav::SpatialHashGrid,
    p: TravelProfile<'_>,
    state: &Motion,
    distance: i64,
) -> bool {
    let Some(order) = march.orders.get(&e.id) else {
        return false;
    };
    let blocked_rank = state.attempts >= 2;
    let reach = if blocked_rank {
        4 * p.radius + 480
    } else {
        2 * p.radius + 160
    };
    if e.action != Action::Moving
        || state.engaged
        || order.group.size < 2
        || e.target_entity_id.is_some()
        || distance > i64::from(reach)
        || !blocked_rank && world.tick - state.since < 6
    {
        return false;
    }
    if distance <= i64::from((p.radius / 2).min(160)) {
        return true;
    }
    if clear_sweep(
        &world.nav,
        &order.goal,
        &order.goal,
        TravelProfile {
            radius: p.radius + 650,
            ..p
        },
    ) || !clear_sweep(&world.nav, &position(e), &order.goal, p)
    {
        return false;
    }
    for id in spatial.query_radius(e.x, e.y, 2 * p.radius + 800) {
        let Some(peer) = world.entities.get(id as u32) else {
            continue;
        };
        if peer.action != Action::Idle
            || march
                .orders
                .get(&peer.id)
                .is_none_or(|o| o.group.id != order.group.id)
        {
            continue;
        }
        let limit = i64::from(
            p.radius
                + world
                    .get_def_for_entity(peer)
                    .footprint
                    .radius_milli
                    .unwrap_or(300)
                + 120,
        );
        let (dx, dy) = (i64::from(peer.x - e.x), i64::from(peer.y - e.y));
        if dx * dx + dy * dy <= limit * limit
            && dx * i64::from(order.goal.x - e.x) + dy * i64::from(order.goal.y - e.y) > 0
        {
            return true;
        }
    }
    false
}
