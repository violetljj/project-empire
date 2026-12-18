use super::*;
use crate::{
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, Phase, TickSystem},
};
use empire_contracts::generated::{MapEntityPlacement, RulesetId, SIM_TPS, TerrainType, Vec2i};
use std::sync::Arc;

const SHEEP: &str = "steppe_herd_sheep";
const HORSE: &str = "steppe_herd_horse";

fn fixture() -> Engine {
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    cfg.ruleset = Some(RulesetId::DesktopV1);
    cfg.map.terrain.fill(TerrainType::Grass);
    cfg.map.elevation.fill(0);
    cfg.map.placements.clear();
    cfg.map.player_starts.clear();
    cfg.players[0].civ_id = "steppe_khanate".into();
    let mut raider = cfg.players[0].clone();
    raider.player_id = 1;
    raider.team = 1;
    cfg.players.push(raider);
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    Engine::new(Arc::new(registry), cfg).unwrap()
}

fn place(w: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(
        &MapEntityPlacement {
            def_id: def.into(),
            owner_id: owner,
            tile_x: x,
            tile_y: y,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
            facing_milli_deg: 0,
        },
        true,
    )
    .unwrap()
}

fn scan(w: &mut World, tick: u32) {
    w.tick = tick;
    step(w, &mut Vec::new());
}

fn pasture(w: &mut World) -> (u32, usize) {
    let site = place(w, "steppe_pasture", 0, 9, 9);
    place(w, "villager", 0, 11, 9);
    let index = recipes(w, 0)
        .iter()
        .position(|r| r.livestock_def_id == SHEEP)
        .unwrap();
    (site, index)
}

fn prime(w: &mut World, key: (u32, usize)) {
    EconomySystem::default().run(Phase::Economy, w);
    assert!(staffed(w, key.0));
    let due = recipes(w, 0)[key.1].birth_interval_ticks;
    w.mechanics
        .as_mut()
        .unwrap()
        .pastures
        .get_mut(&key)
        .unwrap()
        .work_ticks = due - 1;
}

fn own_stock(w: &World) -> i32 {
    hud(w, 0, w.mechanics.as_ref().unwrap())[0].livestock_count
}

#[test]
fn camping_cannot_farm_births_and_the_boundary_releases_exactly_one_slot() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let key = pasture(w);
    let rule = recipes(w, 0)[key.1].clone();
    let sheep: Vec<_> = (0..rule.capacity)
        .map(|i| place(w, SHEEP, 0, 8, 7 + i))
        .collect();
    prime(w, key);
    assert_eq!(own_stock(w), rule.capacity);
    let stray = place(w, SHEEP, 0, 7, 8); // Never registered at this pasture.
    place(w, "scout_cavalry", 1, 7, 9);
    for tick in [10, 20, 30] {
        scan(w, tick);
        assert_eq!(own_stock(w), 0);
        assert_eq!(w.entities.get(stray).unwrap().owner_id, 0);
        assert_eq!(
            w.mechanics.as_ref().unwrap().pastures[&key].animals.len(),
            sheep.len()
        );
    }
    assert_eq!(
        w.events
            .iter()
            .filter(|e| matches!(e, SimEvent::HerdDrivenOff { .. }))
            .count(),
        sheep.len()
    );
    let site = w.entities.get(key.0).unwrap();
    let edge = (site.x + rule.capture_radius_milli, site.y);
    let sheep = sheep[0];
    let animal = w.entities.get_mut(sheep).unwrap();
    (animal.x, animal.y) = edge;
    scan(w, 31);
    assert!(
        !w.events
            .iter()
            .any(|e| matches!(e, SimEvent::HerdBorn { .. }))
    );

    // Just outside the boundary on a scan tick, even a nearby guard cannot
    // reclaim the animal; its old pen now has room for one replacement.
    place(w, "scout_cavalry", 0, 16, 10);
    w.entities.get_mut(sheep).unwrap().x += 1;
    scan(w, 40);
    assert_eq!(w.entities.get(sheep).unwrap().owner_id, 1);
    assert!(
        !w.mechanics.as_ref().unwrap().pastures[&key]
            .animals
            .contains(&sheep)
    );
    assert_eq!(own_stock(w), 1);
    assert_eq!(
        w.events
            .iter()
            .filter(|e| matches!(e, SimEvent::HerdBorn { .. }))
            .count(),
        1
    );
    w.entities.get_mut(sheep).unwrap().x -= 2;
    scan(w, 50);
    assert_eq!(w.entities.get(sheep).unwrap().owner_id, 1);
}

