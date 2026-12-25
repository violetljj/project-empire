use super::*;
use empire_contracts::map::{MapBridge, MapBridgeStyle};
use empire_host::battlefield::WaterArea;

fn field(w: i32) -> MapDocument {
    MapDocument {
        format_version: 1,
        id: "skeleton_test".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 1,
        width: w,
        height: w,
        elevation: vec![1; (w * w) as usize],
        terrain: vec![TerrainType::Grass; (w * w) as usize],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    }
}

fn wet(map: &mut MapDocument, x: i32, z: i32) -> usize {
    let i = (x + z * map.width) as usize;
    map.terrain[i] = TerrainType::DeepWater;
    map.elevation[i] = 0;
    i
}

#[test]
fn the_pass_requires_two_real_shoulders_and_never_the_centre_tile() {
    let mut map = field(100);
    let mut rock = Vec::new();
    for (x, y) in [(42, 36), (36, 42)] {
        for i in x - 1..x + 2 {
            for j in y - 1..y + 2 {
                let index = (i + j * map.width) as usize;
                map.terrain[index] = TerrainType::Rock;
                map.elevation[index] = 4;
                rock.push(index);
            }
        }
    }
    let mut scene = Ensemble::default();
    uplands::gates(&map, &rock[..9], &mut scene);
    assert!(scene.0.is_empty());
    uplands::gates(&map, &rock, &mut scene);
    assert_eq!(scene.0.len(), 2);
    for part in scene.0 {
        assert_eq!(tile(&map, part.rest.translation.xz()), Some(TerrainType::Rock));
        assert!(part.mesh.finish().count_vertices() > 500);
    }
    let mut gold = Ensemble::default();
    uplands::headframes(&map, &rock, &mut gold);
    assert_eq!(gold.0.len(), 1);
}

#[test]
fn stone_bridge_survey_is_reversible_and_respects_the_wider_even_lane() {
    let mut map = field(28);
    for z in 8..19 {
        for x in 0..28 {
            wet(&mut map, x, z);
        }
    }
    let mut b = MapBridge {
        id: "arch".into(),
        style: MapBridgeStyle::Stone,
        start_tile_x: 13,
        end_tile_x: 13,
        start_tile_y: 7,
        end_tile_y: 19,
        width_tiles: 4,
        deck_height_offset: 0.4,
    };
    let before = ford::Span::survey(&map, &b).expect("surveyed bridge");
    assert_eq!(before.centre, Vec2::new(14., 13.5));
    std::mem::swap(&mut b.start_tile_y, &mut b.end_tile_y);
    assert_eq!(
        before.centre,
        ford::Span::survey(&map, &b).expect("reverse survey").centre
    );
    map.bridges = Some(vec![b]);
    for key in ["twin_river_crossings", "longwater_demesne"] {
        map.template_id = key.into();
        let mut scene = Ensemble::default();
        ford::crossings(&map, &mut scene);
        assert_eq!(scene.0.len(), 5);
        let mut vertices = 0;
        for part in scene.0 {
            assert!(part.rest.translation.is_finite());
            if let Some(kind) = part.motion {
                assert!(part.water.is_some());
                let motion = Motion {
                    rest: part.rest,
                    kind,
                };
                let same = motion.at(34.);
                assert_ne!(motion.at(35.), same);
                assert_eq!(motion.at(34.), same);
            }
            vertices += part.mesh.finish().count_vertices();
        }
        assert!((1000..160_000).contains(&vertices), "{key} {vertices}");
    }
}

#[test]
fn clear_rim_of_an_isolated_spring_not_a_river_ford() {
    let mut map = field(16);
    let mut pool = WaterArea {
        cells: vec![],
        open_edges: [false; 4],
    };
    for z in 5..12 {
        for x in 5..12 {
            pool.cells.push(wet(&mut map, x, z));
        }
    }
    let mut scene = Ensemble::default();
    let first = pool.cells[0];
    map.terrain[first] = TerrainType::ShallowWater;
    grass::rings(&map, std::slice::from_ref(&pool), &mut scene);
    assert!(scene.0.is_empty());
    map.terrain[first] = TerrainType::DeepWater;
    grass::rings(&map, &[pool], &mut scene);
    assert_eq!(scene.0.len(), 4);
    assert_eq!(scene.0.iter().filter(|part| part.motion.is_some()).count(), 3);
}
