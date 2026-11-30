use std::sync::Arc;

use empire_contracts::{
    generated::{EntityActionState as Action, TerrainType, TickCommandBundle},
    map::MapEntityPlacement,
};
use serde_json::{Value, json};

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
};

use super::EconomySystem;

#[test]
fn thaw_keeps_missing_rally_until_building_topology_changes() {
    let fixture: Value =
        serde_json::from_str(include_str!("fixtures/settlement.json")).expect("settlement fixture");
    let content: Value = serde_json::from_str(include_str!("../ai/fixtures/pure.json"))
        .expect("base AI fixture definitions");
    let mut registry_data = fixture["registry"].clone();
    registry_data["entities"]
        .as_array_mut()
        .expect("fixture definitions")
        .extend(
            content["definitions"]
                .as_array()
                .expect("AI definitions")
                .iter()
                .filter(|def| matches!(def["id"].as_str(), Some("dock" | "fishing_boat")))
                .cloned(),
        );
    let registry = Arc::new(
        ContentRegistry::from_json(&serde_json::to_vec(&registry_data).expect("base content"))
            .expect("content registry"),
    );
    let mut config: MatchConfig =
        serde_json::from_value(fixture["config"].clone()).expect("settlement map configuration");
    config.map.terrain.fill(TerrainType::ShallowWater);
    config.map.placements.clear();
    config.map.player_starts.clear();
    config.seasons_enabled = Some(false);
    let mut engine = Engine::new(registry, config).expect("isolated harbor fixture");
    engine.add_system(EconomySystem::default());
    let dock = engine
        .world_mut()
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: "dock".to_owned(),
                owner_id: 0,
                tile_x: 7,
                tile_y: 7,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .expect("frozen dock");
    let has_rally = |engine: &Engine| {
        engine
            .world()
            .entities
            .get(dock)
            .expect("dock intact")
            .rally_point
            .is_some()
    };
    engine.world_mut().nav.set_winter_freeze(true);
    engine.step(&[]);
    assert!(!has_rally(&engine));
    engine.world_mut().nav.set_winter_freeze(false);
    engine.step(&[]);
    assert!(!has_rally(&engine));
    engine
        .world_mut()
        .rebuild_resolved_defs(0)
        .expect("refresh seat rules");
    engine.step(&[]);
    assert!(has_rally(&engine));
}

fn projection(world: &World) -> Value {
    let player = &world.players[&0];
    let entities: Vec<_> = world
        .entities
        .iter()
        .filter(|entity| entity.action != Action::Dead)
        .map(|entity| {
            let queue: Vec<_> = entity
                .production_queue
                .iter()
                .map(|item| json!([item.id, item.progress_ticks, item.total_ticks]))
                .collect();
            json!([
                entity.id,
                entity.def_id,
                entity.x,
                entity.y,
                entity.hp,
                entity.construction_work_done,
                entity.is_complete,
                entity.resource_remaining,
                entity.gather_accum_milli,
                entity.carry_amount,
                entity.carry_type,
                entity.gather_target_id,
                entity.drop_off_target_id,
                entity.villager_role,
                entity.action,
                queue,
            ])
        })
        .collect();
    json!({
        "resources": player.resources,
        "population": player.population,
        "populationCap": player.population_cap,
        "score": player.score,
        "prices": world.market_prices,
        "entities": entities,
    })
}

#[test]
fn settlement_phases_match_typescript() {
    let fixture: Value = serde_json::from_str(include_str!("fixtures/settlement.json"))
        .expect("valid function fixture");
    let registry =
        ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"]).expect("valid JSON"))
            .expect("valid content registry");
    let config: MatchConfig =
        serde_json::from_value(fixture["config"].clone()).expect("valid match config");
    let foundation: MapEntityPlacement =
        serde_json::from_value(fixture["foundation"].clone()).expect("valid fixture foundation");
    let commands: Vec<TickCommandBundle> =
        serde_json::from_value(fixture["commandLog"].clone()).expect("valid fixture commands");
    let mut engine = Engine::new(Arc::new(registry), config).expect("playable settlement fixture");
    engine.add_system(EconomySystem::default());
    let world = engine.world_mut();
    let site = world
        .spawn_entity_at_tile(&foundation, false)
        .expect("fixture foundation spawns");
    world
        .entities
        .get_mut(4)
        .expect("farm exists")
        .resource_remaining = Some(2);
    for id in [6, 7] {
        let builder = world.entities.get_mut(id).expect("builder exists");
        builder.action = Action::Building;
        builder.target_entity_id = Some(site);
    }
    world
        .players
        .get_mut(&0)
        .expect("owner exists")
        .resources
        .gold = 500;
    world.flags.instant_build = true;

    let mut snapshots = fixture["snapshots"]
        .as_array()
        .expect("fixture snapshots")
        .iter()
        .peekable();
    let steps = fixture["steps"].as_u64().expect("fixture tick count") as u32;
    for tick in 0..steps {
        let commands = commands
            .iter()
            .find(|bundle| bundle.tick == tick)
            .map_or(&[][..], |bundle| bundle.commands.as_slice());
        engine.step(commands);
        // Use the stationary world shared by the TypeScript fixture.
        for entity in engine.world_mut().entities.iter_mut() {
            if entity.action == Action::Moving {
                entity.action = Action::Idle;
                entity.replace_waypoints(Vec::new());
            }
        }
        let boundary = tick + 1;
        if snapshots
            .peek()
            .is_some_and(|next| next["boundary"].as_u64() == Some(u64::from(boundary)))
        {
            let expected = &snapshots.next().expect("boundary is checked")["expected"];
            let actual = projection(engine.world());
            for key in [
                "resources",
                "population",
                "populationCap",
                "score",
                "prices",
            ] {
                assert_eq!(actual[key], expected[key], "{key} at boundary {boundary}");
            }
            let rust = actual["entities"].as_array().expect("entities");
            let typescript = expected["entities"].as_array().expect("entities");
            assert_eq!(
                rust.len(),
                typescript.len(),
                "entity count at boundary {boundary}"
            );
            for (entity, expected) in rust.iter().zip(typescript) {
                assert_eq!(
                    entity, expected,
                    "entity {} at boundary {boundary}",
                    entity[0]
                );
            }
        }
    }
    assert!(snapshots.next().is_none());
}
