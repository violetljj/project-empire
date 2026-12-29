use super::*;
use empire_contracts::map::PlayerStartSlot;

fn grassland() -> MapDocument {
    MapDocument {
        format_version: 1,
        id: "ridge".into(),
        name: String::new(),
        template_id: "grass_sea".into(),
        seed: 1000,
        width: 32,
        height: 32,
        elevation: vec![0; 1024],
        terrain: (0..1024)
            .map(|i| {
                if i % 32 == 17 {
                    TerrainType::Dirt
                } else {
                    TerrainType::Grass
                }
            })
            .collect(),
        player_starts: vec![PlayerStartSlot {
            player_index: 0,
            tile_x: 8,
            tile_y: 8,
        }],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    }
}

#[test]
fn delta_grows_reedmace_by_the_channel_but_not_across_the_ford() {
    let mut map = grassland();
    map.template_id = "six_rivers".into();
    map.elevation.fill(1);
    for i in 0..map.terrain.len() {
        if (22..28).contains(&(i % 32)) {
            map.elevation[i] = 0;
            map.terrain[i] = if (12..20).contains(&(i / 32)) {
                TerrainType::ShallowWater
            } else {
                TerrainType::DeepWater
            };
        }
    }
    let rows = survey(&map, std::iter::empty());
    assert!(rows.iter().any(|p| p.form == Form::Reedmace));
    for p in rows.iter().filter(|p| p.form == Form::Reedmace) {
        let bank = p.patch.middle.floor().as_ivec2();
        assert!(matches!(bank.x, 21 | 28));
        assert!(!(12..20).contains(&bank.y));
    }
}

#[test]
fn a_prop_clips_only_its_own_cell_and_no_drift_occupies_the_road_or_start() {
    let map = grassland();
    let mut original = survey(&map, std::iter::empty());
    assert!(original.len() > 2);
    let prop = original[0].patch.middle;
    for plant in &original {
        for point in plant.patch.samples() {
            let cell = point.floor().as_ivec2();
            assert_ne!(cell.x, 17);
            assert!((cell - IVec2::splat(8)).abs().max_element() > CLEARING);
        }
    }
    original.retain(|plant| {
        plant
            .patch
            .samples()
            .into_iter()
            .all(|p| p.floor() != prop.floor())
    });
    let clipped = survey(&map, std::iter::once(prop));
    let pose = |p: &Plant| (p.patch.middle, p.patch.half, p.variant, p.size);
    assert!(original.iter().map(pose).eq(clipped.iter().map(pose)));
}
