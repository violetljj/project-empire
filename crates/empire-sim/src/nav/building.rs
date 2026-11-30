use empire_contracts::generated::Vec2i;

use super::{NavGrid, TravelProfile, clear_sweep, plan_route};
use crate::math::{MILLI_TILE, dist_sq_big_int};

const DOCK_MARGIN: i32 = 80;
const MELEE_BUILDING_MARGIN: i32 = 130;

pub fn building_strike_reach(
    range: i32,
    projectile_speed: i32,
    radius: i32,
    extra_range: i32,
) -> i32 {
    let dock = radius + DOCK_MARGIN;
    let desired = range + extra_range;
    dock.max(if projectile_speed <= 0 {
        desired.min(radius + MELEE_BUILDING_MARGIN)
    } else {
        desired
    })
}

pub fn in_building_strike_range(
    from: &Vec2i,
    center: &Vec2i,
    footprint: (i32, i32),
    reach: i32,
) -> bool {
    let dx = 0.max((from.x - center.x).abs() - footprint.0 * MILLI_TILE / 2);
    let dy = 0.max((from.y - center.y).abs() - footprint.1 * MILLI_TILE / 2);
    i64::from(dx).pow(2) + i64::from(dy).pow(2) <= i64::from(reach).pow(2)
}

/// Approach the closest accessible face of the footprint with room for the hull.
pub fn building_attack_path(
    nav: &NavGrid,
    from: &Vec2i,
    center: &Vec2i,
    footprint: (i32, i32),
    profile: TravelProfile<'_>,
) -> Vec<Vec2i> {
    let (hx, hy) = (footprint.0 * MILLI_TILE / 2, footprint.1 * MILLI_TILE / 2);
    let (left, right, top, bottom) = (center.x - hx, center.x + hx, center.y - hy, center.y + hy);
    let gap = profile.radius + DOCK_MARGIN;
    let (x, y) = (from.x.clamp(left, right), from.y.clamp(top, bottom));
    let mut candidates = vec![
        Vec2i { x, y: top - gap },
        Vec2i { x, y: bottom + gap },
        Vec2i { x: left - gap, y },
        Vec2i { x: right + gap, y },
    ];
    for along in (left + MILLI_TILE / 2..right).step_by(MILLI_TILE as usize) {
        if along != x {
            candidates.push(Vec2i {
                x: along,
                y: top - gap,
            });
            candidates.push(Vec2i {
                x: along,
                y: bottom + gap,
            });
        }
    }
    for along in (top + MILLI_TILE / 2..bottom).step_by(MILLI_TILE as usize) {
        if along != y {
            candidates.push(Vec2i {
                x: left - gap,
                y: along,
            });
            candidates.push(Vec2i {
                x: right + gap,
                y: along,
            });
        }
    }
    candidates.sort_by_key(|point| {
        (
            dist_sq_big_int(from.x, from.y, point.x, point.y),
            point.y,
            point.x,
        )
    });
    for goal in candidates {
        if clear_sweep(nav, &goal, &goal, profile) {
            let path = plan_route(nav, from, &goal, profile, None);
            if !path.is_empty() {
                return path;
            }
        }
    }
    Vec::new()
}

pub struct SiegeBody {
    pub position: Vec2i,
    pub radius: i32,
    pub melee_reach: Option<i32>,
    pub last_waypoint: Option<Vec2i>,
}

pub struct SiegeBerthRequest<'a> {
    pub start: &'a Vec2i,
    pub center: &'a Vec2i,
    pub footprint: (i32, i32),
    pub profile: TravelProfile<'a>,
    pub melee_reach: Option<i32>,
    pub crew_size: usize,
    pub retry: bool,
    pub previous: Option<&'a Vec2i>,
}

struct Berth {
    point: Vec2i,
    face: usize,
    along: i32,
}

fn edge_of(x: i32, y: i32, hx: i32, hy: i32) -> usize {
    let distances = [-y - hy, x - hx, y - hy, -x - hx];
    let mut face = 0;
    for i in 1..4 {
        if distances[i] > distances[face] {
            face = i;
        }
    }
    face
}

fn edge_point(center: &Vec2i, (hx, hy): (i32, i32), face: usize, along: i32, gap: i32) -> Vec2i {
    let (x, y) = match face {
        0 => (along, -hy - gap),
        1 => (hx + gap, along),
        2 => (along, hy + gap),
        _ => (-hx - gap, along),
    };
    Vec2i {
        x: center.x + x,
        y: center.y + y,
    }
}

