//! A file trapped between a storage yard and the river cannot move in pairs:
//! the next pair of feet may already be against the second soldier's heels.
//! Ask a short chain to take one short step each; never change a route or a post.
use super::{Action, LAND, MovementSystem, Stalled, Vec2i, World, clear_sweep, dot};
use empire_contracts::generated::{CombatStance, SIM_TPS};

mod bend;
mod dray;
#[cfg(test)]
mod tests;

const LIMIT: usize = 14;
const MAX_STEP: i32 = 56;
// A previously assigned escort head can take a diagonal free_step:
// ceil(hypot(64, 64)). Unplanned cart contacts only add 30, not both.
const OTHER_REACH: i32 = 91;

// Workspace only; plans and per-depth contacts are always overwritten
// before they can be read by the next attempt.
#[derive(Default)]
pub(in crate::nav::movement) struct Relays {
    pub(super) paired: Stalled,
    assigned: Stalled,
    queue: Vec<(bool, bool, u32, i32)>,
    plan: Vec<(i32, Vec2i)>,
    queries: [Vec<i32>; LIMIT],
}

#[derive(Clone, Copy)]
struct Pressure {
    x: i32,
    y: i32,
    need: i64,
}

impl MovementSystem {
    fn yieldable(&self, w: &World, id: i32, owner: i32) -> bool {
        let key = id as u32;
        let Some(e) = w.entities.get(key) else {
            return false;
        };
        let Some(m) = self.memory.get(&key) else {
            return false;
        };
        // Automatic pursuit can be Moving, Idle (first approach), or
        // Attacking (closing again). A job outside weapon range can take
        // a traffic step; never displace a firing rank, guard or direct
        // target order. The contact solver still checks the entire step.
        let closing = matches!(e.action, Action::Moving | Action::Idle | Action::Attacking)
            && !e.waypoints.is_empty()
            && e.explicit_attack_target_id.is_none()
            && e.target_entity_id.is_some_and(|v| {
                w.entities
                    .get(v)
                    .is_some_and(|target| target.owner_id != owner && target.tile_x.is_none())
            })
            && e.target_entity_id == m.job_id
            && e.stance != CombatStance::StandGround
            && self.stalled.contains(&id)
            && w.tick.saturating_sub(m.last_travel) >= 3 * SIM_TPS
            && m.job.as_ref().is_some_and(|goal| {
                let (x, y) = (goal.x - e.x, goal.y - e.y);
                dot(x, y, x, y) >= 2_000_i64.pow(2)
            });
        if e.owner_id != owner
            || ((m.engaged || e.target_entity_id.is_some()) && !closing)
            || m.docking
            || e.attack_cooldown_ticks != 0
            || e.guard_target_id.is_some()
            || e.attack_ground_target.is_some()
            || e.last_combat_tick
                .is_some_and(|t| w.tick.saturating_sub(t as u32) < 2 * SIM_TPS)
        {
            return false;
        }
        if closing && m.exit.is_none() {
            return true;
        }
        if m.exit.is_some() || (e.action == Action::Idle && e.carry_amount > 0) {
            return (m.exit.is_none() || self.stalled.contains(&id))
                && !self.march.orders.contains_key(&key)
                && dray::pinned(w, e);
        }
        match e.action {
            Action::Moving => {
                self.stalled.contains(&id)
                    || (m.velocity.x.abs() + m.velocity.y.abs() <= 8
                        && w.tick - m.last_travel >= 3
                        && self.frame.get(id).is_some_and(|a| a.moving))
            }
            Action::Idle => {
                e.stance != CombatStance::StandGround
                    && e.waypoints.is_empty()
                    && e.command_queue.is_empty()
                    && e.attack_move_target.is_none()
                    && e.carry_amount == 0
                    && !self.march.orders.contains_key(&key)
                    && w.get_def_for_entity(e).gatherer.is_none()
            }
            _ => false,
        }
    }

    // A merchant may only ask its own loose bodies for room. In particular,
    // the more permissive unjamming path for a manual march can involve
    // stalled pursuers. It must not be entered through a cart-led relay.
    fn yields_to_cart(&self, w: &World, id: i32, owner: i32) -> bool {
        let Some(e) = w.entities.get(id as u32) else {
            return false;
        };
        if e.owner_id != owner || e.explicit_attack_target_id.is_some() {
            return false;
        }
        if e.action == Action::Idle {
            return super::can_edge_aside(&self.march, w, e);
        }
        e.action == Action::Moving
            && !self.march.orders.contains_key(&e.id)
            && e.command_queue.is_empty()
            && e.target_entity_id.is_none()
            && e.attack_move_target.is_none()
            && e.stance != CombatStance::StandGround
            && self.yieldable(w, id, owner)
    }

