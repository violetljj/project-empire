use empire_contracts::generated::Vec2i;

use super::Sample;
use super::geometry::length;
use super::orca::speed_limit;
use super::{AgentFrame, ContactNeighbors, OrcaAgent, ZERO, ceil_ratio, squared};
use crate::math::{cos_deg_milli, sin_deg_milli};
use crate::nav::VelocityMap;

#[derive(Default)]
struct Motion {
    x: i64,
    y: i64,
    steps: i64,
    // A full, untested velocity is one step; only a collision needs its
    // primitive integer direction. Zero here means it hasn't been split.
    initial: i64,
    stride: i64,
    edges: Vec<usize>,
}

impl Motion {
    fn split(&mut self) {
        if self.initial != 0 || self.steps == 0 {
            return;
        }
        let steps = gcd(self.x.unsigned_abs() as u32, self.y.unsigned_abs() as u32);
        self.initial = steps;
        self.steps = steps;
        if steps > 1 {
            self.x /= steps;
            self.y /= steps;
            self.stride = self.x.abs() + self.y.abs();
        }
    }
}

struct Contact {
    a: usize,
    b: usize,
    px: i64,
    py: i64,
    initial_sq: i64,
    radius_sq: i64,
    queued: bool,
}

pub fn resting_push(
    a: &OrcaAgent,
    frame: &AgentFrame,
    max_radius: i32,
    scratch: &mut Vec<i32>,
) -> Option<Vec2i> {
    let (mut x, mut y) = (0i32, 0i32);
    frame.visit_nearby::<0>(a.x, a.y, a.radius + max_radius, scratch, |_, b| {
        if a.id == b.id || a.layer != b.layer {
            return;
        }
        let (mut dx, mut dy) = (i64::from(a.x - b.x), i64::from(a.y - b.y));
        let sq = squared(dx, dy);
        let diameter = i64::from(a.radius + b.radius);
        if sq >= diameter * diameter {
            return;
        }
        let mut distance = length(sq);
        let push = ceil_ratio(diameter - distance + 2, 2);
        if distance == 0 {
            let (angle_a, angle_b) = (
                (i64::from(a.id) * 137 % 360) as i32,
                (i64::from(b.id) * 137 % 360) as i32,
            );
            dx = i64::from(cos_deg_milli(angle_a) - cos_deg_milli(angle_b));
            dy = i64::from(sin_deg_milli(angle_a) - sin_deg_milli(angle_b));
            if dx == 0 && dy == 0 {
                dx = if a.id < b.id { 1 } else { -1 };
            }
            distance = length(squared(dx, dy));
        }
        let round =
            |value: i64| value.signum() * ((2 * value.abs() * push + distance) / (2 * distance));
        x += round(dx) as i32;
        y += round(dy) as i32;
    });
    (x != 0 || y != 0).then(|| speed_limit(&Vec2i { x, y }, (a.speed / 2).max(1)))
}

fn gcd(mut a: u32, mut b: u32) -> i64 {
    if a == 0 || b == 0 {
        return i64::from(a | b);
    }
    // Steps are small integer velocities. Strip common powers of two once,
    // then reduce the odd pair without a chain of dependent divisions.
    let shift = (a | b).trailing_zeros();
    a >>= a.trailing_zeros();
    loop {
        b >>= b.trailing_zeros();
        if a > b {
            std::mem::swap(&mut a, &mut b);
        }
        b -= a;
        if b == 0 {
            return i64::from(a << shift);
        }
    }
}

impl Contact {
    fn clear(&self, a: &Motion, b: &Motion, a_steps: i64, b_steps: i64) -> bool {
        let (vx, vy) = (b.x * b_steps - a.x * a_steps, b.y * b_steps - a.y * a_steps);
        let closing = -(self.px * vx + self.py * vy);
        if closing <= 0 {
            return true;
        }
        if self.initial_sq <= self.radius_sq {
            // At spawn some discs already intersect. Their distance cannot decrease.
            return false;
        }
        let speed = squared(vx, vy);
        if closing >= speed {
            return squared(self.px + vx, self.py + vy) >= self.radius_sq;
        }
        let cross = i128::from(self.px * vy - self.py * vx);
        cross * cross >= i128::from(speed) * i128::from(self.radius_sq)
    }

    fn last_clear(&self, a: &Motion, b: &Motion, vary_a: bool, fixed: i64) -> i64 {
        let clear = |steps| {
            if vary_a {
                self.clear(a, b, steps, fixed)
            } else {
                self.clear(a, b, fixed, steps)
            }
        };
        let mut high = if vary_a { a.steps } else { b.steps };
        if clear(high) {
            return high;
        }
        let mut low = 0;
        while high - low > 1 {
            let mid = (low + high) / 2;
            if clear(mid) {
                low = mid;
            } else {
                high = mid;
            }
        }
        low
    }
}

/// Resolve all swept pairs in stable ID order after terrain clipping. Repairs
/// only shorten tested integer segments and can requeue incident pairs.
#[derive(Default)]
pub struct ContactSolver {
    motions: Vec<Motion>,
    active: Vec<usize>,
    pairs: Vec<Contact>,
    queue: Vec<usize>,
    neighbors: Vec<i32>,
}

