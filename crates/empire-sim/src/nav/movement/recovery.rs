use super::Stalled;

use empire_contracts::generated::{
    EntityActionState as Action, EntityDefFootprintShape, SIM_TPS, Vec2i,
};

use super::jobs::{Crews, position, siege_path, work_path, work_target};
use super::state::Motion;
use crate::engine::{Entity, World};
use crate::math::{dist_milli, dist_sq_big_int};
use crate::nav::{
    AgentFrame, MarchPlanner, NavGrid, OrcaAgent, ParkedPath, ParkedQuery, TravelProfile,
    clear_shortcut, clear_sweep, find_clearance_path, toward,
};

mod contact;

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
    pub stalled: &'a Stalled,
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
        // A trading cart isn't a Move order. It cannot ask a held rank to
        // break formation, and repeatedly solving for a corner occupied by
        // that rank can leave both legs of the route blocked indefinitely.
        // One early attempt inside the existing 12-tick recovery cadence.
        // A delivery can be blocked at a legal face long before a two-second
        // stall. Thereafter amortise retries, including the shuffling case.
        let wait = world.tick.saturating_sub(state.last_travel);
        let early = (SIM_TPS / 2..SIM_TPS).contains(&wait);
        let cart_detour = e.action == Action::Trading
            && (early || (state.attempts % 3 == 1 && (wait >= 2 * SIM_TPS || state.attempts >= 7)));
        // A blocked corner is itself a bad local goal. Occasionally try
        // rejoining a later leg instead; neither the ultimate destination
        // nor the original march order changes.
        let march_detour = e.action == Action::Moving
            && e.waypoints.len() > 1
            && !state.engaged
            && state.attempts % 6 == 2
            && wait >= 5 * SIM_TPS
            && self.march.orders.contains_key(&id)
            && e.target_entity_id.is_none()
            && e.guard_target_id.is_none()
            && !state.docking;
        let mut replacement = if world.nav.street_traffic && (cart_detour || march_detour) {
            self.rejoin_ahead(world, a, e, p, state.attempts / 3)
        } else {
            Vec::new()
        };
        if replacement.is_empty()
            && state.attempts % 3 == 2
            && let Some(target) = state.job_id.and_then(|id| world.entities.get(id))
            && dist_sq_big_int(from.x, from.y, end.x, end.y) < 4201_i128.pow(2)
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
                terrain_detour: false,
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

    // Try one bounded local route PAST the blockage. Near its destination,
    // a cart can also aim for a different legal face on the same building.
    // Neither counts as a visit. Only step_cart may change the cargo.
    fn rejoin_ahead(
        &mut self,
        w: &World,
        a: &OrcaAgent,
        unit: &Entity,
        p: TravelProfile<'_>,
        attempt: u32,
    ) -> Vec<Vec2i> {
        // Same maximum reach as a normal recovery. Two or three turns
        // may belong to the very same blocked alley (#82128).
        let mut along = None;
        for (i, q) in unit.waypoints.iter().enumerate().skip(1) {
            if !within_milli(dist_sq_big_int(a.x, a.y, q.x, q.y), 18_000) {
                break;
            }
            along = Some((i, q));
        }
        let mut faces = Vec::new();
        if unit.action == Action::Trading
            && (along.is_none() || attempt.is_multiple_of(2))
            && unit
                .waypoints
                .last()
                .is_some_and(|q| within_milli(dist_sq_big_int(a.x, a.y, q.x, q.y), 6_000))
        {
            faces = crate::engine::trade_faces(w, unit);
            faces.retain(|q| Some(q) != unit.waypoints.last());
        }
        let (goal, tail) = if !faces.is_empty() {
            let turn = if along.is_none() {
                attempt
            } else {
                attempt / 2
            };
            (&faces[turn as usize % faces.len()], unit.waypoints.len())
        } else if let Some((index, goal)) = along {
            (goal, index + 1)
        } else {
            return Vec::new();
        };
        let query = ParkedQuery {
            include_stalled: true,
            terrain_detour: true,
            skip_fine_on_exhaustion: true,
            largest_radius: self.largest_parked_radius(a, true),
        };
        let (mut path, blocked) = self
            .parked
            .around(&w.nav, a, goal, p, self.frame, query, |id| {
                self.stalled.contains(&id)
            });
        if path.is_empty() {
            if blocked || !clear_sweep(&w.nav, &position(unit), goal, p) {
                return path;
            }
            path.push(goal.clone());
        }
        path.extend_from_slice(&unit.waypoints[tail..]);
        path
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
            let next_side = lateral.signum();
            let bias = i64::from(
                forward / 3
                    + if state.side == Some(next_side) {
                        p.radius
                    } else {
                        0
                    },
            );
            // The first turn wins ties. Later turns need strictly more.
            let required = if best.is_none() {
                0
            } else {
                (score - bias + 1).max(0)
            };
            if let Some(space) = contact::turn_space(
                self.frame,
                neighbors,
                a,
                &point,
                i64::from(2 * reach),
                required,
            ) {
                (best, score, side) = (Some(point), space + bias, next_side);
            }
        }
        if best.is_some() {
            state.side = Some(side);
        }
        best
    }
}

