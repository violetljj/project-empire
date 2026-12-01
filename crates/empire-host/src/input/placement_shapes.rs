use empire_contracts::generated::{
    EntityDef, EntityDefFootprintVariableSpan, EntityKind, ResourceType,
};
use glam::{IVec2, Vec2};

use super::{
    frame::Frame,
    placement::Site,
    placement_grid::{PlacementGrid, actor_site},
};

const MAX_WALL_CELLS: usize = 20;

pub(super) fn gate_site(
    start: IVec2,
    end: IVec2,
    horizontal: Option<bool>,
    policy: Option<&EntityDefFootprintVariableSpan>,
) -> Site {
    let travel = end - start;
    let horizontal = horizontal.unwrap_or(travel.x.abs() >= travel.y.abs());
    let delta = if horizontal { travel.x } else { travel.y };
    let max = 5.min(policy.map_or(5, |p| p.max));
    let min = max.min(2.max(policy.map_or(2, |p| p.min)));
    let span = if delta == 0 {
        policy.map_or(3, |p| p.default_span)
    } else {
        delta.abs() + 1
    }
    .clamp(min, max);
    let offset = if delta == 0 {
        span / 2
    } else if delta < 0 {
        span - 1
    } else {
        0
    };
    if horizontal {
        Site::new(start - IVec2::X * offset, IVec2::new(span, 1))
    } else {
        Site::new(start - IVec2::Y * offset, IVec2::new(1, span))
    }
}

pub(super) fn wall_path(start: IVec2, end: IVec2, horizontal: bool) -> Vec<IVec2> {
    let mut point = start;
    let mut cells = vec![point];
    for axis in if horizontal { [0, 1] } else { [1, 0] } {
        while point[axis] != end[axis] && cells.len() < MAX_WALL_CELLS {
            point[axis] += (end[axis] - point[axis]).signum();
            cells.push(point);
        }
    }
    cells
}

pub(super) fn farm_snap(
    frame: &Frame<'_>,
    grid: &PlacementGrid<'_>,
    def: &EntityDef,
    point: Vec2,
    ordinary: Site,
) -> Site {
    let (mut best, mut nearest, mut clockwise) = (ordinary, f32::INFINITY, f32::NEG_INFINITY);
    for hub in frame.actors() {
        if hub.view.owner_id != frame.local_id()
            || !hub.live()
            || !hub.complete()
            || hub.kind() != EntityKind::Building
            || !hub
                .def
                .and_then(|def| def.drop_off_resources.as_ref())
                .is_some_and(|dropoff| dropoff.contains(&ResourceType::Food))
        {
            continue;
        }
        let center = Vec2::new(hub.view.x as f32, hub.view.y as f32) / 1_000.0;
        let finger = point - center;
        if finger.length_squared() > 4.5 * 4.5 {
            continue;
        }
        let hub = actor_site(hub);
        let min = hub.tile - ordinary.size;
        let max = hub.tile + hub.size;
        for y in min.y..=max.y {
            for x in min.x..=max.x {
                if x != min.x && x != max.x && y != min.y && y != max.y {
                    continue;
                }
                let site = Site::new(IVec2::new(x, y), ordinary.size);
                let field = site.tile.as_vec2() + site.size.as_vec2() * 0.5;
                let distance = field.distance_squared(point);
                let turn = finger.perp_dot(field - center);
                if (distance < nearest || (distance == nearest && turn > clockwise))
                    && grid.issue(site, def).is_none()
                {
                    (best, nearest, clockwise) = (site, distance, turn);
                }
            }
        }
    }
    best
}