    pub(super) fn clear_files(&mut self, w: &World) {
        let mut scratch = std::mem::take(&mut self.relays);
        let Relays {
            assigned,
            queue,
            plan,
            queries,
            ..
        } = &mut scratch;
        assigned.clear();
        queue.clear();
        // An explicit march takes precedence over opposing automatic
        // traffic. Otherwise haulers repeatedly undo the previous shift
        // while they head for the far end of the same one-body passage.
        queue.extend(self.stalled.iter().filter_map(|&id| {
            let m = self.memory.get(&(id as u32))?;
            let automatic = !self.march.orders.contains_key(&(id as u32));
            if automatic && !w.tick.is_multiple_of(2) {
                return None;
            }
            let cart = automatic
                && w.entities.get(id as u32)?.action == Action::Trading
                && m.exit.is_none()
                && m.escape.is_none();
            // A file can rock at the mouth of a lane indefinitely. A
            // single sideways step resets last_travel, not its blocked
            // march. Let a repeatedly stalled walk ask for room before
            // waiting another full three seconds. Don't unlock a chase.
            let blocked = !automatic
                && m.attempts >= 6
                && w.tick.saturating_sub(m.since) >= 6
                && m.exit.is_none()
                && !m.engaged
                && w.entities.get(id as u32).is_some_and(|e| {
                    e.action == Action::Moving
                        && e.target_entity_id.is_none()
                        && e.guard_target_id.is_none()
                        && e.waypoints.len() > 1
                });
            (cart || blocked || w.tick - m.last_travel >= 3 * SIM_TPS).then_some((
                automatic,
                !cart,
                m.last_travel,
                id,
            ))
        }));
        queue.sort_unstable();
        for &(automatic, normal, _, id) in queue.iter() {
            if assigned.contains(&id) {
                continue;
            }
            let key = id as u32;
            let Some(e) = w.entities.get(key) else {
                continue;
            };
            let Some(head) = e.waypoints.first() else {
                continue;
            };
            if (normal && e.action != Action::Moving && e.target_entity_id.is_none())
                || e.owner_id < 0
            {
                continue;
            }
            if !automatic {
                self.escort_file(w, e, assigned, &mut queries[0]);
            }
            // Leave a full normal frame between short shifts. Walking 12 milli
            // every tick would never refresh the 15-milli progress marker.
            if !w.tick.is_multiple_of(2) {
                continue;
            }
            let (dx, dy) = (head.x - e.x, head.y - e.y);
            plan.clear();
            let mut relay = Relay {
                movement: self,
                world: w,
                owner: e.owner_id,
                cart: !normal,
                assigned,
                plan,
                queries,
                tries: 0,
            };
            if relay.request(id, dx, dy, None) {
                for (other, v) in plan.drain(..) {
                    self.velocities.insert(other, v);
                    assigned.insert(other);
                }
            }
        }
        self.relays = scratch;
    }
}

