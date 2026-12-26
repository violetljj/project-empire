use std::sync::Arc;

use super::*;
use crate::{
    content::ContentRegistry,
    economy::{gathering::distance_sq, world_helpers::point},
    engine::{Engine, MatchConfig, can_interact},
};
use empire_contracts::{generated::TerrainType, map::MapEntityPlacement};
use serde_json::Value;

fn scene() -> (Engine, u32, u32, u32) {
    let fixture: Value =
        serde_json::from_str(include_str!("../../fixtures/settlement.json")).unwrap();
    let registry = Arc::new(
        ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"]).unwrap()).unwrap(),
    );
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.map.placements.clear();
    config.map.player_starts.clear();
    config.map.terrain.fill(TerrainType::Grass);
    config.map.elevation.fill(0);
    let mut engine = Engine::new(registry, config).unwrap();
    let world = engine.world_mut();
    let hall = spawn(world, "town_center", 8, 8);
    let field = spawn(world, "farm", 17, 9);
    let worker = spawn(world, "villager", 16, 9);
    (engine, hall, field, worker)
}

fn spawn(world: &mut World, def_id: &str, tile_x: i32, tile_y: i32) -> u32 {
    world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def_id.into(),
                owner_id: 0,
                tile_x,
                tile_y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
}

fn recipes() -> ResidentRules {
    let pack: Value = serde_json::from_slice(include_bytes!(
        "../../../../../../packages/data/src/packs/desktop/content.json"
    ))
    .unwrap();
    serde_json::from_value(pack["triggers"][0]["actions"][0]["params"].clone()).unwrap()
}

#[test]
fn an_in_progress_batch_uses_the_current_recipe_even_when_another_site_finishes_sooner() {
    let (mut engine, _, field, worker) = scene();
    let world = engine.world_mut();
    let mut rules = recipes();
    for recipe in rules.workplaces.values_mut() {
        recipe.batch_ticks = 10;
    }
    let pad = point(world.entities.get(field).unwrap());
    let actor = world.entities.get_mut(worker).unwrap();
    actor.x = pad.x;
    actor.y = pad.y;
    let mut delivery = Delivery::default();
    for _ in 0..2 {
        delivery.step(world, worker, field, "farm", &mut Shift::new(&rules));
        world.tick += 1;
    }
    assert_eq!(delivery.work_ticks, 2);
    let mut restored: Delivery =
        serde_json::from_value(serde_json::to_value(delivery).unwrap()).unwrap();
    rules.workplaces.get_mut("mining_camp").unwrap().batch_ticks = 1;
    rules.workplaces.get_mut("farm").unwrap().batch_ticks = 4;
    restored.step(world, worker, field, "farm", &mut Shift::new(&rules));
    assert_eq!(restored.work_ticks, 3);
    assert_eq!(world.entities.get(worker).unwrap().carry_amount, 0);
    world.tick += 1;
    restored.step(world, worker, field, "farm", &mut Shift::new(&rules));
    let actor = world.entities.get(worker).unwrap();
    assert_eq!(actor.carry_amount, rules.workplaces["farm"].batch_amount);
    assert_eq!(actor.carry_type, Some(rules.workplaces["farm"].resource));
    assert_eq!(restored.work_ticks, 0);
}

