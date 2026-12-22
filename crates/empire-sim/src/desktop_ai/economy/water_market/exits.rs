//! A company is delivered at once, not queued. Find a door with space for
//! the entire offer using only the same observed streets as other city jobs.
use super::{MercenaryOffer, Sites, VisibleEntityView};
use crate::math::MILLI_TILE;
use crate::regiments::prefer_room_by;
use empire_contracts::generated::{EntityKind, Vec2i};

#[derive(Clone, Copy, Eq, Ord, PartialEq, PartialOrd)]
enum Room {
    BeyondDoor,
    Doorstep,
    Spare,
}

pub(super) fn choose(sites: &Sites, market_def: &str, offer: &MercenaryOffer) -> Option<u32> {
    let count = offer.units.iter().map(|u| u.count as usize).sum();
    let radius = offer
        .units
        .iter()
        .map(|u| {
            sites.view.resolved_defs[&u.unit_def_id]
                .footprint
                .radius_milli
                .unwrap_or(300)
        })
        .max()?;
    let mut best = None;
    for market in sites
        .view
        .own_entities
        .iter()
        .filter(|m| m.hp > 0 && m.is_complete && m.def_id == market_def)
    {
        let Some(space) = room(sites, market, count, radius) else {
            continue;
        };
        let idle = market.production_queue.is_empty();
        if idle && space == Room::Spare {
            return Some(market.id);
        }
        let rank = (idle, space);
        if best.is_none_or(|(previous, _)| rank > previous) {
            best = Some((rank, market.id));
        }
    }
    best.map(|(_, id)| id)
}

fn room(sites: &Sites, market: &VisibleEntityView, need: usize, radius: i32) -> Option<Room> {
    let fp = &sites.view.resolved_defs[&market.def_id].footprint;
    let w = market.footprint_tiles_x.or(fp.tiles_x).unwrap_or(1);
    let h = market.footprint_tiles_y.or(fp.tiles_y).unwrap_or(1);
    let half = MILLI_TILE / 2;
    let x0 = (market.x - w * half).div_euclid(MILLI_TILE);
    let y0 = (market.y - h * half).div_euclid(MILLI_TILE);
    // Workers, carts and passing units also occupy a spawn position. Keep
    // them out of the static street map: a door clears as its worker moves.
    let nearby: Vec<_> = sites
        .view
        .visible_entities()
        .filter_map(|actor| {
            if actor.hp <= 0
                || actor.garrisoned_in_id.is_some()
                || (actor.x - market.x).abs() > w * half + 4 * MILLI_TILE
                || (actor.y - market.y).abs() > h * half + 4 * MILLI_TILE
            {
                return None;
            }
            let def = sites.view.resolved_defs.get(&actor.def_id)?;
            (def.kind == EntityKind::Unit).then_some((
                actor.x,
                actor.y,
                i64::from(def.footprint.radius_milli.unwrap_or(300) + radius).pow(2),
            ))
        })
        .collect();
    let vacant = |x: i32, y: i32| {
        let (cx, cy) = (x * MILLI_TILE + half, y * MILLI_TILE + half);
        nearby
            .iter()
            .all(|&(ux, uy, gap)| i64::from(cx - ux).pow(2) + i64::from(cy - uy).pow(2) >= gap)
    };
    // Doors leading into a shed or the smaller half of a split yard
    // cannot supplement a hire on the main street. Apply the same bounded
    // outlet preference as training, but only to our observed streets.
    let center = |(x, y): (i32, i32)| Vec2i {
        x: x * MILLI_TILE + half,
        y: y * MILLI_TILE + half,
    };
    let mut doors: Vec<_> = (x0..x0 + w)
        .flat_map(|x| [(x, y0 - 1), (x, y0 + h)])
        .chain((y0..y0 + h).flat_map(|y| [(x0 - 1, y), (x0 + w, y)]))
        .filter(|&(x, y)| sites.open_street(x, y))
        .map(center)
        .collect();
    doors.sort_unstable_by_key(|p| (p.y, p.x));
    prefer_room_by(&mut doors, |_, step| {
        sites.open_street(step.x.div_euclid(MILLI_TILE), step.y.div_euclid(MILLI_TILE))
    });
    let doors = doors.iter().map(|p| (p.x / MILLI_TILE, p.y / MILLI_TILE));
    let mut free = doors
        .clone()
        .filter(|&(x, y)| vacant(x, y))
        .take(need + 1)
        .count();
    if free > need {
        return Some(Room::Spare);
    }
    if free == need {
        return Some(Room::Doorstep);
    }
    // A narrow lane can fit a company in file. Probe only in congestion,
    // in straight lines from a real exit, without building another nav map.
    for (x, y) in doors {
        let dx = x - x.clamp(x0, x0 + w - 1);
        let dy = y - y.clamp(y0, y0 + h - 1);
        for step in 1..=2 {
            let (tx, ty) = (x + step * dx, y + step * dy);
            if !sites.open_street(tx, ty) {
                break;
            }
            if vacant(tx, ty) {
                free += 1;
                if free >= need {
                    return Some(Room::BeyondDoor);
                }
            }
        }
    }
    None
}
