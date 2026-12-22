//! A roof is a valid missile target, but a worker or melee unit needs a
//! physical wall. Keep the existing rectangular dock solvers: a covered
//! street offers two smaller rectangles, nearest first, without a new scan.
use empire_contracts::generated::{EntityDefFootprint, Vec2i};

use super::{NavGrid, TravelProfile, building_attack_path, in_building_strike_range};
use crate::engine::plots;

type Size = (i32, i32);

pub(crate) fn wings(
    from: &Vec2i,
    center: &Vec2i,
    size: Size,
    fp: &EntityDefFootprint,
) -> Option<[(Vec2i, Size); 2]> {
    if !plots::open(fp, size) {
        return None;
    }
    let (w, h) = size;
    let mut sides = plots::wings((0, 0), size).map(|(x, y, width, height)| {
        (
            Vec2i {
                x: center.x + (2 * x + width - w) * 500,
                y: center.y + (2 * y + height - h) * 500,
            },
            (width, height),
        )
    });
    let far_side = if w > h {
        from.x > center.x
    } else {
        from.y > center.y
    };
    if far_side {
        sides.swap(0, 1);
    }
    Some(sides)
}

/// Point on the closest stall. A normal lot keeps its original aim and
/// bearing, rather than turning everyone to the closest point on its edge.
pub(crate) fn contact(
    from: &Vec2i,
    center: &Vec2i,
    size: Size,
    fp: &EntityDefFootprint,
) -> Option<Vec2i> {
    let [(side, (w, h)), _] = wings(from, center, size, fp)?;
    Some(Vec2i {
        x: from.x.clamp(side.x - w * 500, side.x + w * 500),
        y: from.y.clamp(side.y - h * 500, side.y + h * 500),
    })
}

pub(crate) fn in_range(
    from: &Vec2i,
    center: &Vec2i,
    size: Size,
    fp: &EntityDefFootprint,
    projectile_speed: i32,
    reach: i32,
) -> bool {
    if projectile_speed <= 0
        && let Some(face) = contact(from, center, size, fp)
    {
        return in_building_strike_range(from, &face, (0, 0), reach);
    }
    in_building_strike_range(from, center, size, reach)
}

/// Fall back to the far wing only if the near wing has no reachable berth.
pub(crate) fn route(
    from: &Vec2i,
    center: &Vec2i,
    size: Size,
    fp: &EntityDefFootprint,
    mut seek: impl FnMut(&Vec2i, Size) -> Vec<Vec2i>,
) -> Vec<Vec2i> {
    let Some(sides) = wings(from, center, size, fp) else {
        return seek(center, size);
    };
    for (wing, size) in sides {
        let path = seek(&wing, size);
        if !path.is_empty() {
            return path;
        }
    }
    Vec::new()
}

pub(crate) fn direct(
    nav: &NavGrid,
    from: &Vec2i,
    center: &Vec2i,
    size: Size,
    fp: &EntityDefFootprint,
    profile: TravelProfile<'_>,
) -> Vec<Vec2i> {
    route(from, center, size, fp, |at, area| {
        building_attack_path(nav, from, at, area, profile)
    })
}

// Stop after a handful of cells: distinguish a pocket from a street,
// not a two-block detour from a city-wide route. The caller supplies the
// edges it can see (the planner must not read the world's nav grid).
pub(crate) const YARD_SPACE: usize = 8;

pub(crate) fn yard_space(
    start: (i32, i32),
    can_step: impl Fn((i32, i32), (i32, i32)) -> bool,
) -> usize {
    let mut cells = [start; YARD_SPACE];
    let mut len = 1;
    let mut read = 0;
    while read < len {
        let from @ (x, y) = cells[read];
        read += 1;
        for to in [(x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)] {
            if !cells[..len].contains(&to) && can_step(from, to) {
                cells[len] = to;
                len += 1;
                if len == YARD_SPACE {
                    return len;
                }
            }
        }
    }
    len
}