impl ContactSolver {
    pub fn resolve<'a>(
        &mut self,
        frame: &AgentFrame,
        velocities: &mut impl VelocityMap,
        earlier_neighbors: impl FnMut(i32) -> Option<&'a ContactNeighbors>,
    ) {
        self.resolve_cached(frame, velocities, earlier_neighbors);
    }

    pub(in crate::nav) fn resolve_cached<'a, C: Sample + 'a>(
        &mut self,
        frame: &AgentFrame,
        velocities: &mut impl VelocityMap,
        mut earlier_neighbors: impl FnMut(i32) -> Option<&'a C>,
    ) {
        let agents = frame.agents();
        if self.motions.len() < agents.len() {
            self.motions.resize_with(agents.len(), Motion::default);
        }
        self.active.clear();
        self.pairs.clear();
        self.queue.clear();
        let mut max_travel = 0;
        for (index, (agent, motion)) in agents.iter().zip(&mut self.motions).enumerate() {
            let v = velocities.velocity(agent.id).unwrap_or(&ZERO);
            motion.x = i64::from(v.x);
            motion.y = i64::from(v.y);
            motion.stride = motion.x.abs() + motion.y.abs();
            motion.steps = i64::from(motion.stride != 0);
            motion.initial = 0;
            motion.edges.clear();
            if motion.steps != 0 {
                max_travel = max_travel.max(motion.stride);
                self.active.push(index);
            }
        }
        if !frame.bands.ready
            && !self
                .active
                .windows(2)
                .all(|pair| agents[pair[0]].id < agents[pair[1]].id)
        {
            self.active.sort_unstable_by_key(|&i| agents[i].id);
        }
        for &a in &self.active {
            let p = &agents[a];
            let own = &self.motions[a];
            let own_travel = own.stride;
            let radius = (i64::from(p.radius + frame.max_radius) + own_travel + max_travel) as i32;
            let mut pair = |b: usize, q: &OrcaAgent| {
                let (own, other) = (&self.motions[a], &self.motions[b]);
                if q.id == p.id || other.steps != 0 && q.id < p.id || p.layer != q.layer {
                    return;
                }
                let (px, py) = (i64::from(q.x - p.x), i64::from(q.y - p.y));
                let radius = i64::from(p.radius + q.radius);
                let reach = radius + own_travel + other.stride;
                let initial_sq = squared(px, py);
                if initial_sq > reach * reach {
                    return;
                }
                // For any prefixes of the two velocities the squared gap
                // can shrink by at most twice the sum of positive closing
                // projections: |p + v|² = |p|² + 2 p·v + |v|².
                let approach = (px * own.x + py * own.y)
                    .max(0)
                    .saturating_add((px * other.x + py * other.y).saturating_neg().max(0));
                let radius_sq = radius * radius;
                if approach == 0 || (initial_sq - radius_sq) / 2 >= approach {
                    return;
                }
                let mut contact = Contact {
                    a,
                    b,
                    px,
                    py,
                    initial_sq,
                    radius_sq,
                    queued: false,
                };
                contact.queued = !contact.clear(own, other, own.steps, other.steps);
                let index = self.pairs.len();
                let moving_other = other.steps != 0;
                if contact.queued {
                    self.queue.push(index);
                } else if !moving_other {
                    // A clear sweep past a fixed center stays clear for
                    // every shorter prefix, even after other repairs.
                    return;
                }
                self.pairs.push(contact);
                self.motions[a].edges.push(index);
                if moving_other {
                    self.motions[b].edges.push(index);
                }
            };
            if !earlier_neighbors(p.id).is_some_and(|hits| hits.visit(frame, radius, &mut pair)) {
                frame.visit_nearby::<0>(p.x, p.y, radius, &mut self.neighbors, pair);
            }
        }
        if !self.queue.is_empty() {
            self.repair(agents, velocities);
        }
    }

    fn repair(&mut self, agents: &[OrcaAgent], velocities: &mut impl VelocityMap) {
        let mut head = 0;
        while let Some(&index) = self.queue.get(head) {
            head += 1;
            let c = &mut self.pairs[index];
            c.queued = false;
            let (a, b) = (&self.motions[c.a], &self.motions[c.b]);
            if c.clear(a, b, a.steps, b.steps) {
                continue;
            }
            self.motions[c.a].split();
            self.motions[c.b].split();
            let (a, b) = (&self.motions[c.a], &self.motions[c.b]);
            // With one side stopped, both repair orders return the same
            // prefix. This includes a neighbor stopped by an earlier pair.
            if b.steps == 0 {
                let (id, steps) = (c.a, c.last_clear(a, b, true, 0));
                self.shorten(id, steps, index);
                continue;
            }
            if a.steps == 0 {
                let (id, steps) = (c.b, c.last_clear(a, b, false, 0));
                self.shorten(id, steps, index);
                continue;
            }
            let a_first = c.last_clear(a, b, true, 0);
            let b_after_a = c.last_clear(a, b, false, a_first);
            let b_first = c.last_clear(a, b, false, 0);
            let a_after_b = c.last_clear(a, b, true, b_first);
            let prefer_a = a_first * a.stride + b_after_a * b.stride
                >= a_after_b * a.stride + b_first * b.stride;
            let ids = (c.a, c.b);
            let steps = if prefer_a {
                (a_first, b_after_a)
            } else {
                (a_after_b, b_first)
            };
            self.shorten(ids.0, steps.0, index);
            self.shorten(ids.1, steps.1, index);
        }
        for &i in &self.active {
            let motion = &self.motions[i];
            if motion.steps < motion.initial {
                velocities.set_velocity(
                    agents[i].id,
                    Vec2i {
                        x: (motion.x * motion.steps) as i32,
                        y: (motion.y * motion.steps) as i32,
                    },
                );
            }
        }
    }

    fn shorten(&mut self, i: usize, steps: i64, repaired: usize) {
        let motion = &mut self.motions[i];
        if motion.steps == steps {
            return;
        }
        motion.steps = steps;
        for &index in &motion.edges {
            if index != repaired && !self.pairs[index].queued {
                self.pairs[index].queued = true;
                self.queue.push(index);
            }
        }
    }
}

#[cfg(test)]
mod tests;
