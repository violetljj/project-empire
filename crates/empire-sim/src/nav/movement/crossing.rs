//! Spread shared orders across adjacent short openings before the first
//! movement step. Ordinary waypoints retain the choice through avoidance,
//! deployment and save/load; never park or teleport units to clear a door.
use super::jobs::position;
use crate::engine::World;
use crate::math::{MILLI_TILE as TILE, dist_milli, milli_to_tile};
use crate::nav::{AIR, Axis, LAND, MarchPlanner, NavGrid, TravelProfile, clear_shortcut};
use empire_contracts::generated::{EntityActionState as Action, Vec2i};

const REACH: i32 = 8;
const APPROACH_BUFFER: i32 = 660;
const QUEUE_COST: i32 = 1500;
struct Lane {
    across: i32,
    pressure: i32,
    merge: i32,
}

struct Crossing {
    openings: usize,
    axis: Axis,
    sign: i32,
    entrance: i32,
    exit: i32,
    lanes: Vec<Lane>,
}

fn row(nav: &NavGrid, center: &Vec2i, target: &Vec2i, profile: TravelProfile) -> Option<Crossing> {
    let axis = if (target.x - center.x).abs() > (target.y - center.y).abs() {
        Axis::X
    } else {
        Axis::Y
    };
    let start = axis.along(center);
    let delta = axis.along(target) - start;
    if delta.abs() < 4 * TILE {
        return None;
    }
    let sign = delta.signum();
    let right = if axis == Axis::X { sign } else { -sign };
    let walk = |a, b| {
        let p = axis.point(a, b);
        nav.is_walkable(p.x, p.y, profile.mask, profile.team, None)
    };
    // Probe only the local approach, never scan all the way to a remote goal.
    for step in 1..=(delta.abs() / TILE - 1).min(12) {
        let a = milli_to_tile(start) + step * sign;
        let middle = milli_to_tile(
            axis.across(center)
                + (i64::from(axis.across(target) - axis.across(center)) * i64::from(step * TILE)
                    / i64::from(delta.abs())) as i32,
        );
        if (-2..=2).all(|i| walk(a, middle + i)) {
            continue;
        }
        let mut lanes = Vec::new();
        let mut openings = 0;
        let mut near = false;
        // Start beyond the maximum opening width until the first post.
        let mut last = middle - REACH - 5;
        for b in middle - REACH..=middle + REACH {
            if walk(a, b) {
                continue;
            }
            let width = b - last - 1;
            if (1..=3).contains(&width)
                && walk(a - sign, last)
                && walk(a - sign, b)
                && walk(a + sign * 2, last)
                && walk(a + sign * 2, b)
            {
                let mid = (b + last + 1) * 500;
                let span = width * TILE;
                let pitch = profile.radius * 2 + 100;
                if span >= pitch {
                    let n = span / pitch.max(TILE);
                    for j in 0..n {
                        let across = mid + (2 * j + 1 - n) * span / (2 * n);
                        lanes.push(Lane {
                            across,
                            pressure: 0,
                            merge: 0,
                        });
                    }
                    openings += 1;
                    near |= (mid - middle * TILE - 500).abs() <= 2500;
                }
            }
            last = b;
        }
        if lanes.len() < 2 || !near {
            continue;
        }
        let entrance = (a + i32::from(sign < 0)) * TILE;
        // Keep even a thin threshold straight until the body clears the jamb.
        let exit = entrance + sign * 2 * TILE;
        if right < 0 {
            lanes.reverse();
        }
        return Some(Crossing {
            openings,
            axis,
            sign,
            entrance,
            exit,
            lanes,
        });
    }
    None
}

