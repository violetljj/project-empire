use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;

use super::{AgentFrame, NavGrid, OrcaAgent, TravelProfile, clear_sweep};

const ROTATIONS: [(i32, i32); 4] = [(906, 422), (642, 766), (258, 965), (0, 1000)];
const ZERO: Vec2i = Vec2i { x: 0, y: 0 };

pub fn toward(from: &Vec2i, target: &Vec2i, speed: i32) -> Vec2i {
    let (dx, dy) = (
        i64::from(target.x) - i64::from(from.x),
        i64::from(target.y) - i64::from(from.y),
    );
    let speed = i64::from(speed);
    let distance_sq = dx * dx + dy * dy;
    if distance_sq <= speed * speed {
        return Vec2i {
            x: dx as i32,
            y: dy as i32,
        };
    }
    let length = (distance_sq - 1).isqrt() + 1;
    Vec2i {
        x: (dx * speed / length) as i32,
        y: (dy * speed / length) as i32,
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
    velocities: &mut BTreeMap<i32, Vec2i>,
    scratch: &mut Vec<i32>,
) {
    let mut largest = 0;
    let mut has_idle = false;
    for a in frame.agents().iter().filter(|a| !a.moving) {
        largest = largest.max(a.radius);
        if !has_idle && a.speed != 0 && !velocities.contains_key(&a.id) {
            has_idle = body(a.id).is_some_and(|b| b.idle && b.target_id.is_none());
        }
    }
    if largest == 0 || !has_idle {
        return;
    }
    let mut requests = BTreeMap::<i32, Request>::new();
    for walker in frame.agents().iter().filter(|a| a.moving) {
        let Some(unit) = body(walker.id) else {
            continue;
        };
        let Some(goal) = unit.goal else { continue };
        let (dx, dy) = (i64::from(goal.x - walker.x), i64::from(goal.y - walker.y));
        let sq = dx * dx + dy * dy;
        if sq <= i64::from(walker.speed).pow(2) {
            continue;
        }
        let length = (sq - 1).isqrt() + 1;
        let threshold = 4 * i64::from(walker.speed) * length;
        let projection = |x: i32, y: i32| 5 * (i64::from(x) * dx + i64::from(y) * dy);
        if velocities
            .get(&walker.id)
            .is_some_and(|v| projection(v.x, v.y) >= threshold)
            && projection(walker.vx, walker.vy) >= threshold
        {
            continue;
        }
        let lookahead = if unit.trader && unit.needs_bend {
            walker.speed * 8
        } else {
            4 * walker.speed
        };
        frame.spatial.query_radius_into(
            walker.x,
            walker.y,
            walker.radius + largest + lookahead,
            scratch,
        );
        for &id in scratch.iter() {
            let Some(parked) = frame.get(id) else {
                continue;
            };
            if parked.moving
                || parked.speed == 0
                || parked.layer != walker.layer
                || velocities.contains_key(&id)
            {
                continue;
            }
            let Some(other) = body(id) else { continue };
            let teammate = unit.group.is_some() && unit.group == other.group;
            if !other.idle
                || unit.trader && (!other.may_edge || unit.owner != other.owner)
                || other.target_id.is_some()
                || unit.target_id == Some(id)
                || unit.owner != other.owner
                    && (unit.profile.team.is_none() || unit.profile.team != other.profile.team)
                || teammate && !(nav.street_traffic && unit.shared)
            {
                continue;
            }
            let (px, py) = (
                i64::from(parked.x - walker.x),
                i64::from(parked.y - walker.y),
            );
            let (along, cross) = (px * dx + py * dy, dx * py - dy * px);
            let clearance = i64::from(walker.radius + parked.radius + 30);
            // A parked rank can cover the end of a short docking step even
            // when its centre projects just past that waypoint.
            let bend = unit.needs_bend && other.may_edge && unit.owner == other.owner;
            let covers =
                (teammate || bend) && (dx - px).pow(2) + (dy - py).pow(2) < clearance.pow(2);
            if along <= 0 || along >= sq && !covers || cross.abs() >= clearance * length {
                continue;
            }
            let distance_sq = px * px + py * py;
            if distance_sq > (clearance + i64::from(lookahead)).pow(2)
                || requests
                    .get(&id)
                    .is_some_and(|r| (distance_sq, walker.id) >= (r.distance_sq, r.walker.id))
            {
                continue;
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
        }
    }
    for (id, request) in requests {
        if let Some(parked) = frame.get(id)
            && let Some(other) = body(id)
            && let Some(v) = sidestep(nav, parked, other.profile, &request)
        {
            velocities.insert(id, v);
        }
    }
}