// A queue need not be straight. At an elbow the next person can
// move along the wall rather than copy a step straight into it.
// Bound both depth and work; a declined request leaves no partial motion.
struct Relay<'a> {
    movement: &'a MovementSystem,
    world: &'a World,
    owner: i32,
    cart: bool,
    assigned: &'a Stalled,
    plan: &'a mut Vec<(i32, Vec2i)>,
    queries: &'a mut [Vec<i32>; LIMIT],
    tries: usize,
}
impl Relay<'_> {
    fn request(&mut self, id: i32, dx: i32, dy: i32, along: Option<Pressure>) -> bool {
        let at = self.plan.len();
        let m = self.movement;
        let Some(index) = m.frame.index(id) else {
            return false;
        };
        let body = &m.movers[index];
        let a = body.a;
        let eligible = if self.cart {
            at == 0 || m.yields_to_cart(self.world, id, self.owner)
        } else {
            m.yieldable(self.world, id, self.owner)
        };
        if at == LIMIT
            || (at > 0 && self.tries == 0)
            || a.speed < 14
            || body.profile.mask & LAND == 0
            || self.assigned.contains(&id)
            || !eligible
        {
            return false;
        }
        let mut dirs = [
            (12, 0),
            (7, 7),
            (0, 12),
            (-7, 7),
            (-12, 0),
            (-7, -7),
            (0, -12),
            (7, -7),
        ];

        dirs.sort_unstable_by_key(|&(x, y)| -dot(dx, dy, x, y));
        // Clip the expanded rectangle to the original four-tile cells.
        m.frame.nearby::<{ OTHER_REACH - MAX_STEP }>(
            a.x,
            a.y,
            a.radius + m.frame.max_radius + 2 * MAX_STEP,
            &mut self.queries[at],
        );
        // Cull once, not for every direction/recursive retry.
        self.queries[at].retain(|&other| {
            if other == id {
                return false;
            }
            m.frame.get(other).is_some_and(|b| {
                let (px, py) = (b.x - a.x, b.y - a.y);
                let reach = a.radius + b.radius + MAX_STEP + OTHER_REACH;
                a.layer == b.layer && dot(px, py, px, py) < i64::from(reach).pow(2)
            })
        });
        if self.queries[at].is_empty() && self.cart && at == 0 {
            return false;
        }
        let exiting = m.memory.get(&(id as u32)).is_some_and(|p| p.exit.is_some());
        // Try translating together first. If that would hit a wall,
        // take just enough of a tangential step to relieve the pressure.
        let cart = self.cart;
        let straight = along.map(|pressure| (pressure.x, pressure.y));
        let grant = |p: Pressure, u: i32, v: i32| {
            let gap = dot(dx, dy, u, v);
            if gap <= 0 {
                return None;
            }
            let stride = (p.need + gap - 1) / gap;
            if !(1..=i64::from(MAX_STEP)).contains(&stride) {
                return None;
            }
            let shift = (u * stride as i32, v * stride as i32);
            (Some(shift) != straight).then_some(shift)
        };
        let usual = dirs.into_iter().filter_map(|(x, y)| {
            if let Some(p) = along {
                return grant(p, x.signum(), y.signum());
            }
            let projection = dot(dx, dy, x, y);
            // A pivot may be a few degrees past the tangent:
            // allow it only to unlock a neighbour, not to wander.
            (if cart {
                projection > 0
            } else {
                projection >= -i64::from(dx.abs().max(dy.abs()))
            })
            .then_some((x, y))
        });
        // Between a wall and a wheel there may be a legal tangent
        // between two octants. Only the *first* loose, resting neighbour
        // gets these intermediate directions, within the same search budget.
        let corner = along
            .filter(|_| {
                at == 1
                    && self
                        .world
                        .entities
                        .get(id as u32)
                        .is_some_and(|e| e.action == Action::Idle)
            })
            .into_iter()
            .flat_map(|p| {
                [
                    (3, 4),
                    (4, 3),
                    (4, -3),
                    (3, -4),
                    (-3, -4),
                    (-4, -3),
                    (-4, 3),
                    (-3, 4),
                ]
                .into_iter()
                .filter_map(move |(u, v)| grant(p, u, v))
            });
        'sweep: for (x, y) in straight.into_iter().chain(usual).chain(corner) {
            // A rejected forward cascade must not starve the tangent.
            // Budget each initial direction separately (at most five).
            if at == 0 {
                self.tries = LIMIT + 4;
            }
            if self.tries == 0 {
                break;
            }
            self.tries -= 1;
            if dot(x, y, x, y) > i64::from(a.speed.min(MAX_STEP)).pow(2) {
                continue;
            }
            let end = Vec2i {
                x: a.x + x,
                y: a.y + y,
            };
            let clear = if exiting {
                dray::separates(&self.world.nav, &a.position(), &end, body.profile)
            } else {
                clear_sweep(&self.world.nav, &a.position(), &end, body.profile)
            };
            if !clear {
                continue;
            }
            self.plan.push((id, Vec2i { x, y }));
            for j in 0..self.queries[at].len() {
                let other = self.queries[at][j];
                let Some(b) = m.frame.get(other) else {
                    continue;
                };
                let (px, py) = (b.x - a.x, b.y - a.y);
                let planned = self
                    .plan
                    .iter()
                    .find(|p| p.0 == other)
                    .map(|p| &p.1)
                    .or_else(|| {
                        self.assigned
                            .contains(&other)
                            .then(|| &m.velocities[&other])
                    });
                let (vx, vy) = planned.map_or((0, 0), |p| (p.x, p.y));
                let (ex, ey) = (px + vx - x, py + vy - y);
                // A strung-out queue may brake a few milli before discs
                // touch. Ask the first neighbour for the same 30-milli
                // buffer as a sidestep; use the physical diameter for all
                // subsequent contacts, and never enlarge a receding pair.
                let ahead = self.cart && at == 0 && planned.is_none() && dot(px, py, x, y) > 0;
                let limit = i64::from(a.radius + b.radius + if ahead { 30 } else { 0 }).pow(2);
                if dot(ex, ey, ex, ey) >= limit {
                    continue;
                }
                // For relative position p and steps u, v, ignoring the
                // non-negative term |v-u|² gives the conservative condition
                // p·v >= p·u - (|p|² - diameter²)/2 over the entire step.
                // The normal contact pass remains the final authority.
                let slack = (dot(px, py, px, py) - limit).max(0) / 2;
                let need = dot(px, py, x, y) - slack;
                if planned.is_some()
                    || need <= 0
                    || !self.request(other, px, py, Some(Pressure { x, y, need }))
                {
                    self.plan.truncate(at);
                    continue 'sweep;
                }
            }
            // Never replace the cart's own steering by an unaccompanied
            // shuffle. Only a contact that actually yields earns a relay.
            if at == 0 && self.plan.len() == 1 && (self.cart || dot(dx, dy, x, y) <= 0) {
                self.plan.clear();
                continue;
            }
            return true;
        }
        false
    }
}
