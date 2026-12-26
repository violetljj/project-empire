use std::collections::BTreeMap;

use crate::math::length_from_sq;
use empire_contracts::generated::Vec2i;

mod traffic;
use super::{AgentFrame, NavGrid, OrcaAgent, TravelProfile, VelocityMap, clear_sweep};
pub(super) use traffic::YieldFrame;

const ROTATIONS: [(i32, i32); 4] = [(906, 422), (642, 766), (258, 965), (0, 1000)];
const ZERO: Vec2i = Vec2i { x: 0, y: 0 };

pub fn toward(from: &Vec2i, target: &Vec2i, speed: i32) -> Vec2i {
    step::<false>(from, target, speed).1
}

pub(super) fn step_with_progress(from: &Vec2i, target: &Vec2i, speed: i32) -> (i64, Vec2i) {
    step::<true>(from, target, speed)
}

// Progress uses floor(sqrt), speed limiting uses ceil(sqrt). Both follow
// from one root. A steering-only request need not measure a short step.
fn step<const MEASURE: bool>(from: &Vec2i, target: &Vec2i, speed: i32) -> (i64, Vec2i) {
    let (dx, dy) = (
        i64::from(target.x) - i64::from(from.x),
        i64::from(target.y) - i64::from(from.y),
    );
    let speed = i64::from(speed);
    let distance_sq = dx * dx + dy * dy;
    let floor = if MEASURE {
        length_from_sq(distance_sq)
    } else {
        0
    };
    if distance_sq <= speed * speed {
        return (
            floor,
            Vec2i {
                x: dx as i32,
                y: dy as i32,
            },
        );
    }
    let length = if MEASURE {
        floor + i64::from(floor * floor != distance_sq)
    } else {
        length_from_sq(distance_sq - 1) + 1
    };
    (
        floor,
        Vec2i {
            x: (dx * speed / length) as i32,
            y: (dy * speed / length) as i32,
        },
    )
}

#[test]
fn one_root_matches_independent_progress_and_speed_limit() {
    let from = Vec2i { x: 17600, y: -340 };
    for dx in [-50500, -320, -3, 0, 3, 4000, 60000] {
        for dy in [-4000, -4, 0, 1, 4, 3000, 23950] {
            let to = Vec2i {
                x: from.x + dx,
                y: from.y + dy,
            };
            for speed in [0, 4, 5, 6, 80, 5000, 18000] {
                let (distance, v) = step_with_progress(&from, &to, speed);
                assert_eq!(
                    distance,
                    crate::math::dist_milli(from.x, from.y, to.x, to.y)
                );
                assert_eq!(v, toward(&from, &to, speed));
            }
        }
    }
}

fn squared(point: &Vec2i) -> i64 {
    i64::from(point.x).pow(2) + i64::from(point.y).pow(2)
}

fn swept(nav: &NavGrid, a: &OrcaAgent, v: &Vec2i, p: TravelProfile<'_>) -> bool {
    clear_sweep(
        nav,
        &a.position(),
        &Vec2i {
            x: a.x + v.x,
            y: a.y + v.y,
        },
        p,
    )
}

pub fn terrain_velocity(
    nav: &NavGrid,
    a: &OrcaAgent,
    v: Vec2i,
    p: TravelProfile<'_>,
    preferred: &Vec2i,
) -> Vec2i {
    if v == ZERO || swept(nav, a, &v, p) {
        return v;
    }
    let side =
        if i64::from(v.x) * i64::from(preferred.y) - i64::from(v.y) * i64::from(preferred.x) < 0 {
            -1
        } else {
            1
        };
    let x = Vec2i { x: v.x, y: 0 };
    let y = Vec2i { x: 0, y: v.y };
    let axes = if v.x.abs() >= v.y.abs() {
        [x, y]
    } else {
        [y, x]
    };
    let v_sq = squared(&v);
    for axis in &axes {
        if squared(axis) * 10 >= v_sq * 9 && swept(nav, a, axis, p) {
            return axis.clone();
        }
    }
    for (cos, sin) in ROTATIONS {
        for sign in [side, -side] {
            let tangent = Vec2i {
                x: ((i64::from(v.x) * i64::from(cos) - i64::from(v.y) * i64::from(sign * sin))
                    / 1000) as i32,
                y: ((i64::from(v.y) * i64::from(cos) + i64::from(v.x) * i64::from(sign * sin))
                    / 1000) as i32,
            };
            if tangent != ZERO && swept(nav, a, &tangent, p) {
                return tangent;
            }
        }
    }
    axes.into_iter()
        .find(|a_v| *a_v != ZERO && swept(nav, a, a_v, p))
        .unwrap_or(ZERO)
}

