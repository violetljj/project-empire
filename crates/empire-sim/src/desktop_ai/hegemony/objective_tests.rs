use std::{collections::BTreeMap, sync::Arc};

use empire_contracts::generated::{RevealMode, RulesetId};
use serde_json::{Value, json};

use super::{Route, army::Task, objectives, strategy::Intent};
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

pub(super) fn district_scene() -> Engine {
    district_terrain(|_| {})
}

fn district_terrain(edit: impl FnOnce(&mut empire_contracts::generated::MapDocument)) -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    let map = &mut config.map;
    edit(map);
    map.placements = serde_json::from_value(json!([
        {"defId":"wild_boar","ownerId":-1,"tileX":18,"tileY":20},
        {"defId":"wild_boar","ownerId":-1,"tileX":16,"tileY":5},
        {"defId":"militia","ownerId":0,"tileX":16,"tileY":4}
    ]))
    .unwrap();
    map.player_starts = serde_json::from_value(json!([
        {"playerIndex":0,"tileX":3,"tileY":4}
    ]))
    .unwrap();
    let indices: Vec<_> = (0..map.height * map.width)
        .map(|i| i32::from(i % map.width >= 12))
        .collect();
    map.territory = Some(serde_json::from_value(json!({
        "tileRegionIndices":indices,
        "regions":[
            {"id":"home","name":"Home","captureTile":{"x":3,"y":4},"values":[{"kind":"core_resource","tile":{"x":3,"y":4}}]},
            {"id":"frontier","name":"Frontier","captureTile":{"x":16,"y":4},"values":[{"kind":"core_resource","tile":{"x":16,"y":4}}],
             "blockers":[{"kind":"wild_beasts","placementIndices":[0]}]}
        ]
    })).unwrap());
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.world_mut().update_fog();
    engine
}

#[test]
fn clearing_a_district_targets_its_visible_blocker_not_other_hunt_or_the_marker() {
    let engine = district_scene();
    let world = engine.world();
    let view = world.player_view(0).unwrap();
    let blockers: Vec<_> = world.visible_region_blockers(0).collect();
    assert_eq!(blockers.len(), 1);
    assert!(
        view.discovered_resources
            .iter()
            .any(|hunter| hunter.id == blockers[0])
    );
    let target = |known: Option<&[u32]>| {
        objectives::target(
            &view,
            &[],
            Intent {
                route: Some(Route::Diplomacy),
                ..Intent::default()
            },
            &BTreeMap::new(),
            None,
            known,
        )
        .map(|(task, _)| task)
    };
    assert_eq!(target(Some(&blockers)), Some(Task::Raid(blockers[0])));
    assert!(matches!(target(Some(&[])), Some(Task::Take { .. })));
    assert!(matches!(target(None), Some(Task::Take { .. })));
}

#[test]
fn diplomatic_seat_trades_only_across_two_secure_discovered_districts() {
    use empire_contracts::{
        generated::SimCommand,
        map::{MapEntityPlacement, TerrainType},
    };
    let mut engine = district_terrain(|map| {
        for y in 0..map.height {
            map.terrain[(y * map.width + 12) as usize] = if (8..=10).contains(&y) {
                TerrainType::ShallowWater
            } else {
                TerrainType::DeepWater
            };
        }
        map.bridges = Some(
            serde_json::from_value(json!([{
                 "id":"crossing", "style":"stone", "startTileX":11, "startTileY":15,
                 "endTileX":13, "endTileY":15, "widthTiles":1, "deckHeightOffset":0
            }]))
            .unwrap(),
        );
    });
    let mut add = |def: &str, owner, x| {
        engine
            .world_mut()
            .spawn_entity_at_tile(
                &MapEntityPlacement {
                    def_id: def.into(),
                    owner_id: owner,
                    tile_x: x,
                    tile_y: 8,
                    facing_milli_deg: 0,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                },
                true,
            )
            .unwrap()
    };
    let source = add("market", 0, 3);
    let cart = add("trade_cart", 0, 7);
    let partner = add("neutral_market", -1, 17);
    let builder = add("villager", 0, 8);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = empire_contracts::generated::AgeId::Feudal;
    view.resources.wood = 1000;
    assert!(super::road::traversable(&view, 12, 8));
    assert!(super::road::traversable(&view, 12, 15));
    assert!(!super::road::traversable(&view, 12, 12));
    for region in view.regions.as_mut().unwrap() {
        region.controller_player_id = Some(0);
        region.owner_player_id = Some(0);
        region.occupied_value_permille = None;
    }
    let policy = super::Profiles::default().for_civilization(&view.civ_id);
    assert_eq!(policy.route, Route::Diplomacy);
    let mut orders = Vec::new();
    let mut routes = super::trade::Routes::default();
    let known = std::mem::take(&mut view.visible_objectives);
    routes.plan(&view, policy, None, &mut orders);
    assert!(orders.is_empty() && !routes.has_lane());
    view.visible_objectives = known;
    view.regions.as_mut().unwrap()[1].occupied_value_permille = Some(500);
    view.tick += 600;
    routes.plan(&view, policy, None, &mut orders);
    assert!(orders.is_empty() && !routes.has_lane());
    view.regions.as_mut().unwrap()[1].occupied_value_permille = None;
    view.tick += 600;
    let mut missing = view.clone();
    // The starting town supplies additional residents. Keep just one available
    // builder in the outpost case, so the order cannot name a phantom worker.
    missing.own_entities.retain(|e| e.id != source && (e.def_id != "villager" || e.id == builder));
    let mut outpost = super::trade::Routes::default();
    outpost.plan(&missing, policy, None, &mut orders);
    assert!(matches!(&orders[..],
        [SimCommand::Build { building_def_id, builder_ids, tile_x, .. }]
            if building_def_id == "market" && builder_ids == &[builder] && *tile_x + 3 <= 12
    ), "expected a home market, got {orders:?}");
    orders.clear();
    routes.plan(&view, policy, None, &mut orders);
    assert!(matches!(&orders[..],
        [SimCommand::Trade { entity_ids, target_market_id, .. }]
            if entity_ids == &[cart] && *target_market_id == partner as i32
    ));
    assert!(
        !routes.in_service(&view),
        "a declined order must not claim guards"
    );
    engine.install_gameplay_systems();
    engine.step(&orders);
    view.own_entities = engine.world().player_view(0).unwrap().own_entities;
    assert!(routes.in_service(&view));
    view.regions.as_mut().unwrap()[1].controller_player_id = None;
    assert!(!routes.in_service(&view));
}
