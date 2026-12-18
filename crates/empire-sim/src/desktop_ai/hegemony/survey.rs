//! Choose a reachable frontier from a seat's explored terrain. A local search around
//! the unit cannot find a side road once its entire immediate neighbourhood is charted.
use std::collections::{BTreeMap, VecDeque};

use empire_contracts::generated::Vec2i;

use crate::engine::{PlayerView, VisibleEntityView, plots};

use super::tagged;

const ADJACENT: [(i32, i32); 4] = [(0, -1), (-1, 0), (1, 0), (0, 1)];

pub(super) fn destination(
    view: &PlayerView,
    from: &Vec2i,
    failed: &BTreeMap<u32, u32>,
) -> Option<Vec2i> {
    let width = view.map_width;
    let height = view.map_height;
    let index = |x: i32, y: i32| {
        ((0..width).contains(&x) && (0..height).contains(&y)).then_some((y * width + x) as usize)
    };
    let origin = (from.x.div_euclid(1000), from.y.div_euclid(1000));
    let home = view
        .own_entities
        .iter()
        .find(|e| e.hp > 0 && tagged(view, &e.def_id, "town_center"))
        .map_or(origin, |e| (e.x.div_euclid(1000), e.y.div_euclid(1000)));
    let axis = (width - 1 - 2 * home.0, height - 1 - 2 * home.1);
    let scale = axis.0.abs().max(axis.1.abs()).max(1);

    let mut best = None;
    reachable(view, origin, |x, y, steps, border| {
        let key = (y * width + x) as u32;
        if !border || steps == 0 || failed.get(&key).is_some_and(|until| *until > view.tick) {
            return;
        }
        let mut unseen = 0;
        for dy in -3..=3 {
            for dx in -3..=3 {
                if dx * dx + dy * dy <= 9
                    && index(x + dx, y + dy).is_some()
                    && !view.is_explored(x + dx, y + dy)
                {
                    unseen += 1;
                }
            }
        }
        // Prefer the nearer half of the board. Within it, compare fresh sight, lateral
        // distance from the home-to-centre line and actual walking cost, in tile units.
        let (hx, hy) = (x - home.0, y - home.1);
        let far_half = 2 * (hx * axis.0 + hy * axis.1) > axis.0 * axis.0 + axis.1 * axis.1;
        let flank = (hx * axis.1 - hy * axis.0).abs() / scale;
        let rank = (far_half, steps - unseen * 3 - flank.min(18), steps, y, x);
        if best.is_none_or(|previous| rank < previous) {
            best = Some(rank);
        }
    });
    best.map(|(_, _, _, y, x)| Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    })
}

/// Visit charted, walkable approaches reachable from this particular detachment.
pub(super) fn reachable(
    view: &PlayerView,
    origin: (i32, i32),
    visit: impl FnMut(i32, i32, i32, bool),
) {
    reachable_without(view, origin, None, visit);
}

pub(super) fn reachable_without(
    view: &PlayerView,
    origin: (i32, i32),
    ignored: Option<u32>,
    visit: impl FnMut(i32, i32, i32, bool),
) {
    walk(view, origin, ignored, true, visit);
}