#[test]
fn shared_storage_candidates_match_a_full_live_roster_scan_in_distance_then_id_order() {
    use crate::engine::Roster;
    use empire_contracts::generated::EntityKind;

    let (mut engine, hall, field, worker) = scene();
    let world = engine.world_mut();
    let rules = recipes();
    let left = spawn(world, "market", 2, 5);
    let right = spawn(world, "market", 2, 15);
    let source = (world.entities.get(left).unwrap().y + world.entities.get(right).unwrap().y) / 2;
    world.entities.get_mut(worker).unwrap().y = source;
    let compare = |w: &World, shift: &mut Shift<'_>, workplace: u32, previous: Option<u32>| {
        let actor = w.entities.get(worker).unwrap();
        let mut expected: Vec<_> = w
            .entities
            .roster(Roster::UnitsAndBuildings)
            .filter(|e| {
                let def = w.get_def_for_entity(e);
                e.id != workplace
                    && Some(e.id) != previous
                    && e.owner_id == actor.owner_id
                    && e.is_complete
                    && e.action != Action::Dead
                    && def.kind == EntityKind::Building
                    && def.tags.iter().any(|tag| rules.storage_tags.contains(tag))
            })
            .map(|e| (distance_sq(&point(actor), &point(e)), e.id))
            .collect();
        expected.sort_unstable();
        assert_eq!(shift.options(w, worker, workplace, previous), expected);
    };
    let mut shift = Shift::new(&rules);
    assert!(shift.accepts(world, world.entities.get(hall).unwrap(), 0));
    assert!(shift.stores.is_none());
    compare(world, &mut shift, field, None);
    compare(world, &mut shift, hall, Some(left));
    world.entities.get_mut(left).unwrap().is_complete = false;
    world.change_entity_owner(right, -1);
    compare(world, &mut shift, field, None);
    world.change_entity_owner(right, 0);
    world.entities.get_mut(worker).unwrap().y += 4000;
    compare(world, &mut shift, field, Some(hall));
    world.tick += 1;
    spawn(world, "market", 14, 4);
    compare(world, &mut Shift::new(&rules), field, None);
}

#[test]
fn loaded_carrier_can_use_a_clear_corner_without_changing_general_interactions() {
    let (mut engine, hall, field, worker) = scene();
    let world = engine.world_mut();
    let rules = recipes();
    let recipe = &rules.workplaces["farm"];
    let actor = world.entities.get_mut(worker).unwrap();
    // Twin River 1304, carrier 934 at tick 10900: 559 milli-tiles from
    // the hull, yet 3318 from the centre of a 4x4 store.
    actor.x = 12543;
    actor.y = 12132;
    actor.carry_amount = recipe.batch_amount;
    actor.carry_type = Some(recipe.resource);
    actor.action = Action::Moving;
    actor.replace_waypoints(vec![Vec2i { x: 12360, y: 12000 }]);
    let actor = world.entities.get(worker).unwrap();
    let store = world.entities.get(hall).unwrap();
    assert!(!can_interact(world, actor, store));
    assert!(docks::arrived(world, actor, store));
    let before = world.players[&0].resources.food;
    let mut delivery = Delivery::default();
    delivery.step(world, worker, field, "farm", &mut Shift::new(&rules));
    let actor = world.entities.get(worker).unwrap();
    assert_eq!(actor.carry_amount, 0);
    assert!(actor.waypoints.is_empty());
    delivery.step(world, worker, field, "farm", &mut Shift::new(&rules));
    assert_eq!(
        world.players[&0].resources.food,
        before + recipe.batch_amount
    );
}

#[test]
fn a_worker_between_two_solid_faces_releases_a_dead_end_after_unloading() {
    let (mut engine, hall, _, worker) = scene();
    let rules = recipes();
    let recipe = &rules.workplaces["mining_camp"];
    let world = engine.world_mut();
    // Replica of Twin River's one-way exit. The small fixture only has a
    // house with the same two-tile blocking footprint as a mining camp.
    spawn(world, "house", 7, 12);
    spawn(world, "house", 9, 13);
    let camp = spawn(world, "house", 11, 13);
    let actor = world.entities.get_mut(worker).unwrap();
    actor.x = 10603;
    actor.y = 12716;
    actor.carry_type = Some(recipe.resource);
    actor.carry_amount = recipe.batch_amount;
    let actor = world.entities.get(worker).unwrap();
    assert!(docks::arrived(
        world,
        actor,
        world.entities.get(hall).unwrap()
    ));
    assert!(docks::arrived(
        world,
        actor,
        world.entities.get(camp).unwrap()
    ));
    assert!(docks::release_lane(world, worker, camp).is_empty());
    let waiting = spawn(world, "villager", 10, 12);
    let other = world.entities.get_mut(waiting).unwrap();
    other.x = 10043;
    other.y = 12716;
    other.action = Action::Moving;
    other.replace_waypoints(vec![Vec2i { x: 9500, y: 12500 }]);
    assert!(docks::release_lane(world, worker, camp).is_empty());
    let path = vec![Vec2i { x: 12500, y: 12500 }];
    world
        .entities
        .get_mut(waiting)
        .unwrap()
        .replace_waypoints(path.clone());
    let mut delivery = Delivery::default();
    delivery.step(world, worker, camp, "mining_camp", &mut Shift::new(&rules));
    assert_eq!(world.entities.get(worker).unwrap().carry_amount, 0);
    world.tick += 1;
    delivery.step(world, worker, camp, "mining_camp", &mut Shift::new(&rules));
    let actor = world.entities.get(worker).unwrap();
    assert_eq!(actor.action, Action::Moving);
    let goal = actor.waypoints.last().unwrap();
    assert!(distance_sq(goal, &point(actor)) >= 560u128.pow(2));
    assert_eq!(world.entities.get(waiting).unwrap().waypoints, path);
    assert_eq!(delivery.work_ticks, 0);
}

