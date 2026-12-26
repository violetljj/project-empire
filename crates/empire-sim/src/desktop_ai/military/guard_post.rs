//! Guard follows a mobile ward. A building instead needs a defensive post
//! outside its footprint, and an idle detachment need not abandon a safe flag.
use std::collections::BTreeSet;

use empire_contracts::generated::{RegimentArchetype, RegimentView, TerrainType, Vec2i};

use super::{
    intel::{Battle, distance, point},
    strategy::Mission,
};
use crate::engine::{PlayerView, VisibleEntityView};

pub(in crate::desktop_ai) const STATION_RADIUS: i64 = 5_500;

fn land(view: &PlayerView, x: i32, y: i32) -> bool {
    view.tile_terrain(x, y).is_some_and(|tile| {
        !matches!(
            tile,
            TerrainType::Rock | TerrainType::DeepWater | TerrainType::ShallowWater
        )
    })
}

pub(in crate::desktop_ai) fn approach(
    view: &PlayerView,
    building: &VisibleEntityView,
    from: &Vec2i,
) -> Option<Vec2i> {
    let center = point(building);
    let (cx, cy) = (center.x.div_euclid(1000), center.y.div_euclid(1000));
    // Candidate cells and their exits are all inside the ten-tile cull.
    let cells = view.surveyed_cells();
    let obstacles: Vec<_> = view
        .survey_actors()
        .filter(|actor| {
            actor.hp > 0
                && (actor.x - center.x).abs() < 10_000
                && (actor.y - center.y).abs() < 10_000
        })
        .filter_map(|actor| {
            let footprint = &view.resolved_defs.get(&actor.def_id)?.footprint;
            let w = actor.footprint_tiles_x.or(footprint.tiles_x).unwrap_or(1);
            let h = actor.footprint_tiles_y.or(footprint.tiles_y).unwrap_or(1);
            (actor.id == building.id || footprint.blocks_movement).then_some((
                (actor.x - 500 * w).div_euclid(1000),
                (actor.y - 500 * h).div_euclid(1000),
                w,
                h,
            ))
        })
        .collect();
    let open = |x, y| {
        land(view, x, y)
            && !cells(x, y)
            && !obstacles
                .iter()
                .any(|&(a, b, w, h)| a <= x && x < a + w && b <= y && y < b + h)
    };
    (cy - 5..=cy + 5)
        .flat_map(|y| (cx - 5..=cx + 5).map(move |x| (x, y)))
        .filter_map(|(x, y)| {
            let at = Vec2i {
                x: x * 1000 + 500,
                y: y * 1000 + 500,
            };
            if distance(&center, &at) > 4_500_i64.pow(2) || !open(x, y) {
                return None;
            }
            let exits = [(-1, 0), (1, 0), (0, 1), (0, -1)]
                .into_iter()
                .filter(|&(dx, dy)| open(x + dx, y + dy))
                .count();
            (exits != 0).then(|| ((exits < 3, distance(from, &at), x, y), at))
        })
        .min_by_key(|(rank, _)| *rank)
        .map(|(_, at)| at)
}

pub(super) fn cover(
    battle: &Battle,
    group: &RegimentView,
    claimed: &BTreeSet<String>,
) -> Option<Mission> {
    let town = point(battle.town?);
    if !battle.view.visible_attackers.is_empty()
        || battle.enemies.iter().any(|e| {
            distance(&town, &e.center) <= 12_000_i64.pow(2)
                || distance(&group.center, &e.center) <= 12_000_i64.pow(2)
        })
    {
        return None;
    }
    let guarded = |d: &&super::intel::District<'_>| {
        d.enemies == 0
            && distance(&town, &d.center) > STATION_RADIUS.pow(2)
            && (battle.friendly(d.region)
                || d.region.owner_player_id.is_none()
                    && d.region.controller_player_id.is_none()
                    && claimed.contains(&d.region.id))
    };
    // Let the company already marching on the flag take it; nearby pickets
    // cover their own side rather than packing the same tile or walking home.
    if let Some(post) = battle
        .districts
        .iter()
        .filter(guarded)
        .find(|d| distance(&group.center, &d.center) <= 4_000_i64.pow(2))
    {
        return Some(Mission::Hold(post.region.id.clone(), group.center.clone()));
    }
    if group.archetype != RegimentArchetype::LightCavalry {
        return None;
    }
    // A mounted reserve can watch the approach between a manned outer flag
    // and town. Keep the home alarm and short-range threats above this task.
    let outer = battle
        .districts
        .iter()
        .filter(guarded)
        .filter(|d| {
            d.ours > 0
                && (10_000_i64.pow(2)..=16_000_i64.pow(2)).contains(&distance(&town, &d.center))
        })
        .min_by_key(|d| (distance(&town, &d.center), &d.region.id))?;
    let at = Vec2i {
        x: (town.x + outer.center.x) / 2,
        y: (town.y + outer.center.y) / 2,
    };
    land(battle.view, at.x.div_euclid(1000), at.y.div_euclid(1000))
        .then(|| Mission::Hold(outer.region.id.clone(), at))
}