pub struct YieldBody<'a> {
    pub profile: TravelProfile<'a>,
    pub owner: i32,
    pub trader: bool,
    pub needs_bend: bool,
    pub may_edge: bool,
    pub idle: bool,
    pub target_id: Option<i32>,
    pub goal: Option<&'a Vec2i>,
    pub group: Option<u64>,
    pub shared: bool,
}

struct Request {
    distance_sq: i64,
    walker: OrcaAgent,
    dx: i64,
    dy: i64,
    length: i64,
    cross: i64,
    bend: bool,
}

fn sidestep(nav: &NavGrid, parked: &OrcaAgent, p: TravelProfile<'_>, r: &Request) -> Option<Vec2i> {
    let offset = r.cross.abs() / r.length;
    let distance = i64::from(parked.radius + r.walker.radius + 30) - offset;
    let speed = distance.min(i64::from(parked.speed * 2 / 3).max(1));
    if speed < 1 {
        return None;
    }
    let side: i64 = if r.cross > 0 { 1 } else { -1 };
    let tangent = |sign, step| Vec2i {
        x: (-r.dy * sign * step / r.length) as i32,
        y: (r.dx * sign * step / r.length) as i32,
    };
    for sign in [side, -side] {
        let travel = if sign == side {
            distance
        } else {
            distance + 2 * offset
        };
        if swept(nav, parked, &tangent(sign, travel), p) {
            return Some(tangent(sign, speed));
        }
    }
    // A cart or a marching file may be aiming for a bend in the aisle,
    // not its exit. A perpendicular dodge can hit the wall on both
    // sides. Follow the wall briefly, then let the normal sidestep win.
    if r.bend {
        let step = speed as i32;
        let x = Vec2i {
            x: r.dx.signum() as i32 * step,
            y: 0,
        };
        let y = Vec2i {
            x: 0,
            y: r.dy.signum() as i32 * step,
        };
        let along = if r.dy.abs() >= r.dx.abs() {
            [y, x]
        } else {
            [x, y]
        };
        if let Some(v) = along
            .into_iter()
            .find(|v| *v != ZERO && swept(nav, parked, v, p))
        {
            return Some(v);
        }
    }
    let partial = tangent(side, speed);
    swept(nav, parked, &partial, p).then_some(partial)
}

pub fn yield_to_traffic<'a>(
    nav: &NavGrid,
    frame: &AgentFrame,
    body: impl Fn(i32) -> Option<YieldBody<'a>>,
    velocities: &mut impl VelocityMap,
    scratch: &mut Vec<i32>,
) {
    let traffic = YieldFrame::new(frame, |id| {
        velocities.velocity(id).is_none()
            && body(id).is_some_and(|b| b.idle && b.target_id.is_none())
    });
    yield_from(nav, &traffic, body, |b| b.goal, Some, velocities, scratch);
}

fn delayed_length(
    walker: &OrcaAgent,
    velocity: Option<&Vec2i>,
    dx: i64,
    dy: i64,
    sq: i64,
) -> Option<i64> {
    let projection = |x: i32, y: i32| 5 * (i64::from(x) * dx + i64::from(y) * dy);
    let progress = velocity.map(|v| projection(v.x, v.y).min(projection(walker.vx, walker.vy)));
    let scale = 4 * i64::from(walker.speed);
    if scale > 0
        && let Some(progress) = progress
    {
        // max + ceil(min / 2) bounds ceil(length) from above. An unobstructed
        // walker passing this stricter test needs neither a root nor a lookup.
        let (u, v) = (dx.abs(), dy.abs());
        let upper = u.max(v) + (u.min(v) + 1) / 2;
        if scale
            .checked_mul(upper)
            .is_some_and(|bound| progress >= bound)
        {
            return None;
        }
    }
    let length = length_from_sq(sq - 1) + 1;
    progress
        .is_none_or(|p| p < scale * length)
        .then_some(length)
}

