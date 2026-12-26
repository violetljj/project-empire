use super::{PlayerView, Vec2i, available, plot};
use crate::{
    content::ContentRegistry,
    desktop_ai::military::guard_post,
    engine::{Engine, MatchConfig},
};
use empire_contracts::{
    generated::{RevealMode, RulesetId, TerrainType},
    map::MapEntityPlacement,
};
use serde_json::{Value, json};
use std::sync::Arc;

fn inspect(view: &PlayerView) -> (bool, Option<Vec2i>) {
    let camp = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "barracks")
        .unwrap();
    (
        available(view, camp, &view.resolved_defs["spearman"], 3),
        guard_post::approach(view, camp, &Vec2i { x: 4500, y: 11_500 }),
    )
}

#[test]
fn a_surveyed_tree_closes_the_same_outlets_and_guard_post_as_a_full_observation() {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.terrain.fill(TerrainType::Grass);
    config.map.placements = serde_json::from_value(json!([
        {"defId":"barracks","ownerId":0,"tileX":10,"tileY":10}
    ]))
    .unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut game = Engine::new(Arc::new(registry), config).unwrap();
    let w = game.world_mut();
    let full = w.player_view(0).unwrap();
    let indexed = w.player_view_with_ratings(0, &w.power_ratings()).unwrap();
    let (open, guard) = inspect(&full);
    assert!(open);
    assert_eq!(inspect(&indexed), (open, guard.clone()));
    let guard = guard.unwrap();
    let post = (guard.x / 1000, guard.y / 1000);
    let camp = full
        .own_entities
        .iter()
        .find(|e| e.def_id == "barracks")
        .unwrap();
    let (x, y, width, height) = plot(camp, &full.resolved_defs["barracks"]);
    let doors = (x..x + width)
        .flat_map(|tx| [(tx, y - 1), (tx, y + height)])
        .chain((y..y + height).flat_map(|ty| [(x - 1, ty), (x + width, ty)]));
    for (tile_x, tile_y) in doors.filter(|&p| p != post).chain([post]) {
        w.spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: "oak_tree".into(),
                owner_id: -1,
                tile_x,
                tile_y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap();
    }
    w.update_fog();
    let full = w.player_view(0).unwrap();
    let indexed = w.player_view_with_ratings(0, &w.power_ratings()).unwrap();
    assert!(indexed.surveyed_cells()(post.0, post.1));
    let changed = inspect(&full);
    assert!(!changed.0);
    assert_ne!(changed.1, Some(guard));
    assert_eq!(inspect(&indexed), changed);
}
