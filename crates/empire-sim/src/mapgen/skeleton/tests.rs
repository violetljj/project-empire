use super::*;
use empire_contracts::generated::{MapTerritory, RegionBlockerKind, RegionValueKind, TerrainType};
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
fn rolling_ground_keeps_both_homes_and_the_oasis_level() {
    let (registry, mut def) = open_map();
    def.biome = MapSkeletonDefBiome::Steppe;
    def.sites.push(
        serde_json::from_value(json!({
            "id":"oasis","kind":"oasis","radiusTiles":3,
            "candidates":[{"x":0.29,"y":0.55}],
            "contents":[{"defId":"berry_bush","count":{"min":6,"max":6}}]
        }))
        .unwrap(),
    );
    let map = generate(&registry, &def, 1000, 2, true).unwrap().map;
    let h = &map.elevation;
    let w = map.width as usize;
    assert!(h.contains(&4));
    assert!(h.iter().eq(h.iter().rev()));
    for (i, &level) in h.iter().enumerate() {
        if i % w > 0 {
            assert!(h[i - 1].abs_diff(level) <= 1);
        }
        if i >= w {
            assert!(h[i - w].abs_diff(level) <= 1);
        }
    }
    for start in &map.player_starts {
        for x in start.tile_x - 7..=start.tile_x + 7 {
            for y in start.tile_y - 7..=start.tile_y + 7 {
                assert_eq!(h[(y * map.width + x) as usize], 1);
            }
        }
    }
    for p in map.placements.iter().filter(|p| p.def_id == "berry_bush") {
        let i = (p.tile_y * map.width + p.tile_x) as usize;
        for j in [i - 1, i + 1, i - w, i + w] {
            assert_eq!(h[i], h[j]);
        }
    }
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

#[test]
fn paired_lake_captures_use_opposite_harbours_even_if_one_shore_is_occupied() {
    let (registry, mut def) = open_map();
    // Exercise the desktop opt-in without loading the full launch map via Node.
    def.id = "twin_river_crossings".into();
    def.regions[0].territory_names = Some(vec!["North".into(), "South".into()]);
    def.regions.push(
        serde_json::from_value(json!({
            "id": "upper_bay", "kind": "lake", "territoryNames": ["A", "B"],
            "centre": {"x": 0.40, "y": 0.36}, "radiusTiles": 7
        }))
        .unwrap(),
    );
    def.sites.push(
        serde_json::from_value(json!({
            "id": "port", "kind": "harbour", "radiusTiles": 6,
            "candidates": [{"x": 0.39, "y": 0.28}], "regionValue": "trade_chokepoint"
        }))
        .unwrap(),
    );
    let mut map = generate_desktop(&registry, &def, 1207, 2, false)
        .unwrap()
        .map;
    let layer = map.territory.take().unwrap();
    assert_eq!(map, generate(&registry, &def, 1207, 2, false).unwrap().map);
    let check = |layer: &MapTerritory| {
        let a = &layer.regions[2].capture_tile;
        let b = &layer.regions[3].capture_tile;
        assert_eq!((a.x + b.x, a.y + b.y), (95, 95));
        assert!(a.y < 34 && b.y > 61);
        for (region, p) in [(2, a), (3, b)] {
            assert_eq!(layer.tile_region_indices[(96 * p.y + p.x) as usize], region);
        }
    };
    check(&layer);

    // Replay just the final territorial pass. A non-blocking shrine on the
    // second harbour must force *both* markers to a different legal pair.
    let blocked = &layer.regions[3].capture_tile;
    map.placements.push(
        serde_json::from_value(json!({
            "defId": "sacred_site", "ownerId": -1, "tileX": blocked.x, "tileY": blocked.y
        }))
        .unwrap(),
    );
    let moved = markers(&registry, &def, &map);
    check(&moved);
    assert_ne!(moved.regions[3].capture_tile, *blocked);

    def.id = "test_meadow".into();
    let plain = markers(&registry, &def, &map);
    assert_eq!(plain.regions[..2], moved.regions[..2]);
    assert_eq!(plain.tile_region_indices, moved.tile_region_indices);
    assert!(plain.regions[3].capture_tile.y < 61);
}

// Fixed, single-candidate two-seat fixtures, no site blockers or jitter.
fn markers(registry: &ContentRegistry, def: &MapSkeletonDef, map: &MapDocument) -> MapTerritory {
    let layout = layout::resolve(def, 2, map.width, false, &mut SeededRng::new(1)).unwrap();
    let allocation = economy::Allocation {
        homes: vec![(0..map.placements.len()).collect(); 2],
        sites: vec![vec![]; layout.sites.len()],
    };
    let indices: Vec<_> = (0..map.placements.len() as i32).map(Some).collect();
    territory::Authored::load(registry, def)
        .unwrap()
        .unwrap()
        .layer(registry, def, map, &layout, &allocation, &indices)
        .unwrap()
}

#[test]
fn inward_home_flags_clear_the_actual_town_centre_and_its_obstructed_fallback() {
    let (registry, mut def) = open_map();
    def.regions[0].territory_names = Some(vec!["North".into(), "South".into()]);
    let mut map = generate(&registry, &def, 42, 2, false).unwrap().map;
    let check = |map: &MapDocument| {
        let layer = markers(&registry, &def, map);
        let raw = &registry.raw_entity("town_center").unwrap()["footprint"];
        let fp = serde_json::from_value(raw.clone()).unwrap();
        let nav = crate::nav::NavGrid::new(map);
        for (s, region) in map.player_starts.iter().zip(&layer.regions) {
            let yard =
                crate::engine::muster::Yard::project_opening(&nav, &fp, (s.tile_x, s.tile_y));
            let (x, y) = yard.corner();
            let p = &region.capture_tile;
            assert!(
                !(x..x + fp.tiles_x.unwrap()).contains(&p.x)
                    || !(y..y + fp.tiles_y.unwrap()).contains(&p.y)
            );
            assert!(nav.is_walkable(p.x, p.y, crate::nav::LAND, None, None));
        }
        layer
    };
    let inward = check(&map);
    let (a, b) = (
        &inward.regions[0].capture_tile,
        &inward.regions[1].capture_tile,
    );
    assert_eq!((a.x + b.x, a.y + b.y), (map.width - 1, map.height - 1));

    // This independent scenario overrides the global rules without inwardMuster.
    let mut legacy = def.clone();
    legacy.id = "hegemony_review".into();
    let old = markers(&registry, &legacy, &map);
    let old_flag = &old.regions[1].capture_tile;
    assert_ne!(b, old_flag);
    map.terrain[(old_flag.y * map.width + old_flag.x) as usize] = TerrainType::DeepWater;
    let fallback = check(&map);
    assert_ne!(&fallback.regions[1].capture_tile, b);
}
