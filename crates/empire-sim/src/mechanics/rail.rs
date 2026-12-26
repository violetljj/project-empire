mod path;
use crate::{
    engine::{Entity, World},
    math::StateHasher,
    mechanics::chain,
    nav::{TravelProfile, plan_route},
};
use empire_contracts::generated::{
    DesktopHudRail, DesktopHudRailStatus as Status, EntityActionState as Action,
    MapEntityPlacement, RailMechanic, SIM_TPS, Vec2i,
};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
struct Line {
    owner: i32,
    cart: Option<u32>,
    mine: Option<u32>,
    tracks: Vec<u32>,
    next: usize,
    returning: bool,
    cargo: i32,
    ready: u32,
    depleted: bool,
    recovering: bool,
}
#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
pub(super) struct State(BTreeMap<u32, Line>);

fn point(e: &Entity) -> Vec2i {
    Vec2i { x: e.x, y: e.y }
}
fn sq(a: &Vec2i, b: &Vec2i) -> i64 {
    i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
}
fn stop(w: &mut World, cart: Option<u32>) {
    if let Some(e) = cart
        .and_then(|id| w.entities.get_mut(id))
        .filter(|e| e.hp > 0 && e.action == Action::Moving)
    {
        e.cancel_march();
        e.replace_waypoints(Vec::new());
        e.action = Action::Idle;
    }
}
fn install(
    w: &mut World,
    id: u32,
    owner: i32,
    rule: &RailMechanic,
    layout: &path::Layout,
    state: &mut State,
    taken: &mut BTreeSet<u32>,
) {
    let line = state.0.entry(id).or_insert_with(|| Line {
        owner,
        ..Default::default()
    });
    if line.cart.is_some_and(|uid| {
        w.entities
            .get(uid)
            .is_none_or(|e| e.hp <= 0 || e.owner_id != owner)
    }) {
        line.cart = None;
        line.cargo = 0;
        line.returning = false;
        line.recovering = false;
        line.ready = w.tick.saturating_add(
            super::rules(w, owner)
                .expect("rail seat")
                .mechanics
                .chain
                .as_ref()
                .expect("rail chain")
                .batch_ticks as u32,
        );
    }
    if !line.tracks.is_empty()
        && (line.cargo > 0
            || line
                .mine
                .and_then(|m| w.entities.get(m))
                .is_some_and(|e| e.hp > 0 && e.resource_remaining.is_some_and(|n| n > 0)))
        && line.cart.is_some()
    {
        return;
    }
    if line.cargo > 0 {
        if let Some(cart) = line.cart.and_then(|cid| w.entities.get(cid))
            && let Some(route) =
                layout.homeward(w, w.entities.get(id).expect("foundry"), cart, rule)
        {
            line.next = route.len() - 1;
            line.tracks = route;
            line.returning = true;
            line.recovering = true;
            return;
        }
        // The broken route cannot deliver its current load. Rejoin a valid line
        // empty, rather than leaving a permanent loading reservation at the mine.
        line.cargo = 0;
        line.returning = false;
        line.recovering = false;
    }
    if let Some((mine, route)) = layout.trace(w, w.entities.get(id).expect("foundry"), rule) {
        if line.tracks != route || line.mine != Some(mine) {
            line.tracks = route;
            line.mine = Some(mine);
            line.next = if line.returning {
                line.tracks.len() - 1
            } else {
                0
            };
            stop(w, line.cart);
        }
        line.depleted = false;
    } else {
        stop(w, line.cart);
        line.tracks.clear();
        return;
    }
    if line.cart.is_some() || w.tick < line.ready || line.tracks.is_empty() {
        return;
    }
    let first = w.entities.get(line.tracks[0]).expect("complete track");
    let start = point(first);
    let cart = w
        .entities
        .owned()
        .filter(|e| {
            e.hp > 0
                && e.is_complete
                && e.owner_id == owner
                && e.def_id == rule.cart_def_id
                && e.garrisoned_in_id.is_none()
                && !taken.contains(&e.id)
        })
        .min_by_key(|e| (sq(&point(e), &start), e.id))
        .map(|e| e.id);
    let cart = cart.unwrap_or_else(|| {
        w.spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: rule.cart_def_id.clone(),
                owner_id: owner,
                tile_x: start.x / 1000,
                tile_y: start.y / 1000,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
                facing_milli_deg: 0,
            },
            true,
        )
        .expect("validated horse cart")
    });
    taken.insert(cart);
    line.cart = Some(cart);
    line.next = 0;
    line.returning = false;
    line.ready = w.tick;
}

