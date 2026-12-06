use std::{collections::BTreeMap, sync::Arc};

use empire_contracts::generated::{RevealMode, RulesetId};
use serde_json::{Value, json};

use super::{Route, army::Task, objectives, strategy::Intent};
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

pub(super) fn district_scene() -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    let map = &mut config.map;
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