fn flank_route(
    nav: &NavGrid,
    request: &SiegeBerthRequest<'_>,
    (hx, hy): (i32, i32),
    berth: &Berth,
    reach: i32,
) -> Vec<Vec2i> {
    let SiegeBerthRequest {
        start,
        center,
        profile,
        ..
    } = *request;
    let outer = reach + 2 * profile.radius + DOCK_MARGIN;
    let (rx, ry) = (hx + outer, hy + outer);
    let (sx, sy) = (start.x - center.x, start.y - center.y);
    let near = edge_of(sx, sy, hx, hy);
    let entry = edge_point(
        center,
        (hx, hy),
        near,
        if near.is_multiple_of(2) {
            sx.clamp(-rx, rx)
        } else {
            sy.clamp(-ry, ry)
        },
        outer,
    );
    let stage = edge_point(center, (hx, hy), berth.face, berth.along, outer);
    if !clear_sweep(nav, &stage, &berth.point, profile) {
        return Vec::new();
    }
    let corners = [(rx, -ry), (rx, ry), (-rx, ry), (-rx, -ry)];
    let mut routes = [1i32, -1].map(|turn| {
        let mut route = vec![entry.clone()];
        let mut face = near;
        while face != berth.face {
            let (dx, dy) = corners[(face + if turn > 0 { 0 } else { 3 }) % 4];
            route.push(Vec2i {
                x: center.x + dx,
                y: center.y + dy,
            });
            face = (face as i32 + turn).rem_euclid(4) as usize;
        }
        route.push(stage.clone());
        let distance = route
            .windows(2)
            .map(|p| (p[0].x - p[1].x).abs() + (p[0].y - p[1].y).abs())
            .sum::<i32>();
        (distance, route)
    });
    routes.sort_by_key(|r| r.0);
    let outside = match near {
        0 => -sy >= ry,
        1 => sx >= rx,
        2 => sy >= ry,
        _ => -sx >= rx,
    };
    for (_, points) in routes {
        let first = usize::from(outside && clear_sweep(nav, start, &points[1], profile));
        let mut route = plan_route(nav, start, &points[first], profile, None);
        if route.is_empty()
            || !points[first..]
                .windows(2)
                .all(|p| clear_sweep(nav, &p[0], &p[1], profile))
        {
            continue;
        }
        route.extend(points.into_iter().skip(first + 1));
        route.push(berth.point.clone());
        return route;
    }
    Vec::new()
}

/// Spread melee siege units across accessible faces before routing toward a berth.
pub fn siege_approach(
    nav: &NavGrid,
    request: &SiegeBerthRequest<'_>,
    bodies: &[SiegeBody],
) -> Vec<Vec2i> {
    let SiegeBerthRequest {
        start,
        center,
        footprint,
        profile,
        melee_reach,
        crew_size,
        retry,
        previous,
    } = *request;
    let direct = || building_attack_path(nav, start, center, footprint, profile);
    let Some(reach) = melee_reach else {
        return direct();
    };
    let (hx, hy) = (footprint.0 * 500, footprint.1 * 500);
    let gap = profile.radius + DOCK_MARGIN;
    let mut loads = [0; 4];
    let mut parked = Vec::new();
    for body in bodies {
        let mut point = body.position.clone();
        if let Some(reach) = body.melee_reach {
            if let Some(goal) = &body.last_waypoint
                && ((goal.x - center.x).abs() - hx).max((goal.y - center.y).abs() - hy)
                    == body.radius + DOCK_MARGIN
            {
                point = goal.clone();
            } else if !in_building_strike_range(&point, center, footprint, reach) {
                continue;
            }
            let (dx, dy) = (point.x - center.x, point.y - center.y);
            let face = edge_of(dx, dy, hx, hy);
            loads[face] += 1;
            point = edge_point(
                center,
                (hx, hy),
                face,
                if face.is_multiple_of(2) { dx } else { dy },
                gap,
            );
        } else if body.last_waypoint.is_some() {
            continue;
        }
        parked.push((point, body.radius));
    }
    let occupied = |p: &Vec2i| {
        parked
            .iter()
            .any(|(q, r)| super::work::sq(p, q) < i128::from(r + profile.radius + 16).pow(2))
    };
    if crew_size < 2 && !retry {
        let path = direct();
        if path.last().is_some_and(|p| !occupied(p)) {
            return path;
        }
    }
    let mut candidates = Vec::new();
    for (face, &load) in loads.iter().enumerate() {
        let half = if face % 2 == 0 { hx } else { hy };
        let count = (2 * half / (2 * profile.radius + DOCK_MARGIN)).max(1);
        for i in 0..count {
            let along = (2 * i + 1) * half / count - half;
            let point = edge_point(center, (hx, hy), face, along, gap);
            if clear_sweep(nav, &point, &point, profile) {
                let used = occupied(&point);
                let repeat = retry
                    && previous.is_some_and(|p| {
                        super::work::sq(p, &point) < i128::from(profile.radius).pow(2)
                    });
                candidates.push((
                    (
                        used,
                        repeat,
                        load,
                        along.abs(),
                        super::work::sq(start, &point),
                        face,
                        along,
                    ),
                    Berth { point, face, along },
                ));
            }
        }
    }
    candidates.sort_by_key(|(rank, _)| *rank);
    for (_, berth) in candidates {
        let route = flank_route(nav, request, (hx, hy), &berth, reach);
        if !route.is_empty() {
            return route;
        }
        let path = plan_route(nav, start, &berth.point, profile, None);
        if !path.is_empty() {
            return path;
        }
    }
    direct()
}
