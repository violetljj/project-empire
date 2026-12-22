//! One flag, multiple approaches, no cross-turn cache.
use std::collections::VecDeque;

use empire_contracts::generated::Vec2i;

use crate::engine::PlayerView;

use super::super::road;
use super::{ADJACENT, barriers, board_index};

/// All companies are asking about the same flag. Flood back from its legal
/// goals in (distance to flag, y, x) order. FIFO preserves that tie break on
/// every layer. Resume at the next company rather than exploring the whole map.
pub(in super::super) fn capture_approaches<'a>(
    view: &'a PlayerView,
    region: &'a str,
    marker: &'a Vec2i,
) -> impl FnMut((i32, i32)) -> Option<(i32, Vec2i)> + 'a {
    let index = board_index(view);
    let target = |x: i32, y: i32| {
        let gap = (x - marker.x).pow(2) + (y - marker.y).pow(2);
        (gap <= 16 && view.known_region_id_at(x, y) == Some(region)).then_some((gap, y, x))
    };
    let blocked = barriers(view, None);
    let mut goals = Vec::new();
    for y in marker.y - 4..=marker.y + 4 {
        for x in marker.x - 4..=marker.x + 4 {
            if let Some(rank) = target(x, y)
                && let Some(i) = index(x, y)
                && !blocked[i]
                && road::traversable(view, x, y)
            {
                goals.push(rank);
            }
        }
    }
    goals.sort_unstable();
    let mut routes = vec![(0u8, 0); view.fog.len()];
    let mut queue = VecDeque::new();
    // A four-tile disk has at most 49 goals; zero denotes unreached.
    for (n, &(_, y, x)) in goals.iter().enumerate() {
        let i = (y * view.map_width + x) as usize;
        let tag = (n + 1) as u8;
        routes[i] = (tag, 0);
        queue.push_back((x, y, 0, tag));
    }
    let center = |x, y| Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    };
    move |(a, b)| {
        let start = index(a, b)?;
        if target(a, b).is_some() {
            return Some((0, center(a, b)));
        }
        while routes[start].0 == 0 {
            let (x, y, steps, tag) = queue.pop_front()?;
            for (dx, dy) in ADJACENT {
                let (nx, ny) = (x + dx, y + dy);
                let Some(i) = index(nx, ny) else { continue };
                if routes[i].0 != 0 {
                    continue;
                }
                // As in a forward walk, a company can leave an obstructed
                // starting cell but cannot enter it from a different cell.
                routes[i] = (tag, steps + 1);
                if !blocked[i] && road::traversable(view, nx, ny) {
                    queue.push_back((nx, ny, steps + 1, tag));
                }
            }
        }
        let (tag, steps) = routes[start];
        let (_, y, x) = goals[usize::from(tag) - 1];
        Some((steps, center(x, y)))
    }
}

#[cfg(test)]
fn forward(
    view: &PlayerView,
    origin: (i32, i32),
    region: &str,
    marker: &Vec2i,
) -> Option<(i32, Vec2i)> {
    let mut best = None;
    super::walk(view, origin, None, false, |x, y, steps, _| {
        let gap = (x - marker.x).pow(2) + (y - marker.y).pow(2);
        let rank = (steps, gap, y, x);
        if gap <= 16
            && view.known_region_id_at(x, y) == Some(region)
            && best.is_none_or(|old| rank < old)
        {
            best = Some(rank);
        }
    });
    best.map(|(steps, _, y, x)| {
        (
            steps,
            Vec2i {
                x: x * 1000 + 500,
                y: y * 1000 + 500,
            },
        )
    })
}

#[test]
fn shared_approach_matches_independent_walks_from_every_tile() {
    let engine = super::super::objective_tests::district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    let marker = Vec2i { x: 16, y: 4 };
    assert_eq!(view.known_region_id_at(16, 4), Some("frontier"));
    let mut gate = view.own_entities[0].clone();
    gate.def_id = view
        .resolved_defs
        .values()
        .find(|def| def.footprint.blocks_movement)
        .unwrap()
        .id
        .clone();
    gate.x = 16_500;
    gate.y = 4_500;
    gate.footprint_tiles_x = Some(5);
    gate.footprint_tiles_y = Some(1);
    gate.garrisoned_in_id = None;
    gate.open_passage = true;
    view.own_entities.push(gate);
    let mut fog = view.fog.to_vec();
    for y in 0..view.map_height {
        fog[(y * view.map_width + 8) as usize] = 0;
    }
    // Also hide the nearest target. Search must not infer its region.
    fog[(4 * view.map_width + 12) as usize] = 0;
    view.fog = fog.into();
    let mut shared = capture_approaches(&view, "frontier", &marker);
    assert_eq!(shared((-1, 4)), None);
    assert_eq!(shared((0, 0)), None);
    assert_eq!(
        shared((14, 4)),
        Some((
            0,
            Vec2i {
                x: 14_500,
                y: 4_500
            }
        ))
    );
    assert_eq!(
        shared((16, 4)),
        Some((
            0,
            Vec2i {
                x: 16_500,
                y: 4_500
            }
        ))
    );
    let origins = (0..view.map_height).flat_map(|y| (0..view.map_width).map(move |x| (x, y)));
    let mut streamed = capture_approaches(&view, "frontier", &marker);
    for origin in origins.rev() {
        let expected = forward(&view, origin, "frontier", &marker);
        assert_eq!(shared(origin), expected, "exhausted at {origin:?}");
        assert_eq!(streamed(origin), expected, "incremental at {origin:?}");
    }
    assert_eq!(capture_approaches(&view, "unseen", &marker)((16, 4)), None);
}
