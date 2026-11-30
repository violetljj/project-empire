use empire_contracts::generated::{EntityDefFootprintShape, Vec2i};

use super::{NavGrid, TravelProfile, clear_sweep, plan_route, route_around_obstacle};
use crate::math::dist_sq_big_int;

const SECTORS: [(i32, i32); 8] = [
    (0, -1),
    (1, -1),
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
];

pub struct DockOccupant {
    pub position: Vec2i,
    pub radius: i32,
}

pub struct WorkSite {
    pub position: Vec2i,
    pub shape: EntityDefFootprintShape,
    pub size: (i32, i32),
    pub radius: i32,
    pub farm: bool,
}

pub fn work_approach(
    nav: &NavGrid,
    worker: (u32, &Vec2i),
    target: &WorkSite,
    profile: TravelProfile<'_>,
    bodies: &[DockOccupant],
    rotation: usize,
) -> Vec<Vec2i> {
    let hx = target.size.0 * 500;
    let hy = target.size.1 * 500;
    let gap = profile.radius + 70;
    let (id, worker) = worker;
    let mut berths = Vec::new();
    for rank in 0..SECTORS.len() {
        let (dx, dy) = SECTORS[(id as usize + rank + rotation) % SECTORS.len()];
        let mut add = |x: i32, y: i32| {
            let point = Vec2i {
                x: target.position.x + x,
                y: target.position.y + y,
            };
            if bodies.iter().any(|b| {
                sq(&point, &b.position) < i128::from(profile.radius + b.radius + 48).pow(2)
            }) || !clear_sweep(nav, &point, &point, profile)
            {
                return;
            }
            let travel = sq(&point, worker);
            berths.push((rank, travel, point));
        };
        if target.farm {
            add(dx * 450, dy * 450);
        } else if target.shape == EntityDefFootprintShape::Circle {
            let dist = target.radius + gap;
            let offset = if dx != 0 && dy != 0 {
                dist * 707 / 1000
            } else {
                dist
            };
            add(dx * offset, dy * offset);
        } else if dx != 0 && dy != 0 {
            let (near, far) = (gap * 7 / 25, gap * 24 / 25);
            add(dx * (hx + far), dy * (hy + near));
            add(dx * (hx + near), dy * (hy + far));
            add(dx * (hx + gap), dy * (hy + gap));
        } else {
            let half = if dx != 0 { hy } else { hx };
            for along in (-half..=half).step_by(250) {
                add(
                    if dx != 0 { dx * (hx + gap) } else { along },
                    if dy != 0 { dy * (hy + gap) } else { along },
                );
            }
        }
    }
    berths.sort_by_key(|&(rank, travel, _)| (if rotation != 0 { rank } else { 0 }, travel, rank));
    for (_, _, point) in &berths {
        if clear_sweep(nav, worker, point, profile) {
            return vec![point.clone()];
        }
    }
    for (_, _, point) in berths {
        let path = if nav.shortcut_mask(profile.mask) == profile.mask {
            route_around_obstacle(nav, worker, &point, profile, None)
        } else {
            plan_route(nav, worker, &point, profile, None)
        };
        if !path.is_empty() {
            return path;
        }
    }
    Vec::new()
}

pub(super) fn sq(a: &Vec2i, b: &Vec2i) -> i128 {
    dist_sq_big_int(a.x, a.y, b.x, b.y)
}
