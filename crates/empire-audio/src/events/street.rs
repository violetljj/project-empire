//! Audible street activity comes from the seat's observations, not the
//! simulation's schedule. A building alone is never evidence of a delivery.
#[cfg(test)]
mod tests;

use super::{EntityKind, Signal, WorldView};
use bevy::math::IVec2;
use empire_host::input::placement::Site;
use std::collections::BTreeSet;

/// Same 14-tile catchment as the town centre's worker recall. Keep
/// faraway counters and work active when only one district takes shelter.
#[derive(Default)]
pub(crate) struct Bells(Vec<(i32, i32)>);

impl Bells {
    pub fn read(&mut self, view: &WorldView) {
        self.0.clear();
        if let Some(seat) = &view.player_view {
            self.0.extend(
                seat.own_entities
                    .iter()
                    .filter(|e| e.town_bell_active)
                    .map(|e| (e.x, e.y)),
            );
        }
    }

    pub fn at(&self, x: i32, y: i32) -> bool {
        self.0.iter().any(|&(a, b)| {
            let dx = a.abs_diff(x);
            let dy = b.abs_diff(y);
            dx <= 14_000 && dy <= 14_000 && dx * dx + dy * dy <= 196_000_000
        })
    }
}

struct Passage {
    id: u32,
    x: i32,
    y: i32,
    width: i32,
    depth: i32,
}

impl Passage {
    fn contains(&self, x: i32, y: i32) -> bool {
        (self.x - self.width..self.x + self.width).contains(&x)
            && (self.y - self.depth..self.y + self.depth).contains(&y)
    }
}

pub(super) fn observe(before: &WorldView, now: &WorldView, bells: &Bells, shots: &mut Vec<Signal>) {
    let (Some(last), Some(seat)) = (&before.player_view, &now.player_view) else {
        return;
    };
    if last.player_id != seat.player_id
        || now.observing != before.observing
        || now.paused
        || now.tick <= before.tick
    {
        return;
    }
    let mut desks = BTreeSet::new();
    // A caravan can pay out without a house requesting a market benefit.
    // Count the desk once, regardless of how many households benefited.
    for trip in &now.deliveries {
        if (before.tick..now.tick).contains(&trip.tick) {
            desks.insert(trip.home);
        }
    }
    for (&id, house) in &now.city_entities {
        // Settlement runs *inside* tick T and the next published
        // boundary is T+1. Checking only (T,T+1] silenced real carts.
        if let Some(receipt) = &house.market_receipt
            && receipt.tick >= before.tick
            && receipt.tick <= now.tick
            && receipt.advanced_ticks > 0
            && before
                .city_entities
                .get(&id)
                .and_then(|prior| prior.market_receipt.as_ref())
                .is_none_or(|r| r.tick != receipt.tick || r.building_id != receipt.building_id)
        {
            desks.insert(receipt.building_id);
        }
    }
    let mut arches = Vec::new();
    for a in &seat.own_entities {
        if !a.is_complete || a.hp <= 0 {
            continue;
        }
        if a.loaded_cart()
            && let Ok(i) = last.own_entities.binary_search_by_key(&a.id, |e| e.id)
            && !last.own_entities[i].loaded_cart()
            && seat.is_visible(a.x.div_euclid(1000), a.y.div_euclid(1000))
            && !bells.at(a.x, a.y)
        {
            shots.push(Signal::world("street.lading", a.id, a.x, a.y));
        }
        let Some(def) = seat.resolved_defs.get(&a.def_id) else {
            continue;
        };
        if def.kind != EntityKind::Building
            || !seat.is_visible(a.x.div_euclid(1000), a.y.div_euclid(1000))
        {
            continue;
        }
        let silent = bells.at(a.x, a.y);
        if !silent && desks.contains(&a.id) {
            shots.push(Signal::world("street.receipt", a.id, a.x, a.y));
        }
        if def.tags.iter().any(|tag| tag == "town_center")
            && let Ok(i) = last.own_entities.binary_search_by_key(&a.id, |e| e.id)
            && last.own_entities[i].town_bell_active != a.town_bell_active
        {
            let shutters = if a.town_bell_active {
                "street.shut"
            } else {
                "street.open"
            };
            shots.push(Signal::world(shutters, a.id, a.x, a.y));
        }
        if !silent && (def.footprint.is_gate || def.footprint.arcade_width.is_some()) {
            let size = IVec2::new(
                a.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1),
                a.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1),
            );
            // Do not mistake a square market (or a stall in an open
            // market) for a passage. The aisle is centred, like a gate.
            let lane = if def.footprint.is_gate {
                size
            } else if let Some(plan) = Site::new(IVec2::ZERO, size).arcade(&def.footprint) {
                plan.passage.size
            } else {
                continue;
            };
            arches.push(Passage {
                id: a.id,
                x: a.x,
                y: a.y,
                width: lane.x * 500,
                depth: lane.y * 500,
            });
        }
    }

    // One actual entry per arch suffices, irrespective of formation size.
    // No inference from enemy movement, garrisons or a disappearing target.
    if arches.is_empty() || now.tick - before.tick != 1 {
        return;
    }
    let mut previous = last.own_entities.iter().peekable();
    for a in &seat.own_entities {
        if a.hp <= 0 || a.garrisoned_in_id.is_some() {
            continue;
        }
        while previous.next_if(|e| e.id < a.id).is_some() {}
        let Some(p) = previous.next_if(|e| e.id == a.id) else {
            continue;
        };
        if (a.x, a.y) == (p.x, p.y)
            || p.garrisoned_in_id.is_some()
            || seat
                .resolved_defs
                .get(&a.def_id)
                .is_none_or(|d| d.kind != EntityKind::Unit)
            || !seat.is_visible(a.x.div_euclid(1000), a.y.div_euclid(1000))
        {
            continue;
        }
        if let Some(i) = arches
            .iter()
            .position(|arc| arc.contains(a.x, a.y) && !arc.contains(p.x, p.y))
        {
            let arc = arches.swap_remove(i);
            shots.push(Signal::world("street.passage", arc.id, a.x, a.y));
            if arches.is_empty() {
                break;
            }
        }
    }
}