impl Crossing {
    // A unit in the doorway, or already too close to turn, needs a clear
    // outlet. Check only the identified friendly column, not idle bystanders.
    fn mark_outlets(
        &mut self,
        world: &World,
        march: &MarchPlanner,
        group: u64,
        radius: i32,
    ) -> bool {
        let lo = self.lanes.first().unwrap().across;
        let hi = self.lanes.last().unwrap().across;
        let mut occupied = false;
        for (&id, o) in &march.orders {
            if o.group.id != group {
                continue;
            }
            let Some(e) = world.entities.get(id) else {
                continue;
            };
            if e.action != Action::Moving || e.waypoints.is_empty() || e.garrisoned_in_id.is_some()
            {
                continue;
            }
            let pos = position(e);
            let depth = self.sign * (self.axis.along(&pos) - self.exit);
            let side = self.axis.across(&pos);
            if !(-2 * TILE..2 * radius + APPROACH_BUFFER).contains(&depth)
                || !(lo.min(hi) - TILE..=lo.max(hi) + TILE).contains(&side)
            {
                continue;
            }
            occupied = true;
            // Let the first three ranks fan out around an occupied outlet.
            // Cap per lane: a long oncoming queue must not seal a usable path.
            for lane in &mut self.lanes {
                if (lane.across - side).abs() < TILE {
                    lane.pressure = 3 * QUEUE_COST;
                }
            }
        }
        occupied
    }

    // Only friendly orders, not unseen opponents. Read positions and final
    // targets, never the route another batch may already have rewritten.
    fn counterflow(
        &self,
        world: &World,
        march: &MarchPlanner,
        profile: TravelProfile,
    ) -> Option<u64> {
        let lo = self.lanes.first().unwrap().across;
        let hi = self.lanes.last().unwrap().across;
        let mut count = 0;
        for (&id, o) in &march.orders {
            if !o.shared || o.profile.team != profile.team || o.profile.mask != profile.mask {
                continue;
            }
            let Some(e) = world.entities.get(id) else {
                continue;
            };
            if e.action != Action::Moving || e.waypoints.is_empty() || e.garrisoned_in_id.is_some()
            {
                continue;
            }
            let pos = position(e);
            let target = &o.group.target;
            let from = self.axis.along(&pos);
            let to = self.axis.along(target);
            let depth = self.sign * (from - self.exit);
            if !(0..=12 * TILE).contains(&depth) || self.sign * (to - self.entrance) >= 0 {
                continue;
            }
            let side = self.axis.across(&pos);
            let intercept = side
                + (i64::from(self.axis.across(target) - side) * i64::from(self.exit - from)
                    / i64::from(to - from)) as i32;
            if (lo.min(hi) - TILE..=lo.max(hi) + TILE).contains(&intercept) {
                count += 1;
                if count >= 6 {
                    return Some(o.group.id);
                }
            }
        }
        None
    }
}