#[test]
fn guards_must_win_control_locally_and_honor_the_current_holders_truce() {
    let mut engine = fixture();
    let w = engine.world_mut();
    pasture(w);
    let sheep = place(w, SHEEP, 0, 8, 9);
    let butcher = place(w, "steppe_slaughter_site", 0, 5, 9);
    let raider = place(w, "scout_cavalry", 1, 7, 9);
    let guard = place(w, "scout_cavalry", 0, 8, 8);
    scan(w, 0);
    scan(w, 10);
    assert_eq!(own_stock(w), 1); // Exactly tied; lower raider ID is not a claim.
    order(w, 0, butcher, &[sheep as i32]);
    assert!(
        w.mechanics
            .as_ref()
            .unwrap()
            .slaughter
            .contains_key(&butcher)
    );
    w.kill_entity(guard);
    scan(w, 20);
    assert_eq!(own_stock(w), 0);
    assert!(
        !w.mechanics
            .as_ref()
            .unwrap()
            .slaughter
            .contains_key(&butcher)
    );
    assert!(slaughter_choices(w, 0)[&butcher].is_empty());
    w.entities
        .get_mut(sheep)
        .unwrap()
        .replace_waypoints(vec![Vec2i { x: 4000, y: 9000 }]);
    scan(w, 30);
    assert_eq!(w.entities.get(sheep).unwrap().waypoints.len(), 1);
    w.kill_entity(raider);
    scan(w, 40);
    assert_eq!(own_stock(w), 0); // No automatic return to the site owner.
    place(w, "scout_cavalry", 0, 7, 9);
    w.treaty_remaining_ticks = 1;
    scan(w, 50);
    assert_eq!(own_stock(w), 0);
    w.treaty_remaining_ticks = 0;
    for (tick, seat) in [(60, 1), (70, 0)] {
        w.players
            .get_mut(&seat)
            .unwrap()
            .truces
            .insert(1 - seat, tick as i32 + 1);
        scan(w, tick);
        assert_eq!(own_stock(w), 0);
    }
    scan(w, 80);
    scan(w, 90);
    assert_eq!(own_stock(w), 1);
    assert!(w.entities.get(sheep).unwrap().waypoints.is_empty());
    assert_eq!(slaughter_choices(w, 0)[&butcher], [sheep as i32]);
    let transfers: Vec<_> = w
        .events
        .iter()
        .filter_map(|e| match e {
            SimEvent::HerdDrivenOff {
                former_owner_id,
                player_id,
                ..
            } => Some((*former_owner_id, *player_id)),
            _ => None,
        })
        .collect();
    assert_eq!(transfers, [(0, 1), (1, 0)]);
}

#[test]
fn stolen_mounts_release_the_old_reservation_but_never_pay_for_a_free_company() {
    let mut engine = fixture();
    let w = engine.world_mut();
    pasture(w);
    let stable = place(w, "barracks", 0, 2, 2);
    let def = w.definition(0, "knight").unwrap().clone();
    let size = def.regiment.as_ref().unwrap().size;
    for i in 0..size {
        place(w, HORSE, 0, 8, 7 + i);
    }
    scan(w, 0);
    assert!(reserve(w, 0, stable, 0, &def));
    let raider = place(w, "scout_cavalry", 1, 7, 9);
    scan(w, 10);
    assert_eq!(reservable_count(w, 1, HORSE), size as usize);
    assert!(!ready(w, 0, stable, &def.id));
    w.kill_entity(raider);
    place(w, "scout_cavalry", 0, 7, 9);
    scan(w, 20);
    assert!(ready(w, 0, stable, &def.id));
    assert_eq!(reservable_count(w, 0, HORSE), 0);
}

#[test]
fn a_blocked_birth_waits_for_its_staggered_retry_after_space_reopens() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let key = pasture(w);
    prime(w, key);
    let due = recipes(w, 0)[key.1].birth_interval_ticks;
    let retry = 2 * SIM_TPS - (key.0 + key.1 as u32) % SIM_TPS;
    w.nav.stamp_obstacle(5, 5, 11, 11, 1, None);
    scan(w, retry - SIM_TPS + 1);
    assert_eq!(w.mechanics.as_ref().unwrap().pastures[&key].work_ticks, due);
    w.nav.stamp_obstacle(5, 5, 11, 11, -1, None);
    scan(w, retry - 1);
    assert_eq!(own_stock(w), 0);
    scan(w, retry);
    assert_eq!(own_stock(w), 1);
    assert_eq!(w.mechanics.as_ref().unwrap().pastures[&key].work_ticks, 0);
}
