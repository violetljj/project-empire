use std::sync::Arc;

use super::*;
use crate::{
    content::ContentRegistry,
    economy::world_helpers::placement,
    engine::{Engine, MatchConfig, QueuedOrder},
};
use empire_contracts::generated::{RulesetId, TerrainType, Vec2i};
use serde_json::Value;

fn crew() -> (Engine, Residents, u32, [u32; 3]) {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../fixtures/settlement.json")).unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.placements.clear();
    config.map.player_starts.clear();
    config.map.terrain.fill(TerrainType::Grass);
    config.map.elevation.fill(0);
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    let w = engine.world_mut();
    let mut city = w.residents.take().unwrap();
    city.rules.max_builders_per_foundation = 2;
    let site = w
        .spawn_entity_at_tile(&placement("house".into(), 0, 13, 8), false)
        .unwrap();
    let worker = |w: &mut World, x| {
        w.spawn_entity_at_tile(&placement("villager".into(), 0, x, 8), true)
            .unwrap()
    };
    let (far, near) = (worker(w, 6), worker(w, 7));
    city.discover(w);
    city.crew_foundations(w);
    let spare = worker(w, 17);
    city.discover(w);
    city.crew_foundations(w);
    assert!(city.crew_watches.contains_key(&site));
    (engine, city, site, [far, near, spare])
}

fn digest(city: &Residents) -> u32 {
    let mut h = StateHasher::default();
    city.write_hash(&mut h);
    h.digest()
}

#[test]
fn full_crews_rotate_one_automatic_builder_after_restore_and_never_credit_work() {
    let (mut engine, mut city, site, [far, near, spare]) = crew();
    let w = engine.world_mut();
    let hash = digest(&city);
    let saved = serde_json::to_value(city.save()).unwrap();
    let mut old = saved.clone();
    old.as_object_mut().unwrap().remove("crew_watches");
    city.restore(serde_json::from_value(old).unwrap());
    assert!(city.crew_watches.is_empty());
    assert_ne!(hash, digest(&city));
    city.restore(serde_json::from_value(saved).unwrap());
    assert_eq!(hash, digest(&city));
    w.tick += STALL_TICKS - 1;
    city.crew_foundations(w);
    assert_eq!(city.people[&far].auto_foundation, Some(site));
    w.tick += 1;
    city.crew_foundations(w);
    assert_eq!(city.people[&far].auto_foundation, None);
    assert_eq!(city.people[&near].auto_foundation, Some(site));
    assert_eq!(city.people[&spare].auto_foundation, Some(site));
    assert!(building(w.entities.get(spare).unwrap(), site));
    assert!(!w.entities.get(spare).unwrap().waypoints.is_empty());
    assert_eq!(w.entities.get(site).unwrap().construction_work_done, 0);
    city.crew_foundations(w);
    assert_eq!(city.people[&far].auto_foundation, None);
    w.entities.get_mut(site).unwrap().is_complete = true;
    city.crew_foundations(w);
    assert!(city.crew_watches.is_empty());
}

#[test]
fn movement_by_one_builder_or_progress_at_the_site_restarts_the_watch() {
    let (mut engine, mut city, site, [_, near, spare]) = crew();
    let w = engine.world_mut();
    for _ in 0..2 {
        w.tick += STALL_TICKS / 2;
        w.entities.get_mut(near).unwrap().x += 300;
        city.crew_foundations(w);
    }
    assert_eq!(city.people[&spare].auto_foundation, None);
    w.tick += STALL_TICKS;
    w.entities.get_mut(site).unwrap().construction_work_done += 10;
    city.crew_foundations(w);
    assert_eq!(city.people[&spare].auto_foundation, None);
    w.tick += STALL_TICKS;
    w.entities.get_mut(near).unwrap().x = 12500;
    city.crew_foundations(w);
    assert!(city.crew_watches.is_empty());
    assert_eq!(city.people[&spare].auto_foundation, None);
}

#[test]
fn manual_orders_queues_and_inaccessible_reserves_do_not_cost_a_crew_slot() {
    let (mut engine, mut city, site, [far, near, spare]) = crew();
    let w = engine.world_mut();
    assert_eq!(city.admit_manual_builders(w, &[far], site), vec![far]);
    w.entities
        .get_mut(near)
        .unwrap()
        .command_queue
        .push(QueuedOrder::Move {
            attack: false,
            target: Vec2i { x: 6000, y: 8000 },
            formation: None,
            slot: None,
            facing_milli_deg: None,
        });
    w.tick += STALL_TICKS;
    city.crew_foundations(w);
    assert_eq!(w.entities.get(near).unwrap().command_queue.len(), 1);
    assert!(city.crew_watches.is_empty());
    w.entities.get_mut(near).unwrap().command_queue.clear();
    let height = w.nav.height;
    w.nav.stamp_obstacle(16, 0, 1, height, 1, None);
    city.crew_foundations(w);
    w.tick += STALL_TICKS;
    city.crew_foundations(w);
    assert_eq!(city.people[&near].auto_foundation, Some(site));
    assert_eq!(city.people[&spare].auto_foundation, None);
    w.nav.stamp_obstacle(16, 0, 1, height, -1, None);
    w.tick += STALL_TICKS;
    city.crew_foundations(w);
    assert_eq!(city.people[&spare].auto_foundation, Some(site));
    assert_eq!(city.people[&near].auto_foundation, None);
    assert!(building(w.entities.get(far).unwrap(), site));
    assert_eq!(city.people[&far].auto_foundation, None);
}