fn drive(w: &mut World, building: u32, line: &mut Line, rule: &RailMechanic) {
    if line.tracks.is_empty() {
        return;
    }
    if line.tracks.iter().any(|&id| {
        w.entities.get(id).is_none_or(|e| {
            e.hp <= 0 || e.owner_id != line.owner || !e.is_complete || e.def_id != rule.track_def_id
        })
    }) {
        stop(w, line.cart);
        line.tracks.clear();
        line.next = 0;
        return;
    }
    let Some(cart) = line
        .cart
        .and_then(|id| w.entities.get(id))
        .filter(|c| c.hp > 0 && c.owner_id == line.owner && c.garrisoned_in_id.is_none())
    else {
        return;
    };
    if w.tick < line.ready {
        return;
    }
    let id = cart.id;
    let from = point(cart);
    let track = w.entities.get(line.tracks[line.next]).expect("live track");
    let mut to = point(track);
    let fp = &w.get_def_for_entity(cart).footprint;
    let radius = fp.radius_milli.unwrap_or(200);
    let dock_offset = (500 - radius).clamp(0, 200);
    // Even a one-tile siding has two distinct docking points facing its loader and furnace.
    if line.tracks.len() == 1 {
        let dock = if line.returning {
            Some(building)
        } else {
            line.mine
        };
        if let Some(e) = dock.and_then(|d| w.entities.get(d)) {
            to.x += (e.x - to.x).signum() * dock_offset;
            to.y += (e.y - to.y).signum() * dock_offset;
        }
    }
    let docking_radius: i64 = if line.tracks.len() == 1 {
        i64::from((dock_offset / 3).max(24))
    } else {
        280
    };
    if sq(&from, &to) > docking_radius.pow(2) {
        if cart.action == Action::Moving
            && !cart.waypoints.is_empty()
            && cart.waypoints.last().is_some_and(|p| p == &to)
        {
            return;
        }
        let path = plan_route(
            &w.nav,
            &from,
            &to,
            TravelProfile {
                mask: fp.passability_mask,
                radius,
                team: w.players.get(&line.owner).map(|p| p.team),
                excluded_tiles: None,
            },
            None,
        );
        if !path.is_empty() {
            let e = w.entities.get_mut(id).expect("cart");
            e.cancel_march();
            e.replace_waypoints(path);
            e.action = Action::Moving;
        }
        return;
    }
    if line.returning && line.next > 0 {
        line.next -= 1;
        return;
    }
    if !line.returning && line.next + 1 < line.tracks.len() {
        line.next += 1;
        return;
    }
    stop(w, Some(id));
    if line.returning {
        chain::ore(w, building, line.owner, line.cargo);
        line.cargo = 0;
        line.returning = false;
        if line.recovering {
            line.tracks.clear();
            line.recovering = false;
        }
    } else if let Some(mine) = line
        .mine
        .and_then(|mid| w.entities.get_mut(mid))
        .filter(|e| e.hp > 0 && (e.owner_id == line.owner || e.owner_id < 0))
    {
        let amount = mine
            .resource_remaining
            .unwrap_or(0)
            .min(rule.cargo_capacity);
        if amount <= 0 {
            line.depleted = true;
            line.tracks.clear();
            return;
        }
        let remaining = mine.resource_remaining.as_mut().expect("declared mine");
        *remaining -= amount;
        let (mine_id, empty) = (mine.id, *remaining == 0);
        line.cargo = amount;
        line.returning = true;
        if empty {
            line.depleted = true;
            w.deplete_resource(mine_id);
        }
    } else {
        line.tracks.clear();
        return;
    }
    line.ready = w.tick.saturating_add(SIM_TPS);
}

