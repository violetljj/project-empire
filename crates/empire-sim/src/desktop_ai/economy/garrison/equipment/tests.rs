use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, PlayerView},
};
use empire_contracts::{
    generated::{AgeId, RevealMode, RulesetId},
    map::MapEntityPlacement,
};
use serde_json::Value;
use std::sync::Arc;

fn opening() -> Engine {
    let desktop: Value = serde_json::from_slice(include_bytes!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../packages/data/src/packs/desktop/content.json"
    )))
    .unwrap();
    let civ = desktop["triggers"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|trigger| trigger["actions"].as_array().unwrap())
        .filter_map(|a| a["params"]["civilizations"].as_object())
        .flat_map(|entries| entries.iter())
        .find(|(_, entry)| entry["mechanics"]["refit"].is_object())
        .unwrap()
        .0;
    let fixture: Value = serde_json::from_str(include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/src/economy/fixtures/settlement.json"
    )))
    .unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    cfg.players[0].civ_id = civ.clone();
    cfg.ruleset = Some(RulesetId::DesktopV1);
    cfg.reveal_mode = Some(RevealMode::Visible);
    cfg.map.placements.clear();
    cfg.map.player_starts.clear();
    cfg.map.terrain.fill(TerrainType::Grass);
    let registry = ContentRegistry::from_json(include_bytes!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../empire-client/src/host/registry.generated.json"
    )))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), cfg).unwrap();
    engine.install_gameplay_systems();
    engine
}

fn place(engine: &mut Engine, def: &str, x: i32, y: i32) -> u32 {
    let id = engine
        .world_mut()
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: 0,
                tile_x: x,
                tile_y: y,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
                facing_milli_deg: 0,
            },
            true,
        )
        .unwrap();
    engine.world_mut().recompute_populations();
    id
}

fn decide(view: &PlayerView) -> (Vec<SimCommand>, BTreeSet<u32>) {
    let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
    let rule = sites.city.rules.as_ref().unwrap().refit.as_ref().unwrap();
    let mut reserved = BTreeSet::new();
    let mut orders = Vec::new();
    prepare(&sites, rule, true, &mut reserved, &mut orders);
    (orders, reserved)
}

#[test]
fn muster_a_local_recruit_without_recalling_the_field_army_or_bypassing_population() {
    let mut engine = opening();
    let rules = crate::mechanics::civilization_mechanics(engine.world(), 0).unwrap();
    let rule = rules.refit.unwrap();
    let recruit = &rule.recipes[0].from_def_id;
    place(&mut engine, "town_center", 2, 4);
    place(&mut engine, &rules.chain.unwrap().foundry_def_id, 14, 15);
    let shop = place(&mut engine, &rule.armory_def_id, 16, 15);
    let distant = place(&mut engine, recruit, 12, 20);
    let view = engine.world().desktop_player_view(0).unwrap();
    assert_eq!(view.age, AgeId::Dark);
    assert_eq!(sites_arms(&view), 0);
    let (orders, reserved) = decide(&view);
    assert!(reserved.is_empty());
    assert!(
        matches!(&orders[..], [SimCommand::Train { building_id, unit_def_id, count:1, .. }]
        if *building_id == shop && unit_def_id == recruit)
    );
    let mut full = view.clone();
    full.population_cap = full.population;
    assert!(decide(&full).0.is_empty());
    let mut broke = view;
    broke.resources.food = 0;
    assert!(decide(&broke).0.is_empty());
    engine.step(&orders);
    let queued = engine.world().desktop_player_view(0).unwrap();
    assert!(
        queued
            .own_entities
            .iter()
            .find(|e| e.id == shop)
            .unwrap()
            .production_queue
            .iter()
            .any(|q| &q.id == recruit)
    );
    assert!(decide(&queued).0.is_empty());
    let local = place(&mut engine, recruit, 14, 13);
    let (orders, reserved) = decide(&engine.world().desktop_player_view(0).unwrap());
    assert_eq!(reserved, BTreeSet::from([local]));
    assert!(matches!(&orders[..], [SimCommand::Move { entity_ids, .. }] if entity_ids == &[local]));
    assert!(!reserved.contains(&distant));
}

fn sites_arms(view: &PlayerView) -> i32 {
    view.desktop_city
        .as_ref()
        .unwrap()
        .mechanics
        .as_ref()
        .unwrap()
        .chain
        .as_ref()
        .unwrap()
        .arms
}
