use super::*;
use empire_contracts::generated::{RegionBlockerKind, RegionValueKind};
use serde_json::json;

fn open_map() -> (ContentRegistry, MapSkeletonDef) {
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../empire-client/src/host/registry.generated.json");
    let registry = ContentRegistry::from_json(&std::fs::read(path).unwrap()).unwrap();
    let centre = json!({"x":0.22,"y":0.22});
    let data = json!({
        "id":"test_meadow","displayName":"Meadow","question":"Open country",
        "biome":"temperate","lightPreset":"noon","sizes":[{"seats":2,"sizeTiles":96}],
        "symmetry":{"kind":"rotate","order":2},"minSpawnPathTiles":30,"forestCover":0,
        "regions":[{"id":"home","kind":"home","centre":centre,"radiusTiles":14,"seatSlot":0,"exits":2}],
        "sites":[{"id":"spawn","kind":"start","candidates":[centre],"seatSlot":0}]
    });
    (registry, serde_json::from_value(data).unwrap())
}

#[test]
fn document_is_byte_stable_and_uses_the_requested_seed() {
    let (registry, def) = open_map();
    for competitive in [false, true] {
        let run = || generate(&registry, &def, 42, 2, competitive).unwrap().map;
        let map = run();
        if !competitive {
            floor::assert_floor_regressions(&registry, &map);
            landscape::assert_cliff_and_dressing(&map);
        }
        assert_eq!(map.seed, 42);
        assert_eq!(
            serde_json::to_vec(&map).unwrap(),
            serde_json::to_vec(&run()).unwrap()
        );
    }
}

#[test]
fn impossible_walking_distance_exhausts_sixteen_distinct_subseeds() {
    let (registry, mut def) = open_map();
    let mut random_start = def.clone();
    random_start.sites[0].candidates.insert(
        0,
        empire_contracts::generated::SkeletonPoint { x: 0.5, y: 0.5 },
    );
    let recovered = generate(&registry, &random_start, 0, 2, true).unwrap();
    let first = &recovered.report.attempts[0];
    assert!(first.error.as_deref().unwrap().contains("same start"));
    assert!(first.draws[1].picks[0].shared);
    assert!(recovered.report.attempts.len() >= 2);
    assert!(recovered.report.passed);

    def.min_spawn_path_tiles = 512;
    let err = generate(&registry, &def, 42, 2, false).unwrap_err();
    assert!(!err.report.passed);
    assert_eq!(err.report.attempts.len(), 16);
    let seeds: std::collections::BTreeSet<_> =
        err.report.attempts.iter().map(|a| a.sub_seed).collect();
    assert_eq!(seeds.len(), 16);
    assert!(
        err.report
            .attempts
            .iter()
            .all(|a| a.floor.as_ref().is_some_and(|f| !f.spawn_distance))
    );
}

#[test]
fn point_objective_at_a_road_endpoint_remains_reachable() {
    let (registry, mut def) = open_map();
    let centre = json!({"x": 0.5, "y": 0.5});
    def.lines.push(
        serde_json::from_value(json!({
            "id": "road", "kind": "road", "widthTiles": 2,
            "points": [{"x": 0.3, "y": 0.3}, centre]
        }))
        .unwrap(),
    );
    def.sites.push(
        serde_json::from_value(json!({
            "id": "shrine", "kind": "sacred_site", "radiusTiles": 0,
            "candidates": [centre],
            "contents": [{"defId": "sacred_site", "count": {"min": 1, "max": 1}}]
        }))
        .unwrap(),
    );
    let map = generate(&registry, &def, 42, 2, false).unwrap().map;
    assert!(
        map.placements
            .iter()
            .any(|p| p.def_id == "sacred_site" && (p.tile_x, p.tile_y) == (48, 48))
    );
}

#[test]
fn desktop_territory_keeps_named_anchors_and_final_neutral_placement_indices() {
    let (registry, mut def) = open_map();
    let centre = json!({"x": 0.5, "y": 0.5});
    def.regions.push(
        serde_json::from_value(json!({
            "id": "centre", "kind": "midfield", "centre": centre, "radiusTiles": 8
        }))
        .unwrap(),
    );
    let authored: territory::Authored = serde_json::from_value(json!({
        "regions": {"home": ["西甸", "东甸"], "centre": ["商丘"]},
        "sites": [{
            "id": "market", "kind": "market", "candidates": [centre], "radiusTiles": 4,
            "regionValue": "neutral_city",
            "contents": [{"defId": "neutral_market", "count": {"min": 1, "max": 1}}]
        }, {
            "id": "guard", "kind": "hunt", "candidates": [{"x": 0.47, "y": 0.52}], "radiusTiles": 3,
            "regionBlocker": "wild_beasts",
            "contents": [{"defId": "wild_boar", "count": {"min": 1, "max": 1}}]
        }]
    }))
    .unwrap();
    assert!(
        generate(&registry, &def, 42, 2, false)
            .unwrap()
            .map
            .territory
            .is_none()
    );
    let augmented = authored.with_sites(&def).unwrap();
    let regular = generate(&registry, &augmented, 42, 2, false).unwrap().map;
    let market = regular
        .placements
        .iter()
        .find(|p| p.def_id == "neutral_market")
        .unwrap();
    assert_eq!(
        (market.footprint_tiles_x, market.footprint_tiles_y),
        (Some(2), Some(2))
    );
    let map = generate_with(&registry, &augmented, 42, 2, false, Some(&authored))
        .unwrap()
        .map;
    let layer = map.territory.unwrap();
    let region_at = |x, y| layer.tile_region_indices[(y * map.width + x) as usize] as usize;
    let starts: Vec<_> = map
        .player_starts
        .iter()
        .map(|s| region_at(s.tile_x, s.tile_y))
        .collect();
    assert_ne!(starts[0], starts[1]);
    assert_eq!(layer.regions.len(), 3);
    for (index, region) in layer.regions.iter().enumerate() {
        assert!(!region.name.is_ascii());
        assert_eq!(
            region_at(region.capture_tile.x, region.capture_tile.y),
            index
        );
        assert!(!region.values.is_empty());
    }
    let centre = layer
        .regions
        .iter()
        .position(|region| region.name == "商丘")
        .unwrap();
    let region = &layer.regions[centre];
    assert!(
        region
            .values
            .iter()
            .any(|value| value.kind == RegionValueKind::NeutralCity)
    );
    let blockers = region.blockers.as_ref().unwrap();
    assert_eq!(blockers[0].kind, RegionBlockerKind::WildBeasts);
    assert_eq!(blockers[0].placement_indices.len(), 2);
    for &index in &blockers[0].placement_indices {
        let placement = &map.placements[index as usize];
        assert_eq!(placement.def_id, "wild_boar");
        assert_eq!(placement.owner_id, -1);
        assert_eq!(region_at(placement.tile_x, placement.tile_y), centre);
    }
}
