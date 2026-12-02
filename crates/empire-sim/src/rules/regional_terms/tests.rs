use std::sync::Arc;

use empire_contracts::generated::{
    MapEntityPlacement, MapRegion, MapRegionBlockers, MapTerritory, PlayerStartSlot,
    RegionBlockerKind, RegionValue, RegionValueKind, RulesetId, SimCommand,
    SimCommandProposeTermsKind, SimEvent, TerrainType, Vec2i,
};
use serde_json::Value;

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
    rules::{terms, territory, victory},
};

fn spear(owner_id: i32, tile_x: i32, tile_y: i32) -> MapEntityPlacement {
    MapEntityPlacement {
        def_id: "spearman".into(),
        owner_id,
        tile_x,
        tile_y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}

fn fixture(seats: i32, blocked: bool) -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.diplomacy_locked = Some(false);
    let base = config.players[0].clone();
    config.players = (0..seats)
        .map(|player_id| {
            let mut player = base.clone();
            player.player_id = player_id;
            player.team = player_id;
            player
        })
        .collect();
    let map = &mut config.map;
    map.width = 32;
    map.height = 32;
    map.elevation = vec![0; 1024];
    map.terrain = vec![TerrainType::Grass; 1024];
    map.placements.clear();
    map.player_starts = (0..seats)
        .map(|player_index| PlayerStartSlot {
            player_index,
            tile_x: (2 * player_index + 1) * 32 / (2 * seats),
            tile_y: 8,
        })
        .collect();
    map.territory = Some(MapTerritory {
        tile_region_indices: (0..1024).map(|i| (i % 32) * seats / 32).collect(),
        regions: map
            .player_starts
            .iter()
            .map(|start| {
                let tile = Vec2i {
                    x: start.tile_x,
                    y: start.tile_y,
                };
                MapRegion {
                    id: format!("region-{}", start.player_index),
                    name: format!("边境{}", start.player_index + 1),
                    capture_tile: tile.clone(),
                    values: vec![RegionValue {
                        kind: RegionValueKind::StrategicPass,
                        tile,
                    }],
                    blockers: (blocked && start.player_index == 1).then(|| {
                        vec![MapRegionBlockers {
                            kind: RegionBlockerKind::BanditCamp,
                            placement_indices: vec![0],
                        }]
                    }),
                }
            })
            .collect(),
    });
    if blocked {
        map.placements
            .push(spear(-1, map.player_starts[1].tile_x, 10));
    }
    Engine::new(Arc::new(registry), config).unwrap()
}

fn propose_and_accept(world: &mut World, kind: SimCommandProposeTermsKind) {
    terms::command(
        world,
        &SimCommand::ProposeTerms {
            player_id: 1,
            queued: None,
            target_player_id: 0,
            kind,
            subject_id: 1,
        },
    );
    let offer_id = world
        .terms_offers
        .values()
        .next()
        .expect("proposed terms")
        .id;
    terms::command(
        world,
        &SimCommand::RespondTerms {
            player_id: 0,
            queued: None,
            offer_id,
            accept: true,
        },
    );
}

#[test]
fn regional_tribute_pays_on_schedule_and_ends_on_independence() {
    let mut engine = fixture(3, false);
    let world = engine.world_mut();
    let territory = world.territory.as_ref().expect("territory enabled");
    let interval = territory.config.tribute_interval_ticks;
    let amount = territory.config.tribute_gold;
    world.players.get_mut(&1).unwrap().resources.gold = 20_000;
    propose_and_accept(world, SimCommandProposeTermsKind::Vassalage);
    assert_eq!(world.players[&1].overlord_id, Some(0));

    let starting_gold = world.players[&0].resources.gold;
    world.tick = interval - 1;
    terms::step(world);
    assert_eq!(world.players[&0].resources.gold, starting_gold);
    world.tick = interval;
    terms::step(world);
    assert_eq!(world.players[&0].resources.gold, starting_gold + amount);
    assert_eq!(world.players[&1].resources.gold, 20_000 - amount);

    world.players.get_mut(&0).unwrap().war_weariness = 60;
    terms::command(
        world,
        &SimCommand::DeclareIndependence {
            player_id: 1,
            queued: None,
        },
    );
    assert_eq!(world.players[&1].overlord_id, None);
    world.tick = interval * 2;
    terms::step(world);
    assert_eq!(world.players[&0].resources.gold, starting_gold + amount);
}

#[test]
fn regional_conquest_waits_for_surrender_or_fealty() {
    for kind in [
        SimCommandProposeTermsKind::Surrender,
        SimCommandProposeTermsKind::Vassalage,
    ] {
        let mut engine = fixture(2, false);
        let world = engine.world_mut();
        victory::step(world);
        assert!(world.game_over.is_none());
        propose_and_accept(world, kind);
        if kind == SimCommandProposeTermsKind::Surrender {
            let regions = world.territory.as_ref().unwrap().regions();
            assert_eq!(regions[1].owner, Some(0));
        }
        victory::step(world);
        assert!(matches!(
            &world.game_over,
            Some(SimEvent::GameOver { winner_team: 0, reason, .. }) if reason == "conquest"
        ));
    }
}

#[test]
fn regional_capture_waits_for_blockers_and_contest_then_preserves_legal_title() {
    let mut engine = fixture(2, true);
    let world = engine.world_mut();
    let territory = world.territory.as_ref().unwrap();
    let capture_ticks = territory.config.capture_ticks;
    let loss = territory.config.region_loss_weariness;
    let x = world.map.player_starts[1].tile_x;
    let blocker = world.entities.iter().find(|e| e.owner_id == -1).unwrap().id;
    let opening_armies: Vec<_> = world
        .entities
        .iter()
        .filter(|e| e.owner_id >= 0 && territory::military(world, e))
        .map(|e| e.id)
        .collect();
    for unit in opening_armies {
        world.kill_entity(unit);
    }
    world
        .spawn_entity_at_tile(&spear(0, x - 1, 8), true)
        .unwrap();
    let tick = |world: &mut World| {
        territory::step(world);
        world.tick += 1;
    };
    let observe = |world: &World| world.region_views(-1).unwrap().remove(1);
    tick(world);
    assert_eq!(observe(world).capture.unwrap().progress_permille, 0);
    world.kill_entity(blocker);
    let defender = world
        .spawn_entity_at_tile(&spear(1, x + 1, 8), true)
        .unwrap();
    tick(world);
    let contested = observe(world).capture.unwrap();
    assert!(contested.contested);
    assert_eq!(contested.progress_permille, 0);
    world.kill_entity(defender);
    for _ in 0..capture_ticks {
        tick(world);
    }
    let captured = observe(world);
    assert_eq!(captured.controller_player_id, Some(0));
    assert_eq!(captured.owner_player_id, Some(1));
    assert_eq!(world.players[&1].war_weariness, loss);
}
