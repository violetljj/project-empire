//! A through-market leases the whole rectangle, but only its two rows of
//! shops are walls. Everyone (including an enemy) may use the road. Unlike
//! a gate this cannot be closed by changing ownership or diplomacy.
use crate::nav::NavGrid;
use empire_contracts::generated::EntityDefFootprint;

pub fn open(f: &EntityDefFootprint, (w, h): (i32, i32)) -> bool {
    f.arcade_width
        .is_some_and(|front| w.max(h) == front && w != h)
}

pub(super) fn alternative(f: &EntityDefFootprint, w: i32, h: i32) -> bool {
    // Only on the resolved, unbuilt square. An arbitrary length, a thin
    // sliver, or a partial-width packet is not a legal street building.
    f.arcade_width.is_some_and(|front| {
        f.tiles_x == f.tiles_y && w.max(h) == front && Some(w.min(h)) == f.tiles_y
    })
}

pub fn wings((x, y): (i32, i32), (w, h): (i32, i32)) -> [(i32, i32, i32, i32); 2] {
    if w > h {
        [(x, y, 1, h), (x + w - 1, y, 1, h)]
    } else {
        [(x, y, w, 1), (x, y + h - 1, w, 1)]
    }
}

pub(in crate::engine) fn stamp(
    nav: &mut NavGrid,
    (x, y): (i32, i32),
    (w, h): (i32, i32),
    delta: i32,
    team: Option<i32>,
    street: bool,
) {
    if !street {
        nav.stamp_obstacle(x, y, w, h, delta, team);
        return;
    }
    for (a, b, width, height) in wings((x, y), (w, h)) {
        nav.stamp_obstacle(a, b, width, height, delta, None);
    }
    let i = i32::from(w > h);
    let j = 1 - i;
    nav.reserve_passage(x + i, y + j, w - 2 * i, h - 2 * j, delta);
}
