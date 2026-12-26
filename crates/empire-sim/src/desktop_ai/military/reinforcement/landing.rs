//! A refill needs just one landing, not a formation plan. Only observed
//! obstructions count here; the simulation still validates the purchase.
#[cfg(test)]
mod tests;

use empire_contracts::generated::{EntityDef, EntityKind, Vec2i};

use crate::{
    engine::{PlayerView, VisibleEntityView, plots},
    math::MILLI_TILE as TILE,
    nav::{LAND, Sweep, terrain_passability},
    regiments::{OUTLET_ROOM, prefer_room_by},
};

fn plot(actor: &VisibleEntityView, def: &EntityDef) -> (i32, i32, i32, i32) {
    let w = actor
        .footprint_tiles_x
        .or(def.footprint.tiles_x)
        .unwrap_or(1);
    let h = actor
        .footprint_tiles_y
        .or(def.footprint.tiles_y)
        .unwrap_or(1);
    let x = (actor.x - w * TILE / 2).div_euclid(TILE);
    let y = (actor.y - h * TILE / 2).div_euclid(TILE);
    (x, y, w, h)
}

fn center(x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: x * TILE + TILE / 2,
        y: y * TILE + TILE / 2,
    }
}

pub(super) fn available(
    view: &PlayerView,
    camp: &VisibleEntityView,
    unit: &EntityDef,
    search: i32,
) -> bool {
    if search == 0 {
        return false;
    }
    let (x0, y0, w, h) = plot(camp, &view.resolved_defs[&camp.def_id]);
    let (x1, y1) = (x0 + w, y0 + h);
    let mask = unit.footprint.passability_mask;
    let radius = unit.footprint.radius_milli.unwrap_or(300);
    // Cover even a one-tile-wide alley for the shared outlet probe. Sample
    // terrain lazily, without constructing a world-sized navigation grid.
    let pad = search.max(OUTLET_ROOM as i32) + radius / TILE;
    let (left, top) = ((x0 - pad).max(0), (y0 - pad).max(0));
    let (right, bottom) = (
        (x1 + pad).min(view.map_width),
        (y1 + pad).min(view.map_height),
    );
    let index = |x: i32, y: i32| ((y - top) * (right - left) + x - left) as usize;
    let mut walls = vec![false; ((right - left) * (bottom - top)) as usize];
    let cells = view.surveyed_cells();
    let mut occupants = Vec::new();
    for actor in view
        .survey_actors()
        .filter(|a| a.hp > 0 && a.garrisoned_in_id.is_none())
    {
        let Some(def) = view.resolved_defs.get(&actor.def_id) else {
            continue;
        };
        if def.kind == EntityKind::Unit {
            let r = radius + def.footprint.radius_milli.unwrap_or(300);
            if actor.x + r >= (x0 - search) * TILE
                && actor.x - r < (x1 + search) * TILE
                && actor.y + r >= (y0 - search) * TILE
                && actor.y - r < (y1 + search) * TILE
            {
                occupants.push((actor.x, actor.y, i64::from(r).pow(2)));
            }
        } else if def.footprint.blocks_movement {
            let (x, y, width, height) = plot(actor, def);
            let mut block = |(a, b, dx, dy): (i32, i32, i32, i32)| {
                for j in b.max(top)..(b + dy).min(bottom) {
                    for i in a.max(left)..(a + dx).min(right) {
                        walls[index(i, j)] = true;
                    }
                }
            };
            if actor.open_passage {
                plots::wings((x, y), (width, height))
                    .into_iter()
                    .for_each(block);
            } else {
                block((x, y, width, height));
            }
        }
    }
    let open = |x: i32, y: i32| {
        (left..right).contains(&x)
            && (top..bottom).contains(&y)
            && !walls[index(x, y)]
            && !cells(x, y)
            && view.tile_terrain(x, y).is_some_and(|t| {
                terrain_passability(t) & mask != 0
                    || (mask & LAND != 0
                        && (view.is_bridge_tile(x, y)
                            || (view.water_frozen
                                && view.crosses_known_ice(&center(x, y), &center(x, y)))))
            })
    };
    let vacant = |p: &Vec2i| {
        occupants
            .iter()
            .all(|&(x, y, r2)| i64::from(x - p.x).pow(2) + i64::from(y - p.y).pow(2) >= r2)
    };
    let clear = |a: &Vec2i, b: &Vec2i| {
        let span = |p: i32, q: i32| {
            (p.min(q) - radius).div_euclid(TILE)..=(p.max(q) + radius).div_euclid(TILE)
        };
        let sweep = Sweep::new(a, b, radius);
        span(a.y, b.y).all(|y| span(a.x, b.x).all(|x| open(x, y) || sweep.clears_tile(x, y)))
    };
    let mut exits: Vec<_> = (x0..x1)
        .flat_map(|x| [center(x, y0 - 1), center(x, y1)])
        .chain((y0..y1).flat_map(|y| [center(x0 - 1, y), center(x1, y)]))
        .filter(|p| clear(p, p))
        .collect();
    if exits.is_empty() {
        return false;
    }
    if exits.iter().all(vacant) {
        return true;
    }
    // Men reserve destinations, not lanes. An empty side yard is useless
    // if the producer only deploys towards the larger street.
    prefer_room_by(&mut exits, clear);
    exits.iter().any(vacant)
        || (y0 - search..y1 + search).any(|y| {
            (x0 - search..x1 + search).any(|x| {
                if !open(x, y) || ((x0..x1).contains(&x) && (y0..y1).contains(&y)) {
                    return false;
                }
                let pos = center(x, y);
                vacant(&pos) && exits.iter().any(|door| clear(door, &pos))
            })
        })
}