pub(super) fn distribute(
    world: &mut World,
    march: &MarchPlanner,
    ids: impl Iterator<Item = u32>,
    earlier: bool,
) -> Option<u64> {
    let mut queue = Vec::new();
    let (mut x, mut y) = (0i64, 0i64);
    let mut radius = 0;
    for id in ids {
        let e = world.entities.get(id)?;
        let order = &march.orders[&id];
        if e.action != Action::Moving
            || e.waypoints.is_empty()
            || e.target_entity_id.is_some()
            || order.after_passage.is_some()
            || order.revision != world.nav.revision
        {
            return None;
        }
        x += i64::from(e.x);
        y += i64::from(e.y);
        radius = radius.max(order.profile.radius);
        queue.push((id, position(e)));
    }
    if queue.len() < 12 {
        return None;
    }
    let first = &march.orders[&queue[0].0];
    let profile = TravelProfile {
        radius,
        ..first.profile
    };
    if profile.mask & LAND == 0
        || profile.mask & AIR != 0
        || queue
            .iter()
            .any(|(id, _)| march.orders[id].profile.mask != profile.mask)
    {
        return None;
    }
    let center = Vec2i {
        x: (x / queue.len() as i64) as i32,
        y: (y / queue.len() as i64) as i32,
    };
    let mut crossing = row(&world.nav, &center, &first.group.target, profile)?;
    let incoming = crossing.counterflow(world, march, profile);
    let opposed = incoming.is_some();
    if opposed && crossing.openings == 1 {
        return None;
    }
    let yield_exit = !earlier
        && incoming.is_some_and(|group| crossing.mark_outlets(world, march, group, radius));
    let Crossing {
        axis,
        sign,
        entrance,
        exit,
        mut lanes,
        ..
    } = crossing;
    let right = if axis == Axis::X { sign } else { -sign };
    // Give oncoming columns separate halves of the available frontage. On
    // odd spans the centre lane belongs to the positive direction only.
    if opposed {
        let split = (lanes.len() + usize::from(sign < 0)) / 2;
        lanes.drain(..split);
        // Both columns need an overflow path before their leaders meet.
        // Give up an inner lane only for traffic already committed to it.
        let size = lanes.len();
        let edge = lanes[size - 1].across;
        let narrow = size == 1 || (lanes[size - 2].across - edge).abs() > TILE;
        for i in 1..=if narrow { 5 } else { 4 } {
            let across = edge + right * i * TILE;
            let a = axis.point(entrance - sign * TILE, across);
            let b = axis.point(exit + sign * TILE, across);
            if clear_shortcut(&world.nav, &a, &b, profile) {
                lanes.push(Lane {
                    across,
                    pressure: 0,
                    merge: 0,
                });
            }
        }
        if yield_exit && size > 1 && lanes.len() > size {
            lanes.remove(0);
        }
        // A lone file has no sideways room at the jamb. Line it up at
        // most one diameter earlier, without pulling anyone backwards.
        for i in 0..lanes.len() {
            let side = lanes[i].across;
            if (i == 0 || (lanes[i - 1].across - side).abs() > TILE)
                && (i + 1 == lanes.len() || (lanes[i + 1].across - side).abs() > TILE)
            {
                lanes[i].merge = 2 * radius;
            }
        }
    }
    let approach = entrance - sign * (radius + if opposed { APPROACH_BUFFER } else { 500 });
    let leave = exit + sign * (radius + if opposed { 1120 } else { 1000 });
    // If the queue won't fit on the approach, let aligned units look
    // straight through instead of braking at the same staging point.
    let through = !opposed
        && queue.len() as i64 * i64::from(2 * radius + 100)
            > lanes.len() as i64 * i64::from((approach - axis.along(&center)).abs());
    queue.sort_unstable_by_key(|(id, pos)| (-sign * axis.along(pos), *id));
    for (id, from) in queue {
        let goal = &march.orders[&id].goal;
        // An approaching rank may still slide along the wall. Never
        // reverse to an old staging point or turn a body inside the door.
        let here = axis.along(&from);
        let enter = if opposed && sign * (approach - here) < 0 {
            here
        } else {
            approach
        };
        let cutoff = if opposed { entrance } else { approach };
        if sign * (cutoff - here) < radius || sign * (axis.along(goal) - leave) < radius {
            continue;
        }
        let mut best = None;
        let mut cost = i64::MAX;
        let limit = dist_milli(from.x, from.y, goal.x, goal.y) + if opposed { 9100 } else { 3200 };
        for (idx, lane) in lanes.iter().enumerate() {
            let turn = lane.across - axis.across(&from);
            if turn.abs() > if opposed { 8500 } else { 4500 } {
                continue;
            }
            let lead = lane.merge.min(turn.abs()).min(sign * (enter - here));
            let p = axis.point(enter - sign * lead, lane.across);
            let q = axis.point(leave, lane.across);
            // Credit the straight merge run as queue space; still check the
            // complete physical segment from the actual turn to the exit.
            let path = dist_milli(from.x, from.y, p.x, p.y)
                + dist_milli(q.x, q.y, goal.x, goal.y)
                + i64::from((leave - enter).abs());
            if path > limit {
                continue;
            }
            // Price the queue in walking distance. Avoid weaving; gently
            // favour the right when two paths cost about the same.
            let score = path + i64::from(lane.pressure + turn.abs() / 2 - right * turn / 5);
            if score < cost
                && clear_shortcut(&world.nav, &from, &p, profile)
                && clear_shortcut(&world.nav, &p, &q, profile)
                && clear_shortcut(&world.nav, &q, goal, profile)
            {
                best = Some((idx, p, q));
                cost = score;
            }
        }
        if let Some((idx, p, q)) = best
            && let Some(e) = world.entities.get_mut(id)
        {
            lanes[idx].pressure += if opposed { QUEUE_COST } else { 1000 };
            if through
                && (axis.across(&from) - lanes[idx].across).abs() <= radius
                && clear_shortcut(&world.nav, &from, &q, profile)
            {
                e.replace_waypoints(vec![q, goal.clone()]);
            } else {
                e.replace_waypoints(vec![p, q, goal.clone()]);
            }
        }
    }
    incoming
}
