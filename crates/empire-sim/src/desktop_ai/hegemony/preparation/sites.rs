//! Survey the neighbourhood once, then price only unoccupied candidate plots.
use std::ops::RangeInclusive;

use crate::{
    desktop_ai::economy::placement, economy::TileRect, engine::PlayerView,
    mechanics::BuildInfluence,
};
use empire_contracts::{
    generated::{EntityDef, EntityDefFootprintShape, EntityKind, SimCommand, Vec2i},
    map::TerrainType,
};

/// Candidates and costs refer to the centre tile. The emitted Build command
/// instead takes the footprint's top-left corner.
pub(in super::super) fn build_matching(
    view: &PlayerView,
    def: &EntityDef,
    at: &Vec2i,
    radius: RangeInclusive<i32>,
    candidate: impl Fn(i32, i32) -> Option<u32>,
) -> Option<SimCommand> {
    let w = def.footprint.tiles_x.unwrap_or(1);
    let h = def.footprint.tiles_y.unwrap_or(1);
    let max = *radius.end();
    let scan = placement::scan(view, def, (at.x, at.y), None);
    let base = scan(0, 0);
    // Cull around the rotated footprint centre, not one of its corners.
    let (cx, cy) = (base.x + w / 2, base.y + h / 2);
    let traffic =
        crate::desktop_ai::site_traffic::Traffic::observe(view, view.desktop_city.as_ref());
    let mut resolve = crate::desktop_ai::observed_def(view);
    let (mut occupied, actors) =
        view.survey_ground(|_, x, y| (x - cx).abs() <= max + 4 && (y - cy).abs() <= max + 4);
    let obstacles = actors.filter_map(|actor| {
        if actor.hp <= 0
            || (actor.x.div_euclid(1000) - cx).abs() > max + 4
            || (actor.y.div_euclid(1000) - cy).abs() > max + 4
        {
            return None;
        }
        let def = resolve(&actor.def_id)?;
        if def.kind == EntityKind::Unit {
            return None;
        }
        let w = actor
            .footprint_tiles_x
            .or(def.footprint.tiles_x)
            .unwrap_or(1);
        let h = actor
            .footprint_tiles_y
            .or(def.footprint.tiles_y)
            .unwrap_or(1);
        let (x, y) = if def.footprint.shape == EntityDefFootprintShape::Grid {
            (
                (actor.x - 500 * w).div_euclid(1000),
                (actor.y - 500 * h).div_euclid(1000),
            )
        } else {
            (actor.x.div_euclid(1000), actor.y.div_euclid(1000))
        };
        Some((x, y, w, h))
    });
    // Raster once: scanning every obstacle per candidate is quadratic in
    // crowded towns. Keep the same centre cull and whole reserved footprint.
    for (x, y, width, height) in
        obstacles.chain(traffic.occupied.iter().map(|&(x, y)| (x, y, 1, 1)))
    {
        for ty in y.max(0)..(y + height).min(view.map_height) {
            for tx in x.max(0)..(x + width).min(view.map_width) {
                occupied[(ty * view.map_width + tx) as usize] = true;
            }
        }
    }
    let influence = view
        .desktop_city
        .as_ref()
        .and_then(|city| city.rules.as_ref())
        .and_then(|rules| rules.influence.as_ref())
        .map(BuildInfluence::new)
        .filter(|area| !area.exempt(&def.id))
        .map(|mut area| {
            for anchor in view
                .own_entities
                .iter()
                .filter(|e| e.hp > 0 && e.is_complete)
            {
                area.add_anchor(&anchor.def_id, anchor.x, anchor.y);
            }
            area
        });
    let ward = view
        .desktop_city
        .as_ref()
        .and_then(|city| city.rules.as_ref())
        .and_then(|rules| rules.ward.as_ref());
    let free = |x: i32, y: i32| {
        x >= 0
            && y >= 0
            && x + w <= view.map_width
            && y + h <= view.map_height
            && (y..y + h).all(|ty| {
                let start = (ty * view.map_width + x) as usize;
                !occupied[start..start + w as usize].contains(&true)
            })
    };
    let fits = |x: i32, y: i32| {
        if traffic.outnumbered(def, x, y, w, h) {
            return false;
        }
        if ward.is_some_and(|rule| crate::mechanics::ward::snap_tile(rule, def, x, y) != (x, y)) {
            return false;
        }
        let (mut low, mut high) = (i32::MAX, i32::MIN);
        (y..y + h).all(|ty| {
            (x..x + w).all(|tx| {
                let Some(height) = view.tile_elevation(tx, ty) else {
                    return false;
                };
                low = low.min(height);
                high = high.max(height);
                high - low <= 1
                    && view.is_explored(tx, ty)
                    && !view.is_bridge_tile(tx, ty)
                    && view.tile_terrain(tx, ty).is_some_and(|t| {
                        !matches!(
                            t,
                            TerrainType::Rock | TerrainType::DeepWater | TerrainType::ShallowWater
                        )
                    })
            })
        })
    };
    let offsets = radius.flat_map(|ring| {
        (-ring..=ring).flat_map(move |dy| {
            let step = if dy.abs() == ring {
                1
            } else {
                (2 * ring) as usize
            };
            (-ring..=ring).step_by(step).map(move |dx| (dx, dy))
        })
    });
    let mut best = None;
    for (dx, dy) in offsets {
        let plot = scan(dx, dy);
        let (x, y) = (plot.x, plot.y);
        // Do not price a blocked address: checking its lane can involve
        // several road searches. Keep the same ring and first-fit order.
        if free(x, y)
            && let Some(cost) =
                candidate(x + w / 2, y + h / 2).map(|cost| (traffic.penalty(x, y, w, h), cost))
            && best.is_none_or(|(old, _, _)| cost < old)
            && fits(x, y)
            && influence.as_ref().is_none_or(|area| {
                area.covers(
                    TileRect {
                        x,
                        y,
                        width: w,
                        height: h,
                    },
                    |tx, ty| view.tile_terrain(tx, ty),
                )
            })
        {
            best = Some((cost, x, y));
            if cost == (0, 0) {
                break;
            }
        }
    }
    let (_, tile_x, tile_y) = best?;
    Some(SimCommand::Build {
        player_id: view.player_id,
        queued: None,
        builder_ids: Vec::new(),
        building_def_id: def.id.clone(),
        tile_x,
        tile_y,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    })
}