#[test]
fn traffic_delay_matches_both_exact_progress_thresholds() {
    for dx in [-52_701_i64, -40, 0, 3, 40, 300, 1085, 12_470] {
        for dy in [-4020_i64, -40, 0, 4, 40, 400, 2399] {
            let sq = dx * dx + dy * dy;
            for speed in [0, 1, 4, 5, 50, 100, 125] {
                if sq <= i64::from(speed).pow(2) {
                    continue;
                }
                let length = (sq - 1).isqrt() + 1;
                let threshold = 4 * i64::from(speed) * length;
                let fast =
                    |x: i32, y: i32| 5 * (i64::from(x) * dx + i64::from(y) * dy) >= threshold;
                let cases = [(0, 0), (4, 0), (80, 0), (48, 64), (80, 80), (-80, -40)];
                for (vx, vy) in cases {
                    let walker = OrcaAgent {
                        id: 1,
                        x: 0,
                        y: 0,
                        vx,
                        vy,
                        speed,
                        radius: 300,
                        moving: true,
                        layer: None,
                    };
                    assert_eq!(delayed_length(&walker, None, dx, dy, sq), Some(length));
                    for (x, y) in cases {
                        let v = Vec2i { x, y };
                        let expected = (!(fast(x, y) && fast(vx, vy))).then_some(length);
                        assert_eq!(delayed_length(&walker, Some(&v), dx, dy, sq), expected);
                    }
                }
            }
        }
    }
}

/// Movement can read the waypoint directly and defer team, order, and
/// resident-job metadata until the walker actually needs space.
pub(super) fn yield_from<'a, Row>(
    nav: &NavGrid,
    traffic: &YieldFrame<'_>,
    source: impl Fn(i32) -> Option<Row>,
    goal: impl Fn(&Row) -> Option<&'a Vec2i>,
    body: impl Fn(Row) -> Option<YieldBody<'a>>,
    velocities: &mut impl VelocityMap,
    scratch: &mut Vec<i32>,
) {
    let (frame, largest) = (traffic.frame, traffic.largest);
    if largest == 0 {
        return;
    }
    let read = |id| source(id).and_then(&body);
    let mut requests = BTreeMap::<i32, Request>::new();
    for walker in frame.agents().iter().filter(|a| a.moving) {
        if !traffic.may_be_blocked(walker) {
            continue;
        }
        let Some(row) = source(walker.id) else {
            continue;
        };
        let Some(goal) = goal(&row) else { continue };
        let (dx, dy) = (i64::from(goal.x - walker.x), i64::from(goal.y - walker.y));
        let sq = dx * dx + dy * dy;
        if sq <= i64::from(walker.speed).pow(2) {
            continue;
        }
        let Some(length) = delayed_length(walker, velocities.velocity(walker.id), dx, dy, sq)
        else {
            continue;
        };
        let Some(unit) = body(row) else { continue };
        let lookahead = if unit.trader && unit.needs_bend {
            walker.speed * 8
        } else {
            4 * walker.speed
        };
        traffic.visit_parked(
            walker,
            walker.radius + largest + lookahead,
            scratch,
            |parked| {
                let id = parked.id;
                if parked.moving
                    || parked.speed == 0
                    || parked.layer != walker.layer
                    || velocities.velocity(id).is_some()
                {
                    return;
                }
                // A broad-phase cell is much larger than a sidestep. Reject
                // by exact geometry before looking up orders and resident jobs.
                let (px, py) = (
                    i64::from(parked.x - walker.x),
                    i64::from(parked.y - walker.y),
                );
                let clearance = i64::from(walker.radius + parked.radius + 30);
                let distance_sq = px * px + py * py;
                if distance_sq > (clearance + i64::from(lookahead)).pow(2) {
                    return;
                }
                let (along, cross) = (px * dx + py * dy, dx * py - dy * px);
                if along <= 0 || cross.abs() >= clearance * length {
                    return;
                }
                let Some(other) = read(id) else { return };
                let teammate = unit.group.is_some() && unit.group == other.group;
                if !other.idle
                    || unit.trader && (!other.may_edge || unit.owner != other.owner)
                    || other.target_id.is_some()
                    || unit.target_id == Some(id)
                    || unit.owner != other.owner
                        && (unit.profile.team.is_none() || unit.profile.team != other.profile.team)
                    || teammate && !(nav.street_traffic && unit.shared)
                {
                    return;
                }
                // A parked rank can cover the end of a short docking step even
                // when its centre projects just past that waypoint.
                let bend = unit.needs_bend && other.may_edge && unit.owner == other.owner;
                let covers =
                    (teammate || bend) && (dx - px).pow(2) + (dy - py).pow(2) < clearance.pow(2);
                if along >= sq && !covers
                    || requests
                        .get(&id)
                        .is_some_and(|r| (distance_sq, walker.id) >= (r.distance_sq, r.walker.id))
                {
                    return;
                }
                requests.insert(
                    id,
                    Request {
                        distance_sq,
                        walker: *walker,
                        dx,
                        dy,
                        length,
                        cross,
                        bend,
                    },
                );
            },
        );
    }
    for (id, request) in requests {
        if let Some(parked) = frame.get(id)
            && let Some(other) = read(id)
            && let Some(v) = sidestep(nav, parked, other.profile, &request)
        {
            velocities.set_velocity(id, v);
        }
    }
}