pub(super) fn capture_approach(
    view: &PlayerView,
    origin: (i32, i32),
    region: &str,
    marker: &Vec2i,
) -> Option<(i32, Vec2i)> {
    let mut best = None;
    walk(view, origin, None, false, |x, y, steps, _| {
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

/// Walking surveys share the same observed barriers. The roof reserves the
/// whole plot for construction, but only its wings block a scout or a cart.
pub(super) fn obstacles(
    view: &PlayerView,
    include: impl Fn(&VisibleEntityView) -> bool,
    mut block: impl FnMut(i32, i32, i32, i32),
) {
    for e in view
        .visible_entities()
        .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none() && include(e))
    {
        let Some(def) = view.resolved_defs.get(&e.def_id) else {
            continue;
        };
        if !def.footprint.blocks_movement {
            continue;
        }
        let w = e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
        let h = e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
        let left = (e.x - 500 * w).div_euclid(1000);
        let top = (e.y - 500 * h).div_euclid(1000);
        if e.open_passage {
            for (x, y, width, height) in plots::wings((left, top), (w, h)) {
                block(x, y, width, height);
            }
        } else {
            block(left, top, w, h);
        }
    }
}

fn walk(
    view: &PlayerView,
    origin: (i32, i32),
    ignored: Option<u32>,
    avoid_enemy: bool,
    mut visit: impl FnMut(i32, i32, i32, bool),
) {
    let index = |x: i32, y: i32| {
        ((0..view.map_width).contains(&x) && (0..view.map_height).contains(&y))
            .then_some((y * view.map_width + x) as usize)
    };
    let Some(start) = index(origin.0, origin.1) else {
        return;
    };
    let mut closed = vec![false; view.fog.len()];
    obstacles(
        view,
        |e| Some(e.id) != ignored,
        |left, top, w, h| {
            for y in top..top + h {
                for x in left..left + w {
                    if let Some(i) = index(x, y) {
                        closed[i] = true;
                    }
                }
            }
        },
    );
    // A survey party is not an assault group. Route around visible guard posts and troops.
    for enemy in view
        .visible_enemies
        .iter()
        .filter(|e| avoid_enemy && e.hp > 0 && tagged(view, &e.def_id, "military"))
    {
        let (cx, cy) = (enemy.x.div_euclid(1000), enemy.y.div_euclid(1000));
        for dy in -4..=4 {
            for dx in -4..=4 {
                if dx * dx + dy * dy <= 16
                    && let Some(i) = index(cx + dx, cy + dy)
                {
                    closed[i] = true;
                }
            }
        }
    }

    let mut queue = VecDeque::from([(origin.0, origin.1, 0)]);
    closed[start] = true;
    while let Some((x, y, steps)) = queue.pop_front() {
        let mut border = false;
        for (dx, dy) in ADJACENT {
            let (nx, ny) = (x + dx, y + dy);
            let Some(i) = index(nx, ny) else { continue };
            if !view.is_explored(nx, ny) {
                border = true;
                continue;
            }
            if closed[i] {
                continue;
            }
            closed[i] = true;
            if super::road::traversable(view, nx, ny) {
                queue.push_back((nx, ny, steps + 1));
            }
        }
        visit(x, y, steps, border);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::map::TerrainType;
    use serde_json::Value;
    use std::sync::Arc;

    #[test]
    fn traverses_charted_land_to_a_frontier_beyond_local_sight() {
        let fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
        config.map.terrain.fill(TerrainType::Grass);
        // There is exactly one ford and no bridge. A scout must be able
        // to cross it, but only after this seat has charted it.
        config.map.bridges = None;
        for y in 0..config.map.height {
            config.map.terrain[(y * config.map.width + 12) as usize] = if y == 8 {
                TerrainType::ShallowWater
            } else {
                TerrainType::DeepWater
            };
        }
        config.map.placements.clear();
        config.map.player_starts.clear();
        let registry =
            ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"]).unwrap()).unwrap();
        let engine = Engine::new(Arc::new(registry), config).unwrap();
        let mut view = engine.world().player_view(0).unwrap();
        let width = view.map_width;
        view.fog = (0..width * view.map_height)
            .map(|i| u8::from(i % width < 21))
            .collect::<Vec<_>>()
            .into();
        let origin = Vec2i { x: 1500, y: 8500 };
        let goal = destination(&view, &origin, &BTreeMap::new()).unwrap();
        assert_eq!(goal.x, 20_500);
        let blocked: BTreeMap<_, _> = (0..view.map_height)
            .map(|y| ((width * y + 20) as u32, view.tick + 10))
            .collect();
        assert!(destination(&view, &origin, &blocked).is_none());
        let mut fog = view.fog.to_vec();
        fog[(8 * width + 12) as usize] = 0;
        view.fog = fog.into();
        reachable(&view, (1, 8), |x, _, _, _| assert!(x < 12));
    }
}
