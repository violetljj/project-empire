use crate::{
    engine::{Entity, World, interaction_path},
    nav::{DockOccupant, TravelProfile, WorkSite, find_clearance_path, work_approach},
};
use empire_contracts::generated::{EntityActionState as Action, SIM_TPS, Vec2i};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

#[derive(Clone, Copy, Serialize, Deserialize)]
pub(super) struct Checkpoint {
    pub x: i32,
    pub y: i32,
    pub tick: u32,
    pub retries: u32,
}

pub(super) fn observe(e: &Entity, tick: u32, old: Option<Checkpoint>) -> (Checkpoint, bool) {
    let mut next = Checkpoint {
        x: e.x,
        y: e.y,
        tick,
        retries: 0,
    };
    let Some(old) = old else {
        return (next, false);
    };
    if tick.wrapping_sub(old.tick) < 5 * SIM_TPS {
        return (old, false);
    }
    // A stopped column may still oscillate as units yield to one another.
    let stalled = (e.x - old.x).abs().max((e.y - old.y).abs()) < 1500;
    next.retries = if stalled {
        old.retries.saturating_add(1)
    } else {
        0
    };
    (next, stalled)
}

fn at(e: &Entity) -> Vec2i {
    Vec2i { x: e.x, y: e.y }
}

fn dist(a: &Vec2i, b: &Vec2i) -> i64 {
    i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
}

/// Pick a different, unoccupied altar face and avoid the bodies which have actually
/// stopped this escort. Moving units are not permanently stamped onto the navigation grid.
pub(super) fn detour(w: &World, escort: &Entity, altar: &Entity, retry: u32) -> Vec<Vec2i> {
    let start = at(escort);
    let fp = &w.get_def_for_entity(altar).footprint;
    let site = WorkSite {
        position: at(altar),
        shape: fp.shape,
        size: (
            altar.footprint_tiles_x.or(fp.tiles_x).unwrap_or(1),
            altar.footprint_tiles_y.or(fp.tiles_y).unwrap_or(1),
        ),
        radius: fp.radius_milli.unwrap_or(300),
        farm: false,
    };
    let fp = &w.get_def_for_entity(escort).footprint;
    let p = TravelProfile {
        radius: fp.radius_milli.unwrap_or(300),
        mask: fp.passability_mask,
        team: w.players.get(&escort.owner_id).map(|p| p.team),
        excluded_tiles: None,
    };
    let mut occupied = BTreeSet::new();
    let mut berths = Vec::new();
    for other in w
        .entities
        .roster(crate::engine::Roster::Mobile)
        .filter(|e| {
            e.id != escort.id
                && e.hp > 0
                && e.garrisoned_in_id.is_none()
                && w.get_def_for_entity(e).locomotion.is_some()
        })
    {
        let point = at(other);
        let (x, y) = (point.x.div_euclid(1000), point.y.div_euclid(1000));
        let near_start = dist(&start, &point) <= 8000_i64.pow(2);
        // Never block the tile the escort is standing on, including its collision radius.
        let edge_x = start.x.clamp(x * 1000, (x + 1) * 1000);
        let edge_y = start.y.clamp(y * 1000, (y + 1) * 1000);
        if near_start && (start.x - edge_x).pow(2) + (start.y - edge_y).pow(2) > p.radius.pow(2) {
            occupied.insert(w.nav.index(x, y));
        }
        if dist(&site.position, &point)
            <= (i64::from(site.size.0.max(site.size.1)) * 500 + 2200).pow(2)
        {
            berths.push(DockOccupant {
                position: point,
                radius: w
                    .get_def_for_entity(other)
                    .footprint
                    .radius_milli
                    .unwrap_or(300),
            });
        }
    }
    let route = work_approach(
        &w.nav,
        (escort.id, &start),
        &site,
        p,
        &berths,
        retry as usize,
    );
    if let Some(end) = route.last().filter(|_| !occupied.is_empty()) {
        let avoiding = find_clearance_path(
            &w.nav,
            &start,
            end,
            TravelProfile {
                excluded_tiles: Some(&occupied),
                ..p
            },
            None,
        );
        if !avoiding.is_empty() {
            return avoiding;
        }
    }
    route
}

pub(super) fn withdraw(w: &mut World, id: u32) {
    let unit = w.entities.get(id).expect("released captive");
    let mut havens: Vec<_> = w
        .entities
        .owned()
        .filter(|e| {
            e.owner_id == unit.owner_id
                && e.id != id
                && e.hp > 0
                && e.is_complete
                && e.garrisoned_in_id.is_none()
        })
        .filter_map(|e| {
            let def = w.get_def_for_entity(e);
            let home = def.tags.iter().any(|tag| tag == "town_center");
            let guard = def.locomotion.is_some() && def.tags.iter().any(|tag| tag == "military");
            (home || guard).then_some((!home, dist(&at(unit), &at(e)), e.id))
        })
        .collect();
    havens.sort_unstable();
    for (_, _, target) in havens {
        let path = interaction_path(w, unit, w.entities.get(target).expect("friendly haven"));
        if !path.is_empty() {
            let unit = w.entities.get_mut(id).expect("released captive");
            unit.replace_waypoints(path);
            unit.action = Action::Moving;
            return;
        }
    }
}