pub(super) fn step(w: &mut World) {
    let has = w
        .mechanics
        .as_ref()
        .is_some_and(|m| m.seats.values().any(|s| s.mechanics.rail.is_some()));
    if !has {
        return;
    }
    let mut state = std::mem::take(&mut w.mechanics.as_mut().expect("mechanics").rail);
    state.0.retain(|&id, l| {
        w.entities.get(id).is_some_and(|e| {
            e.owner_id == l.owner
                && e.hp > 0
                && e.is_complete
                && super::rules(w, l.owner)
                    .and_then(|s| s.mechanics.chain.as_ref())
                    .is_some_and(|r| r.foundry_def_id == e.def_id)
        })
    });
    if w.tick.is_multiple_of(SIM_TPS) {
        let seats: Vec<_> = w
            .mechanics
            .as_ref()
            .expect("mechanics")
            .seats
            .iter()
            .filter(|(_, s)| s.mechanics.rail.is_some())
            .map(|(&o, s)| (o, s.clone()))
            .collect();
        let mut taken = state.0.values().filter_map(|s| s.cart).collect();
        for (o, s) in seats {
            let r = s.mechanics.rail.as_ref().expect("rail");
            let c = s.mechanics.chain.as_ref().expect("rail chain");
            let sites: Vec<_> = w
                .entities
                .owned()
                .filter(|e| {
                    e.owner_id == o && e.hp > 0 && e.is_complete && e.def_id == c.foundry_def_id
                })
                .map(|e| e.id)
                .collect();
            if sites.is_empty() {
                continue;
            }
            let layout = path::Layout::collect(w, o, r);
            for id in sites {
                install(w, id, o, r, &layout, &mut state, &mut taken);
            }
        }
    }
    for (&b, l) in &mut state.0 {
        let s = super::civilization_rules(w, l.owner).expect("rail owner");
        drive(w, b, l, s.mechanics.rail.as_ref().expect("rail rule"));
    }
    w.mechanics.as_mut().expect("mechanics").rail = state;
}

pub(super) fn hud(w: &World, owner: i32) -> Option<Vec<DesktopHudRail>> {
    super::rules(w, owner)?.mechanics.rail.as_ref()?;
    Some(
        w.mechanics
            .as_ref()?
            .rail
            .0
            .iter()
            .filter(|(_, l)| l.owner == owner)
            .map(|(&building_id, l)| DesktopHudRail {
                building_id,
                entity_id: l.cart,
                target_entity_id: l.mine,
                entity_ids: l.tracks.clone(),
                cargo: l.cargo,
                status: if l.tracks.is_empty() {
                    if l.depleted {
                        Status::Depleted
                    } else {
                        Status::NoTrack
                    }
                } else if l.cart.is_none() {
                    Status::NoCart
                } else if l.returning {
                    Status::ToFoundry
                } else {
                    Status::ToMine
                },
            })
            .collect(),
    )
}
impl State {
    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        if self.0.is_empty() {
            return;
        }
        h.write_string("horse-rail");
        h.write_int(self.0.len() as i32);
        for (&id, l) in &self.0 {
            for n in [
                id as i32,
                l.owner,
                l.cart.unwrap_or(0) as i32,
                l.mine.unwrap_or(0) as i32,
                l.next as i32,
                i32::from(l.returning),
                l.cargo,
                l.ready as i32,
                i32::from(l.depleted),
                i32::from(l.recovering),
                l.tracks.len() as i32,
            ] {
                h.write_int(n);
            }
            for &track in &l.tracks {
                h.write_int(track as i32);
            }
        }
    }
}
