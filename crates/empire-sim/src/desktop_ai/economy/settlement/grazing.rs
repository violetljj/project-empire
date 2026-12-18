//! Livestock occupy the ground outside the pasture too. Prefer a clearing
//! beside the butcher, not a gap in the town's timber or ore delivery lane.
use std::ops::RangeInclusive;

use empire_contracts::generated::{EntityDef, ResourceType, SimCommand};

use super::{Sites, VisibleEntityView, tile};
use crate::desktop_ai::economy::placement::Plot;

#[cfg(test)]
mod tests;

fn in_range(x: i32, y: i32, anchor: &VisibleEntityView, radius: i32) -> bool {
    i64::from(x - anchor.x).pow(2) + i64::from(y - anchor.y).pow(2) <= i64::from(radius).pow(2)
}

// A narrow, winding lane is fine. A sealed pocket isn't: builders and
// later the regular crew need at least one visible street edge.
fn street(sites: &Sites, p: Plot) -> bool {
    (p.x..p.x + p.width)
        .any(|x| sites.open_street(x, p.y - 1) || sites.open_street(x, p.y + p.height))
        || (p.y..p.y + p.height)
            .any(|y| sites.open_street(p.x - 1, y) || sites.open_street(p.x + p.width, y))
}

fn near_lane(plot: Plot, town: &VisibleEntityView, workplace: &VisibleEntityView) -> bool {
    if plot.within(workplace, 3) {
        return true;
    }
    // Preserve three tiles to either side of the town-to-workplace segment.
    // Use tile units before squaring the cross product.
    let (x, y) = tile(town);
    let (a, b) = tile(workplace);
    let (dx, dy) = (a - x, b - y);
    let (px, py) = (plot.x + plot.width / 2 - x, plot.y + plot.height / 2 - y);
    let along = px * dx + py * dy;
    let length = dx * dx + dy * dy;
    along > 0 && along < length && i64::from(px * dy - py * dx).pow(2) <= 9 * i64::from(length)
}

/// A clear one-tile verge plus one short, visible walk to the town perimeter.
/// This is a preference, not a second pathfinder. A winding-only town falls
/// back to the usual placement search, with its original access penalties.
fn approach(sites: &Sites, def: &EntityDef, plot: Plot, town: Plot) -> bool {
    let verge = Plot {
        x: plot.x - 1,
        y: plot.y - 1,
        width: plot.width + 2,
        height: plot.height + 2,
    };
    if !sites.fits(def, verge) {
        return false;
    }
    let (mut x, mut y) = (plot.x + plot.width / 2, plot.y + plot.height / 2);
    loop {
        let dx = x.clamp(town.x, town.x + town.width - 1) - x;
        let dy = y.clamp(town.y, town.y + town.height - 1) - y;
        if dx == 0 && dy == 0 {
            return true;
        }
        if !sites.fits(
            def,
            Plot {
                x,
                y,
                width: 1,
                height: 1,
            },
        ) {
            return false;
        }
        if dx.abs() >= dy.abs() {
            x += dx.signum();
        } else {
            y += dy.signum();
        }
    }
}

pub(in crate::desktop_ai::economy) fn build(
    sites: &Sites,
    center: &VisibleEntityView,
    def: &EntityDef,
    rings: RangeInclusive<i32>,
) -> Option<SimCommand> {
    if !sites.city.available.contains(&def.id)
        || (sites.view.age as u8) < def.age as u8
        || !sites.affords(def)
    {
        return None;
    }
    let Some(herd) = sites.city.rules.as_ref().and_then(|r| r.herd.as_ref()) else {
        return sites.build(def, tile(center), *rings.start(), *rings.end());
    };
    let own = &sites.view.own_entities;
    let recipe = herd
        .pastures
        .iter()
        .find(|r| r.pasture_def_id == def.id || r.slaughter_site_def_ids.contains(&def.id));
    let mut partners = Vec::new();
    if let Some(r) = recipe {
        let shops = own
            .iter()
            .filter(|e| e.hp > 0 && r.slaughter_site_def_ids.contains(&e.def_id));
        if r.slaughter_site_def_ids.contains(&def.id) {
            // Include foundations in coverage. A stopped or unfinished post
            // needs a worker, not another building on the same pasture.
            partners.extend(own.iter().filter(|e| {
                e.hp > 0
                    && e.is_complete
                    && e.def_id == r.pasture_def_id
                    && !shops
                        .clone()
                        .any(|shop| in_range(e.x, e.y, shop, r.capture_radius_milli))
            }));
            if partners.is_empty() {
                return None;
            }
        } else {
            partners.extend(shops);
        }
    }
    let mut town = Plot::new(0, 0, sites.view.resolved_defs.get(&center.def_id)?);
    town.x = (center.x - town.width * 500).div_euclid(1000);
    town.y = (center.y - town.height * 500).div_euclid(1000);
    let lanes: Vec<_> = own
        .iter()
        .filter(|e| {
            e.hp > 0
                && matches!(
                    sites.city.workplaces.get(&e.def_id),
                    Some(ResourceType::Wood | ResourceType::Gold)
                )
        })
        .collect();
    let clear = |p: Plot| {
        !p.within(center, 5)
            && !lanes.iter().any(|work| near_lane(p, center, work))
            && approach(sites, def, p, town)
    };
    if let Some(r) = recipe.filter(|_| !partners.is_empty()) {
        // Leave room for births on the far side of the yard. Relax the
        // verge and straight route before using the outer capture ring.
        let reach = r.capture_radius_milli;
        let close = reach * 2 / 3;
        for (radius, ideal) in [(close, true), (close, false), (reach, false)] {
            for anchor in &partners {
                let order = sites.build_within_matching(def, anchor, (radius + 999) / 1000, |p| {
                    let (x, y) = (p.x * 1000 + p.width * 500, p.y * 1000 + p.height * 500);
                    in_range(x, y, anchor, radius)
                        && if ideal { clear(p) } else { street(sites, p) }
                });
                if order.is_some() {
                    return order;
                }
            }
        }
        if r.slaughter_site_def_ids.contains(&def.id) {
            // A remote butcher solves nothing and would be requested again.
            return None;
        }
    }
    let origin = tile(center);
    sites
        .find_matching(def, origin, rings.clone(), true, clear)
        .or_else(|| sites.find(def, origin, *rings.start(), *rings.end(), true))
        .map(|p| sites.order(def, p))
}