// floor(sqrt(d²)) <= r includes the annulus up to (but not including) r + 1.
pub(super) fn within_milli(squared: i128, limit: i32) -> bool {
    limit >= 0 && squared < (i128::from(limit) + 1).pow(2)
}

pub(super) fn reached_slot(
    world: &World,
    e: &Entity,
    march: &MarchPlanner,
    spatial: &crate::nav::MotionGrid,
    p: TravelProfile<'_>,
    state: &Motion,
    squared: i128,
) -> bool {
    if e.action != Action::Moving || state.engaged || e.target_entity_id.is_some() {
        return false;
    }
    let blocked_rank = state.attempts >= 2;
    let reach = if blocked_rank {
        4 * p.radius + 480
    } else {
        2 * p.radius + 160
    };
    if !within_milli(squared, reach.max(2500)) {
        return false;
    }
    let Some(order) = march.orders.get(&e.id).filter(|o| o.group.size >= 2) else {
        return false;
    };
    if !blocked_rank && world.tick - state.since < 6 {
        return false;
    }
    if within_milli(squared, (p.radius / 2).min(160)) {
        return true;
    }
    if world.nav.street_traffic
        && blocked_rank
        && !state.docking
        && contact::at_occupied_slot(world, e, order, spatial, p, squared)
    {
        return true;
    }
    let on_deck = |x, y| {
        let tile = world
            .nav
            .index(crate::math::milli_to_tile(x), crate::math::milli_to_tile(y));
        world.nav.is_bridge_tile(tile)
    };
    // A wide line folds into ranks on a narrow bridge. If the front
    // rank has already settled, let a packed rear rank face out in place.
    // Still require contact, a clear final segment and the very same deck.
    // Never truncate a passage, an attack-move or a route off the bridge.
    let rear = !within_milli(squared, reach);
    if rear
        && !(world.nav.street_traffic
            && blocked_rank
            && within_milli(squared, 2500)
            && world.tick.saturating_sub(state.last_travel) >= 3 * SIM_TPS
            && order.group.arrival_facing_milli_deg.is_some()
            && !order.group.attack_move
            && order.after_passage.is_none()
            && e.waypoints.as_slice() == std::slice::from_ref(&order.goal)
            && (0..=6).all(|k| {
                on_deck(
                    e.x + (order.goal.x - e.x) * k / 6,
                    e.y + (order.goal.y - e.y) * k / 6,
                )
            }))
    {
        return false;
    }
    if !rear
        && clear_sweep(
            &world.nav,
            &order.goal,
            &order.goal,
            TravelProfile {
                radius: p.radius + 650,
                ..p
            },
        )
        || !clear_sweep(&world.nav, &position(e), &order.goal, p)
    {
        return false;
    }
    for id in spatial.query_radius(e.x, e.y, 2 * p.radius + 800) {
        let Some(peer) = world.entities.get(id as u32) else {
            continue;
        };
        if peer.action != Action::Idle
            || rear
                && (!on_deck(peer.x, peer.y)
                    || Some(peer.facing_milli_deg) != order.group.arrival_facing_milli_deg)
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
