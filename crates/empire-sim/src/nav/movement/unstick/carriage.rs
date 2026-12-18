//! A file trapped between a storage yard and the river cannot move in pairs:
//! the next pair of feet may already be against the second soldier's heels.
//! Ask a short chain to take one short step each; never change a route or a post.
use super::{Action, BTreeSet, LAND, MovementSystem, Vec2i, World, clear_sweep, dot};
use empire_contracts::generated::{CombatStance, SIM_TPS};

const LIMIT: usize = 14;
const MAX_STEP: i32 = 56;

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
        if e.owner_id != owner
            || m.engaged
            || m.docking
            || m.exit.is_some()
            || e.attack_cooldown_ticks != 0
            || e.target_entity_id.is_some()
            || e.guard_target_id.is_some()
            || e.attack_ground_target.is_some()
            || e.last_combat_tick
                .is_some_and(|t| w.tick.saturating_sub(t as u32) < 2 * SIM_TPS)
        {
            return false;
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

    pub(super) fn clear_files(&mut self, w: &World) {
        let mut assigned = BTreeSet::new();
        // Let the longest-stopped request go first. The ordering stays
        // stable until one of the files escapes, not just for one frame.
        let mut queue: Vec<_> = self
            .stalled
            .iter()
            .filter_map(|&id| {
                let m = self.memory.get(&(id as u32))?;
                (w.tick - m.last_travel >= 3 * SIM_TPS).then_some((m.last_travel, id))
            })
            .collect();
        queue.sort_unstable();
        let mut plan = Vec::new();
        let mut queries: [Vec<i32>; LIMIT] = std::array::from_fn(|_| Vec::new());
        for (_, id) in queue {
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
            if e.action != Action::Moving || e.owner_id < 0 {
                continue;
            }
            let (dx, dy) = (head.x - e.x, head.y - e.y);
            plan.clear();
            let mut relay = Relay {
                movement: self,
                world: w,
                owner: e.owner_id,
                assigned: &assigned,
                plan: &mut plan,
                queries: &mut queries,
                tries: 0,
            };
            if relay.request(id, dx, dy, None) {
                for (other, v) in plan.drain(..) {
                    self.velocities.insert(other, v);
                    assigned.insert(other);
                }
            }
        }
    }
}

// A queue need not be straight. At an elbow the next person can
// move along the wall rather than copy a step straight into it.
// Bound both depth and work; a declined request leaves no partial motion.
struct Relay<'a> {
    movement: &'a MovementSystem,
    world: &'a World,
    owner: i32,
    assigned: &'a BTreeSet<i32>,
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
        if at == LIMIT
            || (at > 0 && self.tries == 0)
            || a.speed < 14
            || body.profile.mask & LAND == 0
            || self.assigned.contains(&id)
            || !m.yieldable(self.world, id, self.owner)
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
        m.frame.spatial.query_radius_into(
            a.x,
            a.y,
            a.radius + m.frame.max_radius + 2 * MAX_STEP,
            &mut self.queries[at],
        );
        // Try translating together first. If that would hit a wall,
        // take just enough of a tangential step to relieve the pressure.
        let straight = along.map(|pressure| (pressure.x, pressure.y));
        'sweep: for (x, y) in straight
            .into_iter()
            .chain(dirs.into_iter().filter_map(|(x, y)| {
                let projection = dot(dx, dy, x, y);
                let Some(pressure) = along else {
                    // A pivot may be a few degrees past the tangent:
                    // allow it only to unlock a neighbour, not to wander.
                    return (projection >= -i64::from(dx.abs().max(dy.abs()))).then_some((x, y));
                };
                if projection <= 0 {
                    return None;
                }
                let (u, v) = (x.signum(), y.signum());
                let gap = dot(dx, dy, u, v);
                let stride = (pressure.need + gap - 1) / gap;
                if !(1..=i64::from(MAX_STEP)).contains(&stride) {
                    return None;
                }
                let shift = (u * stride as i32, v * stride as i32);
                (Some(shift) != straight).then_some(shift)
            }))
        {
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
            if !clear_sweep(&self.world.nav, &a.position(), &end, body.profile) {
                continue;
            }
            self.plan.push((id, Vec2i { x, y }));
            for j in 0..self.queries[at].len() {
                let other = self.queries[at][j];
                let Some(b) = m.frame.get(other) else {
                    continue;
                };
                if id == other || a.layer != b.layer {
                    continue;
                }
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
                let limit = i64::from(a.radius + b.radius).pow(2);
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
            if at == 0 && self.plan.len() == 1 && dot(dx, dy, x, y) <= 0 {
                self.plan.clear();
                continue;
            }
            return true;
        }
        false
    }
}
