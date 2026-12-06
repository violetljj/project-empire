//! Shore transfers preserve TS tile, route and passenger visit order.
use super::{Entity, World};
use crate::nav::{TravelProfile, clear_sweep, plan_route, standing_point};
use empire_contracts::generated::{EntityActionState as Action, Vec2i};
use std::collections::BTreeSet;

pub(super) fn at(e: &Entity) -> Vec2i {
    Vec2i { x: e.x, y: e.y }
}
pub(super) fn distance(a: &Vec2i, b: &Vec2i) -> i64 {
    i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
}
pub(super) fn profile(w: &World, e: &Entity) -> TravelProfile<'static> {
    let d = w.get_def_for_entity(e);
    TravelProfile {
        mask: d.footprint.passability_mask,
        radius: d.footprint.radius_milli.unwrap_or(300),
        team: w.players.get(&e.owner_id).map(|p| p.team),
        excluded_tiles: None,
    }
}
pub(super) fn transfer(
    w: &World,
    ship: &Entity,
    land: &Vec2i,
    p: TravelProfile<'_>,
    range: i32,
) -> bool {
    let host = at(ship);
    distance(&host, land) <= i64::from(range).pow(2)
        && clear_sweep(&w.nav, land, land, p)
        && clear_sweep(
            &w.nav,
            land,
            &host,
            TravelProfile {
                mask: p.mask | w.get_def_for_entity(ship).footprint.passability_mask,
                ..p
            },
        )
}
fn beach(
    w: &World,
    ship: &Entity,
    unit: &Entity,
    goal: &Vec2i,
    boarding: bool,
) -> Option<(Vec2i, Vec<Vec2i>, Vec<Vec2i>)> {
    let land = profile(w, unit);
    let water = profile(w, ship);
    let ship_start = at(ship);
    let passenger_start = at(unit);
    let mut sites = Vec::new();
    for y in 0..w.map.height {
        for x in 0..w.map.width {
            if w.nav.is_walkable(x, y, land.mask, land.team, None) {
                for (dx, dy) in [(0, 0), (0, -1), (-1, 0), (1, 0), (0, 1)] {
                    if w.nav
                        .is_walkable(x + dx, y + dy, water.mask, water.team, None)
                    {
                        sites.push((
                            Vec2i {
                                x: x * 1000 + 500,
                                y: y * 1000 + 500,
                            },
                            Vec2i {
                                x: (x + dx) * 1000 + 500,
                                y: (y + dy) * 1000 + 500,
                            },
                        ))
                    }
                }
            }
        }
    }
    sites.sort_by_key(|(point, berth)| {
        (
            distance(point, goal),
            distance(berth, &ship_start),
            point.y,
            point.x,
        )
    });
    for (site, berth) in sites {
        let Some(point) = standing_point(&w.nav, &site, land) else {
            continue;
        };
        let Some(berth) = standing_point(&w.nav, &berth, water) else {
            continue;
        };
        if !clear_sweep(
            &w.nav,
            &point,
            &berth,
            TravelProfile {
                mask: land.mask | water.mask,
                ..land
            },
        ) {
            continue;
        }
        let walk = if boarding {
            plan_route(&w.nav, &passenger_start, &point, land, None)
        } else {
            Vec::new()
        };
        if boarding
            && (walk.is_empty() || walk.last().is_none_or(|p| p.x != point.x || p.y != point.y))
        {
            continue;
        }
        let sail = plan_route(&w.nav, &ship_start, &berth, water, None);
        if !sail.is_empty()
            && sail
                .last()
                .is_some_and(|p| p.x == berth.x && p.y == berth.y)
        {
            return Some((point, walk, sail));
        }
    }
    None
}
pub(super) fn route_boarding(w: &mut World, ship_id: u32, id: u32) {
    let (ship, unit) = (
        w.entities.get(ship_id).expect("validated host"),
        w.entities.get(id).expect("validated occupant"),
    );
    let goal = ship.waypoints.last().cloned().unwrap_or_else(|| at(ship));
    let Some((point, walk, sail)) = beach(w, ship, unit, &goal, true) else {
        return;
    };
    let summon = ship.action == Action::Idle
        && ship.transport_landing.is_none()
        && !transfer(w, ship, &point, profile(w, unit), 2200);
    let unit = w.entities.get_mut(id).expect("occupant");
    unit.replace_waypoints(walk);
    unit.action = Action::Moving;
    if summon {
        let ship = w.entities.get_mut(ship_id).expect("ship");
        ship.cancel_march();
        ship.replace_waypoints(sail);
        ship.action = Action::Moving;
    }
}
fn widest(w: &World, ship: &Entity) -> Vec<u32> {
    let mut ids: Vec<_> = ship
        .garrisoned_ids
        .iter()
        .copied()
        .filter(|&id| {
            w.entities
                .get(id)
                .is_some_and(|u| u.action != Action::Dead && u.garrisoned_in_id == Some(ship.id))
        })
        .collect();
    ids.sort_by_key(|&id| {
        (
            -profile(w, w.entities.get(id).expect("validated")).radius,
            id,
        )
    });
    ids
}
pub(super) fn sail(w: &mut World, id: u32, goal: &Vec2i) {
    let ship = w.entities.get(id).expect("validated ship");
    for uid in widest(w, ship) {
        let unit = w.entities.get(uid).expect("occupant");
        if let Some((point, _, route)) = beach(w, ship, unit, goal, false) {
            let ship = w.entities.get_mut(id).expect("validated ship");
            ship.transport_landing = Some(point);
            ship.replace_waypoints(route);
            ship.action = Action::Moving;
            break;
        }
    }
}
fn near(p: &Vec2i, range: i32) -> Vec<Vec2i> {
    let mut points = Vec::new();
    let step = 500;
    for y in ((p.y - range + step - 1).div_euclid(step) * step..=p.y + range).step_by(step as usize)
    {
        for x in
            ((p.x - range + step - 1).div_euclid(step) * step..=p.x + range).step_by(step as usize)
        {
            let q = Vec2i { x, y };
            if distance(p, &q) <= i64::from(range).pow(2) {
                points.push(q)
            }
        }
    }
    points.sort_by_key(|q| (distance(p, q), q.y, q.x));
    points
}
pub(super) fn release(w: &mut World, ship_id: u32, selected: Option<&BTreeSet<u32>>) {
    let Some(ship) = w.entities.get(ship_id) else {
        return;
    };
    if ship.garrisoned_ids.is_empty() {
        return;
    }
    let nearby = near(&at(ship), 2500);
    let mut anchor = ship.transport_landing.clone();
    if anchor.is_none() && ship.action == Action::Dead {
        for uid in widest(w, ship) {
            let land = profile(w, w.entities.get(uid).expect("occupant"));
            anchor = nearby
                .iter()
                .find(|p| transfer(w, ship, p, land, 2500))
                .cloned();
            if anchor.is_some() {
                break;
            }
        }
    }
    let points = anchor.as_ref().map_or(nearby, |a| near(a, 4500));
    let mut occupied: Vec<_> = w
        .entities
        .iter()
        .filter(|e| e.garrisoned_in_id.is_none() && w.get_def_for_entity(e).locomotion.is_some())
        .map(|e| (at(e), profile(w, e).radius))
        .collect();
    let mut retained = Vec::new();
    let list = ship.garrisoned_ids.clone();
    for id in list {
        let Some(unit) = w
            .entities
            .get(id)
            .filter(|e| e.action != Action::Dead && e.garrisoned_in_id == Some(ship_id))
        else {
            continue;
        };
        if selected.is_some_and(|s| !s.contains(&id)) {
            retained.push(id);
            continue;
        }
        let land = profile(w, unit);
        let ship = w.entities.get(ship_id).expect("ship");
        if anchor
            .as_ref()
            .is_some_and(|a| !transfer(w, ship, a, land, 2500))
        {
            retained.push(id);
            continue;
        }
        let Some(exit) = points.iter().find(|p| {
            clear_sweep(&w.nav, p, p, land)
                && anchor.as_ref().map_or_else(
                    || transfer(w, ship, p, land, 2500),
                    |a| clear_sweep(&w.nav, a, p, land),
                )
                && occupied
                    .iter()
                    .all(|(q, r)| distance(p, q) >= i64::from(land.radius + r).pow(2))
        }) else {
            retained.push(id);
            continue;
        };
        let u = w.entities.get_mut(id).expect("occupant");
        u.garrisoned_in_id = None;
        u.x = exit.x;
        u.y = exit.y;
        u.z = w.map.elevation
            [(exit.y.div_euclid(1000) * w.map.width + exit.x.div_euclid(1000)) as usize]
            * 750;
        occupied.push((exit.clone(), land.radius));
        crate::mechanics::landing::landed(w, ship_id, id);
    }
    w.entities.get_mut(ship_id).expect("ship").garrisoned_ids = retained;
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::{generated::TerrainType, map::MapEntityPlacement};
    use serde_json::Value;
    use std::sync::Arc;

    #[test]
    fn sunk_transport_releases_passengers_on_the_nearest_shore() {
        let fixture: Value =
            serde_json::from_str(include_str!("../economy/fixtures/settlement.json"))
                .expect("settlement fixture");
        let ships: Value = serde_json::from_str(include_str!("../ai/fixtures/pure.json"))
            .expect("reference entity definitions");
        let mut content = fixture["registry"].clone();
        let definition = ships["definitions"]
            .as_array()
            .expect("definitions")
            .iter()
            .find(|def| def["id"] == "transport_ship")
            .expect("transport ship");
        content["entities"]
            .as_array_mut()
            .expect("fixture definitions")
            .push(definition.clone());
        let registry =
            ContentRegistry::from_json(&serde_json::to_vec(&content).expect("fixture content"))
                .expect("content registry");
        let mut config: MatchConfig =
            serde_json::from_value(fixture["config"].clone()).expect("map configuration");
        config.map.player_starts.clear();
        config.map.placements.clear();
        let width = config.map.width as usize;
        for row in config.map.terrain.chunks_exact_mut(width) {
            row[..5].fill(TerrainType::DeepWater);
            row[5..].fill(TerrainType::Grass);
        }
        let mut engine = Engine::new(Arc::new(registry), config).expect("coastal match");
        let world = engine.world_mut();
        let mut spawn = |def_id: &str| {
            world
                .spawn_entity_at_tile(
                    &MapEntityPlacement {
                        def_id: def_id.to_owned(),
                        owner_id: 0,
                        tile_x: 4,
                        tile_y: 8,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    },
                    true,
                )
                .expect("entity spawns")
        };
        let ship_id = spawn("transport_ship");
        let worker_id = spawn("villager");
        let ship = world.entities.get_mut(ship_id).expect("transport active");
        ship.action = Action::Moving;
        ship.transport_landing = Some(Vec2i { x: 12500, y: 8500 });
        ship.garrisoned_ids.push(worker_id);
        world
            .entities
            .get_mut(worker_id)
            .expect("worker active")
            .garrisoned_in_id = Some(ship_id);

        world.kill_entity(ship_id);

        let ship = world.entities.get(ship_id).expect("sunk hull retained");
        let worker = world.entities.get(worker_id).expect("worker exits");
        assert_eq!(ship.action, Action::Dead);
        assert!(ship.garrisoned_ids.is_empty());
        assert_eq!(worker.garrisoned_in_id, None);
        assert_ne!(worker.action, Action::Dead);
        assert!(worker.x >= 5000 && worker.x < 7000);
        assert!(clear_sweep(
            &world.nav,
            &at(worker),
            &at(worker),
            profile(world, worker)
        ));
    }
}
