use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;

use super::orca::speed_limit;
use super::{AgentFrame, ContactNeighbors, OrcaAgent, ZERO, ceil_ratio, squared};
use crate::math::{cos_deg_milli, sin_deg_milli};

#[derive(Default)]
struct Motion {
    x: i64,
    y: i64,
    steps: i64,
    initial: i64,
    stride: i64,
    edges: Vec<usize>,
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
    frame
        .spatial
        .query_radius_into(a.x, a.y, a.radius + max_radius, scratch);
    for &id in scratch.iter() {
        let Some(b) = frame.get(id) else { continue };
        if a.id == id || a.layer != b.layer {
            continue;
        }
        let (mut dx, mut dy) = (i64::from(a.x - b.x), i64::from(a.y - b.y));
        let sq = squared(dx, dy);
        let diameter = i64::from(a.radius + b.radius);
        if sq >= diameter * diameter {
            continue;
        }
        let mut distance = sq.isqrt();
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
            distance = squared(dx, dy).isqrt();
        }
        let round =
            |value: i64| value.signum() * ((2 * value.abs() * push + distance) / (2 * distance));
        x += round(dx) as i32;
        y += round(dy) as i32;
    }
    (x != 0 || y != 0).then(|| speed_limit(&Vec2i { x, y }, (a.speed / 2).max(1)))
}

fn gcd(mut a: i64, mut b: i64) -> i64 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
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
        velocities: &mut BTreeMap<i32, Vec2i>,
        earlier_neighbors: impl Fn(i32) -> Option<&'a ContactNeighbors>,
    ) {
        let agents = frame.agents();
        self.motions.resize_with(agents.len(), Motion::default);
        self.active.clear();
        self.pairs.clear();
        self.queue.clear();
        let mut max_travel = 0;
        for (index, (agent, motion)) in agents.iter().zip(&mut self.motions).enumerate() {
            let v = velocities.get(&agent.id).unwrap_or(&ZERO);
            let (vx, vy) = (i64::from(v.x), i64::from(v.y));
            let steps = gcd(vx.abs(), vy.abs());
            motion.initial = steps;
            motion.steps = steps;
            motion.edges.clear();
            if steps != 0 {
                motion.x = vx / steps;
                motion.y = vy / steps;
                motion.stride = motion.x.abs() + motion.y.abs();
                max_travel = max_travel.max(vx.abs() + vy.abs());
                self.active.push(index);
            } else {
                motion.x = 0;
                motion.y = 0;
                motion.stride = 0;
            }
        }
        if !self
            .active
            .windows(2)
            .all(|pair| agents[pair[0]].id < agents[pair[1]].id)
        {
            self.active.sort_unstable_by_key(|&i| agents[i].id);
        }
        for &a in &self.active {
            let p = &agents[a];
            let own = &self.motions[a];
            let own_travel = own.stride * own.steps;
            let radius = (i64::from(p.radius + frame.max_radius) + own_travel + max_travel) as i32;
            let neighbors = if let Some(early) =
                earlier_neighbors(p.id).filter(|early| early.radius >= radius)
            {
                &early.ids
            } else {
                frame
                    .spatial
                    .query_radius_into(p.x, p.y, radius, &mut self.neighbors);
                &self.neighbors
            };
            for &id in neighbors {
                let Some(b) = frame.index(id) else { continue };
                let (own, other) = (&self.motions[a], &self.motions[b]);
                let q = &agents[b];
                if id == p.id || other.steps != 0 && id < p.id || p.layer != q.layer {
                    continue;
                }
                let (px, py) = (i64::from(q.x - p.x), i64::from(q.y - p.y));
                let radius = i64::from(p.radius + q.radius);
                let reach = radius + own_travel + other.steps * other.stride;
                let initial_sq = squared(px, py);
                if initial_sq > reach * reach
                    || px * own.x + py * own.y <= 0 && px * other.x + py * other.y >= 0
                {
                    continue;
                }
                let mut contact = Contact {
                    a,
                    b,
                    px,
                    py,
                    initial_sq,
                    radius_sq: radius * radius,
                    queued: false,
                };
                contact.queued = !contact.clear(own, other, own.steps, other.steps);
                let index = self.pairs.len();
                let moving_other = other.steps != 0;
                if contact.queued {
                    self.queue.push(index);
                }
                self.pairs.push(contact);
                self.motions[a].edges.push(index);
                if moving_other {
                    self.motions[b].edges.push(index);
                }
            }
        }
        let mut head = 0;
        while let Some(&index) = self.queue.get(head) {
            head += 1;
            let c = &mut self.pairs[index];
            c.queued = false;
            let (a, b) = (&self.motions[c.a], &self.motions[c.b]);
            if c.clear(a, b, a.steps, b.steps) {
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
            if motion.steps != motion.initial {
                velocities.insert(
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