#[test]
fn a_one_tile_service_lane_cannot_double_as_a_permanent_farm_post() {
    let (mut engine, hall, _, worker) = scene();
    let world = engine.world_mut();
    let field = spawn(world, "farm", 13, 9);
    let actor = world.entities.get_mut(worker).unwrap();
    actor.x = 12500;
    actor.y = 10500;
    let actor = world.entities.get(worker).unwrap();
    let crop = world.entities.get(field).unwrap();
    assert!(docks::arrived(
        world,
        actor,
        world.entities.get(hall).unwrap()
    ));
    assert!(!docks::arrived(world, actor, crop));
    let route = docks::route(world, actor, crop, false);
    let pad = route.last().unwrap();
    let actor = world.entities.get_mut(worker).unwrap();
    actor.x = pad.x;
    actor.y = pad.y;
    let actor = world.entities.get(worker).unwrap();
    assert!(docks::arrived(
        world,
        actor,
        world.entities.get(field).unwrap()
    ));
    assert!(!docks::arrived(
        world,
        actor,
        world.entities.get(hall).unwrap()
    ));
}

#[test]
fn a_diagonal_gap_between_walls_is_not_an_open_face() {
    let (mut engine, hall, _, worker) = scene();
    let world = engine.world_mut();
    let near = |w: &World| {
        docks::arrived(
            w,
            w.entities.get(worker).unwrap(),
            w.entities.get(hall).unwrap(),
        )
    };
    let actor = world.entities.get_mut(worker).unwrap();
    actor.x = 12400;
    actor.y = 12400;
    world.nav.stamp_obstacle(12, 11, 1, 1, 1, None);
    world.nav.stamp_obstacle(11, 12, 1, 1, 1, None);
    assert!(!near(world));
    world.nav.stamp_obstacle(11, 12, 1, 1, -1, None);
    assert!(near(world));
    let actor = world.entities.get_mut(worker).unwrap();
    actor.x = 12781;
    actor.y = 10500;
    assert!(!near(world));
    world.entities.get_mut(worker).unwrap().x -= 1;
    assert!(near(world));
}

#[test]
fn two_carriers_reserve_different_faces_and_a_stalled_route_is_replaced_after_restore() {
    let (mut engine, hall, _, worker) = scene();
    let world = engine.world_mut();
    let other = spawn(world, "villager", 15, 9);
    let mut delivery = Delivery::default();
    let mut next = Delivery::default();
    let end = |w: &World, id| {
        w.entities
            .get(id)
            .unwrap()
            .waypoints
            .last()
            .unwrap()
            .clone()
    };
    assert!(matches!(
        delivery.approach(world, worker, hall),
        Approach::Walking
    ));
    assert!(matches!(
        next.approach(world, other, hall),
        Approach::Walking
    ));
    let original = end(world, worker);
    assert_ne!(original, end(world, other));
    let mut restored: Delivery =
        serde_json::from_value(serde_json::to_value(&delivery).unwrap()).unwrap();
    world.tick += 2 * empire_contracts::generated::SIM_TPS - 1;
    restored.approach(world, worker, hall);
    assert_eq!(original, end(world, worker));
    world.tick += 1;
    restored.approach(world, worker, hall);
    assert_ne!(original, end(world, worker));
    restored.interrupt(world, worker);
    assert!(restored.walk.is_none());
}
