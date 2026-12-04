mod projection;
mod search;

use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;

use self::search::VelocitySearch;
use super::{AgentFrame, ContactNeighbors, OrcaAgent, ZERO, ceil_ratio, squared};

const Q: i64 = 1024;
const HORIZON: i32 = 6;
const MARGIN: i32 = 2;
const COMPASS: [(i64, i64); 8] = [
    (Q, 0),
    (724, 724),
    (0, Q),
    (-724, 724),
    (-Q, 0),
    (-724, -724),
    (0, -Q),
    (724, -724),
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct HalfPlane {
    nx: i64,
    ny: i64,
    offset: i64,
}

struct StoppedSolution {
    speed: i32,
    goal: Vec2i,
    planes: Vec<HalfPlane>,
    result: Vec2i,
}

#[derive(Default)]
pub struct OrcaSolver {
    neighbors: Vec<i32>,
    planes: Vec<HalfPlane>,
    block_planes: Vec<HalfPlane>,
    circles: BTreeMap<i32, Vec<i64>>,
    stopped: BTreeMap<i32, StoppedSolution>,
}

impl OrcaSolver {
    pub fn begin_frame(&mut self, frame: &AgentFrame) {
        self.stopped
            .retain(|id, _| frame.get(*id).is_some_and(|a| a.vx == 0 && a.vy == 0));
    }

    pub fn solve(
        &mut self,
        a: &OrcaAgent,
        preferred: &Vec2i,
        frame: &AgentFrame,
        mut contacts: Option<&mut ContactNeighbors>,
    ) -> Vec2i {
        if !a.moving || a.speed <= 0 {
            return ZERO;
        }
        let horizon = a.speed + frame.max_speed;
        let common = a.radius + frame.max_radius;
        frame.spatial.query_radius_into(
            a.x,
            a.y,
            common + MARGIN + HORIZON * horizon,
            &mut self.neighbors,
        );
        let contact_sq = if let Some(contacts) = contacts.as_deref_mut() {
            contacts.radius = common + 2 * horizon;
            contacts.ids.clear();
            i64::from(contacts.radius).pow(2)
        } else {
            -1
        };
        let goal = speed_limit(preferred, a.speed);
        let (gx, gy) = (i64::from(goal.x), i64::from(goal.y));
        self.planes.clear();
        let (mut min_slack, mut max_slack) = (0, 0);
        let (mut constrained, mut sidestep) = (false, false);
        for &id in &self.neighbors {
            let Some(b) = frame.get(id) else { continue };
            if a.id == b.id || a.layer != b.layer {
                continue;
            }
            let (px, py) = (
                i64::from(b.x) - i64::from(a.x),
                i64::from(b.y) - i64::from(a.y),
            );
            let distance_sq = squared(px, py);
            if distance_sq <= contact_sq
                && let Some(contacts) = contacts.as_deref_mut()
            {
                contacts.ids.push(id);
            }
            let radius = i64::from(a.radius + b.radius + MARGIN);
            let reach =
                radius + i64::from(HORIZON * (a.speed + if b.moving { b.speed } else { 0 }));
            if distance_sq > reach * reach {
                continue;
            }
            let plane = pair_plane(a, b, px, py, radius, distance_sq);
            let support = i64::from(a.speed) * (plane.nx.abs() + plane.ny.abs());
            if plane.offset <= -support {
                continue;
            }
            self.planes.push(plane);
            max_slack = max_slack.max(plane.offset);
            min_slack = min_slack.max(plane.offset - support);
            if plane.nx * gx + plane.ny * gy < plane.offset {
                constrained = true;
                sidestep |= px * gx + py * gy > 0
                    && (px * gy - py * gx).abs() < radius * i64::from(a.speed)
                    && (!b.moving || i64::from(b.vx) * gx + i64::from(b.vy) * gy <= 0);
            }
        }
        if !constrained {
            return goal;
        }
        let goal = if sidestep {
            speed_limit(
                &Vec2i {
                    x: goal.x - goal.y / 2,
                    y: goal.y + goal.x / 2,
                },
                a.speed,
            )
        } else {
            goal
        };
        let memoize = a.vx == 0 && a.vy == 0 && self.planes.len() <= 64;
        if memoize
            && let Some(saved) = self.stopped.get(&a.id)
            && saved.speed == a.speed
            && saved.goal == goal
            && saved.planes == self.planes
        {
            return saved.result.clone();
        }
        let result = self.constrained_velocity(&goal, a.speed, min_slack, max_slack);
        if memoize {
            let saved = self.stopped.entry(a.id).or_insert_with(|| StoppedSolution {
                speed: 0,
                goal: ZERO,
                planes: Vec::new(),
                result: ZERO,
            });
            saved.speed = a.speed;
            saved.goal = goal;
            saved.planes.clone_from(&self.planes);
            saved.result = result.clone();
        }
        result
    }

    fn constrained_velocity(
        &mut self,
        desired: &Vec2i,
        speed: i32,
        mut min_slack: i64,
        max_slack: i64,
    ) -> Vec2i {
        let spans = (speed <= 2048).then(|| {
            self.circles
                .entry(speed)
                .or_insert_with(|| {
                    let speed = i64::from(speed);
                    (0..=speed)
                        .map(|x| (speed * speed - x * x).isqrt())
                        .collect()
                })
                .as_slice()
        });
        let mut search = VelocitySearch {
            goal: (i64::from(desired.x), i64::from(desired.y)),
            speed: i64::from(speed),
            spans,
            planes: &self.planes,
            block: &mut self.block_planes,
            proven_slack: 0,
        };
        if min_slack == 0
            && let Some(v) = search.closest(0, false)
        {
            return v;
        }
        // An opposing pair gives an unconditional lower bound on the shared slack.
        let anchor = self
            .planes
            .iter()
            .find(|p| p.offset == max_slack)
            .copied()
            .unwrap_or(self.planes[self.planes.len() - 1]);
        for b in &self.planes {
            let reach = i64::from(speed) * ((anchor.nx + b.nx).abs() + (anchor.ny + b.ny).abs());
            min_slack = min_slack.max(ceil_ratio(anchor.offset + b.offset - reach, 2));
        }
        let mut low = ceil_ratio(min_slack.max(search.proven_slack), Q).max(1);
        let mut high = ceil_ratio(max_slack, Q);
        while low < high {
            let mid = (low + high) / 2;
            if search.closest(mid * Q, true).is_some() {
                high = mid;
            } else {
                low = (mid + 1).max(ceil_ratio(search.proven_slack, Q));
            }
        }
        search.closest(low * Q, false).unwrap_or(ZERO)
    }
}

fn pair_plane(
    a: &OrcaAgent,
    b: &OrcaAgent,
    px: i64,
    py: i64,
    radius: i64,
    distance_sq: i64,
) -> HalfPlane {
    let (avx, avy) = (i64::from(a.vx), i64::from(a.vy));
    let (rvx, rvy) = if b.moving {
        (avx - i64::from(b.vx), avy - i64::from(b.vy))
    } else {
        (avx, avy)
    };
    let overlapping = distance_sq <= radius * radius;
    let horizon = if overlapping { 1 } else { i64::from(HORIZON) };
    let (wx, wy) = (horizon * rvx - px, horizon * rvy - py);
    let w_length = squared(wx, wy).isqrt();
    let (nx, ny, correction);
    if overlapping || wx * px + wy * py < -radius * w_length {
        (nx, ny) = if w_length > 0 {
            (wx * Q / w_length, wy * Q / w_length)
        } else if distance_sq > 0 {
            let len = distance_sq.isqrt();
            (-px * Q / len, -py * Q / len)
        } else {
            let lo = a.id.min(b.id);
            let hi = a.id.max(b.id);
            let (x, y) = COMPASS[((lo.wrapping_mul(19) ^ hi.wrapping_mul(37)) & 7) as usize];
            if a.id == lo { (x, y) } else { (-x, -y) }
        };
        let gap = radius * Q - nx * wx - ny * wy;
        correction = if overlapping {
            gap
        } else {
            ceil_ratio(gap, i64::from(HORIZON))
        };
    } else {
        let leg = (distance_sq - radius * radius).isqrt();
        let side = if px * wy - py * wx > 0 { 1 } else { -1 };
        nx = (-radius * px - side * leg * py) * Q / distance_sq;
        ny = (-radius * py + side * leg * px) * Q / distance_sq;
        correction = -(nx * rvx + ny * rvy);
    }
    let share = if b.moving {
        ceil_ratio(correction, 2)
    } else {
        correction
    };
    HalfPlane {
        nx,
        ny,
        offset: nx * avx + ny * avy + share,
    }
}

pub(in crate::nav::crowd) fn speed_limit(v: &Vec2i, speed: i32) -> Vec2i {
    let (x, y, speed) = (i64::from(v.x), i64::from(v.y), i64::from(speed));
    let square = squared(x, y);
    if square <= speed * speed {
        return v.clone();
    }
    let length = (square - 1).isqrt() + 1;
    Vec2i {
        x: (x * speed / length) as i32,
        y: (y * speed / length) as i32,
    }
}
