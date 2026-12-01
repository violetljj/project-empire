use super::*;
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
