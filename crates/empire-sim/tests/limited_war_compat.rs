use std::sync::Arc;

use empire_contracts::generated::{RulesetId, SimCommand};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use serde_json::{Value, json};

// Only the pre-occupation rules used by this fixture are supplied. Leaving the
// whole trigger out would silently load the *current* bundled desktop rules.
fn legacy_match() -> Engine {
    let mut registry: Value = serde_json::from_slice(include_bytes!(
        "../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    registry["triggers"] = json!([{
        "id": "desktop_limited_war", "event": "onTick", "enabled": true,
        "actions": [{"type": "limited_war", "params": {
            "captureTicks": 120, "captureRadiusTiles": 6, "regionLossWeariness": 20,
            "tributeGold": 30, "tributeIntervalTicks": 400,
            "hegemony": {"economy": {"minGuardedTradeRoutes": 1, "minWealth": 14000,
                "holdTicks": 2400}, "minRegionPermille": 285, "diplomaticHoldTicks": 26400}
        }}]
    }]);
    let registry = ContentRegistry::from_json(&serde_json::to_vec(&registry).unwrap()).unwrap();
    let fixture: Value =
        serde_json::from_str(include_str!("../src/economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.diplomacy_locked = Some(false);
    let mut opponent = config.players[0].clone();
    opponent.player_id = 1;
    opponent.team = 1;
    config.players.push(opponent);
    let map = &mut config.map;
    map.player_starts = serde_json::from_value(json!([
        {"playerIndex":0,"tileX":4,"tileY":3},{"playerIndex":1,"tileX":19,"tileY":3}
    ]))
    .unwrap();
    // Standard seats spawn a town center and starting troops at their slot;
    // put the two capture points well away from these garrisons.
    map.placements = serde_json::from_value(json!([
        {"defId":"spearman","ownerId":0,"tileX":19,"tileY":20}
    ]))
    .unwrap();
    let regions: Vec<_> = map
        .player_starts
        .iter()
        .map(|start| {
            let tile = json!({"x":start.tile_x,"y":20});
            json!({"id":format!("home-{}",start.player_index),"name":"Home","captureTile":tile,
            "values":[{"kind":"strategic_pass","tile":tile}]})
        })
        .collect();
    let tiles: Vec<_> = (0..map.width * map.height)
        .map(|i| i32::from(i % map.width >= map.width / 2))
        .collect();
    map.territory =
        Some(serde_json::from_value(json!({"regions":regions,"tileRegionIndices":tiles})).unwrap());
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.install_gameplay_systems();
    engine
}

#[test]
fn unconfigured_occupation_matches_the_step_two_engine_every_tick() {
    // One FNV-1a digest per 100 state hashes; each expected segment was
    // recorded independently using the unmodified 7fd215c9 simulation crate.
    const EXPECTED: [u64; 7] = [
        0xb1c4a3f07560b0fb,
        0x9d7b86c4690684ac,
        0x97247210d3d86081,
        0x54c13962154a44db,
        0x6b0f165620475515,
        0xa638e863dd66143b,
        0x1dbb14c4a1ef67c1,
    ];
    let mut engine = legacy_match();
    let spear = engine
        .world()
        .entities
        .iter()
        .find(|e| e.owner_id == 0 && e.def_id == "spearman" && e.y >= 18_000)
        .unwrap()
        .id;
    let withdraw = SimCommand::DeleteEntity {
        player_id: 0,
        queued: None,
        entity_ids: vec![spear],
    };
    let mut actual = [0xcbf29ce484222325_u64; 7];
    for tick in 0..700 {
        engine.step(if tick == 150 {
            std::slice::from_ref(&withdraw)
        } else {
            &[]
        });
        for byte in engine.state_hash().to_le_bytes() {
            actual[tick / 100] = (actual[tick / 100] ^ u64::from(byte)).wrapping_mul(0x100000001b3);
        }
        if tick == 149 || tick == 699 {
            // Without the six opt-in keys the vacant occupation must persist.
            let occupied = engine
                .world()
                .region_views(-1)
                .unwrap()
                .into_iter()
                .find(|r| r.id == "home-1")
                .unwrap();
            assert_eq!(
                (occupied.owner_player_id, occupied.controller_player_id),
                (Some(1), Some(0))
            );
        }
    }
    assert_eq!(actual, EXPECTED);
}
