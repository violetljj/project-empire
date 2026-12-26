use super::{
    Entity, World,
    transport::{self, at, distance, profile},
};
use crate::economy::{
    Battlement, BattlementUnit, BuildingTiles, TileRect, assign_battlements, has_battlements,
};
use crate::nav::plan_route;
use empire_contracts::generated::{EntityActionState as Action, EntityKind, Vec2i};
use std::collections::{BTreeMap, BTreeSet};
fn mobile(w: &World, owner: i32, id: u32) -> Option<&Entity> {
    w.entities.get(id).filter(|e| {
        e.owner_id == owner
            && e.action != Action::Dead
            && e.garrisoned_in_id.is_none()
            && w.get_def_for_entity(e)
                .locomotion
                .as_ref()
                .is_some_and(|v| v.speed_milli_per_tick > 0)
    })
}
fn follow(w: &mut World, id: u32, target_id: u32, immediate: bool) {
    let unit = w.entities.get(id).expect("guard");
    let Some(target) = w.entities.get(target_id).filter(|t| {
        t.hp > 0 && t.garrisoned_in_id.is_none() && w.mutually_allied(unit.owner_id, t.owner_id)
    }) else {
        let u = w.entities.get_mut(id).expect("guard");
        u.guard_target_id = None;
        u.target_entity_id = None;
        u.waypoints.clear();
        u.action = Action::Idle;
        return;
    };
    let goal = at(target);
    let start = at(unit);
    if distance(&start, &goal) <= 2500_i64.pow(2) {
        let unit = w.entities.get_mut(id).expect("guard");
        unit.waypoints.clear();
        unit.action = Action::Idle;
        return;
    }
    if !immediate
        && (!(w.tick + id).is_multiple_of(10)
            || unit
                .waypoints
                .last()
                .is_some_and(|end| distance(end, &goal) < 1000_i64.pow(2)))
    {
        return;
    }
    let route = plan_route(&w.nav, &start, &goal, profile(w, unit), None);
    let unit = w.entities.get_mut(id).expect("guard");
    unit.action = if route.is_empty() {
        Action::Idle
    } else {
        Action::Moving
    };
    unit.replace_waypoints(route);
}
pub(super) fn assign_guard(w: &mut World, owner: i32, ids: &[u32], target_id: u32) {
    let Some(t) = w.entities.get(target_id) else {
        return;
    };
    if t.hp <= 0
        || t.action == Action::Dead
        || t.garrisoned_in_id.is_some()
        || w.get_def_for_entity(t).kind != EntityKind::Unit
        || !w.mutually_allied(owner, t.owner_id)
    {
        return;
    }
    for id in ids.iter().copied().collect::<BTreeSet<_>>() {
        let Some(u) = mobile(w, owner, id) else {
            continue;
        };
        let d = w.get_def_for_entity(u);
        if id == target_id
            || !u.is_complete
            || !d.tags.iter().any(|t| t == "military")
            || d.combat.as_ref().is_none_or(|c| c.weapons.is_empty())
        {
            continue;
        }
        let unit = w.entities.get_mut(id).expect("guard");
        unit.cancel_march();
        unit.target_entity_id = None;
        unit.explicit_attack_target_id = None;
        unit.gather_target_id = None;
        unit.drop_off_target_id = None;
        unit.attack_ground_target = None;
        unit.guard_target_id = Some(target_id);
        follow(w, id, target_id, true);
    }
}
pub(super) fn assign(w: &mut World, owner: i32, ids: &[u32], host_id: u32) {
    let Some(host) = w.entities.get(host_id) else {
        return;
    };
    if host.owner_id != owner
        || !host.is_complete
        || host.action == Action::Dead
        || host.garrisoned_in_id.is_some()
    {
        return;
    }
    let def = w.get_def_for_entity(host);
    let Some(g) = &def.garrison else { return };
    let wall = has_battlements(def);
    if !wall && host.garrisoned_ids.len() >= g.capacity as usize {
        return;
    }
    let allowed = g.allowed_tags.clone();
    let ids = ids.iter().copied().collect::<BTreeSet<_>>();
    let assignments = wall.then(|| wall_assignments(w, host_id, &ids));
    for id in ids {
        let Some(u) = mobile(w, owner, id) else {
            continue;
        };
        if id == host_id
            || !u.garrisoned_ids.is_empty()
            || !w
                .get_def_for_entity(u)
                .tags
                .iter()
                .any(|t| allowed.contains(t))
        {
            continue;
        }
        let destination = if let Some(map) = &assignments {
            let Some(&d) = map.get(&id) else { continue };
            d
        } else {
            host_id
        };
        let u = w.entities.get_mut(id).expect("occupant");
        u.cancel_march();
        u.gather_target_id = None;
        u.drop_off_target_id = None;
        u.target_entity_id = None;
        u.action = Action::Moving;
        u.replace_waypoints(Vec::new());
        u.garrison_order = Some((destination, u32::MAX));
    }
}
fn wall_assignments(w: &World, origin: u32, ids: &BTreeSet<u32>) -> BTreeMap<u32, u32> {
    let owner = w.entities.get(origin).expect("wall").owner_id;
    let mut walls = BTreeMap::new();
    let mut tiles = BuildingTiles::default();
    for e in w
        .entities
        .iter()
        .filter(|e| e.owner_id == owner && e.is_complete)
    {
        let d = w.get_def_for_entity(e);
        if !has_battlements(d) {
            continue;
        }
        let Some(g) = &d.garrison else { continue };
        let Some((x, y)) = e.tile_x.zip(e.tile_y) else {
            continue;
        };
        let rect = TileRect {
            x,
            y,
            width: e.footprint_tiles_x.or(d.footprint.tiles_x).unwrap_or(1),
            height: e.footprint_tiles_y.or(d.footprint.tiles_y).unwrap_or(1),
        };
        tiles.track(e.id, rect);
        walls.insert(
            e.id,
            Battlement {
                id: e.id,
                rect,
                capacity: g.capacity,
                occupied: e.garrisoned_ids.len(),
                allowed_tags: &g.allowed_tags,
            },
        );
    }
    let units: Vec<_> = ids
        .iter()
        .filter_map(|&id| mobile(w, owner, id))
        .map(|e| BattlementUnit {
            id: e.id,
            tags: &w.get_def_for_entity(e).tags,
            carries_passengers: !e.garrisoned_ids.is_empty(),
        })
        .collect();
    let approaching = w
        .entities
        .iter()
        .filter_map(|e| e.garrison_order.map(|o| (e.id, o.0)))
        .collect();
    assign_battlements(origin, &walls, &tiles, &units, &approaching)
        .into_iter()
        .collect()
}
pub(super) fn unload(w: &mut World, owner: i32, id: u32, target: Option<&Vec2i>) {
    let Some(host) = w.entities.get(id) else {
        return;
    };
    if host.owner_id != owner || host.action == Action::Dead {
        return;
    }
    if !w
        .get_def_for_entity(host)
        .tags
        .iter()
        .any(|t| t == "transport")
    {
        w.release_garrison(id, None);
        return;
    }
    if host.garrisoned_ids.is_empty() {
        return;
    }
    let host = w.entities.get_mut(id).expect("ship");
    host.cancel_march();
    host.replace_waypoints(Vec::new());
    host.action = Action::Idle;
    if let Some(p) = target {
        transport::sail(w, id, p)
    } else {
        w.release_garrison(id, None)
    }
}
pub(super) fn step(w: &mut World) {
    let mut orders = Vec::new();
    let mut boarding = Vec::new();
    for e in w.entities.roster(super::Roster::Actors) {
        if e.guard_target_id.is_some() || e.transport_landing.is_some() {
            orders.push((e.id, e.guard_target_id, e.transport_landing.clone()));
        }
        if let Some(order) = e.garrison_order {
            boarding.push((e.id, order));
        }
    }
    let refresh = !orders.is_empty();
    for (id, guard, landing) in orders {
        if let Some(target) = guard
            && w.entities
                .get(id)
                .is_some_and(|u| u.target_entity_id.is_none())
        {
            follow(w, id, target, false)
        }
        if let Some(point) = landing {
            let host = w.entities.get(id).expect("ship");
            if host.garrisoned_ids.is_empty() {
                w.entities.get_mut(id).expect("ship").transport_landing = None;
                continue;
            }
            let close = host.garrisoned_ids.iter().any(|&uid| {
                w.entities
                    .get(uid)
                    .is_some_and(|p| transport::transfer(w, host, &point, profile(w, p), 1500))
            });
            if close && (!host.waypoints.is_empty() || (w.tick + id).is_multiple_of(10)) {
                let ship = w.entities.get_mut(id).expect("ship");
                ship.replace_waypoints(Vec::new());
                ship.action = Action::Idle;
                w.release_garrison(id, None);
                let ship = w.entities.get_mut(id).expect("ship");
                if ship.garrisoned_ids.is_empty() {
                    ship.transport_landing = None;
                }
            } else if !close && host.waypoints.is_empty() && (w.tick + id).is_multiple_of(20) {
                transport::sail(w, id, &point);
            }
        }
    }
    // Landing can release other actors. Take the boarding snapshot after
    // these orders as before, without a second roster walk on quiet ticks.
    if refresh {
        boarding.clear();
        boarding.extend(
            w.entities
                .roster(super::Roster::Actors)
                .filter_map(|e| e.garrison_order.map(|o| (e.id, o))),
        );
    }
    for (id, (mut host_id, mut revision)) in boarding {
        let unit = w.entities.get(id).expect("occupant");
        if unit.garrisoned_in_id.is_some() {
            w.entities.get_mut(id).expect("unit").garrison_order = None;
            continue;
        }
        let mut host = w.entities.get(host_id).filter(|h| {
            h.owner_id == unit.owner_id && h.action != Action::Dead && h.garrisoned_in_id.is_none()
        });
        if host.is_some_and(|h| {
            h.garrisoned_ids.len()
                >= w.get_def_for_entity(h)
                    .garrison
                    .as_ref()
                    .map_or(0, |g| g.capacity as usize)
        }) {
            host = host
                .filter(|h| has_battlements(w.get_def_for_entity(h)))
                .and_then(|h| {
                    wall_assignments(w, h.id, &BTreeSet::from([id]))
                        .get(&id)
                        .and_then(|i| w.entities.get(*i))
                });
            if let Some(h) = host {
                host_id = h.id;
                revision = u32::MAX;
            }
        }
        let Some(host) = host else {
            let u = w.entities.get_mut(id).expect("unit");
            u.garrison_order = None;
            u.replace_waypoints(Vec::new());
            u.action = Action::Idle;
            continue;
        };
        let def = w.get_def_for_entity(host);
        let wall = has_battlements(def);
        let is_mobile = def.locomotion.is_some();
        let ship = def.tags.iter().any(|t| t == "transport");
        let (x, y, z) = (host.x, host.y, host.z);
        let interact = if ship {
            transport::transfer(w, host, &at(unit), profile(w, unit), 2400)
        } else {
            super::can_interact(w, unit, host)
        };
        if interact {
            let u = w.entities.get_mut(id).expect("unit");
            u.garrison_order = None;
            u.replace_waypoints(Vec::new());
            u.action = Action::Idle;
            u.garrisoned_in_id = Some(host_id);
            if wall {
                u.mounted_on_wall_id = Some(host_id)
            }
            if is_mobile || wall {
                u.x = x;
                u.y = y;
                u.z = z + if wall { 1400 } else { 0 }
            }
            let h = w.entities.get_mut(host_id).expect("host");
            h.garrisoned_ids.push(id);
            h.garrisoned_ids.sort_unstable();
            continue;
        }
        if ship {
            if revision != w.nav.revision
                || unit.waypoints.is_empty() && (w.tick + id).is_multiple_of(20)
            {
                transport::route_boarding(w, host_id, id);
                w.entities.get_mut(id).expect("unit").garrison_order =
                    Some((host_id, w.nav.revision));
            }
            continue;
        }
        let should = unit
            .waypoints
            .last()
            .is_none_or(|p| is_mobile && distance(p, &at(host)) >= 500_i64.pow(2))
            || revision != w.nav.revision;
        if should {
            let route = super::interaction_path(w, unit, host);
            let u = w.entities.get_mut(id).expect("unit");
            u.garrison_order = (!route.is_empty()).then_some((host_id, w.nav.revision));
            u.action = if route.is_empty() {
                Action::Idle
            } else {
                Action::Moving
            };
            u.replace_waypoints(route);
        }
    }
}
