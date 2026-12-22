use super::*;
use crate::battlefield::bridges::{deck_height, span};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology, VertexAttributeValues};
use empire_contracts::map::TerrainType;

fn crossing(across_x: bool, width: i32, style: MapBridgeStyle) -> MapDocument {
    let wet = |i| (3..10).contains(&if across_x { i % 13 } else { i / 13 });
    let bridge = MapBridge {
        id: "vault".into(),
        style,
        start_tile_x: if across_x { 10 } else { 6 },
        start_tile_y: if across_x { 6 } else { 10 },
        end_tile_x: if across_x { 2 } else { 6 },
        end_tile_y: if across_x { 6 } else { 2 },
        width_tiles: width,
        deck_height_offset: 0.4,
    };
    MapDocument {
        format_version: 1,
        id: "ford".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 2439,
        width: 13,
        height: 13,
        elevation: (0..169).map(|i| i32::from(!wet(i))).collect(),
        terrain: (0..169)
            .map(|i| {
                if wet(i) {
                    TerrainType::DeepWater
                } else {
                    TerrainType::Dirt
                }
            })
            .collect(),
        player_starts: vec![],
        placements: vec![],
        bridges: Some(vec![bridge]),
        territory: None,
        triggers: vec![],
    }
}

fn profile(map: &MapDocument) -> Vault {
    let bridge = &map.bridges.as_ref().unwrap()[0];
    Vault::fit(map, bridge, &span(bridge)).unwrap()
}

#[test]
fn two_wide_archways_and_no_step_at_either_bank() {
    for width in [3, 5] {
        let v = profile(&crossing(true, width, MapBridgeStyle::Stone));
        for side in [-1.0, 1.0] {
            let opening = v.crest + v.lift(side * 0.611 / HALF) - (PAVING - 0.35082) * v.vertical;
            assert!(opening - v.level > 0.82);
            assert!((v.height(6.5 + side * v.radius, 6.5) - 0.75).abs() < 0.0001);
        }
        assert!(v.placement().translation.y < v.level);
    }
    for style in [MapBridgeStyle::Wood, MapBridgeStyle::EastAsia] {
        let map = crossing(true, 3, style);
        assert_eq!(deck_height(&map, 6.5, 6.5), Some(1.15));
    }
}

#[test]
fn level_bank_approaches_clear_the_water_without_lifting_the_ends() {
    for x_span in [false, true] {
        for style in [MapBridgeStyle::Wood, MapBridgeStyle::EastAsia] {
            let mut map = crossing(x_span, 3, style);
            map.elevation.fill(0);
            map.bridges.as_mut().unwrap()[0].deck_height_offset = 0.15;
            let sample = |along: f32| {
                if x_span {
                    deck_height(&map, along, 6.5).unwrap()
                } else {
                    deck_height(&map, 6.5, along).unwrap()
                }
            };
            assert!(sample(2.).abs() < 0.001 && sample(10.999).abs() < 0.001);
            for i in 0..=70 {
                assert!(sample(3. + i as f32 * 0.1) > 0.39);
            }
        }
    }
}

// The royal causeway has just three quads, the older arched paving has twenty.
fn pavers(source: courses::Profile) -> Mesh {
    let mut points = vec![];
    let mut uv = vec![];
    let cross_sections = if source.crown > 0.0 {
        (-10..=10).map(|i| i as f32 / 10.0).collect::<Vec<_>>()
    } else {
        vec![-1.0, -10.0 / 11.0, 10.0 / 11.0, 1.0]
    };
    let mut indices = vec![];
    for u in cross_sections {
        let j = points.len() as u32;
        if j > 0 {
            indices.extend([j - 2, j - 1, j, j, j - 1, j + 1]);
        }
        for z in [-0.41, 0.41] {
            let y = if source.crown > 0.0 {
                (PAVING - source.crown * u * u) / source.scale.y
            } else if u.abs() == 1.0 {
                PAVING - LIP
            } else {
                PAVING
            };
            points.push([u * HALF / source.scale.x, y, z]);
            uv.push([u, z]);
        }
    }
    let n = points.len();
    Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::MAIN_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, points)
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; n])
    .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, vec![[1., 0., 0., 1.]; n])
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![[1.; 4]; n])
    .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv)
    .with_inserted_indices(Indices::U32(indices))
}

#[test]
fn all_pavers_keep_their_uv_area_and_actor_height_on_both_axes() {
    let arched = courses::Profile::read(&GltfExtras {
        value: r#"{"bridgeDeckLength":2.6,"bridgeDeckBase":0.2816667,"bridgeDeckRise":0.0996667}"#
            .into(),
    })
    .unwrap();
    for (across_x, width, source) in [(true, 5, courses::Profile::FLAT), (false, 4, arched)] {
        let map = crossing(across_x, width, MapBridgeStyle::Stone);
        let v = profile(&map);
        let mesh = courses::fit(&pavers(source), &v, source).unwrap();
        let VertexAttributeValues::Float32x3(points) =
            mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap()
        else {
            panic!()
        };
        let VertexAttributeValues::Float32x2(uv) = mesh.attribute(Mesh::ATTRIBUTE_UV_0).unwrap()
        else {
            panic!()
        };
        for (p, tex) in points.iter().zip(uv) {
            assert!((p[0] / HALF - tex[0]).abs() < 0.00001 && (p[2] - tex[1]).abs() < 0.00001);
        }
        let mut area = 0.0;
        for tri in points.as_chunks::<3>().0 {
            let [a, b, c] = tri.map(Vec3::from);
            let size = 0.5 * (b - a).cross(c - a).y;
            assert!(size > 0.);
            area += size;
            let p = v.placement().transform_point((a + b + c) / 3.0);
            assert!((deck_height(&map, p.x, p.z).unwrap() - p.y).abs() < 0.003);
        }
        assert!((area - 2.0 * HALF * 0.82).abs() < 0.0001);
    }
}
